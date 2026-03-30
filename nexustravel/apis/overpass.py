from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.enums import AccommodationType
from nexustravel.models.schemas import GeoLocation, HotelOption
from nexustravel.utils.cache import DiskCache
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Module-level cache for Overpass queries (survives across client instances)
_overpass_cache = DiskCache()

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
        # Overpass expects form-encoded POST payload (`data=...`).
        return await self._raw_query(overpass_ql)

    _FALLBACK_URLS = [
        "https://overpass-api.de/api",
        "https://lz4.overpass-api.de/api",
        "https://z.overpass-api.de/api",
    ]

    async def _raw_query(self, overpass_ql: str) -> dict[str, Any]:
        """Execute Overpass QL via form-encoded POST with endpoint fallback and caching."""
        assert self._session is not None, "Use as async context manager"

        # Check cache first (Overpass POST results don't go through base_client cache)
        cached = _overpass_cache.get("overpass", {"q": overpass_ql})
        if cached is not None:
            return cached

        last_exc: Exception | None = None
        urls = [self.BASE_URL] + [u for u in self._FALLBACK_URLS if u != self.BASE_URL]
        for url in urls:
            try:
                async with self._limiter:
                    async with self._session.post(
                        f"{url}/interpreter",
                        data={"data": overpass_ql},
                        timeout=aiohttp.ClientTimeout(total=60),
                    ) as resp:
                        if resp.status == 429:
                            retry_after = float(resp.headers.get("Retry-After", "15"))
                            retry_after = min(max(retry_after, 10.0), 60.0)
                            log.warning(
                                "Overpass endpoint %s rate limited (429), waiting %.0fs",
                                url, retry_after,
                            )
                            await asyncio.sleep(retry_after)
                            last_exc = aiohttp.ClientResponseError(
                                resp.request_info, resp.history,
                                status=429, message="Rate limited",
                            )
                            continue
                        resp.raise_for_status()
                        data = await resp.json()
                        _overpass_cache.set("overpass", data, {"q": overpass_ql})
                        return data
            except Exception as exc:
                log.warning("Overpass endpoint %s failed: %s", url, exc)
                last_exc = exc
        raise last_exc  # type: ignore[misc]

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
