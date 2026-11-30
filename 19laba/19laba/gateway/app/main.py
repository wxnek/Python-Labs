from __future__ import annotations

import os
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from common.resilience import CircuitOpenError, ResilientHTTPClient, UpstreamUnavailableError

SERVICES = {
    "readers": os.getenv("READERS_SERVICE_URL", "http://localhost:8001"),
    "books": os.getenv("BOOKS_SERVICE_URL", "http://localhost:8002"),
    "loans": os.getenv("LOANS_SERVICE_URL", "http://localhost:8003"),
}
clients = {name: ResilientHTTPClient(retries=2, timeout=2.0, backoff=0.1) for name in SERVICES}
app = FastAPI(title="Library API Gateway", version="1.0.0")


@app.get("/")
def index():
    return {
        "service": "library-api-gateway",
        "available_routes": ["/readers", "/books", "/loans"],
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    result = {}
    for name, base_url in SERVICES.items():
        try:
            response = await clients[name].request("GET", f"{base_url}/health")
            result[name] = "healthy" if response.status_code == 200 else "unhealthy"
        except (CircuitOpenError, UpstreamUnavailableError, httpx.HTTPError):
            result[name] = "unavailable"
    overall = "healthy" if all(value == "healthy" for value in result.values()) else "degraded"
    return {"status": overall, "services": result}


async def forward(service: str, path: str, request: Request):
    if service not in SERVICES:
        return JSONResponse(status_code=404, content={"detail": "Неизвестный сервис"})
    query = f"?{request.url.query}" if request.url.query else ""
    url = f"{SERVICES[service].rstrip('/')}{path}{query}"
    body = await request.body()
    headers = {
        key: value for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length", "connection"}
    }
    try:
        upstream = await clients[service].request(
            request.method, url, content=body if body else None, headers=headers
        )
    except (CircuitOpenError, UpstreamUnavailableError) as exc:
        return JSONResponse(status_code=503, content={"detail": str(exc), "service": service})
    response_headers = {
        key: value for key, value in upstream.headers.items()
        if key.lower() not in {"content-length", "transfer-encoding", "connection"}
    }
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)


@app.api_route("/{service}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_root(service: str, request: Request):
    return await forward(service, f"/{service}", request)


@app.api_route("/{service}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy_path(service: str, path: str, request: Request):
    return await forward(service, f"/{service}/{path}", request)
