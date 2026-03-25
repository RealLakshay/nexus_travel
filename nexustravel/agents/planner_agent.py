"""Planner agent - creates a day-by-day itinerary from Phase 1 data using LLM."""

from __future__ import annotations

import json
from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.ollama_client import OllamaClient
from nexustravel.models.enums import AgentRole, Phase, MealType
from nexustravel.models.schemas import (
    ActivitySlot,
    CurrencyRate,
    DayPlan,
    FlightOption,
    HotelOption,
    Itinerary,
    Phase1Result,
    TravelQuery,
)


_SYSTEM_PROMPT = """You are a travel itinerary planner. Output ONLY valid JSON, no other text.

Rules:
- 2-3 activities per full day from provided attractions
- Avoid outdoor activities on rainy days (>50% rain)
- Include breakfast, lunch, dinner each day
- Activities between 08:00 and 22:00, HH:MM format
- First day: arrival + check-in + 1 afternoon activity
- Last day: check-out + departure only
- Activity costs: most free, some $5-30"""


class PlannerAgent(BaseAgent):
    """Creates a structured day-by-day itinerary from Phase 1 results."""

    role = AgentRole.COORDINATOR

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)
        self._llm = OllamaClient()

    async def execute(
        self, query: TravelQuery, context: dict[str, Any]
    ) -> Itinerary:
        phase1: Phase1Result = context["phase1"]
        critique_feedback: str | None = context.get("critique_feedback")

        self.emit_thought("Selecting best flight and hotel...", Phase.PLANNING)

        # Select flight and hotel
        flight = self._select_flight(phase1.flights, query)
        hotel = self._select_hotel(phase1.hotels, query)

        # Convert selected options to user's currency for display/logging
        if flight or hotel:
            rate_map = self._build_rate_map(query.currency, phase1.currency_rates)
            if flight and flight.currency != query.currency:
                flight = flight.model_copy()
                flight.price = round(
                    self._convert(flight.price, flight.currency, query.currency, rate_map), 2
                )
                flight.currency = query.currency
            if hotel and hotel.currency != query.currency:
                hotel = hotel.model_copy()
                hotel.price_per_night = round(
                    self._convert(hotel.price_per_night, hotel.currency, query.currency, rate_map), 2
                )
                hotel.currency = query.currency

        if flight:
            self.emit_thought(
                f"Selected flight: {flight.airline} {flight.flight_number} "
                f"{flight.currency} {flight.price:.0f}",
                Phase.PLANNING,
            )
        if hotel:
            self.emit_thought(
                f"Selected hotel: {hotel.name} "
                f"{hotel.currency} {hotel.price_per_night:.0f}/night",
                Phase.PLANNING,
            )

        if critique_feedback:
            self.emit_thought(
                "Re-drafting itinerary with validator feedback...", Phase.PLANNING
            )
        else:
            self.emit_thought("Building day-by-day plan with LLM...", Phase.PLANNING)

        # Build prompt with all Phase 1 data (+ critique feedback if re-drafting)
        prompt = self._build_prompt(query, phase1, flight, hotel, critique_feedback)

        try:
            async with self._llm:
                itinerary = await self._llm.generate_structured(
                    prompt, Itinerary, system=_SYSTEM_PROMPT
                )
                # Override with our selections
                itinerary.query = query
                itinerary.selected_flight = flight
                itinerary.selected_hotel = hotel
                itinerary.currency = query.currency
                self.emit_thought(
                    "LLM itinerary generated successfully", Phase.PLANNING
                )
        except TimeoutError as exc:
            self.emit_thought(
                f"LLM timed out ({type(exc).__name__}) - using rule-based fallback",
                Phase.PLANNING,
                is_error=True,
            )
            itinerary = self._fallback_plan(query, phase1, flight, hotel)
        except (json.JSONDecodeError, ValueError) as exc:
            self.emit_thought(
                f"LLM output could not be parsed ({type(exc).__name__}: {str(exc)[:100]}) "
                "- using rule-based fallback",
                Phase.PLANNING,
                is_error=True,
            )
            itinerary = self._fallback_plan(query, phase1, flight, hotel)
        except Exception as exc:
            self.emit_thought(
                f"LLM planning failed ({type(exc).__name__}: {str(exc)[:100]}) "
                "- using rule-based fallback",
                Phase.PLANNING,
                is_error=True,
            )
            itinerary = self._fallback_plan(query, phase1, flight, hotel)

        # Calculate total cost (converted to budget currency)
        itinerary.total_cost = self._calculate_cost(
            itinerary, query, phase1.currency_rates
        )

        self.emit_thought(
            f"Itinerary ready: {len(itinerary.days)} days, "
            f"{query.currency} {itinerary.total_cost:.0f} total",
            Phase.PLANNING,
            is_complete=True,
        )
        return itinerary

    def _select_flight(
        self, flights: list[FlightOption], query: TravelQuery
    ) -> FlightOption | None:
        if not flights:
            return None
        budget_half = query.budget * 0.4
        affordable = [f for f in flights if f.price <= budget_half]
        pool = affordable if affordable else flights[:5]
        # Prefer direct flights, then cheapest
        pool.sort(key=lambda f: (f.stops, f.price))
        return pool[0]

    def _select_hotel(
        self, hotels: list[HotelOption], query: TravelQuery
    ) -> HotelOption | None:
        if not hotels:
            return None
        nights = (query.end_date - query.start_date).days
        # Respect max_hotel_price from compromise agent if set
        max_hotel_price = query.preferences.get("max_hotel_price")
        if max_hotel_price is not None:
            affordable = [h for h in hotels if h.price_per_night <= max_hotel_price]
        else:
            budget_half = query.budget * 0.4
            max_per_night = budget_half / max(nights, 1)
            affordable = [h for h in hotels if h.price_per_night <= max_per_night]
        pool = affordable if affordable else hotels[:10]
        # Prefer higher rated among affordable
        pool.sort(key=lambda h: (-(h.rating or 0), h.price_per_night))
        return pool[0]

    def _build_prompt(
        self,
        query: TravelQuery,
        phase1: Phase1Result,
        flight: FlightOption | None,
        hotel: HotelOption | None,
        critique_feedback: str | None = None,
    ) -> str:
        nights = (query.end_date - query.start_date).days
        max_activities = int(query.preferences.get("max_activities_per_day", 3))
        max_activities = max(1, min(max_activities, 5))
        attractions_summary = "\n".join(
            f"- {a.name} ({a.category}): {a.description[:60]}"
            for a in phase1.attractions[:15]
        )
        weather_summary = "\n".join(
            f"- {w.date}: {w.condition}, {w.temp_high_c:.0f}/{w.temp_low_c:.0f}C, {w.precipitation_pct:.0f}% rain"
            for w in phase1.weather
        )

        flight_info = f"{flight.airline} {flight.flight_number}, ${flight.price:.0f}" if flight else "None available"
        hotel_info = f"{hotel.name}, ${hotel.price_per_night:.0f}/night" if hotel else "None available"

        hotel_name = hotel.name if hotel else query.destination
        budget_str = f"${query.budget:.0f}"

        example_json = (
            '{{"query":{{"origin":"{origin}","destination":"{dest}",'
            '"start_date":"{start}","end_date":"{end}",'
            '"budget":{budget},"currency":"{curr}","travelers":{trav}}},'
            '"days":[{{"date":"{start}",'
            '"activities":[{{"start_time":"14:00","end_time":"15:00",'
            '"title":"Check in","category":"logistics",'
            '"location":"{hotel}","cost":0}}],'
            '"meals":["breakfast","lunch","dinner"],'
            '"accommodation":"{hotel}","day_cost":0}}],'
            '"notes":"","currency":"{curr}"}}'
        ).format(
            origin=query.origin,
            dest=query.destination,
            start=query.start_date,
            end=query.end_date,
            budget=query.budget,
            curr=query.currency,
            trav=query.travelers,
            hotel=hotel_name,
        )

        prompt = (
            f"Plan a {nights}-day trip: {query.origin} to {query.destination}.\n"
            f"Dates: {query.start_date} to {query.end_date}. "
            f"Budget: {budget_str} {query.currency}. Travelers: {query.travelers}.\n"
            f"Maximum activities per full day: {max_activities}.\n"
            f"Flight: {flight_info}. Hotel: {hotel_info}.\n\n"
            f"Attractions:\n{attractions_summary}\n\n"
            f"Weather:\n{weather_summary}\n\n"
            f"Return JSON with this EXACT structure "
            f"(fill \"days\" array with {nights} entries):\n"
            f"{example_json}"
        )

        if critique_feedback:
            prompt += (
                "\n\nIMPORTANT - PREVIOUS DRAFT FAILED VALIDATION:\n"
                "Fix every issue below in your new draft.\n\n"
                f"{critique_feedback}\n\n"
                f"Generate a corrected itinerary within {budget_str} {query.currency} budget."
            )

        return prompt

    def _fallback_plan(
        self,
        query: TravelQuery,
        phase1: Phase1Result,
        flight: FlightOption | None,
        hotel: HotelOption | None,
    ) -> Itinerary:
        """Rule-based fallback when LLM is unavailable."""
        from datetime import timedelta

        days: list[DayPlan] = []
        attractions = list(phase1.attractions)
        weather_map = {w.date: w for w in phase1.weather}
        attr_idx = 0

        num_days = (query.end_date - query.start_date).days
        max_activities_per_day = int(query.preferences.get("max_activities_per_day", 3))
        max_activities_per_day = max(1, min(max_activities_per_day, 5))
        for day_num in range(num_days):
            current_date = query.start_date + timedelta(days=day_num)
            weather = weather_map.get(current_date)
            is_rainy = weather and weather.precipitation_pct > 50

            activities: list[ActivitySlot] = []

            if day_num == 0:
                # Arrival day
                activities.append(ActivitySlot(
                    start_time="14:00", end_time="15:00",
                    title="Check in to hotel",
                    category="logistics",
                    location=hotel.name if hotel else query.destination,
                ))
                # One afternoon activity
                if attr_idx < len(attractions):
                    a = attractions[attr_idx]
                    attr_idx += 1
                    activities.append(ActivitySlot(
                        start_time="16:00", end_time="18:00",
                        title=a.name, category=a.category,
                        location=a.name, cost=a.price, currency=a.currency,
                    ))
            elif day_num == num_days - 1:
                # Departure day
                activities.append(ActivitySlot(
                    start_time="09:00", end_time="10:00",
                    title="Check out and head to airport",
                    category="logistics",
                    location=hotel.name if hotel else query.destination,
                ))
            else:
                # Full day: configurable number of activities
                times = [("09:00", "11:00"), ("13:00", "15:00"), ("16:00", "18:00")]
                for start, end in times[:max_activities_per_day]:
                    if attr_idx < len(attractions):
                        a = attractions[attr_idx]
                        # Skip outdoor if rainy
                        if is_rainy and a.category in ("nature", "sports", "sightseeing"):
                            if attr_idx + 1 < len(attractions):
                                attr_idx += 1
                                a = attractions[attr_idx]
                        attr_idx += 1
                        activities.append(ActivitySlot(
                            start_time=start, end_time=end,
                            title=a.name, category=a.category,
                            location=a.name, cost=a.price, currency=a.currency,
                        ))

            day_cost = sum(a.cost for a in activities)
            if hotel:
                day_cost += hotel.price_per_night

            days.append(DayPlan(
                date=current_date,
                activities=activities,
                meals=[MealType.BREAKFAST, MealType.LUNCH, MealType.DINNER],
                accommodation=hotel.name if hotel else "",
                day_cost=day_cost,
            ))

        return Itinerary(
            query=query,
            days=days,
            selected_flight=flight,
            selected_hotel=hotel,
            currency=query.currency,
            notes="Generated via rule-based fallback (LLM unavailable)",
        )

    def _calculate_cost(
        self,
        itinerary: Itinerary,
        query: TravelQuery,
        currency_rates: list[CurrencyRate] | None = None,
    ) -> float:
        """Calculate total cost in budget currency.

        Mirrors BudgetAgent's formula to keep UI totals and validation aligned.
        """
        budget_currency = query.currency

        # Build rate lookup: base=budget_currency, target->rate
        rate_map: dict[str, float] = {budget_currency: 1.0}
        for r in (currency_rates or []):
            if r.base == budget_currency:
                rate_map[r.target] = r.rate
            elif r.target == budget_currency:
                rate_map[r.base] = 1.0 / r.rate if r.rate else 1.0

        def convert(amount: float, from_curr: str) -> float:
            if from_curr == budget_currency:
                return amount
            if from_curr in rate_map:
                return amount / rate_map[from_curr]
            return amount  # fallback: assume 1:1

        nights = (query.end_date - query.start_date).days
        travelers = query.travelers
        flight_cost = (
            convert(
                itinerary.selected_flight.price,
                itinerary.selected_flight.currency,
            ) * travelers
            if itinerary.selected_flight else 0
        )
        hotel_cost = (
            convert(
                itinerary.selected_hotel.price_per_night * nights,
                itinerary.selected_hotel.currency,
            ) * travelers
            if itinerary.selected_hotel else 0
        )
        activity_cost = sum(
            convert(a.cost, a.currency) * travelers
            for day in itinerary.days for a in day.activities
        )
        meal_estimate_usd = 30.0 * nights * travelers
        meal_estimate = convert(meal_estimate_usd, "USD")

        return round(flight_cost + hotel_cost + activity_cost + meal_estimate, 2)

    @staticmethod
    def _build_rate_map(
        budget_currency: str, currency_rates: list[CurrencyRate] | None = None
    ) -> dict[str, float]:
        """Build a rate lookup: currency code -> rate relative to budget currency."""
        rate_map: dict[str, float] = {budget_currency: 1.0}
        for r in (currency_rates or []):
            if r.base == budget_currency:
                rate_map[r.target] = r.rate
            elif r.target == budget_currency:
                rate_map[r.base] = 1.0 / r.rate if r.rate else 1.0
        return rate_map

    @staticmethod
    def _convert(
        amount: float, from_curr: str, to_curr: str, rate_map: dict[str, float]
    ) -> float:
        """Convert amount from one currency to another using the rate map."""
        if from_curr == to_curr:
            return amount
        if from_curr in rate_map:
            return amount / rate_map[from_curr]
        return amount  # fallback: assume 1:1
