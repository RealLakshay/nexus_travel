"""Consensus Validator - query-conditioned consensus evaluation.

The ConsensusValidator is initialized with the user's TravelQuery to derive
constraint-specific severity thresholds. After a CompromiseAgent relaxes
constraints, the validator's thresholds are updated so subsequent iterations
evaluate against the modified expectations.

The standalone compute_consensus() function is kept for backward compatibility.
"""

from __future__ import annotations

from nexustravel.models.enums import (
    CompromiseStrategy,
    ConstraintType,
    ValidationVerdict,
)
from nexustravel.models.schemas import (
    CompromiseProposal,
    ConsensusResult,
    ConstraintViolation,
    TravelQuery,
    ValidationFeedback,
)
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class ConsensusValidator:
    """Query-conditioned consensus evaluation with updatable thresholds.

    Initialized from a TravelQuery, the validator derives per-constraint
    severity adjustments. After compromise actions, specific constraint
    severities are dampened so the plan has a realistic chance of passing
    under the relaxed expectations.
    """

    def __init__(
        self, query: TravelQuery, base_threshold: float = 0.8
    ) -> None:
        self._query = query
        self._base_threshold = base_threshold

        # Per-constraint severity dampening factors (1.0 = no dampening).
        # Values < 1.0 reduce violation severity for that constraint type,
        # making it easier to pass consensus.
        self._severity_dampening: dict[ConstraintType, float] = {
            ConstraintType.BUDGET: 1.0,
            ConstraintType.TIME: 1.0,
            ConstraintType.PREFERENCE: 1.0,
            ConstraintType.AVAILABILITY: 1.0,
            ConstraintType.LOGICAL: 1.0,
        }

        # Derive initial dampening from query preferences
        self._condition_from_query(query)

    def _condition_from_query(self, query: TravelQuery) -> None:
        """Adjust initial severity weights based on query characteristics."""
        prefs = query.preferences

        # If user specifies flexible budget, soften budget violations
        if prefs.get("budget_flexible", False):
            self._severity_dampening[ConstraintType.BUDGET] = 0.6

        # If user provides many interest categories, preference mismatches
        # are less critical (more alternatives available)
        interests = prefs.get("interests", [])
        if len(interests) >= 4:
            self._severity_dampening[ConstraintType.PREFERENCE] = 0.7

        # Short trips (1-2 days) have tighter time constraints
        trip_days = (query.end_date - query.start_date).days
        if trip_days <= 2:
            self._severity_dampening[ConstraintType.TIME] = 1.2  # stricter

        log.info(
            "ConsensusValidator initialized: threshold=%.2f, dampening=%s",
            self._base_threshold,
            {k.value: v for k, v in self._severity_dampening.items() if v != 1.0},
        )

    def update_after_compromise(self, proposal: CompromiseProposal) -> None:
        """Relax severity thresholds based on compromise actions.

        When the CompromiseAgent relaxes a constraint (e.g. budget increase),
        the corresponding violation severity is dampened so the validators'
        existing thresholds become passable under the new expectations.
        """
        for action in proposal.actions:
            if action.strategy == CompromiseStrategy.RELAX_BUDGET:
                # Budget was increased — dampen budget violation severity
                self._severity_dampening[ConstraintType.BUDGET] *= 0.6
                log.info(
                    "Consensus updated: budget severity dampened to %.2f",
                    self._severity_dampening[ConstraintType.BUDGET],
                )

            elif action.strategy == CompromiseStrategy.DOWNGRADE:
                # Hotel downgraded — preference violations less severe
                self._severity_dampening[ConstraintType.PREFERENCE] *= 0.7
                log.info(
                    "Consensus updated: preference severity dampened to %.2f",
                    self._severity_dampening[ConstraintType.PREFERENCE],
                )

            elif action.strategy == CompromiseStrategy.DROP_ACTIVITY:
                # Activity dropped — time/preference constraints relaxed
                self._severity_dampening[ConstraintType.TIME] *= 0.8
                self._severity_dampening[ConstraintType.PREFERENCE] *= 0.8
                log.info(
                    "Consensus updated: time/preference dampened after activity drop"
                )

            elif action.strategy == CompromiseStrategy.SHIFT_DATES:
                # Dates shifted — availability constraints relaxed
                self._severity_dampening[ConstraintType.AVAILABILITY] *= 0.7
                log.info(
                    "Consensus updated: availability severity dampened to %.2f",
                    self._severity_dampening[ConstraintType.AVAILABILITY],
                )

    def evaluate(
        self, feedbacks: list[ValidationFeedback]
    ) -> ConsensusResult:
        """Score feedbacks with query-conditioned severity adjustments.

        Violation severities are scaled by the dampening factors before
        computing the weighted consensus score. This means a budget
        violation that was CRITICAL (0.9) before a RELAX_BUDGET compromise
        might be reduced to WARNING (0.54) after dampening.
        """
        if not feedbacks:
            return ConsensusResult(reached=True, score=1.0)

        total_weight = 0.0
        weighted_score = 0.0

        for fb in feedbacks:
            verdict_score = {
                ValidationVerdict.PASS: 1.0,
                ValidationVerdict.WARN: 0.5,
                ValidationVerdict.FAIL: 0.0,
            }[fb.verdict]

            weight = fb.confidence
            weighted_score += verdict_score * weight
            total_weight += weight

        score = weighted_score / total_weight if total_weight > 0 else 0.0

        # Collect blocking violations with dampened severity
        blocking: list[ConstraintViolation] = []
        for fb in feedbacks:
            for v in fb.violations:
                dampened = v.severity * self._severity_dampening.get(
                    v.constraint_type, 1.0
                )
                if dampened >= 0.7:
                    blocking.append(v)

        # Hard fail: any FAIL with high confidence, BUT only if the
        # constraint hasn't been dampened below the hard-fail threshold
        hard_fail = False
        for fb in feedbacks:
            if fb.verdict == ValidationVerdict.FAIL and fb.confidence >= 0.7:
                # Check if ALL violations in this feedback are dampened
                max_dampened = 0.0
                for v in fb.violations:
                    d = v.severity * self._severity_dampening.get(
                        v.constraint_type, 1.0
                    )
                    max_dampened = max(max_dampened, d)
                if max_dampened >= 0.7:
                    hard_fail = True

        reached = score >= self._base_threshold and not hard_fail

        log.info(
            "Consensus: score=%.2f, threshold=%.2f, reached=%s, "
            "blocking=%d, dampening=%s",
            score,
            self._base_threshold,
            reached,
            len(blocking),
            {k.value: v for k, v in self._severity_dampening.items() if v != 1.0},
        )

        return ConsensusResult(
            reached=reached,
            score=round(score, 3),
            feedbacks=feedbacks,
            blocking_violations=blocking,
        )


