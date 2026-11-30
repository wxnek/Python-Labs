from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Iterable


class MongoRepository:
    """Repository layer. Receives a PyMongo Collection instance."""

    def __init__(self, collection: Any):
        self.collection = collection

    def ensure_indexes(self) -> list[str]:
        isbn_index = self.collection.create_index("isbn", unique=True, name="uq_books_isbn")
        genre_year_index = self.collection.create_index(
            [("genres", 1), ("year", -1)], name="idx_books_genres_year"
        )
        return [isbn_index, genre_year_index]

    @staticmethod
    def _mongo_id(book_id: str) -> Any:
        if not isinstance(book_id, str) or not book_id.strip():
            raise ValueError("Идентификатор книги не должен быть пустым")
        if not re.fullmatch(r"[0-9a-fA-F]{24}", book_id):
            raise ValueError("Некорректный ID книги: ожидается 24-значный ObjectId")
        try:
            from bson import ObjectId  # supplied by PyMongo
            return ObjectId(book_id)
        except ImportError:
            # Allows the repository to be tested with an in-memory collection.
            return book_id

    @staticmethod
    def _serialize(document: dict[str, Any] | None) -> dict[str, Any] | None:
        if document is None:
            return None
        result = deepcopy(document)
        if "_id" in result:
            result["_id"] = str(result["_id"])
        return result

    def create_book(self, document: dict[str, Any]) -> dict[str, Any]:
        payload = deepcopy(document)
        result = self.collection.insert_one(payload)
        created = self.collection.find_one({"_id": result.inserted_id})
        return self._serialize(created) or {**payload, "_id": str(result.inserted_id)}

    def get_by_id(self, book_id: str) -> dict[str, Any] | None:
        document = self.collection.find_one({"_id": self._mongo_id(book_id)})
        return self._serialize(document)

    def get_all(self, sort_by: str = "title", descending: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        if sort_by not in {"title", "year", "rating", "isbn"}:
            raise ValueError("Недопустимое поле сортировки")
        if not 1 <= limit <= 500:
            raise ValueError("Лимит должен быть в диапазоне 1–500")
        cursor = self.collection.find({}).sort(sort_by, -1 if descending else 1).limit(limit)
        return [self._serialize(item) for item in cursor]

    def search_books(self, text: str) -> list[dict[str, Any]]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Поисковая строка не должна быть пустой")
        pattern = re.escape(text.strip())
        query = {"$or": [
            {"title": {"$regex": pattern, "$options": "i"}},
            {"authors": {"$regex": pattern, "$options": "i"}},
            {"isbn": {"$regex": pattern, "$options": "i"}},
        ]}
        return [self._serialize(item) for item in self.collection.find(query).limit(100)]

    def update_book(self, book_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        if not changes:
            raise ValueError("Не указаны поля для изменения")
        forbidden = {"_id"}
        if forbidden.intersection(changes):
            raise ValueError("Поле _id изменять нельзя")
        result = self.collection.update_one({"_id": self._mongo_id(book_id)}, {"$set": deepcopy(changes)})
        if getattr(result, "matched_count", 0) == 0:
            return None
        return self.get_by_id(book_id)

    def delete_book(self, book_id: str) -> bool:
        result = self.collection.delete_one({"_id": self._mongo_id(book_id)})
        return getattr(result, "deleted_count", 0) == 1

    # The following methods form the required set of MongoDB queries.
    def query_available_books(self) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({"status": "available", "copies.available": {"$gt": 0}})]

    def query_year_from(self, year: int) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({"year": {"$gte": year}})]

    def query_with_available_copies(self, count: int = 1) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({"copies.available": {"$gte": count}})]

    def query_sort_by_year(self, descending: bool = True) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({}).sort("year", -1 if descending else 1)]

    def query_sort_by_rating(self) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({}).sort("rating", -1)]

    def query_top_books(self, limit: int = 5) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({}).sort("rating", -1).limit(limit)]

    def query_by_publisher_city(self, city: str) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({"publisher.city": city})]

    def query_by_genre(self, genre: str) -> list[dict[str, Any]]:
        return [self._serialize(x) for x in self.collection.find({"genres": genre})]

    def aggregate_genre_distribution(self) -> list[dict[str, Any]]:
        pipeline = [
            {"$unwind": "$genres"},
            {"$group": {"_id": "$genres", "books_count": {"$sum": 1}}},
            {"$sort": {"books_count": -1, "_id": 1}},
        ]
        return list(self.collection.aggregate(pipeline))

    def aggregate_average_rating_by_genre(self) -> list[dict[str, Any]]:
        pipeline = [
            {"$unwind": "$genres"},
            {"$group": {"_id": "$genres", "average_rating": {"$avg": "$rating"}, "books_count": {"$sum": 1}}},
            {"$sort": {"average_rating": -1}},
        ]
        return list(self.collection.aggregate(pipeline))

    def get_statistics(self) -> dict[str, Any]:
        rating_rows = list(self.collection.aggregate([
            {"$group": {"_id": None, "average_rating": {"$avg": "$rating"}, "books_count": {"$sum": 1}}}
        ]))
        overall = rating_rows[0] if rating_rows else {"books_count": 0, "average_rating": 0.0}
        return {
            "books_count": self.collection.count_documents({}),
            "average_rating": round(float(overall.get("average_rating") or 0), 2),
            "genres": self.aggregate_genre_distribution(),
        }

    def run_demo_queries(self) -> dict[str, list[dict[str, Any]]]:
        return {
            "available": self.query_available_books(),
            "year_from_2000": self.query_year_from(2000),
            "at_least_two_copies": self.query_with_available_copies(2),
            "sort_year_desc": self.query_sort_by_year(True),
            "sort_rating_desc": self.query_sort_by_rating(),
            "top_5": self.query_top_books(5),
            "publisher_city_moscow": self.query_by_publisher_city("Москва"),
            "genre_fantasy": self.query_by_genre("Фэнтези"),
            "genre_aggregation": self.aggregate_genre_distribution(),
            "rating_aggregation": self.aggregate_average_rating_by_genre(),
        }


def connect_mongodb(uri: str, database_name: str, collection_name: str = "books"):
    """Create a real MongoDB connection. PyMongo is imported lazily."""
    try:
        from pymongo import MongoClient
    except ImportError as exc:
        raise RuntimeError("Не установлен PyMongo. Выполните: pip install -r requirements.txt") from exc
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    return client, MongoRepository(client[database_name][collection_name])
