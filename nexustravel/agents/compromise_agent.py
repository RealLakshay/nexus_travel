"""Compromise agent - applies minimum constraint relaxation to resolve deadlocks.

This is a CORE NOVELTY component. When deadlock is detected, this agent
analyzes blocking violations and proposes the smallest possible relaxation
to break the deadlock while preserving trip quality.
"""

from __future__ import annotations

from typing import Any

from nexustravel.agents.base_agent import BaseAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.models.enums import (
    AgentRole,
    CompromiseStrategy,
    ConstraintType,
    Phase,
)
from nexustravel.models.schemas import (
    CompromiseAction,
    CompromiseProposal,
    ConsensusResult,
    DeadlockSignal,
    Itinerary,
    Phase1Result,
)

# Strategy priority: prefer least disruptive changes
_STRATEGY_PRIORITY: dict[ConstraintType, list[CompromiseStrategy]] = {
    ConstraintType.BUDGET: [
        CompromiseStrategy.DOWNGRADE,
        CompromiseStrategy.DROP_ACTIVITY,
        CompromiseStrategy.RELAX_BUDGET,
    ],
    ConstraintType.TIME: [
        CompromiseStrategy.DROP_ACTIVITY,
        CompromiseStrategy.SHIFT_DATES,
    ],
    ConstraintType.PREFERENCE: [
        CompromiseStrategy.SUBSTITUTE,
        CompromiseStrategy.DROP_ACTIVITY,
    ],
    ConstraintType.AVAILABILITY: [
        CompromiseStrategy.SUBSTITUTE,
        CompromiseStrategy.SHIFT_DATES,
    ],
    ConstraintType.LOGICAL: [
        CompromiseStrategy.DROP_ACTIVITY,
        CompromiseStrategy.SUBSTITUTE,
    ],
}


class CompromiseAgent(BaseAgent):
    """Proposes minimum relaxation compromises to resolve deadlocks."""

    role = AgentRole.COORDINATOR

    def __init__(self, thought_stream: ThoughtStream) -> None:
        super().__init__(thought_stream)

    async def execute(
        self, query: Any, context: dict[str, Any]
    ) -> CompromiseProposal:
        deadlock: DeadlockSignal = context["deadlock"]
        consensus: ConsensusResult = context["consensus"]
        itinerary: Itinerary = context["itinerary"]
        phase1: Phase1Result = context["phase1"]

        self.emit_thought(
            f"Analyzing deadlock at iteration {deadlock.iteration}...",
            Phase.COMPROMISE,
        )

        actions: list[CompromiseAction] = []

        # Gather all blocking violations
        blocking = consensus.blocking_violations
        if not blocking:
            # Use all violations sorted by severity
            all_violations = []
            for fb in consensus.feedbacks:
                all_violations.extend(fb.violations)
            blocking = sorted(all_violations, key=lambda v: -v.severity)[:3]

        self.emit_thought(
            f"Found {len(blocking)} blocking constraint(s) to resolve",
            Phase.COMPROMISE,
        )

        for violation in blocking:
            strategies = _STRATEGY_PRIORITY.get(
                violation.constraint_type,
                [CompromiseStrategy.SUBSTITUTE],
            )

            # Try strategies in priority order until one produces an action
            action = None
            for strategy in strategies:
                action = self._propose_action(
                    strategy, violation.constraint_type, violation.description,
                    itinerary, phase1,
                )
                if action:
                    break

            if action:
                actions.append(action)
                self.emit_thought(
                    f"Proposed: {action.strategy.value} - {action.description}",
                    Phase.COMPROMISE,
                )

        rationale = self._build_rationale(actions, deadlock)

        self.emit_thought(
            f"Compromise proposal ready: {len(actions)} action(s)",
            Phase.COMPROMISE,
            is_complete=True,
        )

        return CompromiseProposal(
            deadlock=deadlock,
            actions=actions,
            rationale=rationale,
        )

    def _propose_action(
        self,
        strategy: CompromiseStrategy,
        constraint: ConstraintType,
        description: str,
        itinerary: Itinerary,
        phase1: Phase1Result,
    ) -> CompromiseAction | None:
        """Propose a concrete action based on the strategy."""

        if strategy == CompromiseStrategy.DOWNGRADE:
            # Find a cheaper hotel alternative
            current_price = (
                itinerary.selected_hotel.price_per_night
                if itinerary.selected_hotel else 0
            )
            cheaper = [
                h for h in phase1.hotels
                if h.price_per_night < current_price
            ]
            if cheaper:
                alt = min(cheaper, key=lambda h: h.price_per_night)
                savings = current_price - alt.price_per_night
                nights = (itinerary.query.end_date - itinerary.query.start_date).days
                return CompromiseAction(
                    strategy=strategy,
                    target_agent=AgentRole.HOTELS,
                    description=f"Downgrade hotel to {alt.name} (${alt.price_per_night:.0f}/night)",
                    impact=f"Saves ${savings * nights:.0f} over {nights} nights",
                )

        elif strategy == CompromiseStrategy.DROP_ACTIVITY:
            # Drop the most expensive activity
            all_activities = [
                (day, act)
                for day in itinerary.days
                for act in day.activities
                if act.cost > 0
            ]
            if all_activities:
                all_activities.sort(key=lambda x: -x[1].cost)
                _, expensive = all_activities[0]
                return CompromiseAction(
                    strategy=strategy,
                    target_agent=AgentRole.ACTIVITIES,
                    description=f"Drop '{expensive.title}' (${expensive.cost:.0f})",
                    impact=f"Saves ${expensive.cost:.0f}",
                )

        elif strategy == CompromiseStrategy.RELAX_BUDGET:
            # Suggest budget increase
            total = itinerary.total_cost
            budget = itinerary.query.budget
            needed = total - budget
            return CompromiseAction(
                strategy=strategy,
                target_agent=AgentRole.BUDGET,
                description=f"Increase budget by ${needed:.0f} to ${total:.0f}",
                impact=f"Covers all planned expenses (${needed:.0f} additional)",
            )

        elif strategy == CompromiseStrategy.SUBSTITUTE:
            return CompromiseAction(
                strategy=strategy,
                target_agent=AgentRole.ACTIVITIES,
                description=f"Substitute activity affected by: {description[:80]}",
                impact="Resolves constraint without dropping activities",
            )

        elif strategy == CompromiseStrategy.SHIFT_DATES:
            return CompromiseAction(
                strategy=strategy,
                target_agent=AgentRole.COORDINATOR,
                description="Consider flexible dates to improve availability/weather",
                impact="May unlock better flights, hotels, or weather conditions",
            )

        return None

    def _build_rationale(
        self,
        actions: list[CompromiseAction],
        deadlock: DeadlockSignal,
    ) -> str:
        if not actions:
            return "No actionable compromises found - manual review needed"

        parts = [f"Deadlock detected at iteration {deadlock.iteration}."]
        if deadlock.cycle:
            cycle_str = " -> ".join(a.value for a in deadlock.cycle)
            parts.append(f"Conflict cycle: {cycle_str}.")
        parts.append(
            f"Proposing {len(actions)} minimum-relaxation action(s) to break the deadlock."
        )
        return " ".join(parts)
