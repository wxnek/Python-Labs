from __future__ import annotations

import csv
import os
import time
from pathlib import Path


def run_benchmark(repository, cache, book_id: str, counts=(100, 1000, 10000), output_path="benchmark_results.csv"):
    """Compare repeated MongoDB reads with Redis cache reads for the same book."""
    document = repository.get_by_id(book_id)
    if document is None:
        raise ValueError("Книга для теста производительности не найдена")
    cache.set_book(book_id, document)

    results = []
    for count in counts:
        start = time.perf_counter()
        for _ in range(count):
            repository.get_by_id(book_id)
        mongo_seconds = time.perf_counter() - start

        start = time.perf_counter()
        for _ in range(count):
            cache.get_book(book_id)
        redis_seconds = time.perf_counter() - start

        results.append({
            "requests": count,
            "mongodb_total_seconds": mongo_seconds,
            "mongodb_average_ms": mongo_seconds * 1000 / count,
            "redis_total_seconds": redis_seconds,
            "redis_average_ms": redis_seconds * 1000 / count,
        })

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0].keys()))
        if write_header:
            writer.writeheader()
        writer.writerows(results)
    return results
