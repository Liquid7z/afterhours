import asyncio
from collections import OrderedDict
from dataclasses import dataclass
import logging
import random
import time
from typing import Any
import httpx

logger = logging.getLogger("afterhours.providers.resilience")


class TTLCache:
    """Bounded async-friendly in-memory LRU cache with per-entry TTL."""

    def __init__(self, max_entries: int = 512, default_ttl_sec: float = 1800.0):
        self.max_entries = max(16, max_entries)
        self.default_ttl_sec = max(1.0, default_ttl_sec)
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> tuple[bool, Any]:
        entry = self._store.get(key)
        if entry is None:
            return False, None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return False, None
        self._store.move_to_end(key)
        return True, value

    def set(self, key: str, value: Any, ttl_sec: float | None = None) -> None:
        ttl = self.default_ttl_sec if ttl_sec is None else max(1.0, ttl_sec)
        self._store[key] = (time.monotonic() + ttl, value)
        self._store.move_to_end(key)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


class AsyncRateLimiter:
    """Enforces minimum interval spacing and max concurrency per upstream provider."""

    def __init__(self, min_interval_sec: float = 0.2, max_concurrent: int = 4):
        self.min_interval_sec = max(0.0, min_interval_sec)
        self._sem = asyncio.Semaphore(max(1, max_concurrent))
        self._lock = asyncio.Lock()
        self._next_allowed = 0.0

    async def acquire(self) -> asyncio.Semaphore:
        await self._sem.acquire()
        if self.min_interval_sec > 0:
            async with self._lock:
                now = time.monotonic()
                wait = self._next_allowed - now
                if wait > 0:
                    await asyncio.sleep(wait)
                self._next_allowed = time.monotonic() + self.min_interval_sec
        return self._sem

    async def __aenter__(self) -> "AsyncRateLimiter":
        await self.acquire()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._sem.release()


@dataclass
class CircuitState:
    consecutive_failures: int = 0
    open_until: float = 0.0
    last_error: str = ""
    total_calls: int = 0
    total_failures: int = 0


class CircuitBreaker:
    """Per-provider circuit breaker preventing cascading hangs on degraded external APIs."""

    def __init__(self, failure_threshold: int = 4, recovery_sec: float = 60.0):
        self.failure_threshold = max(2, failure_threshold)
        self.recovery_sec = max(5.0, recovery_sec)
        self._states: dict[str, CircuitState] = {}

    def _state(self, provider: str) -> CircuitState:
        if provider not in self._states:
            self._states[provider] = CircuitState()
        return self._states[provider]

    def allow_request(self, provider: str) -> bool:
        st = self._state(provider)
        if st.open_until <= 0:
            return True
        if time.monotonic() >= st.open_until:
            # Half-open probe allowed
            st.open_until = 0.0
            return True
        return False

    def record_success(self, provider: str) -> None:
        st = self._state(provider)
        st.total_calls += 1
        st.consecutive_failures = 0
        st.open_until = 0.0
        st.last_error = ""

    def record_failure(self, provider: str, reason: str) -> None:
        st = self._state(provider)
        st.total_calls += 1
        st.total_failures += 1
        st.consecutive_failures += 1
        st.last_error = reason[:180]
        if st.consecutive_failures >= self.failure_threshold:
            st.open_until = time.monotonic() + self.recovery_sec
            logger.warning("Circuit opened for provider=%s for %.0fs (%s)", provider, self.recovery_sec, st.last_error)

    def snapshot(self) -> dict[str, dict[str, Any]]:
        now = time.monotonic()
        return {
            name: {
                "open": st.open_until > now,
                "consecutive_failures": st.consecutive_failures,
                "total_calls": st.total_calls,
                "total_failures": st.total_failures,
                "last_error": st.last_error,
            }
            for name, st in self._states.items()
        }


RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


