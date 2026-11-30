from __future__ import annotations

import re
import time
from copy import deepcopy
from uuid import uuid4


def _get_path(document, path):
    value = document
    for part in path.split("."):
        if isinstance(value, list):
            value = [item.get(part) if isinstance(item, dict) else None for item in value]
        elif isinstance(value, dict):
            value = value.get(part)
        else:
            return None
    return value


def _matches(document, query):
    if not query:
        return True
    for key, condition in query.items():
        if key == "$or":
            if not any(_matches(document, part) for part in condition):
                return False
            continue
        value = _get_path(document, key)
        if isinstance(condition, dict):
            for operator, expected in condition.items():
                if operator == "$gt" and not (value is not None and value > expected):
                    return False
                if operator == "$gte" and not (value is not None and value >= expected):
                    return False
                if operator == "$lt" and not (value is not None and value < expected):
                    return False
                if operator == "$lte" and not (value is not None and value <= expected):
                    return False
                if operator == "$regex":
                    flags = re.IGNORECASE if condition.get("$options") == "i" else 0
                    values = value if isinstance(value, list) else [value]
                    if not any(isinstance(item, str) and re.search(expected, item, flags) for item in values):
                        return False
        elif isinstance(value, list):
            if condition not in value:
                return False
        elif value != condition:
            return False
    return True


class FakeCursor:
    def __init__(self, rows):
        self.rows = list(rows)

    def sort(self, field, direction=1):
        if isinstance(field, list):
            for name, order in reversed(field):
                self.rows.sort(key=lambda row: (_get_path(row, name) is None, _get_path(row, name)), reverse=order < 0)
        else:
            self.rows.sort(key=lambda row: (_get_path(row, field) is None, _get_path(row, field)), reverse=direction < 0)
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    def __iter__(self):
        return iter(deepcopy(self.rows))


class InsertOneResult:
    def __init__(self, inserted_id):
        self.inserted_id = inserted_id


class UpdateResult:
    def __init__(self, matched_count):
        self.matched_count = matched_count


class DeleteResult:
    def __init__(self, deleted_count):
        self.deleted_count = deleted_count


class FakeCollection:
    def __init__(self):
        self.documents = []
        self.indexes = []

    def create_index(self, key, **kwargs):
        name = kwargs.get("name", str(key))
        self.indexes.append({"key": key, **kwargs})
        return name

    def insert_one(self, document):
        item = deepcopy(document)
        item.setdefault("_id", uuid4().hex[:24])
        if any(existing.get("isbn") == item.get("isbn") for existing in self.documents):
            raise ValueError("duplicate key error: isbn")
        self.documents.append(item)
        return InsertOneResult(item["_id"])

    def insert_many(self, documents):
        return [self.insert_one(document) for document in documents]

    def find_one(self, query):
        return deepcopy(next((item for item in self.documents if _matches(item, query)), None))

    def find(self, query=None, projection=None):
        rows = [item for item in self.documents if _matches(item, query or {})]
        if projection:
            include = [key for key, enabled in projection.items() if enabled and key != "_id"]
            rows = [{key: item.get(key) for key in include} for item in rows]
        return FakeCursor(rows)

    def update_one(self, query, update):
        for item in self.documents:
            if _matches(item, query):
                for key, value in update.get("$set", {}).items():
                    if "." in key:
                        parent, child = key.split(".", 1)
                        item.setdefault(parent, {})[child] = deepcopy(value)
                    else:
                        item[key] = deepcopy(value)
                return UpdateResult(1)
        return UpdateResult(0)

    def delete_one(self, query):
        for index, item in enumerate(self.documents):
            if _matches(item, query):
                del self.documents[index]
                return DeleteResult(1)
        return DeleteResult(0)

    def count_documents(self, query):
        return sum(1 for item in self.documents if _matches(item, query))

    def aggregate(self, pipeline):
        rows = deepcopy(self.documents)
        for stage in pipeline:
            if "$match" in stage:
                rows = [row for row in rows if _matches(row, stage["$match"])]
            elif "$unwind" in stage:
                field = stage["$unwind"].lstrip("$")
                expanded = []
                for row in rows:
                    for value in row.get(field, []) or []:
                        copy = deepcopy(row)
                        copy[field] = value
                        expanded.append(copy)
                rows = expanded
            elif "$group" in stage:
                spec = stage["$group"]
                grouped = {}
                for row in rows:
                    group_key = spec["_id"]
                    if isinstance(group_key, str) and group_key.startswith("$"):
                        group_key = _get_path(row, group_key[1:])
                    group = grouped.setdefault(group_key, {"_id": group_key, "__sums": {}, "__counts": {}})
                    for output, accumulator in spec.items():
                        if output == "_id":
                            continue
                        operator, expression = next(iter(accumulator.items()))
                        field = expression.lstrip("$") if isinstance(expression, str) else None
                        value = _get_path(row, field) if field else expression
                        if operator == "$sum":
                            group[output] = group.get(output, 0) + (value or 0)
                        elif operator == "$avg":
                            group["__sums"][output] = group["__sums"].get(output, 0) + (value or 0)
                            group["__counts"][output] = group["__counts"].get(output, 0) + 1
                output_rows = []
                for group in grouped.values():
                    for key, total in group["__sums"].items():
                        group[key] = total / group["__counts"][key]
                    group.pop("__sums", None)
                    group.pop("__counts", None)
                    output_rows.append(group)
                rows = output_rows
            elif "$sort" in stage:
                for field, order in reversed(list(stage["$sort"].items())):
                    rows.sort(key=lambda row: (row.get(field) is None, row.get(field)), reverse=order < 0)
            elif "$limit" in stage:
                rows = rows[:stage["$limit"]]
        return rows


