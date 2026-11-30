import httpx
import pytest

from common.resilience import CircuitOpenError, CircuitState, ResilientHTTPClient, UpstreamUnavailableError


@pytest.mark.anyio
async def test_retry_succeeds_after_temporary_server_error():
    attempts = {"count": 0}

    async def handler(request):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    client = ResilientHTTPClient(retries=2, backoff=0, transport=httpx.MockTransport(handler))
    response = await client.request("GET", "http://service.test/health")
    assert response.status_code == 200
    assert attempts["count"] == 2


@pytest.mark.anyio
async def test_circuit_breaker_opens_after_repeated_failures():
    async def handler(request):
        return httpx.Response(503)

    client = ResilientHTTPClient(retries=2, backoff=0, transport=httpx.MockTransport(handler))
    with pytest.raises(UpstreamUnavailableError):
        await client.request("GET", "http://service.test/health")
    assert client.breaker.state == CircuitState.OPEN
    with pytest.raises(CircuitOpenError):
        await client.request("GET", "http://service.test/health")


@pytest.mark.anyio
async def test_half_open_breaker_closes_after_success():
    breaker = __import__("common.resilience", fromlist=["CircuitBreaker"]).CircuitBreaker(
        failure_threshold=1, recovery_timeout=0
    )
    breaker.before_request()
    breaker.record_failure()
    assert breaker.state == CircuitState.OPEN
    breaker.before_request()
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.record_success()
    assert breaker.state == CircuitState.CLOSED


@pytest.mark.anyio
async def test_circuit_breaker_reopens_after_failed_probe():
    breaker = __import__("common.resilience", fromlist=["CircuitBreaker"]).CircuitBreaker(
        failure_threshold=1, recovery_timeout=0
    )
    breaker.before_request()
    breaker.record_failure()
    breaker.before_request()
    breaker.record_failure()
    assert breaker.state == CircuitState.OPEN
