"""Budget agent - validates cost constraints with currency conversion."""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.apis.frankfurter import FrankfurterClient
from nexustravel.models.enums import (
    AgentRole,
    ConstraintType,
    Phase,
    ValidationVerdict,
)
from nexustravel.models.schemas import (
    ConstraintViolation,
    CurrencyRate,
    Itinerary,
    ValidationFeedback,
)


class BudgetAgent(BaseAgent):
    """Validates that the itinerary stays within budget, handling currency conversion."""

    role = AgentRole.BUDGET

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)
        self._frankfurter = FrankfurterClient()

    async def execute(
        self, query: Any, context: dict[str, Any]
    ) -> ValidationFeedback:
        itinerary: Itinerary = context["itinerary"]
        currency_rates: list[CurrencyRate] = context.get("currency_rates", [])

        self.emit_thought("Analyzing budget breakdown...", Phase.VALIDATION)

        violations: list[ConstraintViolation] = []
        suggestions: list[str] = []

        budget = itinerary.query.budget
        currency = itinerary.query.currency
        travelers = itinerary.query.travelers
        nights = (itinerary.query.end_date - itinerary.query.start_date).days

        # Build rate lookup from context
        rate_map: dict[str, float] = {currency: 1.0}
        for r in currency_rates:
            if r.base == currency:
                rate_map[r.target] = r.rate
            elif r.target == currency:
                rate_map[r.base] = 1.0 / r.rate if r.rate else 1.0

        def to_budget_currency(amount: float, from_curr: str) -> float:
            if from_curr == currency:
                return amount
            if from_curr in rate_map:
                return amount / rate_map[from_curr]
            # Fallback: assume 1:1 (log warning)
            return amount

        # Calculate costs
        flight_cost = 0.0
        if itinerary.selected_flight:
            flight_cost = to_budget_currency(
                itinerary.selected_flight.price,
                itinerary.selected_flight.currency,
            ) * travelers

        hotel_cost = 0.0
        if itinerary.selected_hotel:
            hotel_cost = to_budget_currency(
                itinerary.selected_hotel.price_per_night * nights,
                itinerary.selected_hotel.currency,
            ) * travelers

        activity_cost = 0.0
        for day in itinerary.days:
            for act in day.activities:
                activity_cost += to_budget_currency(act.cost, act.currency) * travelers

        # Estimate meals: $30 USD/day/person, converted to budget currency
        meal_estimate_usd = 30.0 * nights * travelers
        meal_estimate = to_budget_currency(meal_estimate_usd, "USD")

        total = flight_cost + hotel_cost + activity_cost + meal_estimate

        self.emit_thought(
            f"Cost breakdown: flights {currency} {flight_cost:.0f} + hotel {currency} {hotel_cost:.0f} + "
            f"activities {currency} {activity_cost:.0f} + meals ~{currency} {meal_estimate:.0f} = {currency} {total:.0f}",
            Phase.VALIDATION,
        )

        # Check budget
        budget_ratio = total / budget if budget > 0 else 999
        overage = total - budget

        if budget_ratio > 1.2:
            violations.append(ConstraintViolation(
                constraint_type=ConstraintType.BUDGET,
                description=f"Total {currency} {total:.0f} exceeds budget {currency} {budget:.0f} by {currency} {overage:.0f} ({(budget_ratio - 1) * 100:.0f}% over)",
                severity=min(1.0, (budget_ratio - 1.0)),
                agent=AgentRole.BUDGET,
            ))
            if hotel_cost > budget * 0.5:
                suggestions.append("Consider a cheaper hotel to save on accommodation costs")
            if flight_cost > budget * 0.4:
                suggestions.append("Consider a different flight or travel dates for better fares")
        elif budget_ratio > 1.0:
            violations.append(ConstraintViolation(
                constraint_type=ConstraintType.BUDGET,
                description=f"Total {currency} {total:.0f} slightly over budget {currency} {budget:.0f} by {currency} {overage:.0f}",
                severity=0.3,
                agent=AgentRole.BUDGET,
            ))
        else:
            remaining = budget - total
            suggestions.append(f"{currency} {remaining:.0f} remaining in budget - room for extras")

        # Check per-night hotel cost reasonableness (compare in budget currency)
        if itinerary.selected_hotel:
            hotel_nightly_budget = to_budget_currency(
                itinerary.selected_hotel.price_per_night,
                itinerary.selected_hotel.currency,
            )
            if hotel_nightly_budget > budget * 0.15:
                suggestions.append(
                    f"Hotel at {currency} {hotel_nightly_budget:.0f}/night uses "
                    f"{hotel_nightly_budget * nights / budget * 100:.0f}% of budget"
                )

        # Determine verdict
        if any(v.severity >= 0.5 for v in violations):
            verdict = ValidationVerdict.FAIL
        elif violations:
            verdict = ValidationVerdict.WARN
        else:
            verdict = ValidationVerdict.PASS

        self.emit_thought(
            f"Budget check: {verdict.value} ({currency} {total:.0f} / {currency} {budget:.0f})",
            Phase.VALIDATION,
            is_complete=True,
        )

        return ValidationFeedback(
            agent=AgentRole.BUDGET,
            verdict=verdict,
            violations=violations,
            suggestions=suggestions,
            confidence=0.85,
        )
