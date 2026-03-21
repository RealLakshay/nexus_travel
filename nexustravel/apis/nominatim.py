from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import GeoLocation
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Common misspellings / alternate names → canonical city name
_CITY_CORRECTIONS: dict[str, str] = {
    "banglore": "Bangalore, India",
    "bangalor": "Bangalore, India",
    "bengaluru": "Bangalore, India",
    "manglore": "Mangalore, India",
    "mangaluru": "Mangalore, India",
    "dilli": "Delhi, India",
    "new delhi": "New Delhi, India",
    "bombay": "Mumbai, India",
    "madras": "Chennai, India",
    "calcutta": "Kolkata, India",
    "pondicherry": "Puducherry, India",
    "trivandrum": "Thiruvananthapuram, India",
    "benaras": "Varanasi, India",
    "mysore": "Mysuru, India",
    "baroda": "Vadodara, India",
    "poona": "Pune, India",
    "cochi": "Kochi, India",
    "cochin": "Kochi, India",
    "new york": "New York, USA",
    "newyork": "New York, USA",
    "london": "London, United Kingdom",
    "paris": "Paris, France",
    "rome": "Rome, Italy",
    "tokyo": "Tokyo, Japan",
    "peking": "Beijing, China",
    "prague": "Prague, Czech Republic",
}


def _correct_city_name(query: str) -> str:
    """Apply common spelling corrections and add country hints."""
    normalized = query.strip().lower()

    # Direct match
    if normalized in _CITY_CORRECTIONS:
        corrected = _CITY_CORRECTIONS[normalized]
        log.info("City name corrected: %r -> %r", query, corrected)
        return corrected

    # Fuzzy match (catch close misspellings)
    best_match = None
    best_ratio = 0.0
    for key, value in _CITY_CORRECTIONS.items():
        ratio = SequenceMatcher(None, normalized, key).ratio()
        if ratio > best_ratio and ratio >= 0.80:
            best_ratio = ratio
            best_match = value

    if best_match:
        log.info(
            "City name fuzzy-corrected: %r -> %r (%.0f%% match)",
            query, best_match, best_ratio * 100,
        )
        return best_match

    return query


class NominatimClient(BaseAPIClient):
    """OpenStreetMap Nominatim geocoding client.

    Docs: https://nominatim.org/release-docs/develop/api/Search/
    """

    BASE_URL = "https://nominatim.openstreetmap.org"
    RATE_LIMIT: float = settings.rate_limit_nominatim

    async def __aenter__(self) -> NominatimClient:
        await super().__aenter__()
        assert self._session is not None
        self._session.headers.update(
            {"User-Agent": settings.nominatim_user_agent}
        )
        return self

    async def geocode(self, query: str) -> GeoLocation | None:
        """Forward geocode a place name → lat/lon.

        Applies spelling corrections and fetches multiple results to
        pick the best match (preferring cities/towns over random POIs).
        """
        corrected = _correct_city_name(query)

        data: list[dict[str, Any]] = await self.get(
            "search",
            params={
                "q": corrected,
                "format": "json",
                "limit": "5",
                "addressdetails": "1",
            },
        )
        if not data:
            log.warning("Nominatim: no results for %r", query)
            return None

        # Prefer results that are cities/towns/villages over random POIs
        hit = self._pick_best_hit(data, query)
        return GeoLocation(
            lat=float(hit["lat"]),
            lon=float(hit["lon"]),
            name=hit.get("display_name", query),
        )

    @staticmethod
    def _pick_best_hit(
        results: list[dict[str, Any]], original_query: str
    ) -> dict[str, Any]:
        """Pick the best geocoding result, preferring cities over POIs."""
        # Priority types (higher = better)
        type_priority = {
            "city": 10,
            "town": 9,
            "village": 8,
            "municipality": 8,
            "administrative": 7,
            "suburb": 5,
            "hamlet": 4,
        }

        best = results[0]
        best_score = 0

        for hit in results:
            score = 0
            hit_type = hit.get("type", "")
            hit_class = hit.get("class", "")

            # Boost for being a place/boundary (city-like)
            if hit_class in ("place", "boundary"):
                score += 5
            score += type_priority.get(hit_type, 0)

            # Boost for importance (Nominatim's own ranking)
            score += float(hit.get("importance", 0)) * 3

            if score > best_score:
                best_score = score
                best = hit

        return best

    async def reverse(self, lat: float, lon: float) -> str:
        """Reverse geocode lat/lon → display name."""
        data: dict[str, Any] = await self.get(
            "reverse",
            params={"lat": str(lat), "lon": str(lon), "format": "json"},
        )
        return data.get("display_name", "")

    async def get_bounding_box(
        self, query: str
    ) -> tuple[float, float, float, float] | None:
        """Return (south, north, west, east) bounding box for a place."""
        corrected = _correct_city_name(query)
        data: list[dict[str, Any]] = await self.get(
            "search",
            params={"q": corrected, "format": "json", "limit": "1"},
        )
        if not data or "boundingbox" not in data[0]:
            return None

        bb = data[0]["boundingbox"]  # [south, north, west, east] as strings
        return float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3])
