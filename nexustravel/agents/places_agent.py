"""Places agent — searches attractions using Nominatim + OpenTripMap."""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.opentripmap import OpenTripMapClient
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import Attraction, GeoLocation, TravelQuery


# Map user-facing interest names to valid OpenTripMap API kinds.
# "food" and "nature" are NOT valid — use "foods" and "natural" instead.
_INTEREST_TO_KINDS: dict[str, str] = {
    "beaches": "beaches",
    "nature": "natural",
    "food": "foods",
    "art": "cultural",
    "music": "theatres_and_entertainments",
    "sports": "sport",
    "shopping": "amusements",
}


class PlacesAgent(BaseAgent):
    """Finds attractions and points of interest at the destination."""

    role = AgentRole.ACTIVITIES

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)
        self._nominatim = NominatimClient()
        self._otm = OpenTripMapClient()

    async def execute(
        self, query: TravelQuery, context: dict[str, Any]
    ) -> list[Attraction]:
        self.emit_thought("Locating coordinates for attraction search...")

        async with self._nominatim, self._otm:
            # Get coordinates — prefer context (shared geocoding)
            geo: GeoLocation | None = context.get("geo")
            if not geo:
                self.emit_thought("Geocoding destination...")
                geo = await self._nominatim.geocode(query.destination)

            if not geo:
                self.emit_thought(
                    f"Could not geocode '{query.destination}'",
                    is_error=True,
                    is_complete=True,
                )
                return []

            # Build kinds filter from preferences
            interests = list(query.preferences.get("interests", []))
            broaden_search = bool(query.preferences.get("broaden_search", False))
            if broaden_search:
                expanded = set(interests) | {
                    "interesting_places",
                    "museums",
                    "historic",
                    "natural",
                    "architecture",
                    "cultural",
                }
                interests = sorted(expanded)

            interests = [_INTEREST_TO_KINDS.get(i, i) for i in interests]
            kinds = ",".join(interests) if interests else "interesting_places"
            radius = 15000 if broaden_search else 10000
            limit = 80 if broaden_search else 50

            self.emit_thought(
                f"Searching attractions near {query.destination}...",
                detail=(
                    f"Categories: {kinds}"
                    f"{' (broadened)' if broaden_search else ''}"
                ),
            )

            if not self._otm.is_configured():
                self.emit_thought(
                    "OpenTripMap API key not configured, skipping attractions.",
                    detail="Set OPENTRIPMAP_API_KEY in .env to enable this source.",
                    is_complete=True,
                )
                return []

            try:
                attractions = await self._otm.search_radius(
                    geo.lat,
                    geo.lon,
                    radius=radius,
                    kinds=kinds,
                    limit=limit,
                )
            except Exception as exc:
                message = str(exc)
                if "401" in message or "Unauthorized" in message:
                    self.emit_thought(
                        "OpenTripMap rejected the API key (401), skipping attractions.",
                        detail="Update OPENTRIPMAP_API_KEY in .env with a valid key.",
                        is_complete=True,
                    )
                    return []
                self.emit_thought(
                    f"OpenTripMap error: {exc}",
                    is_error=True,
                    is_complete=True,
                )
                return []

            # Deduplicate by name (case-insensitive)
            seen: set[str] = set()
            unique: list[Attraction] = []
            for a in attractions:
                key = a.name.lower().strip()
                if key not in seen:
                    seen.add(key)
                    unique.append(a)

            self.emit_thought(
                f"Found {len(unique)} attraction(s)",
                is_complete=True,
                detail=f"({len(attractions) - len(unique)} duplicates removed)"
                if len(attractions) != len(unique)
                else "",
            )
            return unique
