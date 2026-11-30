from __future__ import annotations

from app.dependencies import get_cache


class TrackingCache:
    def __init__(self):
        self.data = {}
        self.hits = 0
        self.misses = 0
        self.invalidations = 0

    def get_book(self, book_id):
        if book_id in self.data:
            self.hits += 1
            return self.data[book_id]
        self.misses += 1
        return None

    def set_book(self, book_id, data):
        self.data[book_id] = data

    def invalidate_book(self, book_id):
        self.invalidations += 1
        self.data.pop(book_id, None)


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["docs"] == "/docs"


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_empty_book_list(client):
    response = client.get("/books")
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_create_book_returns_201(client, sample_book):
    response = client.post("/books", json=sample_book)
    assert response.status_code == 201
    assert response.json()["title"] == sample_book["title"]
    assert response.json()["id"] > 0


def test_create_book_rejects_missing_required_field(client, sample_book):
    del sample_book["author"]
    assert client.post("/books", json=sample_book).status_code == 422


def test_create_book_rejects_invalid_rating(client, sample_book):
    sample_book["rating"] = 5.5
    assert client.post("/books", json=sample_book).status_code == 422


def test_create_book_rejects_invalid_year(client, sample_book):
    sample_book["publication_year"] = 1200
    assert client.post("/books", json=sample_book).status_code == 422


def test_duplicate_isbn_returns_409(client, create_book, sample_book):
    create_book()
    response = client.post("/books", json=sample_book)
    assert response.status_code == 409


def test_updating_to_existing_isbn_returns_409(client, create_book):
    first = create_book(title="Первая книга", isbn="978-5-00000-015-5")
    second = create_book(title="Вторая книга", isbn="978-5-00000-016-2")
    response = client.patch(f"/books/{second['id']}", json={"isbn": first["isbn"]})
    assert response.status_code == 409
    unchanged = client.get(f"/books/{second['id']}").json()
    assert unchanged["isbn"] == second["isbn"]


def test_get_book_by_id(client, create_book):
    created = create_book()
    response = client.get(f"/books/{created['id']}")
    assert response.status_code == 200
    assert response.json()["isbn"] == created["isbn"]


def test_get_missing_book_returns_404(client):
    response = client.get("/books/999")
    assert response.status_code == 404


def test_put_replaces_book(client, create_book):
    created = create_book()
    replacement = {
        "title": "Новое название",
        "author": "Новый автор",
        "genre": "Детектив",
        "publication_year": 2022,
        "isbn": "978-5-00000-000-2",
        "publisher": "Новое издательство",
        "copies_count": 7,
        "rating": 4.9,
    }
    response = client.put(f"/books/{created['id']}", json=replacement)
    assert response.status_code == 200
    assert response.json()["title"] == "Новое название"
    assert response.json()["copies_count"] == 7


def test_patch_changes_only_sent_fields(client, create_book):
    created = create_book()
    response = client.patch(f"/books/{created['id']}", json={"rating": 4.9})
    assert response.status_code == 200
    assert response.json()["rating"] == 4.9
    assert response.json()["title"] == created["title"]
    assert response.json()["author"] == created["author"]


def test_patch_rejects_empty_body(client, create_book):
    created = create_book()
    response = client.patch(f"/books/{created['id']}", json={})
    assert response.status_code == 422


def test_patch_rejects_null_value(client, create_book):
    created = create_book()
    response = client.patch(f"/books/{created['id']}", json={"title": None})
    assert response.status_code == 422


def test_delete_book_returns_204(client, create_book):
    created = create_book()
    response = client.delete(f"/books/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/books/{created['id']}").status_code == 404


def test_second_delete_returns_404(client, create_book):
    created = create_book()
    client.delete(f"/books/{created['id']}")
    assert client.delete(f"/books/{created['id']}").status_code == 404


def test_filter_by_genre(client, create_book):
    create_book(title="Роман", genre="Роман", isbn="978-5-00000-001-8")
    create_book(title="Фантастика", genre="Фантастика", isbn="978-5-00000-002-5")
    response = client.get("/books", params={"genre": "роман"})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["genre"] == "Роман"


