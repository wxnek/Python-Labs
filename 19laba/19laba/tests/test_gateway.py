import httpx
from fastapi.testclient import TestClient

from common.resilience import ResilientHTTPClient
from gateway.app import main as gateway_main


def test_gateway_forwards_full_resource_path_and_query(monkeypatch):
    captured = {}

    async def handler(request):
        captured["path"] = request.url.path
        captured["query"] = request.url.query.decode()
        return httpx.Response(200, json={"routed": True})

    monkeypatch.setattr(gateway_main, "SERVICES", {"books": "http://books.test"})
    monkeypatch.setattr(gateway_main, "clients", {
        "books": ResilientHTTPClient(retries=0, transport=httpx.MockTransport(handler))
    })
    with TestClient(gateway_main.app) as client:
        response = client.get("/books", params={"genre": "fantasy"})
    assert response.status_code == 200
    assert captured == {"path": "/books", "query": "genre=fantasy"}


def test_gateway_routes_nested_resources(monkeypatch):
    async def handler(request):
        return httpx.Response(200, json={"path": request.url.path})

    monkeypatch.setattr(gateway_main, "SERVICES", {"readers": "http://readers.test"})
    monkeypatch.setattr(gateway_main, "clients", {
        "readers": ResilientHTTPClient(retries=0, transport=httpx.MockTransport(handler))
    })
    with TestClient(gateway_main.app) as client:
        response = client.get("/readers/notifications", params={"reader_id": 3})
    assert response.status_code == 200
    assert response.json()["path"] == "/readers/notifications"


def test_gateway_returns_503_when_service_is_unavailable(monkeypatch):
    async def handler(request):
        return httpx.Response(503, json={"detail": "unavailable"})

    monkeypatch.setattr(gateway_main, "SERVICES", {"loans": "http://loans.test"})
    monkeypatch.setattr(gateway_main, "clients", {
        "loans": ResilientHTTPClient(retries=2, backoff=0, transport=httpx.MockTransport(handler))
    })
    with TestClient(gateway_main.app) as client:
        response = client.get("/loans")
    assert response.status_code == 503
    assert response.json()["service"] == "loans"


def test_gateway_rejects_unknown_service():
    with TestClient(gateway_main.app) as client:
        response = client.get("/unknown")
    assert response.status_code == 404
