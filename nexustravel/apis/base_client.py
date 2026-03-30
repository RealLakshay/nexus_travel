from __future__ import annotations

from typing import Any

import aiohttp
from aiolimiter import AsyncLimiter
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config.settings import settings
from nexustravel.utils.cache import DiskCache
from nexustravel.utils.logger import get_logger

log = get_logger(__name__)


class BaseAPIClient:
    """Async HTTP client with retry, rate-limiting, and caching.

    Subclasses should set ``BASE_URL`` and ``RATE_LIMIT`` (requests/sec).
    """

    BASE_URL: str = ""
    RATE_LIMIT: float = 5.0

    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        # Express rate limit so max_rate >= 1 (aiolimiter requires it).
        # e.g., 0.5 req/s → 1 req per 2s; 5 req/s → 5 req per 1s.
        if self.RATE_LIMIT >= 1:
            self._limiter = AsyncLimiter(max_rate=self.RATE_LIMIT, time_period=1)
        else:
            self._limiter = AsyncLimiter(max_rate=1, time_period=1.0 / self.RATE_LIMIT)
        self._cache = DiskCache()

    async def __aenter__(self) -> BaseAPIClient:
        # Use longer timeout for Ollama LLM requests
        timeout = settings.http_timeout
        if hasattr(self, '_model'):
            timeout = max(settings.ollama_timeout, settings.http_timeout)
        self._session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=timeout),
        )
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._session:
            await self._session.close()
            self._session = None

    def _url(self, path: str) -> str:
        return f"{self.BASE_URL.rstrip('/')}/{path.lstrip('/')}"

    @retry(
        retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
        stop=stop_after_attempt(settings.http_max_retries),
        wait=wait_exponential(
            min=settings.http_retry_wait_min,
            max=settings.http_retry_wait_max,
        ),
        reraise=True,
    )
    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        use_cache: bool = True,
    ) -> Any:
        url = self._url(path)

        if method.upper() == "GET" and use_cache:
            cached = self._cache.get(url, params)
            if cached is not None:
                return cached

        assert self._session is not None, "Use as async context manager"

        # 429 retry loop — does NOT consume tenacity attempts
        max_429_retries = 5
        for attempt_429 in range(max_429_retries):
            async with self._limiter:
                log.debug("%s %s", method.upper(), url)
                async with self._session.request(
                    method, url, params=params, json=json_body
                ) as resp:
                    if resp.status == 429:
                        import asyncio
                        retry_after = float(resp.headers.get("Retry-After", "10"))
                        retry_after = min(max(retry_after, 5.0), 60.0)
                        log.warning(
                            "Rate limited (429) on %s, waiting %.1fs (attempt %d/%d)",
                            url, retry_after, attempt_429 + 1, max_429_retries,
                        )
                        await asyncio.sleep(retry_after)
                        continue
                    resp.raise_for_status()
                    data = await resp.json()
                    break
        else:
            # Exhausted 429 retries — raise so tenacity can handle it
            raise aiohttp.ClientResponseError(
                resp.request_info, resp.history,
                status=429, message="Rate limited — exhausted 429 retries",
            )

        if method.upper() == "GET" and use_cache:
            self._cache.set(url, data, params)

        return data

    async def get(
        self, path: str, *, params: dict[str, Any] | None = None, use_cache: bool = True
    ) -> Any:
        return await self._request("GET", path, params=params, use_cache=use_cache)

    async def post(
        self, path: str, *, json_body: dict[str, Any] | None = None
    ) -> Any:
        return await self._request("POST", path, json_body=json_body, use_cache=False)