def test_filter_by_multiple_conditions(client, create_book):
    create_book(title="Подходящая", author="Анна Петрова", genre="Фэнтези", publication_year=2021,
                rating=4.8, isbn="978-5-00000-003-2")
    create_book(title="Старшая книга", author="Анна Петрова", genre="Фэнтези", publication_year=1990,
                rating=4.9, isbn="978-5-00000-004-9")
    response = client.get("/books", params={"genre": "Фэнтези", "author": "Анна", "min_year": 2020, "min_rating": 4.5})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Подходящая"


def test_filter_rejects_invalid_year_range(client):
    response = client.get("/books", params={"min_year": 2025, "max_year": 2020})
    assert response.status_code == 400


def test_sort_ascending(client, create_book):
    create_book(title="Яблоко", isbn="978-5-00000-005-6")
    create_book(title="Арбуз", isbn="978-5-00000-006-3")
    response = client.get("/books", params={"sort_by": "title", "order": "asc"})
    titles = [item["title"] for item in response.json()["items"]]
    assert titles == ["Арбуз", "Яблоко"]


def test_sort_descending(client, create_book):
    create_book(title="Арбуз", isbn="978-5-00000-007-0")
    create_book(title="Яблоко", isbn="978-5-00000-008-7")
    response = client.get("/books", params={"sort_by": "title", "order": "desc"})
    titles = [item["title"] for item in response.json()["items"]]
    assert titles == ["Яблоко", "Арбуз"]


def test_pagination(client, create_book):
    create_book(title="Книга 1", isbn="978-5-00000-009-4")
    create_book(title="Книга 2", isbn="978-5-00000-010-0")
    create_book(title="Книга 3", isbn="978-5-00000-011-7")
    response = client.get("/books", params={"limit": 2, "offset": 1, "sort_by": "title"})
    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert len(response.json()["items"]) == 2
    assert response.json()["offset"] == 1


def test_search_finds_by_author(client, create_book):
    create_book(author="Александр Пушкин", title="Капитанская дочка")
    response = client.get("/books/search", params={"q": "Пушкин"})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Капитанская дочка"


def test_search_rejects_short_query(client):
    assert client.get("/books/search", params={"q": "a"}).status_code == 422


def test_statistics_returns_three_required_metrics(client, create_book):
    create_book(title="Роман 1", genre="Роман", rating=4.0, isbn="978-5-00000-012-4")
    create_book(title="Роман 2", genre="Роман", rating=5.0, isbn="978-5-00000-013-1")
    create_book(title="Детектив", genre="Детектив", rating=3.0, isbn="978-5-00000-014-8")
    response = client.get("/books/statistics")
    data = response.json()
    assert response.status_code == 200
    assert data["total_books"] == 3
    assert data["average_rating"] == 4.0
    assert {item["genre"]: item["count"] for item in data["genre_distribution"]} == {"Роман": 2, "Детектив": 1}


def test_async_search_endpoint(client, create_book):
    create_book(title="Асинхронный поиск")
    response = client.get("/books/async-search", params={"q": "Асинхронный"})
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_cache_miss_then_hit(client, create_book):
    cache = TrackingCache()
    client.app.dependency_overrides[get_cache] = lambda: cache
    created = create_book()
    first = client.get(f"/books/{created['id']}")
    second = client.get(f"/books/{created['id']}")
    assert first.status_code == 200 and second.status_code == 200
    assert cache.misses >= 1
    assert cache.hits == 1


def test_update_invalidates_cache(client, create_book):
    cache = TrackingCache()
    client.app.dependency_overrides[get_cache] = lambda: cache
    created = create_book()
    client.get(f"/books/{created['id']}")
    response = client.patch(f"/books/{created['id']}", json={"title": "Обновлённая книга"})
    assert response.status_code == 200
    assert cache.invalidations == 1
    refreshed = client.get(f"/books/{created['id']}")
    assert refreshed.json()["title"] == "Обновлённая книга"
