"""HTTP client helpers implementing bounded retries and a circuit breaker."""
from __future__ import annotations

import asyncio
import time
from enum import Enum
from typing import Any

import httpx


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF-OPEN"


class CircuitOpenError(RuntimeError):
    """Raised when a request is blocked by an open circuit breaker."""


class UpstreamUnavailableError(RuntimeError):
    """Raised when an upstream service stays unavailable after retries."""


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 10.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at: float | None = None
        self._half_open_probe = False

    def before_request(self) -> None:
        if self.state == CircuitState.OPEN:
            assert self.opened_at is not None
            if time.monotonic() - self.opened_at < self.recovery_timeout:
                raise CircuitOpenError("Circuit breaker is OPEN")
            self.state = CircuitState.HALF_OPEN
            self._half_open_probe = False

        if self.state == CircuitState.HALF_OPEN:
            if self._half_open_probe:
                raise CircuitOpenError("Circuit breaker is waiting for a recovery probe")
            self._half_open_probe = True

    def record_success(self) -> None:
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.opened_at = None
        self._half_open_probe = False

    def record_failure(self) -> None:
        self._half_open_probe = False
        self.failure_count += 1
        if self.state == CircuitState.HALF_OPEN or self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            self.opened_at = time.monotonic()


class ResilientHTTPClient:
    """HTTP client with a finite retry policy and a per-instance breaker."""

    def __init__(
        self,
        *,
        retries: int = 2,
        timeout: float = 2.0,
        backoff: float = 0.15,
        failure_threshold: int = 3,
        recovery_timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.retries = retries
        self.timeout = timeout
        self.backoff = backoff
        self.breaker = CircuitBreaker(failure_threshold, recovery_timeout)
        self.transport = transport

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            self.breaker.before_request()
            try:
                async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                    response = await client.request(method, url, **kwargs)
                if response.status_code >= 500:
                    self.breaker.record_failure()
                    last_error = UpstreamUnavailableError(
                        f"Upstream returned HTTP {response.status_code}"
                    )
                else:
                    self.breaker.record_success()
                    return response
            except CircuitOpenError:
                raise
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                self.breaker.record_failure()
                last_error = exc
            except httpx.HTTPError as exc:
                self.breaker.record_failure()
                last_error = exc

            if attempt < self.retries:
                await asyncio.sleep(self.backoff * (2**attempt))

        raise UpstreamUnavailableError(
            f"Service did not respond after {self.retries + 1} attempts: {last_error}"
        ) from last_error
