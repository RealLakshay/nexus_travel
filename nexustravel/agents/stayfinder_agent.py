"""StayFinder agent — searches hotels using Nominatim + Overpass."""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.overpass import OverpassClient
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import HotelOption, TravelQuery


class StayFinderAgent(BaseAgent):
    """Finds hotel and accommodation options at the destination."""

    role = AgentRole.HOTELS

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)
        self._nominatim = NominatimClient()
        self._overpass = OverpassClient()

    async def execute(
        self, query: TravelQuery, context: dict[str, Any]
    ) -> list[HotelOption]:
        self.emit_thought("Getting area boundaries for hotel search...")

        async with self._nominatim, self._overpass:
            # Get bounding box — prefer context (shared geocoding), else query
            bbox = context.get("bbox")
            if not bbox:
                self.emit_thought("Geocoding destination for bounding box...")
                bbox = await self._nominatim.get_bounding_box(query.destination)

            if not bbox:
                self.emit_thought(
                    f"Could not find boundaries for '{query.destination}'",
                    is_error=True,
                    is_complete=True,
                )
                return []

            south, north, west, east = bbox
            self.emit_thought(
                f"Searching hotels in {query.destination}...",
                detail=f"Bbox: ({south:.2f}, {north:.2f}, {west:.2f}, {east:.2f})",
            )

            try:
                hotels = await self._overpass.search_hotels(
                    south, north, west, east, limit=50
                )
            except Exception as exc:
                self.emit_thought(
                    f"Overpass error: {exc}",
                    is_error=True,
                    is_complete=True,
                )
                return []

            # Sort by price
            hotels.sort(key=lambda h: h.price_per_night)

            self.emit_thought(
                f"Found {len(hotels)} hotel(s)",
                is_complete=True,
                detail=f"Price range: ${hotels[0].price_per_night:.0f}–${hotels[-1].price_per_night:.0f}/night"
                if hotels
                else "No hotels found",
            )
            return hotels
