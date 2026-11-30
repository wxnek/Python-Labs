"""RabbitMQ consumer: stores received library events as reader notifications."""
from __future__ import annotations

import asyncio
import json
import logging
import os


from .database import SessionLocal
from .models import LoanNotification, Reader

logger = logging.getLogger(__name__)
QUEUE_NAME = "library.loan_events"


def process_loan_event(payload: dict) -> bool:
    """Persist an event. Returns False when the referenced reader is unknown."""
    required = ("reader_id", "loan_id", "book_id", "event_type")
    if any(key not in payload for key in required):
        raise ValueError("В событии отсутствуют обязательные поля")

    with SessionLocal() as db:
        reader = db.get(Reader, int(payload["reader_id"]))
        if reader is None:
            return False
        title = payload.get("book_title") or f"ID {payload['book_id']}"
        if payload["event_type"] == "LoanIssued":
            message = f"Вам выдана книга «{title}». Срок возврата: {payload.get('due_date', 'не указан')}"
        elif payload["event_type"] == "LoanReturned":
            message = f"Возврат книги «{title}» зарегистрирован."
        else:
            message = f"Получено событие {payload['event_type']} для книги «{title}»."
        notification = LoanNotification(
            reader_id=int(payload["reader_id"]),
            loan_id=int(payload["loan_id"]),
            book_id=int(payload["book_id"]),
            event_type=str(payload["event_type"]),
            message=message,
        )
        db.add(notification)
        db.commit()
        return True


async def consume_loan_events() -> None:
    """Connect and consume with reconnects; called as a background task."""
    import aio_pika

    broker_url = os.getenv("RABBITMQ_URL")
    if not broker_url:
        logger.error("Переменная RABBITMQ_URL не задана")
        return
    while True:
        connection = None
        try:
            connection = await aio_pika.connect_robust(broker_url)
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=10)
            queue = await channel.declare_queue(QUEUE_NAME, durable=True)

            async with queue.iterator() as iterator:
                async for message in iterator:
                    async with message.process():
                        try:
                            payload = json.loads(message.body.decode("utf-8"))
                            await asyncio.to_thread(process_loan_event, payload)
                        except Exception:
                            logger.exception("Не удалось обработать событие библиотеки")
                            raise
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("RabbitMQ недоступен; повтор подключения через 3 секунды")
            await asyncio.sleep(3)
        finally:
            if connection is not None and not connection.is_closed:
                await connection.close()
