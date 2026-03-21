from __future__ import annotations

import math
from datetime import date, datetime, timezone
from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import FlightOption
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Major airport ICAO codes for common cities (fallback lookup)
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


def _to_unix(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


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


class OpenSkyClient(BaseAPIClient):
    """OpenSky Network REST API client.

    Docs: https://openskynetwork.github.io/opensky-api/rest.html
    Anonymous access: ~100 API credits/day.
    """

    BASE_URL = "https://opensky-network.org/api"
    RATE_LIMIT: float = settings.rate_limit_opensky

    def icao_for_city(self, city: str) -> list[str]:
        """Best-effort ICAO lookup by city name (lowercase match)."""
        return _CITY_ICAO.get(city.lower().strip(), [])

    async def get_departures(
        self,
        airport_icao: str,
        start: date,
        end: date,
    ) -> list[dict[str, Any]]:
        """Fetch departures from an airport in a time window (max 7 days)."""
        data = await self.get(
            "flights/departure",
            params={
                "airport": airport_icao,
                "begin": str(_to_unix(start)),
                "end": str(_to_unix(end)),
            },
        )
        return data if isinstance(data, list) else []

    async def get_arrivals(
        self,
        airport_icao: str,
        start: date,
        end: date,
    ) -> list[dict[str, Any]]:
        """Fetch arrivals to an airport in a time window (max 7 days)."""
        data = await self.get(
            "flights/arrival",
            params={
                "airport": airport_icao,
                "begin": str(_to_unix(start)),
                "end": str(_to_unix(end)),
            },
        )
        return data if isinstance(data, list) else []

    async def search_flights(
        self,
        origin_icao: str,
        dest_icao: str,
        departure_date: date,
    ) -> list[FlightOption]:
        """Search for flights between two airports on a given date.

        OpenSky doesn't have a direct route search, so we fetch departures
        from origin and filter by destination ICAO prefix.
        """
        end = date(
            departure_date.year, departure_date.month, departure_date.day
        )
        # OpenSky needs a window; use the full day
        start_ts = departure_date
        end_date = date.fromordinal(departure_date.toordinal() + 1)

        raw = await self.get_departures(origin_icao, start_ts, end_date)

        flights: list[FlightOption] = []
        for f in raw:
            est_dest = f.get("estArrivalAirport") or ""
            if dest_icao and not est_dest.startswith(dest_icao[:2]):
                continue

            dep_time = f.get("firstSeen") or 0
            arr_time = f.get("lastSeen") or 0
            duration = (arr_time - dep_time) // 60 if arr_time > dep_time else None

            # Estimate price from distance (OpenSky doesn't provide pricing)
            price = self._estimate_price(duration)

            callsign = (f.get("callsign") or "").strip()
            flights.append(
                FlightOption(
                    airline=callsign[:2] if len(callsign) >= 2 else "Unknown",
                    flight_number=callsign,
                    origin=f.get("estDepartureAirport") or origin_icao,
                    destination=est_dest or dest_icao,
                    departure=datetime.fromtimestamp(
                        dep_time, tz=timezone.utc
                    ).isoformat()
                    if dep_time
                    else "",
                    arrival=datetime.fromtimestamp(
                        arr_time, tz=timezone.utc
                    ).isoformat()
                    if arr_time
                    else "",
                    price=price,
                    currency="USD",
                    duration_minutes=duration,
                    stops=0,
                )
            )

        log.info(
            "OpenSky: %d flights %s→%s on %s",
            len(flights), origin_icao, dest_icao, departure_date,
        )
        return flights

    @staticmethod
    def _estimate_price(duration_minutes: int | None) -> float:
        """Rough price estimate based on flight duration (no pricing API)."""
        if not duration_minutes or duration_minutes <= 0:
            return 200.0
        # ~$0.80/minute as a rough heuristic
        return round(max(80.0, duration_minutes * 0.80), 2)
