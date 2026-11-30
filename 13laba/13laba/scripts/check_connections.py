from app.cache import connect_redis
from app.config import MONGODB_COLLECTION, MONGODB_DATABASE, MONGODB_URI, REDIS_URL
from app.mongodb import connect_mongodb


def main():
    mongo_client = None
    redis_client = None
    try:
        mongo_client, repository = connect_mongodb(MONGODB_URI, MONGODB_DATABASE, MONGODB_COLLECTION)
        print("MongoDB: подключение и ping выполнены успешно")
        print("MongoDB indexes:", repository.ensure_indexes())

        redis_client = connect_redis(REDIS_URL)
        print("Redis: ping выполнен успешно")
        print("Redis PING:", redis_client.ping())
    except Exception as exc:
        raise SystemExit(f"Проверка подключения не пройдена: {exc}") from exc
    finally:
        if mongo_client is not None:
            mongo_client.close()
        if redis_client is not None:
            redis_client.close()


if __name__ == "__main__":
    main()
