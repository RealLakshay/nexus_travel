from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import FlightOption, GeoLocation
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Major airport ICAO codes for common cities (best-effort lookup)
_CITY_ICAO: dict[str, list[str]] = {
    "new york": ["KJFK", "KEWR", "KLGA"],
    "london": ["EGLL", "EGKK", "EGLC"],
    "paris": ["LFPG", "LFPO"],
    "tokyo": ["RJTT", "RJAA"],
    "dubai": ["OMDB"],
    "singapore": ["WSSS"],
    "mumbai": ["VABB"],
    "delhi": ["VIDP"],
    "bangalore": ["VOBL"],
    "los angeles": ["KLAX"],
    "chicago": ["KORD"],
    "san francisco": ["KSFO"],
    "sydney": ["YSSY"],
    "hong kong": ["VHHH"],
    "bangkok": ["VTBS"],
    "istanbul": ["LTFM"],
    "rome": ["LIRF"],
    "berlin": ["EDDB"],
    "amsterdam": ["EHAM"],
    "madrid": ["LEMD"],
}

_AIRLINE_BY_PREFIX: dict[str, str] = {
    "AA": "American Airlines",
    "UA": "United Airlines",
    "DL": "Delta",
    "LH": "Lufthansa",
    "BA": "British Airways",
    "AF": "Air France",
    "EK": "Emirates",
    "AI": "Air India",
    "TK": "Turkish Airlines",
    "SQ": "Singapore Airlines",
    "FR": "Ryanair",
    "U2": "easyJet",
    "AZ": "ITA Airways",
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(phi2)
    x = (
        math.cos(phi1) * math.sin(phi2)
        - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    )
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def _angle_delta(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


class ADSBLolClient(BaseAPIClient):
    """ADSB.lol API client.

    Uses the public v2 endpoints and converts nearby live traffic into
    planning-friendly flight options.
    """

    BASE_URL = "https://api.adsb.lol"
    RATE_LIMIT: float = settings.rate_limit_adsb

    def __init__(self, base_url: str | None = None) -> None:
        self.BASE_URL = base_url or settings.adsb_base_url
        super().__init__()

    @staticmethod
    def icao_for_city(city: str) -> list[str]:
        return _CITY_ICAO.get(city.lower().strip(), [])

    async def get_nearby_aircraft(
        self,
        lat: float,
        lon: float,
        radius_nm: int = 120,
    ) -> list[dict[str, Any]]:
        """Fetch nearby live traffic from ADSB.lol."""
        radius_nm = max(1, min(int(radius_nm), 250))
        data = await self.get(
            f"v2/point/{lat:.5f}/{lon:.5f}/{radius_nm}",
            use_cache=False,
        )
        if not isinstance(data, dict):
            return []
        aircraft = data.get("ac", [])
        return aircraft if isinstance(aircraft, list) else []

    async def search_flights(
        self,
        origin_geo: GeoLocation,
        dest_geo: GeoLocation,
        departure_date: date,
        origin_code: str,
        dest_code: str,
        *,
        max_results: int = 20,
    ) -> list[FlightOption]:
        """Build route candidates from live aircraft near the origin."""
        route_km = _haversine_km(
            origin_geo.lat, origin_geo.lon, dest_geo.lat, dest_geo.lon
        )
        route_bearing = _bearing_deg(
            origin_geo.lat, origin_geo.lon, dest_geo.lat, dest_geo.lon
        )

        radius_nm = max(80, min(250, int(route_km / 25)))
        raw = await self.get_nearby_aircraft(
            origin_geo.lat, origin_geo.lon, radius_nm=radius_nm
        )

        candidates: list[tuple[float, str, dict[str, Any]]] = []
        seen_callsigns: set[str] = set()

        for item in raw:
            callsign = str(item.get("flight") or item.get("r") or "").strip()
            if not callsign or callsign in seen_callsigns:
                continue

            track = item.get("track")
            if isinstance(track, (int, float)):
                delta = _angle_delta(float(track), route_bearing)
            else:
                delta = 180.0

            seen_callsigns.add(callsign)
            candidates.append((delta, callsign, item))

        if not candidates:
            return []

        directional = [c for c in candidates if c[0] <= 95.0]
        chosen = sorted(directional or candidates, key=lambda x: (x[0], x[1]))[
            :max_results
        ]

        departure_base = datetime(
            departure_date.year,
            departure_date.month,
            departure_date.day,
            6,
            0,
            tzinfo=timezone.utc,
        )

        flights: list[FlightOption] = []
        for i, (heading_delta, callsign, item) in enumerate(chosen):
            gs = item.get("gs")
            try:
                speed_kmh = max(350.0, float(gs) * 1.852) if gs is not None else 780.0
            except (TypeError, ValueError):
                speed_kmh = 780.0

            duration = int(max(45, (route_km / speed_kmh) * 60 + 30))
            dep_time = departure_base + timedelta(minutes=75 * i)
            arr_time = dep_time + timedelta(minutes=duration)

            prefix = "".join(ch for ch in callsign[:2].upper() if ch.isalnum())
            airline = _AIRLINE_BY_PREFIX.get(prefix, prefix or "ADSB")
            flight_number = callsign

            price = self._estimate_price(route_km, heading_delta)
            stops = 0 if route_km < 2800 else (1 if heading_delta > 45 else 0)

            flights.append(
                FlightOption(
                    airline=airline,
                    flight_number=flight_number,
                    origin=origin_code,
                    destination=dest_code,
                    departure=dep_time.isoformat(),
                    arrival=arr_time.isoformat(),
                    price=price,
                    currency="USD",
                    duration_minutes=duration,
                    stops=stops,
                )
            )

        log.info(
            "ADSB.lol: generated %d flight option(s) from %d nearby aircraft",
            len(flights),
            len(raw),
        )
        return flights

    @staticmethod
    def _estimate_price(route_km: float, heading_delta: float) -> float:
        base = 50.0 + route_km * 0.08
        if route_km > 3500:
            base *= 1.15
        if heading_delta > 80:
            base *= 0.92
        return round(max(80.0, base), 2)
