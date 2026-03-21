"""Deadlock monitor - detects oscillating constraints and conflict cycles.

This is a CORE NOVELTY component. Three detection methods:
1. Constraint oscillation: same violation appears, disappears, reappears
2. Score stagnation: consensus score stops improving
3. Conflict graph cycles: circular dependencies between agents (via NetworkX)
"""

from __future__ import annotations

import networkx as nx

from nexustravel.models.enums import AgentRole, ConstraintType
from nexustravel.models.schemas import (
    ConflictEdge,
    ConsensusResult,
    ConstraintViolation,
    DeadlockSignal,
    IterationRecord,
)
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)

# Minimum iterations before deadlock detection activates
_MIN_ITERATIONS = 2
# Score improvement threshold - below this is "stagnant"
_STAGNATION_THRESHOLD = 0.02


def detect_deadlock(
    history: list[IterationRecord],
    current_consensus: ConsensusResult,
) -> DeadlockSignal:
    """Analyze iteration history for deadlock signals.

    Returns a DeadlockSignal indicating whether deadlock is detected and why.
    """
    iteration = len(history)

    if iteration < _MIN_ITERATIONS:
        return DeadlockSignal(detected=False, iteration=iteration)

    # Method 1: Constraint oscillation
    oscillating = _detect_oscillation(history, current_consensus)

    # Method 2: Score stagnation (include current consensus score)
    stagnant = _detect_stagnation(history, current_consensus)

    # Method 3: Conflict graph cycles
    cycle, edges = _detect_cycles(current_consensus)

    detected = bool(oscillating) or stagnant or bool(cycle)

    if detected:
        log.warning(
            "Deadlock detected at iteration %d: oscillation=%s, stagnation=%s, cycle=%s",
            iteration,
            bool(oscillating),
            stagnant,
            bool(cycle),
        )

    return DeadlockSignal(
        detected=detected,
        cycle=cycle,
        edges=edges,
        iteration=iteration,
    )


def _detect_oscillation(
    history: list[IterationRecord],
    current_consensus: ConsensusResult | None = None,
) -> list[str]:
    """Detect violations that appear, disappear, and reappear."""
    # Build a combined list of consensus results (history + current)
    all_consensuses: list[ConsensusResult] = []
    for record in history:
        if record.consensus:
            all_consensuses.append(record.consensus)
    if current_consensus:
        all_consensuses.append(current_consensus)

    if len(all_consensuses) < 3:
        return []

    # Track violation descriptions across iterations
    violation_timeline: dict[str, list[bool]] = {}

    for consensus in all_consensuses:
        current_violations = set()
        for fb in consensus.feedbacks:
            for v in fb.violations:
                current_violations.add(v.description)

        for desc in violation_timeline:
            violation_timeline[desc].append(desc in current_violations)
        for desc in current_violations:
            if desc not in violation_timeline:
                idx = all_consensuses.index(consensus)
                violation_timeline[desc] = [False] * idx + [True]

    # Find oscillating patterns (True, False, True)
    oscillating = []
    for desc, timeline in violation_timeline.items():
        if len(timeline) >= 3:
            for i in range(len(timeline) - 2):
                if timeline[i] and not timeline[i + 1] and timeline[i + 2]:
                    oscillating.append(desc)
                    break

    return oscillating


def _detect_stagnation(
    history: list[IterationRecord],
    current_consensus: ConsensusResult | None = None,
) -> bool:
    """Detect if consensus score has stopped improving."""
    scores = []
    for record in history:
        if record.consensus:
            scores.append(record.consensus.score)
    # Include current consensus score in analysis
    if current_consensus:
        scores.append(current_consensus.score)

    if len(scores) < 2:
        return False

    # Check last 2-3 scores for improvement (reduced from 3 to catch earlier)
    recent = scores[-min(3, len(scores)):]
    if len(recent) < 2:
        return False
    max_improvement = max(
        recent[i + 1] - recent[i] for i in range(len(recent) - 1)
    )
    return max_improvement < _STAGNATION_THRESHOLD


def _detect_cycles(
    consensus: ConsensusResult,
) -> tuple[list[AgentRole], list[ConflictEdge]]:
    """Build a constraint conflict graph and detect cycles using NetworkX."""
    edges: list[ConflictEdge] = []

    # Build edges from violations: if agent A's violation affects agent B's domain
    agent_domain = {
        ConstraintType.BUDGET: AgentRole.BUDGET,
        ConstraintType.TIME: AgentRole.VALIDATOR,
        ConstraintType.PREFERENCE: AgentRole.ACTIVITIES,
        ConstraintType.AVAILABILITY: AgentRole.FLIGHTS,
        ConstraintType.LOGICAL: AgentRole.VALIDATOR,
    }

    for fb in consensus.feedbacks:
        for v in fb.violations:
            target_agent = agent_domain.get(v.constraint_type)
            if target_agent and target_agent != fb.agent:
                edges.append(ConflictEdge(
                    from_agent=fb.agent,
                    to_agent=target_agent,
                    constraint_type=v.constraint_type,
                    description=v.description,
                ))

    if not edges:
        return [], []

    # Build directed graph
    G = nx.DiGraph()
    for edge in edges:
        G.add_edge(edge.from_agent, edge.to_agent, constraint=edge.constraint_type)

    # Detect cycles
    try:
        cycles = list(nx.simple_cycles(G))
        if cycles:
            longest_cycle = max(cycles, key=len)
            return longest_cycle, edges
    except nx.NetworkXError:
        pass

    return [], edges
