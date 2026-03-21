"""Critic agent - validates logical consistency of an itinerary."""

from __future__ import annotations

from datetime import datetime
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
)


class CriticAgent(BaseAgent):
    """Checks logical consistency: time overlaps, missing days, unrealistic scheduling."""

    role = AgentRole.VALIDATOR

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)

    async def execute(
        self, query: Any, context: dict[str, Any]
    ) -> ValidationFeedback:
        itinerary: Itinerary = context["itinerary"]

        self.emit_thought("Checking itinerary for logical consistency...", Phase.VALIDATION)

        violations: list[ConstraintViolation] = []
        suggestions: list[str] = []

        # Check 1: Correct number of days
        expected_days = (itinerary.query.end_date - itinerary.query.start_date).days
        if len(itinerary.days) != expected_days:
            violations.append(ConstraintViolation(
                constraint_type=ConstraintType.LOGICAL,
                description=f"Expected {expected_days} days but got {len(itinerary.days)}",
                severity=0.8,
                agent=AgentRole.VALIDATOR,
            ))

        # Check 2: Time overlaps within each day
        for day in itinerary.days:
            slots = sorted(day.activities, key=lambda a: a.start_time)
            for i in range(len(slots) - 1):
                if slots[i].end_time > slots[i + 1].start_time:
                    violations.append(ConstraintViolation(
                        constraint_type=ConstraintType.TIME,
                        description=(
                            f"Time overlap on {day.date}: "
                            f"'{slots[i].title}' ends {slots[i].end_time} but "
                            f"'{slots[i + 1].title}' starts {slots[i + 1].start_time}"
                        ),
                        severity=0.6,
                        agent=AgentRole.VALIDATOR,
                    ))

        # Check 3: Activities outside reasonable hours (before 6am or after 23:00)
        for day in itinerary.days:
            for act in day.activities:
                if act.start_time < "06:00":
                    violations.append(ConstraintViolation(
                        constraint_type=ConstraintType.TIME,
                        description=f"Activity '{act.title}' starts too early ({act.start_time})",
                        severity=0.3,
                        agent=AgentRole.VALIDATOR,
                    ))
                if act.end_time > "23:00":
                    violations.append(ConstraintViolation(
                        constraint_type=ConstraintType.TIME,
                        description=f"Activity '{act.title}' ends too late ({act.end_time})",
                        severity=0.3,
                        agent=AgentRole.VALIDATOR,
                    ))

        # Check 4: Empty days (no activities)
        for day in itinerary.days:
            if not day.activities:
                suggestions.append(f"Day {day.date} has no activities planned")

        # Check 5: No flight selected
        if not itinerary.selected_flight:
            violations.append(ConstraintViolation(
                constraint_type=ConstraintType.AVAILABILITY,
                description="No flight selected for the trip",
                severity=0.7,
                agent=AgentRole.VALIDATOR,
            ))

        # Check 6: No hotel selected
        if not itinerary.selected_hotel:
            violations.append(ConstraintViolation(
                constraint_type=ConstraintType.AVAILABILITY,
                description="No hotel selected for the trip",
                severity=0.7,
                agent=AgentRole.VALIDATOR,
            ))

        # Determine verdict
        max_severity = max((v.severity for v in violations), default=0)
        if max_severity >= 0.7:
            verdict = ValidationVerdict.FAIL
        elif max_severity >= 0.3 or violations:
            verdict = ValidationVerdict.WARN
        else:
            verdict = ValidationVerdict.PASS

        self.emit_thought(
            f"Logic check: {verdict.value} ({len(violations)} issue(s))",
            Phase.VALIDATION,
            is_complete=True,
            detail="; ".join(v.description for v in violations[:3]) if violations else "All checks passed",
        )

        return ValidationFeedback(
            agent=AgentRole.VALIDATOR,
            verdict=verdict,
            violations=violations,
            suggestions=suggestions,
            confidence=0.9,
        )
