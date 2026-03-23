"""Compromise agent - applies minimum constraint relaxation to resolve deadlocks.

This is a CORE NOVELTY component. When deadlock is detected, this agent
analyzes blocking violations and proposes the smallest possible relaxation
to break the deadlock while preserving trip quality.
"""

from __future__ import annotations

import re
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
        # Strategies already tried in previous compromise iterations
        tried_strategies: set[str] = set(
            context.get("tried_strategies", set())
        )

        currency = itinerary.query.currency

        self.emit_thought(
            f"Analyzing deadlock at iteration {deadlock.iteration}...",
            Phase.COMPROMISE,
        )

        # Extract actual total cost in budget currency from BudgetAgent feedback
        budget_total = self._extract_budget_total(consensus, currency)

        actions: list[CompromiseAction] = []

        # Gather all blocking violations
        blocking = consensus.blocking_violations
        if not blocking:
            all_violations = []
            for fb in consensus.feedbacks:
                all_violations.extend(fb.violations)
            blocking = sorted(all_violations, key=lambda v: -v.severity)[:3]

        self.emit_thought(
            f"Found {len(blocking)} blocking constraint(s) to resolve",
            Phase.COMPROMISE,
        )

        proposed_now: set[str] = set()

        for violation in blocking:
            strategies = _STRATEGY_PRIORITY.get(
                violation.constraint_type,
                [CompromiseStrategy.SUBSTITUTE],
            )

            # If budget overage is massive (>3x), skip less impactful
            # strategies and go straight to RELAX_BUDGET
            if violation.constraint_type == ConstraintType.BUDGET:
                budget = itinerary.query.budget
                if budget_total > budget * 3:
                    if (
                        CompromiseStrategy.RELAX_BUDGET.value
                        not in tried_strategies
                        and CompromiseStrategy.RELAX_BUDGET.value
                        not in proposed_now
                    ):
                        self.emit_thought(
                            f"Budget gap is massive ({currency} {budget_total:.0f} vs "
                            f"{currency} {budget:.0f}) - escalating to budget relaxation",
                            Phase.COMPROMISE,
                        )
                        strategies = [CompromiseStrategy.RELAX_BUDGET]
                    else:
                        strategies = []

            # Filter out strategies already used in prior iterations and
            # those already proposed for this iteration.
            strategies = [
                s for s in strategies
                if s.value not in tried_strategies and s.value not in proposed_now
            ]
            if not strategies:
                continue

            action = None
            for strategy in strategies:
                action = self._propose_action(
                    strategy, violation.constraint_type, violation.description,
                    itinerary, phase1, currency, budget_total,
                )
                if action:
                    break

            if action:
                actions.append(action)
                proposed_now.add(action.strategy.value)
                self.emit_thought(
                    f"Proposed: {action.strategy.value} - {action.description}",
                    Phase.COMPROMISE,
                )

        # If no novel strategy is available from violation-mapped priorities,
        # choose one untried global fallback so iterations keep progressing
        # without repeating the same compromise action.
        if not actions:
            fallback: CompromiseAction | None = None
            fallback_order = [
                CompromiseStrategy.RELAX_BUDGET,
                CompromiseStrategy.SHIFT_DATES,
                CompromiseStrategy.DOWNGRADE,
                CompromiseStrategy.DROP_ACTIVITY,
                CompromiseStrategy.SUBSTITUTE,
            ]
            for strategy in fallback_order:
                if (
                    strategy.value in tried_strategies
                    or strategy.value in proposed_now
                ):
                    continue
                constraint = (
                    ConstraintType.BUDGET
                    if strategy in (
                        CompromiseStrategy.RELAX_BUDGET,
                        CompromiseStrategy.DOWNGRADE,
                    )
                    else ConstraintType.AVAILABILITY
                    if strategy == CompromiseStrategy.SHIFT_DATES
                    else ConstraintType.PREFERENCE
                )
                fallback = self._propose_action(
                    strategy,
                    constraint,
                    "Escalation fallback",
                    itinerary,
                    phase1,
                    currency,
                    budget_total,
                )
                if fallback:
                    break

            if fallback:
                actions.append(fallback)
                proposed_now.add(fallback.strategy.value)
                self.emit_thought(
                    f"Proposed fallback: {fallback.strategy.value} - "
                    f"{fallback.description}",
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

    @staticmethod
    def _extract_budget_total(
        consensus: ConsensusResult, currency: str
    ) -> float:
        """Extract the actual calculated total from BudgetAgent's violation description.

        The BudgetAgent reports violations like:
          'Total INR 93852 exceeds budget INR 2000 by INR 91852 (4593% over)'
        We parse the total from this to get the real cost in budget currency.
        """
        for fb in consensus.feedbacks:
            if fb.agent == AgentRole.BUDGET:
                for v in fb.violations:
                    match = re.search(
                        r"Total\s+\S+\s+([\d,.]+)\s+exceeds", v.description
                    )
                    if match:
                        try:
                            return float(match.group(1).replace(",", ""))
                        except ValueError:
                            pass
        return 0.0

    def _propose_action(
        self,
        strategy: CompromiseStrategy,
        constraint: ConstraintType,
        description: str,
        itinerary: Itinerary,
        phase1: Phase1Result,
        currency: str = "USD",
        budget_total: float = 0.0,
    ) -> CompromiseAction | None:
        """Propose a concrete action based on the strategy."""

        if strategy == CompromiseStrategy.DOWNGRADE:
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
                    description=(
                        f"Downgrade hotel to {alt.name} "
                        f"({currency} {alt.price_per_night:.0f}/night)"
                    ),
                    impact=(
                        f"Saves {currency} {savings * nights:.0f} "
                        f"over {nights} nights"
                    ),
                )

        elif strategy == CompromiseStrategy.DROP_ACTIVITY:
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
                    description=(
                        f"Drop '{expensive.title}' "
                        f"({currency} {expensive.cost:.0f})"
                    ),
                    impact=f"Saves {currency} {expensive.cost:.0f}",
                )

        elif strategy == CompromiseStrategy.RELAX_BUDGET:
            budget = itinerary.query.budget
            # Use the budget agent's calculated total if available,
            # otherwise fall back to itinerary total_cost
            actual_total = budget_total if budget_total > 0 else itinerary.total_cost
            needed = actual_total - budget
            target = round(actual_total * 1.05, 2)  # 5% buffer
            return CompromiseAction(
                strategy=strategy,
                target_agent=AgentRole.BUDGET,
                description=(
                    f"Increase budget by {currency} {needed:.0f} "
                    f"to {currency} {target:.0f}"
                ),
                impact=(
                    f"Covers all planned expenses "
                    f"({currency} {needed:.0f} additional)"
                ),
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
