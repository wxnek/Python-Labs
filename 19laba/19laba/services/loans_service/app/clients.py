"""HTTP clients used by Loans Service to call Readers and Books services."""
import os

from fastapi import HTTPException

from common.resilience import CircuitOpenError, ResilientHTTPClient, UpstreamUnavailableError

READERS_URL = os.getenv("READERS_SERVICE_URL", "http://localhost:8001")
BOOKS_URL = os.getenv("BOOKS_SERVICE_URL", "http://localhost:8002")
reader_http = ResilientHTTPClient(retries=2, timeout=2.0, backoff=0.1)
book_http = ResilientHTTPClient(retries=2, timeout=2.0, backoff=0.1)


async def _request(client: ResilientHTTPClient, method: str, url: str):
    try:
        response = await client.request(method, url)
    except (CircuitOpenError, UpstreamUnavailableError) as exc:
        raise HTTPException(status_code=503, detail=f"Связанный сервис временно недоступен: {exc}") from exc
    return response


async def get_reader(reader_id: int) -> dict | None:
    response = await _request(reader_http, "GET", f"{READERS_URL}/readers/{reader_id}")
    if response.status_code == 404:
        return None
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Ошибка сервиса читателей")
    return response.json()


async def reserve_book(book_id: int) -> dict:
    response = await _request(book_http, "POST", f"{BOOKS_URL}/books/{book_id}/reserve")
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    if response.status_code == 409:
        raise HTTPException(status_code=409, detail="Нет свободных экземпляров книги")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Ошибка сервиса книг")
    return response.json()


async def release_book(book_id: int) -> dict:
    response = await _request(book_http, "POST", f"{BOOKS_URL}/books/{book_id}/release")
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Не удалось вернуть экземпляр в каталог")
    return response.json()
