"""Thread-safe thought streaming for agent → UI communication.

Uses queue.Queue (not asyncio.Queue) because producers run in a background
thread (asyncio event loop) while the consumer is the Streamlit main thread.
"""

from __future__ import annotations

import queue
import time
from dataclasses import dataclass, field

from nexustravel.models.enums import AgentRole, Phase


@dataclass(frozen=True)
class ThoughtEvent:
    """A single thought emitted by an agent."""

    timestamp: float
    agent: AgentRole
    phase: Phase
    message: str
    detail: str = ""
    is_error: bool = False
    is_complete: bool = False


class ThoughtStream:
    """Thread-safe stream that agents push thoughts into and the UI drains."""

    def __init__(self) -> None:
        self._queue: queue.Queue[ThoughtEvent] = queue.Queue()
        self._history: list[ThoughtEvent] = []

    def emit(
        self,
        agent: AgentRole,
        phase: Phase,
        message: str,
        *,
        detail: str = "",
        is_error: bool = False,
        is_complete: bool = False,
    ) -> ThoughtEvent:
        """Push a thought event (called from agent threads)."""
        event = ThoughtEvent(
            timestamp=time.time(),
            agent=agent,
            phase=phase,
            message=message,
            detail=detail,
            is_error=is_error,
            is_complete=is_complete,
        )
        self._queue.put_nowait(event)
        self._history.append(event)
        return event

    def drain(self) -> list[ThoughtEvent]:
        """Pull all pending events (called from Streamlit main thread)."""
        events: list[ThoughtEvent] = []
        while True:
            try:
                events.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return events

    @property
    def history(self) -> list[ThoughtEvent]:
        """All events emitted so far (for replay)."""
        return list(self._history)
