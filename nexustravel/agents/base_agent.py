"""Abstract base class for all NexusTravel agents."""

from __future__ import annotations

import abc
from typing import Any

from nexustravel.agents.thought_stream import ThoughtStream
from nexustravel.models.enums import AgentRole, Phase
from nexustravel.utils.logger import get_logger


class BaseAgent(abc.ABC):
    """Base agent with thought streaming and logging."""

    role: AgentRole

    def __init__(self, thought_stream: ThoughtStream) -> None:
        self._stream = thought_stream
        self._log = get_logger(f"agent.{self.role.value}")

    def emit_thought(
        self,
        message: str,
        phase: Phase = Phase.DATA_GATHERING,
        *,
        detail: str = "",
        is_error: bool = False,
        is_complete: bool = False,
    ) -> None:
        """Emit a thought to the stream and log it."""
        self._stream.emit(
            agent=self.role,
            phase=phase,
            message=message,
            detail=detail,
            is_error=is_error,
            is_complete=is_complete,
        )
        if is_error:
            self._log.error(message, extra={"agent": self.role.value, "phase": phase.value})
        else:
            self._log.info(message, extra={"agent": self.role.value, "phase": phase.value})

    @abc.abstractmethod
    async def execute(self, query: Any, context: dict[str, Any]) -> Any:
        """Run the agent's main task. Subclasses must implement."""
        ...
