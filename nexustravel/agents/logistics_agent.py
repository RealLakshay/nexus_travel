"""Logistics agent - validates weather and timing constraints."""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.models.enums import (
    AgentRole,
    ConstraintType,
    Phase,
    ValidationVerdict,
)
from nexustravel.models.schemas import (
    ConstraintViolation,
    Itinerary,
    ValidationFeedback,
    WeatherForecast,
)

# Categories likely affected by bad weather
_OUTDOOR_CATEGORIES = {"nature", "natural", "sports", "sport", "sightseeing", "architecture"}


class LogisticsAgent(BaseAgent):
    """Validates weather-based timing constraints and activity feasibility."""

    role = AgentRole.VALIDATOR

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)

    async def execute(
        self, query: Any, context: dict[str, Any]
    ) -> ValidationFeedback:
        itinerary: Itinerary = context["itinerary"]
        weather: list[WeatherForecast] = context.get("weather", [])

        self.emit_thought("Checking weather and logistics constraints...", Phase.VALIDATION)

        violations: list[ConstraintViolation] = []
        suggestions: list[str] = []

        weather_map = {w.date: w for w in weather}

        # Check each day's activities against weather
        outdoor_in_rain = 0
        extreme_temp_days = 0

        for day in itinerary.days:
            forecast = weather_map.get(day.date)
            if not forecast:
                continue

            is_bad_weather = (
                forecast.precipitation_pct > 60
                or "rain" in forecast.condition.lower()
                or "storm" in forecast.condition.lower()
                or "snow" in forecast.condition.lower()
            )

            is_extreme_temp = forecast.temp_high_c > 40 or forecast.temp_low_c < -5

            for act in day.activities:
                cat = act.category.lower()
                if is_bad_weather and cat in _OUTDOOR_CATEGORIES:
                    outdoor_in_rain += 1
                    violations.append(ConstraintViolation(
                        constraint_type=ConstraintType.PREFERENCE,
                        description=(
                            f"Outdoor activity '{act.title}' on {day.date} "
                            f"during {forecast.condition} ({forecast.precipitation_pct:.0f}% rain)"
                        ),
                        severity=0.4,
                        agent=AgentRole.VALIDATOR,
                    ))

            if is_extreme_temp:
                extreme_temp_days += 1
                suggestions.append(
                    f"Extreme temperatures on {day.date}: "
                    f"{forecast.temp_high_c:.0f}C/{forecast.temp_low_c:.0f}C - "
                    f"plan accordingly"
                )

        # Check activity density per day
        for day in itinerary.days:
            if len(day.activities) > 5:
                violations.append(ConstraintViolation(
                    constraint_type=ConstraintType.TIME,
                    description=f"Day {day.date} has {len(day.activities)} activities - too packed",
                    severity=0.3,
                    agent=AgentRole.VALIDATOR,
                ))
                suggestions.append(f"Consider reducing activities on {day.date}")

        # Check total trip is not too short for planned activities
        total_activities = sum(len(d.activities) for d in itinerary.days)
        num_days = len(itinerary.days)
        if num_days > 0 and total_activities / num_days > 4:
            suggestions.append("Average activity density is high - consider a more relaxed pace")

        if outdoor_in_rain > 0:
            suggestions.append(
                f"{outdoor_in_rain} outdoor activity(ies) scheduled during bad weather - "
                f"consider swapping with indoor alternatives"
            )

        # Determine verdict
        high_severity = [v for v in violations if v.severity >= 0.5]
        if len(high_severity) >= 3:
            verdict = ValidationVerdict.FAIL
        elif violations:
            verdict = ValidationVerdict.WARN
        else:
            verdict = ValidationVerdict.PASS

        self.emit_thought(
            f"Logistics check: {verdict.value} ({len(violations)} issue(s), "
            f"{outdoor_in_rain} weather conflicts)",
            Phase.VALIDATION,
            is_complete=True,
        )

        return ValidationFeedback(
            agent=AgentRole.VALIDATOR,
            verdict=verdict,
            violations=violations,
            suggestions=suggestions,
            confidence=0.8,
        )
