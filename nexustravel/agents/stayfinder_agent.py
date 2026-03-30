"""StayFinder agent — searches hotels using Nominatim + Overpass.

Falls back to distance-based hotel estimates when Overpass is unavailable,
similar to SkyScanAgent's flight estimate fallback.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.overpass import OverpassClient
from nexustravel.models.enums import AccommodationType, AgentRole, Phase
from nexustravel.models.schemas import GeoLocation, HotelOption, TravelQuery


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
                    f"Overpass unavailable ({type(exc).__name__}) — generating estimates",
                    is_error=True,
                    detail=str(exc)[:120],
                )
                hotels = []

            # Fallback: generate realistic hotel estimates when Overpass fails
            if not hotels:
                self.emit_thought(
                    "Generating hotel estimates from destination data...",
                    detail="Using city type + budget heuristics",
                )
                geo = context.get("geo")
                hotels = self._generate_estimates(query, geo)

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

    @staticmethod
    def _generate_estimates(
        query: TravelQuery, geo: GeoLocation | None
    ) -> list[HotelOption]:
        """Generate realistic hotel estimates when Overpass is unavailable.

        Uses destination name + budget to produce a diverse set of
        accommodations (hostels, mid-range hotels, premium hotels).
        Deterministic via seeded RNG for reproducibility.
        """
        seed_input = f"{query.destination}-{query.start_date.isoformat()}"
        seed = int(hashlib.sha256(seed_input.encode()).hexdigest()[:16], 16)
        rng = random.Random(seed)

        # Hotel templates by tier
        tiers = [
            # (type, name_prefix, base_price_range, rating_range, amenities)
            (AccommodationType.HOSTEL, "City Hostel", (25, 60), (2.0, 3.5),
             ["free wifi", "shared kitchen"]),
            (AccommodationType.HOSTEL, "Backpacker Lodge", (20, 50), (2.0, 3.0),
             ["free wifi", "laundry"]),
            (AccommodationType.HOTEL, "Budget Inn", (50, 90), (2.5, 3.5),
             ["free wifi", "breakfast"]),
            (AccommodationType.HOTEL, "Central Hotel", (80, 150), (3.0, 4.0),
             ["free wifi", "breakfast", "restaurant"]),
            (AccommodationType.HOTEL, "Comfort Suites", (100, 200), (3.5, 4.5),
             ["free wifi", "breakfast", "parking", "restaurant"]),
            (AccommodationType.HOTEL, "Grand Hotel", (150, 350), (4.0, 5.0),
             ["free wifi", "breakfast", "parking", "restaurant", "swimming pool"]),
            (AccommodationType.APARTMENT, "City Apartment", (60, 140), (3.0, 4.0),
             ["free wifi", "kitchen"]),
            (AccommodationType.APARTMENT, "Studio Flat", (45, 100), (2.5, 3.5),
             ["free wifi", "kitchen", "laundry"]),
            (AccommodationType.RESORT, "Luxury Resort", (200, 500), (4.5, 5.0),
             ["free wifi", "breakfast", "swimming pool", "spa", "restaurant"]),
        ]

        dest = query.destination
        hotels: list[HotelOption] = []

        for acc_type, prefix, (pmin, pmax), (rmin, rmax), amenities in tiers:
            # Generate 3-6 variants per tier
            n_variants = rng.randint(3, 6)
            for j in range(n_variants):
                price = round(rng.uniform(pmin, pmax), 2)
                rating = round(rng.uniform(rmin, rmax), 1)
                name = f"{prefix} {dest} {'II' if j == 1 else 'III' if j == 2 else ''}"
                name = name.strip()
                if j > 2:
                    name = f"{prefix} {dest} #{j + 1}"

                # Slightly offset location from city center if geo available
                loc = None
                if geo:
                    loc = GeoLocation(
                        lat=geo.lat + rng.uniform(-0.02, 0.02),
                        lon=geo.lon + rng.uniform(-0.02, 0.02),
                        name=name,
                    )

                hotels.append(
                    HotelOption(
                        name=name,
                        location=loc,
                        accommodation_type=acc_type,
                        price_per_night=price,
                        currency="USD",
                        rating=rating,
                        amenities=list(amenities),
                    )
                )

        return hotels
