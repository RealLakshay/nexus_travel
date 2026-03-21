from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from config.settings import settings
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class DiskCache:
    """Simple JSON-file disk cache with TTL-based lazy expiry."""

    def __init__(self, cache_dir: str | None = None, ttl: int | None = None) -> None:
        self._dir = Path(cache_dir or settings.cache_dir)
        self._ttl = ttl or settings.cache_ttl
        self._dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _make_key(url: str, params: dict[str, Any] | None = None) -> str:
        raw = url + (json.dumps(params, sort_keys=True) if params else "")
        return hashlib.sha256(raw.encode()).hexdigest()

    def _path(self, key: str) -> Path:
        return self._dir / f"{key}.json"

    def get(self, url: str, params: dict[str, Any] | None = None) -> Any | None:
        key = self._make_key(url, params)
        path = self._path(key)
        if not path.exists():
            return None

        data = json.loads(path.read_text(encoding="utf-8"))
        if time.time() - data["ts"] > self._ttl:
            path.unlink(missing_ok=True)
            log.debug("Cache expired for %s", key[:12])
            return None

        log.debug("Cache hit for %s", key[:12])
        return data["value"]

    def set(
        self,
        url: str,
        value: Any,
        params: dict[str, Any] | None = None,
    ) -> None:
        key = self._make_key(url, params)
        payload = {"ts": time.time(), "value": value}
        self._path(key).write_text(
            json.dumps(payload, default=str), encoding="utf-8"
        )
        log.debug("Cache set for %s", key[:12])

    def invalidate(self, url: str, params: dict[str, Any] | None = None) -> None:
        self._path(self._make_key(url, params)).unlink(missing_ok=True)

    def clear(self) -> None:
        for f in self._dir.glob("*.json"):
            f.unlink()
        log.info("Cache cleared")
