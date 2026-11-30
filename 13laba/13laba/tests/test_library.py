from __future__ import annotations

from unittest.mock import Mock

import pytest

from app.cache import RedisCache
from app.models import Book
from app.mongodb import MongoRepository
from app.service import LibraryService
from tests.fakes import FakeCollection, FakeRedis


def make_book(**changes):
    data = {
        "title": "Тестовая книга",
        "authors": ["Иван Иванов"],
        "publisher": {"name": "Тест", "city": "Москва"},
        "genres": ["Фэнтези"],
        "year": 2020,
        "isbn": "9780000000001",
        "copies": {"total": 4, "available": 3},
        "readers": [],
        "status": "available",
        "rating": 4.5,
    }
    data.update(changes)
    return Book(**data)


@pytest.fixture
def collection():
    return FakeCollection()


@pytest.fixture
def repository(collection):
    repo = MongoRepository(collection)
    repo.ensure_indexes()
    return repo


@pytest.fixture
def cache():
    return RedisCache(FakeRedis(), ttl_seconds=60)


@pytest.fixture
def service(repository, cache):
    return LibraryService(repository, cache)


def test_book_model_accepts_valid_document():
    book = make_book()
    assert book.to_document()["title"] == "Тестовая книга"


@pytest.mark.parametrize("year", [1449, 3000, -1])
def test_book_model_rejects_invalid_year(year):
    with pytest.raises(ValueError):
        make_book(year=year)


@pytest.mark.parametrize("copies", [{"total": -1, "available": 0}, {"total": 2, "available": 3}])
def test_book_model_rejects_invalid_copies(copies):
    with pytest.raises(ValueError):
        make_book(copies=copies)


def test_repository_create_get_and_indexes(repository, collection):
    created = repository.create_book(make_book().to_document())
    assert repository.get_by_id(created["_id"])["isbn"] == "9780000000001"
    assert len(collection.indexes) == 2


def test_repository_list_sort_and_limit(repository):
    repository.create_book(make_book().to_document())
    repository.create_book(make_book(title="Другая", isbn="9780000000002", year=2022).to_document())
    rows = repository.get_all(sort_by="year", descending=True, limit=1)
    assert len(rows) == 1
    assert rows[0]["year"] == 2022


def test_repository_update_and_delete(repository):
    created = repository.create_book(make_book().to_document())
    updated = repository.update_book(created["_id"], {"title": "Новое название"})
    assert updated["title"] == "Новое название"
    assert repository.delete_book(created["_id"]) is True
    assert repository.get_by_id(created["_id"]) is None


def test_repository_nested_and_array_queries(repository):
    repository.create_book(make_book().to_document())
    assert len(repository.query_by_publisher_city("Москва")) == 1
    assert len(repository.query_by_genre("Фэнтези")) == 1
    assert len(repository.query_available_books()) == 1


def test_repository_aggregation_and_ten_query_bundle(repository):
    repository.create_book(make_book().to_document())
    repository.create_book(make_book(title="Книга 2", isbn="9780000000002", genres=["Детектив"], rating=3.5).to_document())
    assert repository.aggregate_genre_distribution()
    assert repository.aggregate_average_rating_by_genre()
    assert len(repository.run_demo_queries()) == 10


def test_redis_string_cache_ttl_and_invalidation(cache):
    document = {"_id": "abc", "title": "Книга"}
    cache.set_book("abc", document)
    assert cache.get_book("abc") == document
    assert cache.get_book_ttl("abc") >= 0
    cache.delete_book("abc")
    assert cache.get_book("abc") is None


def test_redis_list_keeps_recent_searches(cache):
    for term in ["Толстой", "Оруэлл", "Ремарк"]:
        cache.add_recent_search(term)
    assert cache.get_recent_searches() == ["Ремарк", "Оруэлл", "Толстой"]


def test_redis_sorted_set_and_hash(cache):
    cache.record_popular_book("id-1")
    cache.record_popular_book("id-1")
    cache.record_popular_book("id-2")
    assert cache.get_popular_books(1)[0] == ("id-1", 2.0)
    cache.increment_stat("cache_hits")
    assert cache.get_stats()["cache_hits"] == "1"


def test_cache_aside_first_miss_then_hit(service, repository, cache):
    created = repository.create_book(make_book().to_document())
    first = service.get_book(created["_id"])
    second = service.get_book(created["_id"])
    assert first["title"] == second["title"]
    assert cache.get_stats() == {"cache_misses": "1", "cache_hits": "1"}


def test_update_invalidates_cached_book(service, repository, cache):
    created = repository.create_book(make_book().to_document())
    service.get_book(created["_id"])
    assert cache.get_book(created["_id"]) is not None
    service.update_book(created["_id"], {"title": "Изменённая книга"})
    assert cache.get_book(created["_id"]) is None
    assert service.get_book(created["_id"])["title"] == "Изменённая книга"


def test_delete_invalidates_cached_book(service, repository, cache):
    created = repository.create_book(make_book().to_document())
    service.get_book(created["_id"])
    assert service.delete_book(created["_id"]) is True
    assert cache.get_book(created["_id"]) is None


def test_search_writes_recent_query(service, repository, cache):
    repository.create_book(make_book().to_document())
    assert len(service.search_books("Иван")) == 1
    assert cache.get_recent_searches() == ["Иван"]


def test_service_falls_back_to_mongodb_when_redis_fails(repository):
    created = repository.create_book(make_book().to_document())
    broken_cache = Mock()
    broken_cache.get_book.side_effect = ConnectionError("Redis offline")
    service = LibraryService(repository, broken_cache)
    assert service.get_book(created["_id"])["title"] == "Тестовая книга"


def test_seed_database_adds_twenty_documents(repository):
    from app.seed import seed_database

    assert seed_database(repository) == 20
    assert repository.get_statistics()["books_count"] == 20
    assert seed_database(repository) == 0


def test_duplicate_isbn_is_rejected(repository):
    repository.create_book(make_book().to_document())
    with pytest.raises(ValueError):
        repository.create_book(make_book(title="Дубликат ISBN").to_document())


def test_redis_clear_removes_only_library_keys(cache):
    cache.set_book("book-1", {"title": "Книга"})
    cache.add_recent_search("Тест")
    cache.client.set("unrelated:key", "keep")
    removed = cache.clear_library_cache()
    assert removed >= 2
    assert cache.get_book("book-1") is None
    assert cache.client.get("unrelated:key") == "keep"


def test_cache_rejects_ttl_below_thirty_seconds():
    with pytest.raises(ValueError):
        RedisCache(FakeRedis(), ttl_seconds=29)


def test_benchmark_measures_both_backends_and_writes_csv(repository, cache, tmp_path):
    from app.benchmark import run_benchmark

    created = repository.create_book(make_book().to_document())
    output = tmp_path / "benchmark.csv"
    result = run_benchmark(repository, cache, created["_id"], counts=(2, 4), output_path=output)
    assert [row["requests"] for row in result] == [2, 4]
    assert all(row["mongodb_total_seconds"] >= 0 for row in result)
    assert all(row["redis_total_seconds"] >= 0 for row in result)
    assert output.exists()


def test_repository_rejects_malformed_object_id(repository):
    with pytest.raises(ValueError, match="Некорректный ID"):
        repository.get_by_id("not-an-object-id")