class FakeRedis:
    def __init__(self):
        self.values = {}
        self.lists = {}
        self.sorted_sets = {}
        self.hashes = {}
        self.expirations = {}

    def _purge(self, key):
        expires = self.expirations.get(key)
        if expires is not None and expires <= time.monotonic():
            self.values.pop(key, None)
            self.expirations.pop(key, None)

    def get(self, key):
        self._purge(key)
        return self.values.get(key)

    def set(self, key, value, ex=None):
        self.values[key] = str(value)
        if ex is not None:
            self.expirations[key] = time.monotonic() + ex
        return True

    def delete(self, *keys):
        removed = 0
        for key in keys:
            for store in (self.values, self.lists, self.sorted_sets, self.hashes):
                if key in store:
                    del store[key]
                    removed += 1
            self.expirations.pop(key, None)
        return removed

    def exists(self, key):
        self._purge(key)
        return int(any(key in store for store in (self.values, self.lists, self.sorted_sets, self.hashes)))

    def ttl(self, key):
        self._purge(key)
        if not self.exists(key):
            return -2
        if key not in self.expirations:
            return -1
        return max(0, int(self.expirations[key] - time.monotonic()))

    def dbsize(self):
        return len(set(self.values) | set(self.lists) | set(self.sorted_sets) | set(self.hashes))

    def lpush(self, key, value):
        self.lists.setdefault(key, []).insert(0, str(value))
        return len(self.lists[key])

    def ltrim(self, key, start, end):
        self.lists[key] = self.lists.get(key, [])[start:end + 1]
        return True

    def lrange(self, key, start, end):
        rows = self.lists.get(key, [])
        return deepcopy(rows[start:end + 1])

    def zincrby(self, key, amount, member):
        values = self.sorted_sets.setdefault(key, {})
        values[str(member)] = values.get(str(member), 0.0) + float(amount)
        return values[str(member)]

    def zrevrange(self, key, start, end, withscores=False):
        rows = sorted(self.sorted_sets.get(key, {}).items(), key=lambda item: item[1], reverse=True)
        selected = rows[start:end + 1]
        return selected if withscores else [member for member, _ in selected]

    def hincrby(self, key, field, amount=1):
        values = self.hashes.setdefault(key, {})
        values[str(field)] = str(int(values.get(str(field), "0")) + int(amount))
        return int(values[str(field)])

    def hgetall(self, key):
        return deepcopy(self.hashes.get(key, {}))

    def scan_iter(self, match="*"):
        import fnmatch
        all_keys = set(self.values) | set(self.lists) | set(self.sorted_sets) | set(self.hashes)
        return iter([key for key in all_keys if fnmatch.fnmatch(key, match)])

    def ping(self):
        return True

    def close(self):
        return None
