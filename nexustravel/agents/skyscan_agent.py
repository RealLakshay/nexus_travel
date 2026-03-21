"""SkyScan agent -searches flights using Nominatim + OpenSky.

When OpenSky returns no results (future dates, API limits), generates
distance-based flight estimates using geocoded airport coordinates.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.opensky import OpenSkyClient
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import FlightOption, GeoLocation, TravelQuery

# Known airlines per route region (for realistic estimates)
_AIRLINES: dict[str, list[tuple[str, str]]] = {
    "europe": [
        ("AF", "Air France"),
        ("LH", "Lufthansa"),
        ("BA", "British Airways"),
        ("AZ", "ITA Airways"),
        ("VY", "Vueling"),
        ("FR", "Ryanair"),
        ("U2", "easyJet"),
        ("KL", "KLM"),
    ],
    "asia": [
        ("SQ", "Singapore Airlines"),
        ("TG", "Thai Airways"),
        ("AI", "Air India"),
        ("EK", "Emirates"),
        ("CX", "Cathay Pacific"),
        ("NH", "ANA"),
    ],
    "americas": [
        ("AA", "American Airlines"),
        ("UA", "United Airlines"),
        ("DL", "Delta"),
        ("WN", "Southwest"),
        ("B6", "JetBlue"),
    ],
    "default": [
        ("QR", "Qatar Airways"),
        ("EK", "Emirates"),
        ("TK", "Turkish Airlines"),
        ("LH", "Lufthansa"),
    ],
}

# ICAO prefix → region
_ICAO_REGION: dict[str, str] = {
    "K": "americas", "C": "americas",  # US, Canada
    "E": "europe", "L": "europe",      # Northern/Southern Europe
    "V": "asia", "W": "asia", "R": "asia", "Z": "asia",  # Asia
    "O": "asia",  # Middle East
    "Y": "default",  # Australia
    "D": "default", "H": "default",  # Africa
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class SkyScanAgent(BaseAgent):
    """Finds flight options between origin and destination."""

    role = AgentRole.FLIGHTS

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)
        self._opensky = OpenSkyClient()
        self._nominatim = NominatimClient()

    async def execute(
        self, query: TravelQuery, context: dict[str, Any]
    ) -> list[FlightOption]:
        self.emit_thought("Looking up airports for origin and destination...")

        async with self._opensky, self._nominatim:
            # Resolve ICAO codes
            origin_icaos = self._opensky.icao_for_city(query.origin)
            dest_icaos = self._opensky.icao_for_city(query.destination)

            # Geocode both cities for distance calculation
            origin_geo = context.get("origin_geo")
            dest_geo = context.get("geo")

            if not origin_geo:
                origin_geo = await self._nominatim.geocode(query.origin)
            if not dest_geo:
                dest_geo = await self._nominatim.geocode(query.destination)

            if not origin_icaos:
                self.emit_thought(
                    f"No ICAO code for '{query.origin}' -will use estimates",
                    detail="City not in ICAO lookup table",
                )
            if not dest_icaos:
                self.emit_thought(
                    f"No ICAO code for '{query.destination}' -will use estimates",
                    detail="City not in ICAO lookup table",
                )

            # Try OpenSky first (works for recent/past dates)
            all_flights: list[FlightOption] = []
            if origin_icaos and dest_icaos:
                self.emit_thought(
                    f"Querying OpenSky: {origin_icaos[0]} -> {dest_icaos[0]}...",
                    detail=f"Date: {query.start_date}",
                )
                for o_icao in origin_icaos[:2]:
                    for d_icao in dest_icaos[:2]:
                        try:
                            flights = await self._opensky.search_flights(
                                o_icao, d_icao, query.start_date
                            )
                            all_flights.extend(flights)
                        except Exception as exc:
                            # OpenSky returns 404 for future dates - expected
                            exc_str = str(exc)
                            if "404" in exc_str or "Not Found" in exc_str:
                                self.emit_thought(
                                    f"OpenSky has no data for {o_icao} to {d_icao} (future date)",
                                    detail="Will use distance-based estimates",
                                )
                            else:
                                self.emit_thought(
                                    f"OpenSky unavailable for {o_icao} to {d_icao}",
                                    is_error=True,
                                    detail=f"Reason: {type(exc).__name__}",
                                )

            # Fallback: generate distance-based estimates
            if not all_flights and origin_geo and dest_geo:
                self.emit_thought(
                    "OpenSky returned no results (future date or API limit) -generating estimates...",
                    detail="Using geocoded distance + known airline data",
                )
                all_flights = self._generate_estimates(
                    query, origin_geo, dest_geo,
                    origin_icaos[0] if origin_icaos else query.origin[:3].upper(),
                    dest_icaos[0] if dest_icaos else query.destination[:3].upper(),
                )

            # Sort by price
            all_flights.sort(key=lambda f: f.price)

            self.emit_thought(
                f"Found {len(all_flights)} flight option(s)",
                is_complete=True,
                detail=f"Cheapest: ${all_flights[0].price:.0f}"
                if all_flights
                else "Could not find or estimate flights",
            )
            return all_flights

    def _generate_estimates(
        self,
        query: TravelQuery,
        origin_geo: GeoLocation,
        dest_geo: GeoLocation,
        origin_code: str,
        dest_code: str,
    ) -> list[FlightOption]:
        """Generate realistic flight estimates based on distance."""
        dist_km = _haversine_km(
            origin_geo.lat, origin_geo.lon, dest_geo.lat, dest_geo.lon
        )
        # Flight duration: ~800 km/h cruise speed + 30 min overhead
        base_duration = int((dist_km / 800) * 60 + 30)

        # Price model: base $50 + $0.08/km, varies by airline type
        base_price = 50 + dist_km * 0.08

        # Pick airlines based on region
        region = _ICAO_REGION.get(dest_code[0], "default")
        airlines = _AIRLINES.get(region, _AIRLINES["default"])

        # Use a seeded RNG for reproducibility per route+date
        seed = hash(f"{origin_code}-{dest_code}-{query.start_date}")
        rng = random.Random(seed)

        flights: list[FlightOption] = []
        departure_base = datetime(
            query.start_date.year, query.start_date.month, query.start_date.day,
            6, 0, tzinfo=timezone.utc,
        )

        # Generate 4-8 flight options at different times
        num_flights = min(len(airlines), rng.randint(4, 8))
        selected = rng.sample(airlines, num_flights)

        for i, (code, name) in enumerate(selected):
            # Vary departure time (6:00 - 22:00)
            dep_offset = timedelta(hours=rng.uniform(0, 16))
            dep_time = departure_base + dep_offset

            # Vary duration slightly (+/- 15%)
            duration = int(base_duration * rng.uniform(0.85, 1.15))

            arr_time = dep_time + timedelta(minutes=duration)

            # Price varies by airline: budget ~0.7x, premium ~1.4x
            price_mult = rng.uniform(0.6, 1.5)
            price = round(base_price * price_mult, 2)

            # Some flights have stops
            stops = 0
            if dist_km > 3000 and rng.random() < 0.3:
                stops = 1
                duration += rng.randint(60, 120)
                price *= 0.85  # connecting flights slightly cheaper

            flight_num = f"{code}{rng.randint(100, 9999)}"
            flights.append(
                FlightOption(
                    airline=name,
                    flight_number=flight_num,
                    origin=origin_code,
                    destination=dest_code,
                    departure=dep_time.isoformat(),
                    arrival=arr_time.isoformat(),
                    price=round(price, 2),
                    currency="USD",
                    duration_minutes=duration,
                    stops=stops,
                )
            )

        self.emit_thought(
            f"Generated {len(flights)} estimated flights ({dist_km:.0f} km route)",
            detail=f"Duration ~{base_duration // 60}h {base_duration % 60}m, prices ${base_price * 0.6:.0f}–${base_price * 1.5:.0f}",
        )
        return flights
