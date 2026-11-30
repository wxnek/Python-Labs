"""Publish loan lifecycle events to RabbitMQ."""
import json
import logging
import os
from datetime import datetime, timezone
from uuid import uuid4


logger = logging.getLogger(__name__)
QUEUE_NAME = "library.loan_events"


async def publish_loan_event(loan, event_type: str) -> bool:
    import aio_pika

    broker_url = os.getenv("RABBITMQ_URL")
    if not broker_url:
        logger.error("Переменная RABBITMQ_URL не задана; событие не отправлено")
        return False
    payload = {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "loan_id": loan.id,
        "reader_id": loan.reader_id,
        "book_id": loan.book_id,
        "book_title": loan.book_title,
        "due_date": loan.due_date.isoformat(),
    }
    try:
        connection = await aio_pika.connect_robust(broker_url, timeout=3)
        async with connection:
            channel = await connection.channel()
            queue = await channel.declare_queue(QUEUE_NAME, durable=True)
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    content_type="application/json",
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                    message_id=payload["event_id"],
                ),
                routing_key=queue.name,
            )
        return True
    except Exception:
        logger.exception("Не удалось отправить событие %s в RabbitMQ", event_type)
        return False
