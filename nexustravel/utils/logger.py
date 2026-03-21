from __future__ import annotations

import json
import logging
import sys
from typing import Any

from config.settings import settings


class _JsonFormatter(logging.Formatter):
    """Outputs one JSON object per log line — useful for automated evaluation."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in ("agent", "phase", "iteration"):
            value = getattr(record, key, None)
            if value is not None:
                entry[key] = value
        if record.exc_info and record.exc_info[1]:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


class _TextFormatter(logging.Formatter):
    """Human-readable coloured output for local development."""

    FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"

    def __init__(self) -> None:
        super().__init__(fmt=self.FMT, datefmt="%H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        extras: list[str] = []
        for key in ("agent", "phase", "iteration"):
            value = getattr(record, key, None)
            if value is not None:
                extras.append(f"{key}={value}")
        if extras:
            record.msg = f"[{', '.join(extras)}] {record.msg}"
        return super().format(record)


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger. Safe to call multiple times with the same *name*."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    logger.propagate = False

    handler = logging.StreamHandler(sys.stdout)
    if settings.log_format == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(_TextFormatter())

    logger.addHandler(handler)
    return logger
