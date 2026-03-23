"""Orchestrator -coordinates all agents in parallel for Phase 1 data gathering."""

from __future__ import annotations

import asyncio
from typing import Any

from nexustravel.agents.places_agent import PlacesAgent
from nexustravel.agents.skyscan_agent import SkyScanAgent
from nexustravel.agents.stayfinder_agent import StayFinderAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.frankfurter import FrankfurterClient
from nexustravel.apis.nominatim import NominatimClient
from nexustravel.apis.open_meteo import OpenMeteoClient
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import (
    CurrencyRate,
    Phase1Result,
    TravelQuery,
    WeatherForecast,
)
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class Orchestrator:
    """Coordinates Phase 1: parallel data gathering from all agents + services."""

    def __init__(self, thought_stream: ThoughtStream) -> None:
        self._stream = thought_stream

    def _emit(
        self, message: str, *, detail: str = "", is_error: bool = False, is_complete: bool = False
    ) -> None:
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.DATA_GATHERING,
            message=message,
            detail=detail,
            is_error=is_error,
            is_complete=is_complete,
        )

    async def run_phase1(self, query: TravelQuery) -> Phase1Result:
        """Run all data-gathering agents in parallel and aggregate results."""
        self._emit(
            f"Starting data gathering for {query.origin} -> {query.destination}",
            detail=f"{query.start_date} to {query.end_date}, budget ${query.budget:.0f} {query.currency}",
        )

        # Step 1: Geocode origin + destination once, share with all agents
        self._emit("Geocoding origin and destination...")
        context: dict[str, Any] = {}

        async with NominatimClient() as nominatim:
            geo = await nominatim.geocode(query.destination)
            if geo:
                context["geo"] = geo
                self._emit(
                    f"Destination: {geo.name}",
                    detail=f"({geo.lat:.4f}, {geo.lon:.4f})",
                )
            else:
                self._emit(
                    f"Could not geocode '{query.destination}' -agents will try individually",
                    is_error=True,
                )

            origin_geo = await nominatim.geocode(query.origin)
            if origin_geo:
                context["origin_geo"] = origin_geo
                self._emit(
                    f"Origin: {origin_geo.name}",
                    detail=f"({origin_geo.lat:.4f}, {origin_geo.lon:.4f})",
                )

            bbox = await nominatim.get_bounding_box(query.destination)
            if bbox:
                context["bbox"] = bbox

        # Step 2: Launch all tasks in parallel
        self._emit("Launching agents in parallel...")

        skyscan = SkyScanAgent(self._stream)
        stayfinder = StayFinderAgent(self._stream)
        places = PlacesAgent(self._stream)

        results = await asyncio.gather(
            skyscan.execute(query, context),
            stayfinder.execute(query, context),
            places.execute(query, context),
            self._fetch_weather(query, context),
            self._fetch_currency(query),
            return_exceptions=True,
        )

        # Step 3: Unpack with graceful failure handling
        flights = results[0] if not isinstance(results[0], BaseException) else []
        hotels = results[1] if not isinstance(results[1], BaseException) else []
        attractions = results[2] if not isinstance(results[2], BaseException) else []
        weather = results[3] if not isinstance(results[3], BaseException) else []
        currency = results[4] if not isinstance(results[4], BaseException) else []

        # Log any exceptions
        for i, (label, res) in enumerate(
            zip(
                ["flights", "hotels", "attractions", "weather", "currency"],
                results,
            )
        ):
            if isinstance(res, BaseException):
                self._emit(
                    f"{label} agent failed: {res}",
                    is_error=True,
                    detail=type(res).__name__,
                )
                log.error("Agent %s failed: %s", label, res, exc_info=res)

        phase1 = Phase1Result(
            flights=flights,
            hotels=hotels,
            attractions=attractions,
            weather=weather,
            currency_rates=currency,
        )

        self._emit(
            "Phase 1 complete!",
            is_complete=True,
            detail=(
                f"{len(flights)} flights, {len(hotels)} hotels, "
                f"{len(attractions)} attractions, {len(weather)} weather days"
            ),
        )
        return phase1

    async def _fetch_weather(
        self, query: TravelQuery, context: dict[str, Any]
    ) -> list[WeatherForecast]:
        """Fetch weather forecast for destination."""
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.DATA_GATHERING,
            message="Fetching weather forecast...",
        )
        geo = context.get("geo")
        if not geo:
            return []

        try:
            async with OpenMeteoClient() as meteo:
                forecasts = await meteo.get_forecast(
                    geo.lat,
                    geo.lon,
                    query.start_date,
                    query.end_date,
                    location_name=query.destination,
                )
        except Exception as exc:
            self._stream.emit(
                agent=AgentRole.COORDINATOR,
                phase=Phase.DATA_GATHERING,
                message=f"Weather data unavailable: {exc}",
                is_error=True,
                is_complete=True,
            )
            log.error("Weather fetch failed: %s", exc, exc_info=exc)
            return []
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.DATA_GATHERING,
            message=f"Weather: {len(forecasts)} day(s) of forecast data",
        )
        return forecasts

    async def _fetch_currency(
        self, query: TravelQuery
    ) -> list[CurrencyRate]:
        """Fetch currency exchange rates."""
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.DATA_GATHERING,
            message=f"Fetching currency rates for {query.currency}...",
        )
        # Always include USD (flight/hotel prices default to USD) plus
        # a few common currencies.  The user's own currency is the base,
        # so it is excluded from the target list automatically.
        common_targets = [
            "USD", "EUR", "GBP", "JPY", "INR",
            "AUD", "CAD", "CHF", "CNY", "SEK",
            "NZD", "MXN", "SGD", "HKD", "NOK",
            "KRW", "TRY", "BRL", "ZAR", "THB",
            "IDR", "MYR", "PHP", "AED", "SAR",
            "PLN", "CZK", "HUF", "DKK", "RON",
            "COP", "CLP", "ILS", "BGN",
        ]
        targets = [t for t in common_targets if t != query.currency]

        async with FrankfurterClient() as frank:
            rates = await frank.get_latest(base=query.currency, targets=targets)

        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.DATA_GATHERING,
            message=f"Currency: {len(rates)} exchange rate(s) fetched",
        )
        return rates
