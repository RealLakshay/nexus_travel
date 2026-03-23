"""End-to-end pipeline - wires all agents together with iteration loop.

Architecture (4 Phases):
  Phase 1  Data Gathering     Orchestrator -> SkyScan + StayFinder + Places (parallel)
  Phase 2  Planning            PlannerAgent -> Draft Itinerary V1 (LLM)
  Phase 3  Parallel Validation CritiqueOrchestrator -> Critic + Budget + Logistics
                               ConsensusValidator evaluates critiques
  Phase 4  Consensus & Resolution (CORE NOVELTY)
           - If PASS -> Final Plan
           - If FAIL -> Deadlock Monitor checks iteration history
             - Routing Rule A (no deadlock): critiques -> Phase 2 (re-draft)
             - Routing Rule B (deadlock):    CompromiseAgent -> modify query
               -> update ConsensusValidator thresholds -> Phase 1 (fresh data) -> Phase 2
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from config.settings import settings
from nexustravel.agents.compromise_agent import CompromiseAgent
from nexustravel.agents.consensus import ConsensusValidator
from nexustravel.agents.critique_orchestrator import CritiqueOrchestrator
from nexustravel.agents.deadlock_monitor import detect_deadlock
from nexustravel.agents.orchestrator import Orchestrator
from nexustravel.agents.planner_agent import PlannerAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.models.enums import AgentRole, CompromiseStrategy, Phase
from nexustravel.models.schemas import (
    CompromiseProposal,
    ConsensusResult,
    Itinerary,
    IterationRecord,
    Phase1Result,
    TravelQuery,
)
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class Pipeline:
    """Full multi-agent pipeline with deadlock detection and compromise resolution."""

    def __init__(self, thought_stream: ThoughtStream | None = None) -> None:
        self._stream = thought_stream or ThoughtStream()
        self._max_iterations = settings.max_iterations
        self._consensus_threshold = settings.consensus_threshold

    @property
    def stream(self) -> ThoughtStream:
        return self._stream

    def _emit(self, message: str, phase: Phase, **kwargs: Any) -> None:
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=phase,
            message=message,
            **kwargs,
        )

    async def run(self, query: TravelQuery) -> PipelineResult:
        """Run the full pipeline and return the final result."""

        orchestrator = Orchestrator(self._stream)
        critique_orchestrator = CritiqueOrchestrator(self._stream)

        # Build a ConsensusValidator conditioned on the user query.
        # Its thresholds are derived from query constraints and will be
        # updated if the CompromiseAgent relaxes any constraints.
        consensus_validator = ConsensusValidator(
            query, base_threshold=self._consensus_threshold
        )

        # ── Phase 1: Data Gathering ────────────────────────────────
        self._emit("=== Phase 1: Data Gathering ===", Phase.DATA_GATHERING)
        phase1 = await orchestrator.run_phase1(query)

        # ── Phase 2: Planning (Draft V1) ───────────────────────────
        self._emit("=== Phase 2: Planning ===", Phase.PLANNING)
        planner = PlannerAgent(self._stream)
        itinerary = await planner.execute(query, {"phase1": phase1})

        # ── Phase 3-4: Validation + Routing Loop ───────────────────
        history: list[IterationRecord] = []
        consensus = ConsensusResult(reached=False, score=0.0)
        tried_strategies: set[str] = set()

        for iteration in range(self._max_iterations):
            self._emit(
                f"=== Iteration {iteration + 1}/{self._max_iterations}: Validation ===",
                Phase.VALIDATION,
            )

            # Phase 3: CritiqueOrchestrator fans out to validators (NO plan modification)
            feedbacks = await critique_orchestrator.run_validation(
                itinerary, phase1
            )

            # ConsensusValidator evaluates feedbacks with query-conditioned thresholds
            consensus = consensus_validator.evaluate(feedbacks)

            record = IterationRecord(
                iteration=iteration + 1,
                phase=Phase.VALIDATION,
                itinerary=itinerary,
                consensus=consensus,
            )

            # ── Consensus PASS -> Final Plan ──
            if consensus.reached:
                self._emit(
                    f"Consensus reached! Score: {consensus.score:.2f}",
                    Phase.VALIDATION,
                    is_complete=True,
                )
                history.append(record)
                break

            # ── Consensus FAIL -> Phase 4: Deadlock Monitor ──
            self._emit(
                f"Consensus not reached (score: {consensus.score:.2f}). "
                f"Checking for deadlock...",
                Phase.COMPROMISE,
            )
            deadlock = detect_deadlock(history, consensus)
            record.deadlock = deadlock

            if deadlock.detected:
                # ── Routing Rule B: Deadlock detected ──
                # CompromiseAgent -> modify query -> update ConsensusValidator
                # -> re-run Phase 1 (fresh data) -> re-run Phase 2
                self._emit(
                    "Deadlock detected! Invoking compromise agent...",
                    Phase.COMPROMISE,
                )
                # Store itinerary cost for proportional fallback budget relaxation
                self._last_itinerary_cost = itinerary.total_cost
                compromise = await self._compromise(
                    deadlock, consensus, itinerary, phase1, tried_strategies
                )
                # Track which strategies were tried so next iteration escalates
                for action in compromise.actions:
                    tried_strategies.add(action.strategy.value)
                record.compromise = compromise

                # Update the ConsensusValidator thresholds based on compromise
                consensus_validator.update_after_compromise(compromise)
                self._emit(
                    "Consensus validator thresholds updated after compromise",
                    Phase.COMPROMISE,
                )

                # Modify constraints on the query
                modified_query = self._apply_query_modifications(
                    query, compromise
                )

                # Re-run Phase 1 with modified constraints (fresh API data)
                self._emit(
                    "=== Re-running Phase 1 with modified constraints ===",
                    Phase.DATA_GATHERING,
                )
                phase1 = await orchestrator.run_phase1(modified_query)

                # Re-run Phase 2 with fresh data + critique context
                self._emit(
                    "=== Re-running Phase 2 with fresh data ===",
                    Phase.PLANNING,
                )
                critique = self._format_critique_feedback(
                    consensus, compromise
                )
                planner = PlannerAgent(self._stream)
                itinerary = await planner.execute(
                    modified_query,
                    {"phase1": phase1, "critique_feedback": critique},
                )

                # Update query for subsequent iterations
                query = modified_query

            else:
                # ── Routing Rule A: No deadlock, just critiques ──
                # Route all critiques back to Phase 2 (Planner) for re-draft.
                # The planner receives the full critique feedback and generates
                # a new itinerary using the SAME Phase 1 data.
                self._emit(
                    "No deadlock - routing critiques back to Planner for re-draft...",
                    Phase.PLANNING,
                )
                critique = self._format_critique_feedback(consensus)
                planner = PlannerAgent(self._stream)
                itinerary = await planner.execute(
                    query,
                    {"phase1": phase1, "critique_feedback": critique},
                )

            history.append(record)

        else:
            self._emit(
                f"Max iterations ({self._max_iterations}) reached "
                f"without full consensus",
                Phase.COMPROMISE,
                is_complete=True,
            )

        return PipelineResult(
            query=query,
            phase1=phase1,
            itinerary=itinerary,
            history=history,
            final_consensus=consensus,
        )

    async def _compromise(
        self,
        deadlock: Any,
        consensus: ConsensusResult,
        itinerary: Itinerary,
        phase1: Phase1Result,
        tried_strategies: set[str] | None = None,
    ) -> CompromiseProposal:
        """Invoke compromise agent to resolve deadlock."""
        agent = CompromiseAgent(self._stream)
        return await agent.execute(None, {
            "deadlock": deadlock,
            "consensus": consensus,
            "itinerary": itinerary,
            "phase1": phase1,
            "tried_strategies": tried_strategies or set(),
        })

    def _format_critique_feedback(
        self,
        consensus: ConsensusResult,
        compromise: CompromiseProposal | None = None,
    ) -> str:
        """Format validator output into structured critique for the Planner LLM."""
        parts: list[str] = []

        for fb in consensus.feedbacks:
            agent_name = fb.agent.value.upper()
            parts.append(f"[{agent_name}] Verdict: {fb.verdict.value.upper()}")

            for v in fb.violations:
                severity_label = (
                    "CRITICAL" if v.severity >= 0.7
                    else "WARNING" if v.severity >= 0.3
                    else "MINOR"
                )
                parts.append(
                    f"  - [{severity_label}] {v.constraint_type.value}: "
                    f"{v.description}"
                )

            for s in fb.suggestions:
                parts.append(f"  - Suggestion: {s}")

        if compromise:
            parts.append("")
            parts.append(
                f"CONSTRAINT MODIFICATIONS APPLIED: {compromise.rationale}"
            )
            for action in compromise.actions:
                parts.append(
                    f"  - {action.strategy.value}: {action.description} "
                    f"(impact: {action.impact})"
                )

        return "\n".join(parts)

    def _apply_query_modifications(
        self,
        query: TravelQuery,
        proposal: CompromiseProposal,
    ) -> TravelQuery:
        """Create a modified TravelQuery based on compromise actions.

        Uses Pydantic model_copy to produce a new query with relaxed
        constraints so that Phase 1 re-fetches fresh data under the
        new parameters.
        """
        updates: dict[str, Any] = {}
        pref_updates: dict[str, Any] = dict(query.preferences)

        for action in proposal.actions:
            if action.strategy == CompromiseStrategy.RELAX_BUDGET:
                current = updates.get("budget", query.budget)
                # Parse the suggested budget from the action description
                # (CompromiseAgent includes the target amount)
                suggested = self._parse_suggested_budget(
                    action.description, current
                )
                updates["budget"] = round(suggested, 2)
                self._emit(
                    f"Modified constraint: budget "
                    f"{query.currency} {query.budget:.0f} -> {query.currency} {updates['budget']:.0f}",
                    Phase.COMPROMISE,
                )

            elif action.strategy == CompromiseStrategy.DOWNGRADE:
                nights = max(
                    (query.end_date - query.start_date).days, 1
                )
                pref_updates["max_hotel_price"] = round(
                    query.budget * 0.25 / nights, 2
                )
                self._emit(
                    f"Modified constraint: max hotel "
                    f"{query.currency} {pref_updates['max_hotel_price']:.0f}/night",
                    Phase.COMPROMISE,
                )

            elif action.strategy == CompromiseStrategy.DROP_ACTIVITY:
                pref_updates["max_activities_per_day"] = 2
                self._emit(
                    "Modified constraint: max 2 activities per day",
                    Phase.COMPROMISE,
                )

            elif action.strategy == CompromiseStrategy.SUBSTITUTE:
                pref_updates["broaden_search"] = True
                self._emit(
                    "Modified constraint: broadened attraction search",
                    Phase.COMPROMISE,
                )

            elif action.strategy == CompromiseStrategy.SHIFT_DATES:
                trip_len = max((query.end_date - query.start_date).days, 1)
                shifted_start = query.start_date + timedelta(days=1)
                updates["start_date"] = shifted_start
                updates["end_date"] = shifted_start + timedelta(days=trip_len)
                self._emit(
                    f"Modified constraint: shifted travel window to "
                    f"{updates['start_date']} -> {updates['end_date']}",
                    Phase.COMPROMISE,
                )

        if pref_updates != query.preferences:
            updates["preferences"] = pref_updates

        if not updates:
            # Fallback: increase budget proportionally to the itinerary cost
            # so the relaxation is meaningful (not a fixed 10%)
            itinerary_cost = getattr(self, "_last_itinerary_cost", 0)
            if itinerary_cost > query.budget * 1.5:
                # Massive overage - bump to cover at least the minimum
                updates["budget"] = round(itinerary_cost * 1.05, 2)
            else:
                updates["budget"] = round(query.budget * 1.20, 2)
            self._emit(
                f"Modified constraint (fallback): budget "
                f"{query.currency} {query.budget:.0f} -> {query.currency} {updates['budget']:.0f}",
                Phase.COMPROMISE,
            )

        modified = query.model_copy(update=updates)

        log.info(
            "Query modified for Phase 1 re-run: budget=%.2f, preferences=%s",
            modified.budget,
            modified.preferences,
        )
        return modified

    @staticmethod
    def _parse_suggested_budget(description: str, fallback: float) -> float:
        """Extract the suggested new budget from a RELAX_BUDGET action description.

        Expected format: 'Increase budget by CURRENCY X to CURRENCY Y'
        """
        import re
        # Try to find the target amount (after "to" + optional currency code)
        match = re.search(r"to\s+(?:\$|[A-Z]{3}\s+)?([\d,.]+)", description)
        if match:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                pass
        # Fallback: 20% increase
        return fallback * 1.20


class PipelineResult:
    """Container for the full pipeline output."""

    def __init__(
        self,
        query: TravelQuery,
        phase1: Phase1Result,
        itinerary: Itinerary,
        history: list[IterationRecord],
        final_consensus: ConsensusResult,
    ) -> None:
        self.query = query
        self.phase1 = phase1
        self.itinerary = itinerary
        self.history = history
        self.final_consensus = final_consensus

    @property
    def converged(self) -> bool:
        return self.final_consensus.reached

    @property
    def iterations(self) -> int:
        return len(self.history)