class ResilientHttpClient:
    """Shared async HTTP client with timeouts, rate limiting, retries, and circuit breaking."""

    def __init__(
        self,
        *,
        timeout_sec: float = 12.0,
        user_agent: str = "AFTERHOURS/2.0 (https://github.com/Liquid7z/afterhours)",
    ):
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_sec, connect=min(6.0, timeout_sec)),
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            follow_redirects=True,
        )
        self.cache = TTLCache(max_entries=1024, default_ttl_sec=1800.0)
        self.breaker = CircuitBreaker(failure_threshold=4, recovery_sec=60.0)
        self.limiters: dict[str, AsyncRateLimiter] = {
            "itunes": AsyncRateLimiter(min_interval_sec=0.22, max_concurrent=3),
            "internet_archive": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=3),
            "audius": AsyncRateLimiter(min_interval_sec=0.12, max_concurrent=4),
            "musicbrainz": AsyncRateLimiter(min_interval_sec=1.15, max_concurrent=1),
            "listenbrainz": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=2),
            "radio_browser": AsyncRateLimiter(min_interval_sec=0.20, max_concurrent=3),
            "lrclib": AsyncRateLimiter(min_interval_sec=0.20, max_concurrent=3),
            "lyrics_ovh": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=2),
            "theaudiodb": AsyncRateLimiter(min_interval_sec=0.50, max_concurrent=2),
            "lastfm": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=3),
            "lineup_atlas": AsyncRateLimiter(min_interval_sec=0.35, max_concurrent=2),
            "ticketmaster": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=3),
            "musixmatch": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=2),
            "jamendo": AsyncRateLimiter(min_interval_sec=0.25, max_concurrent=3),
            "youtube": AsyncRateLimiter(min_interval_sec=0.20, max_concurrent=3),
        }

    def _limiter(self, provider: str) -> AsyncRateLimiter:
        if provider not in self.limiters:
            self.limiters[provider] = AsyncRateLimiter(min_interval_sec=0.2, max_concurrent=3)
        return self.limiters[provider]

    async def get_json(
        self,
        provider: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        cache_key: str | None = None,
        cache_ttl_sec: float = 900.0,
        max_retries: int = 2,
        timeout: float | None = None,
        raise_on_404: bool = False,
    ) -> Any:
        if cache_key:
            hit, cached = self.cache.get(cache_key)
            if hit:
                return cached

        if not self.breaker.allow_request(provider):
            raise RuntimeError(f"Circuit open for provider '{provider}'")

        limiter = self._limiter(provider)
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                async with limiter:
                    kwargs: dict[str, Any] = {}
                    if params is not None:
                        kwargs["params"] = params
                    if headers is not None:
                        kwargs["headers"] = headers
                    if timeout is not None:
                        kwargs["timeout"] = timeout
                    resp = await self._client.get(url, **kwargs)

                if resp.status_code == 404 and not raise_on_404:
                    self.breaker.record_success(provider)
                    if cache_key:
                        self.cache.set(cache_key, None, ttl_sec=min(120.0, cache_ttl_sec))
                    return None

                if resp.status_code in RETRY_STATUS_CODES and attempt < max_retries:
                    retry_after = resp.headers.get("retry-after")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else (0.55 * (2**attempt) + random.uniform(0.05, 0.25))
                    await asyncio.sleep(min(delay, 4.0))
                    continue

                resp.raise_for_status()
                if not resp.text.strip():
                    if attempt < max_retries:
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue
                    self.breaker.record_failure(provider, "Empty response body")
                    return None

                data = resp.json()
                self.breaker.record_success(provider)
                if cache_key:
                    self.cache.set(cache_key, data, ttl_sec=cache_ttl_sec)
                return data
            except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
                last_exc = exc
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (2**attempt) + random.uniform(0.05, 0.25))
                    continue
            except Exception as exc:
                last_exc = exc
                break

        reason = f"{type(last_exc).__name__}: {last_exc}" if last_exc else "Unknown failure"
        self.breaker.record_failure(provider, reason)
        if last_exc:
            raise last_exc
        return None

    async def raw_get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self._client.get(url, **kwargs)

    async def close(self) -> None:
        await self._client.aclose()
