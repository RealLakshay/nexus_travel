"""Places agent — searches attractions using Nominatim + OpenTripMap."""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.opentripmap import OpenTripMapClient
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import Attraction, GeoLocation, TravelQuery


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
            interests = query.preferences.get("interests", [])
            kinds = ",".join(interests) if interests else "interesting_places"

            self.emit_thought(
                f"Searching attractions near {query.destination}...",
                detail=f"Categories: {kinds}",
            )

            try:
                attractions = await self._otm.search_radius(
                    geo.lat, geo.lon, radius=10000, kinds=kinds, limit=50
                )
            except Exception as exc:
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
