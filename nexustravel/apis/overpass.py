from __future__ import annotations

from typing import Any

import aiohttp

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.enums import AccommodationType
from nexustravel.models.schemas import GeoLocation, HotelOption
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Overpass QL tag → our AccommodationType
_TAG_MAP: dict[str, AccommodationType] = {
    "hotel": AccommodationType.HOTEL,
    "hostel": AccommodationType.HOSTEL,
    "apartment": AccommodationType.APARTMENT,
    "resort": AccommodationType.RESORT,
    "guest_house": AccommodationType.HOTEL,
    "motel": AccommodationType.HOTEL,
}


class OverpassClient(BaseAPIClient):
    """OpenStreetMap Overpass API client for accommodation search.

    Docs: https://wiki.openstreetmap.org/wiki/Overpass_API
    """

    BASE_URL = "https://overpass-api.de/api"
    RATE_LIMIT: float = settings.rate_limit_overpass

    async def query(self, overpass_ql: str) -> dict[str, Any]:
        """Execute a raw Overpass QL query."""
        data = await self.post(
            "interpreter",
            json_body=None,
        )
        # Overpass expects form-encoded, not JSON; use _request directly
        return data

    async def _raw_query(self, overpass_ql: str) -> dict[str, Any]:
        """Execute Overpass QL via form-encoded POST."""
        assert self._session is not None, "Use as async context manager"
        async with self._limiter:
            async with self._session.post(
                f"{self.BASE_URL}/interpreter",
                data={"data": overpass_ql},
                timeout=aiohttp.ClientTimeout(total=60),
            ) as resp:
                resp.raise_for_status()
                return await resp.json()

    async def search_hotels(
        self,
        south: float,
        north: float,
        west: float,
        east: float,
        *,
        limit: int = 50,
    ) -> list[HotelOption]:
        """Search for accommodations within a bounding box."""
        query = f"""
        [out:json][timeout:25];
        (
          node["tourism"~"hotel|hostel|apartment|resort|guest_house|motel"]
            ({south},{west},{north},{east});
          way["tourism"~"hotel|hostel|apartment|resort|guest_house|motel"]
            ({south},{west},{north},{east});
        );
        out center {limit};
        """
        data = await self._raw_query(query)
        elements = data.get("elements", [])

        hotels: list[HotelOption] = []
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name")
            if not name:
                continue

            lat = el.get("lat") or el.get("center", {}).get("lat")
            lon = el.get("lon") or el.get("center", {}).get("lon")

            tourism_tag = tags.get("tourism", "hotel")
            acc_type = _TAG_MAP.get(tourism_tag, AccommodationType.HOTEL)

            stars = tags.get("stars")
            rating = float(stars) if stars and stars.replace(".", "").isdigit() else None

            amenities: list[str] = []
            for key in ("internet_access", "swimming_pool", "parking", "restaurant"):
                if tags.get(key) in ("yes", "free"):
                    amenities.append(key.replace("_", " "))

            hotels.append(
                HotelOption(
                    name=name,
                    location=GeoLocation(lat=lat, lon=lon, name=name)
                    if lat and lon
                    else None,
                    accommodation_type=acc_type,
                    price_per_night=self._estimate_price(acc_type, rating),
                    currency="USD",
                    rating=rating,
                    amenities=amenities,
                )
            )

        log.info(
            "Overpass: %d hotels in bbox (%.2f,%.2f,%.2f,%.2f)",
            len(hotels), south, west, north, east,
        )
        return hotels

    @staticmethod
    def _estimate_price(
        acc_type: AccommodationType, rating: float | None
    ) -> float:
        """Estimate nightly price — OSM has no pricing data."""
        base = {
            AccommodationType.HOSTEL: 30.0,
            AccommodationType.HOTEL: 100.0,
            AccommodationType.APARTMENT: 80.0,
            AccommodationType.RESORT: 200.0,
        }.get(acc_type, 100.0)
        if rating:
            base *= 1 + (rating - 3) * 0.2  # scale by star rating
        return round(max(20.0, base), 2)
