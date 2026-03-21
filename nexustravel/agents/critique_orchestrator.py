"""Critique Orchestrator - Phase 3 parallel validation fan-out.

Receives a draft itinerary and fans it out to all validation agents in
parallel. Collects their critiques (ValidationFeedback) WITHOUT altering
the itinerary. The collected feedbacks are then passed to the Consensus
Validator for scoring.
"""

from __future__ import annotations

import asyncio
from typing import Any

from nexustravel.agents.budget_agent import BudgetAgent
from nexustravel.agents.critic_agent import CriticAgent
from nexustravel.agents.logistics_agent import LogisticsAgent
from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.models.schemas import (
    Itinerary,
    Phase1Result,
    ValidationFeedback,
)
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class CritiqueOrchestrator:
    """Phase 3: fans out itinerary to validation agents, collects critiques.

    This is the validation counterpart to the Phase 1 Orchestrator. It does
    NOT modify the itinerary -- it only observes and reports issues.
    """

    def __init__(self, thought_stream: ThoughtStream) -> None:
        self._stream = thought_stream

    def _emit(self, message: str, **kwargs: Any) -> None:
        self._stream.emit(
            agent=AgentRole.COORDINATOR,
            phase=Phase.VALIDATION,
            message=message,
            **kwargs,
        )

    async def run_validation(
        self,
        itinerary: Itinerary,
        phase1: Phase1Result,
    ) -> list[ValidationFeedback]:
        """Fan out the draft itinerary to all validators in parallel.

        Returns the raw list of ValidationFeedback from each agent.
        The itinerary is NOT modified -- critique only.
        """
        self._emit("Critique Orchestrator: dispatching to validation agents...")

        context: dict[str, Any] = {
            "itinerary": itinerary,
            "weather": phase1.weather,
            "currency_rates": phase1.currency_rates,
        }

        critic = CriticAgent(self._stream)
        budget = BudgetAgent(self._stream)
        logistics = LogisticsAgent(self._stream)

        results = await asyncio.gather(
            critic.execute(None, context),
            budget.execute(None, context),
            logistics.execute(None, context),
            return_exceptions=True,
        )

        feedbacks: list[ValidationFeedback] = []
        for i, (label, res) in enumerate(
            zip(["CriticAgent", "BudgetAgent", "LogisticsAgent"], results)
        ):
            if isinstance(res, BaseException):
                log.error("Validator %s failed: %s", label, res, exc_info=res)
                self._emit(
                    f"Critique Orchestrator: {label} failed - {res}",
                    is_error=True,
                )
            else:
                feedbacks.append(res)

        self._emit(
            f"Critique Orchestrator: collected {len(feedbacks)} feedback(s) "
            f"from {len(results)} agents",
            is_complete=True,
        )
        return feedbacks
