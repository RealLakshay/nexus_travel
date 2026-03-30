from __future__ import annotations

import hashlib
import math
import random
from datetime import date, timedelta
from typing import Any

from config.settings import settings
from nexustravel.apis.base_client import BaseAPIClient
from nexustravel.models.schemas import WeatherForecast
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# WMO Weather interpretation codes → human-readable condition
_WMO_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class OpenMeteoClient(BaseAPIClient):
    """Open-Meteo weather forecast API client.

    Docs: https://open-meteo.com/en/docs
    Free, no API key needed. Supports up to 16-day forecasts.
    """

    BASE_URL = "https://api.open-meteo.com/v1"
    RATE_LIMIT: float = settings.rate_limit_open_meteo
    MAX_FORECAST_DAYS = 16

    async def get_forecast(
        self,
        lat: float,
        lon: float,
        start_date: date,
        end_date: date,
        *,
        location_name: str = "",
    ) -> list[WeatherForecast]:
        """Fetch daily weather forecast for a location and date range."""
        today = date.today()
        max_supported_date = today + timedelta(days=self.MAX_FORECAST_DAYS - 1)
        effective_start = max(start_date, today)
        effective_end = min(end_date, max_supported_date)

        if effective_start > effective_end:
            log.info(
                "Open-Meteo: requested range %s to %s outside supported window %s to %s — using climate estimates",
                start_date,
                end_date,
                today,
                max_supported_date,
            )
            return self._climate_estimates(lat, lon, start_date, end_date, location_name)

        if effective_start != start_date or effective_end != end_date:
            log.info(
                "Open-Meteo: clamped weather range from %s..%s to %s..%s",
                start_date,
                end_date,
                effective_start,
                effective_end,
            )

        data: dict[str, Any] = await self.get(
            "forecast",
            params={
                "latitude": str(lat),
                "longitude": str(lon),
                "daily": "temperature_2m_max,temperature_2m_min,weathercode,precipitation_probability_max",
                "start_date": effective_start.isoformat(),
                "end_date": effective_end.isoformat(),
                "timezone": "auto",
            },
        )

        daily = data.get("daily", {})
        dates = daily.get("time", [])
        highs = daily.get("temperature_2m_max", [])
        lows = daily.get("temperature_2m_min", [])
        codes = daily.get("weathercode", [])
        precip = daily.get("precipitation_probability_max", [])

        forecasts: list[WeatherForecast] = []
        for i, d in enumerate(dates):
            code = codes[i] if i < len(codes) else 0
            forecasts.append(
                WeatherForecast(
                    date=date.fromisoformat(d),
                    location=location_name,
                    temp_high_c=highs[i] if i < len(highs) else 0.0,
                    temp_low_c=lows[i] if i < len(lows) else 0.0,
                    condition=_WMO_CODES.get(code, f"WMO code {code}"),
                    precipitation_pct=precip[i] if i < len(precip) else 0.0,
                )
            )

        log.info(
            "Open-Meteo: %d days forecast for %s (%.4f, %.4f)",
            len(forecasts), location_name or "location", lat, lon,
        )
        return forecasts

    @staticmethod
    def _climate_estimates(
        lat: float,
        lon: float,
        start_date: date,
        end_date: date,
        location_name: str,
    ) -> list[WeatherForecast]:
        """Generate climate-based weather estimates for dates beyond 16-day window.

        Uses latitude + month to produce seasonally appropriate temperature
        and precipitation estimates. Deterministic via seeded RNG.
        """
        seed_input = f"{lat:.2f}-{lon:.2f}-{start_date.isoformat()}"
        seed = int(hashlib.sha256(seed_input.encode()).hexdigest()[:16], 16)
        rng = random.Random(seed)

        # Base temperatures by latitude band and month (Northern Hemisphere)
        # Approximate monthly average highs for temperate zone (~45°N)
        monthly_base_high = {
            1: 5, 2: 7, 3: 12, 4: 17, 5: 22, 6: 26,
            7: 29, 8: 28, 9: 24, 10: 18, 11: 11, 12: 6,
        }

        # Adjust for latitude: base data is for ~45°N
        # Positive shift for lower latitudes (warmer), negative for higher
        lat_offset = (45 - abs(lat)) * 0.4  # ~0.4°C per degree of latitude

        # Southern hemisphere: flip months
        is_southern = lat < 0

        forecasts: list[WeatherForecast] = []
        current = start_date
        while current < end_date:
            month = current.month
            if is_southern:
                month = ((month + 5) % 12) + 1  # flip seasons

            base_high = monthly_base_high[month]
            adjusted_high = base_high + lat_offset
            temp_high = round(adjusted_high + rng.uniform(-3, 3), 1)
            temp_low = round(temp_high - rng.uniform(7, 11), 1)

            # Precipitation: higher in spring/autumn, varies by location
            base_precip = 30 + 15 * math.sin(math.radians((month - 1) * 30))
            precip_pct = max(0, min(100, base_precip + rng.uniform(-15, 15)))

            # Condition based on precipitation
            if precip_pct > 60:
                condition = rng.choice(["Moderate rain", "Slight rain", "Rain showers"])
            elif precip_pct > 40:
                condition = rng.choice(["Partly cloudy", "Overcast", "Light drizzle"])
            elif precip_pct > 20:
                condition = rng.choice(["Partly cloudy", "Mainly clear"])
            else:
                condition = rng.choice(["Clear sky", "Mainly clear"])

            # Snow conditions at high latitudes / cold temps
            if temp_high < 2 and precip_pct > 30:
                condition = rng.choice(["Slight snow", "Moderate snow", "Snow showers"])

            forecasts.append(
                WeatherForecast(
                    date=current,
                    location=location_name,
                    temp_high_c=temp_high,
                    temp_low_c=temp_low,
                    condition=f"{condition} (climate estimate)",
                    precipitation_pct=round(precip_pct, 1),
                )
            )
            current += timedelta(days=1)

        log.info(
            "Open-Meteo: %d days climate estimate for %s (%.4f, %.4f) — beyond forecast window",
            len(forecasts), location_name or "location", lat, lon,
        )
        return forecasts
