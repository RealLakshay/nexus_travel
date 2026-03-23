from __future__ import annotations

from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import Attraction, GeoLocation
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# OpenTripMap category kinds → human-readable
_CATEGORY_MAP: dict[str, str] = {
    "interesting_places": "sightseeing",
    "amusements": "entertainment",
    "sport": "sports",
    "museums": "museum",
    "theatres_and_entertainments": "entertainment",
    "historic": "historic",
    "cultural": "cultural",
    "natural": "nature",
    "religion": "religious",
    "architecture": "architecture",
    "industrial_facilities": "industrial",
    "other": "other",
}

_PLACEHOLDER_KEYS = {
    "",
    "your_opentripmap_key_here",
    "opentripmap_api_key_here",
    "replace_with_opentripmap_key",
}


class OpenTripMapClient(BaseAPIClient):
    """OpenTripMap places API client.

    Docs: https://opentripmap.io/docs
    Requires a free API key (set OPENTRIPMAP_API_KEY in .env).
    """

    BASE_URL = "https://api.opentripmap.com/0.1/en/places"
    RATE_LIMIT: float = settings.rate_limit_opentripmap

    def __init__(self) -> None:
        super().__init__()
        self._api_key = settings.opentripmap_api_key

    def is_configured(self) -> bool:
        """Return True when a non-placeholder API key is configured."""
        key = self._api_key.strip()
        return key.lower() not in _PLACEHOLDER_KEYS

    def _params(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        p = {"apikey": self._api_key}
        if extra:
            p.update(extra)
        return p

    async def geoname(self, name: str) -> dict[str, Any] | None:
        """Resolve a place name to lat/lon via OpenTripMap's geoname endpoint."""
        data = await self.get(
            "geoname",
            params=self._params({"name": name}),
        )
        if not data or data.get("status") == "NOT_FOUND":
            return None
        return data

    async def search_radius(
        self,
        lat: float,
        lon: float,
        *,
        radius: int = 10000,
        kinds: str = "interesting_places",
        limit: int = 50,
    ) -> list[Attraction]:
        """Search for attractions within a radius (meters) of a point."""
        data = await self.get(
            "radius",
            params=self._params({
                "lat": str(lat),
                "lon": str(lon),
                "radius": str(radius),
                "kinds": kinds,
                "limit": str(limit),
                "format": "json",
            }),
        )

        if not isinstance(data, list):
            log.warning("OpenTripMap radius: unexpected response type")
            return []

        attractions: list[Attraction] = []
        for item in data:
            name = item.get("name", "").strip()
            if not name:
                continue

            kind_str = item.get("kinds", "")
            category = self._parse_category(kind_str)

            attractions.append(
                Attraction(
                    name=name,
                    location=GeoLocation(
                        lat=item.get("point", {}).get("lat", lat),
                        lon=item.get("point", {}).get("lon", lon),
                        name=name,
                    ),
                    category=category,
                    description=kind_str,
                )
            )

        log.info(
            "OpenTripMap: %d attractions near (%.4f, %.4f)",
            len(attractions), lat, lon,
        )
        return attractions

    async def get_details(self, xid: str) -> dict[str, Any]:
        """Fetch full details for a specific place by its xid."""
        return await self.get(f"xid/{xid}", params=self._params())

    @staticmethod
    def _parse_category(kinds: str) -> str:
        """Extract the best human-readable category from kinds CSV."""
        for kind in kinds.split(","):
            kind = kind.strip()
            if kind in _CATEGORY_MAP:
                return _CATEGORY_MAP[kind]
        return kinds.split(",")[0].strip() if kinds else "other"