def compute_consensus(
    feedbacks: list[ValidationFeedback],
    threshold: float = 0.8,
) -> ConsensusResult:
    """Standalone consensus function (backward compatibility).

    For full query-conditioned evaluation, use ConsensusValidator instead.
    """
    if not feedbacks:
        return ConsensusResult(reached=True, score=1.0)

    total_weight = 0.0
    weighted_score = 0.0

    for fb in feedbacks:
        verdict_score = {
            ValidationVerdict.PASS: 1.0,
            ValidationVerdict.WARN: 0.5,
            ValidationVerdict.FAIL: 0.0,
        }[fb.verdict]

        weight = fb.confidence
        weighted_score += verdict_score * weight
        total_weight += weight

    score = weighted_score / total_weight if total_weight > 0 else 0.0

    blocking: list[ConstraintViolation] = []
    for fb in feedbacks:
        for v in fb.violations:
            if v.severity >= 0.7:
                blocking.append(v)

    hard_fail = any(
        fb.verdict == ValidationVerdict.FAIL and fb.confidence >= 0.7
        for fb in feedbacks
    )

    reached = score >= threshold and not hard_fail

    log.info(
        "Consensus: score=%.2f, threshold=%.2f, reached=%s, blocking=%d",
        score, threshold, reached, len(blocking),
    )

    return ConsensusResult(
        reached=reached,
        score=round(score, 3),
        feedbacks=feedbacks,
        blocking_violations=blocking,
    )
