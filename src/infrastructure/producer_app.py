from __future__ import annotations

import logging
import sys
from datetime import datetime

import pika

from src.adapters.messaging import RabbitMQPublisher
from src.domain.entities import Transaction
from src.use_cases.publish_dinner import PublishDinnerUseCase

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

RABBITMQ_HOST = "213.199.42.57"
RABBITMQ_PORT = 5672
RABBITMQ_VHOST = "/"
RABBITMQ_USER = "students"
RABBITMQ_PASSWORD = "Ut3c2026"
QUEUE_NAME = "laboratorio_1"


def build_connection_params() -> pika.ConnectionParameters:
    return pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        virtual_host=RABBITMQ_VHOST,
        credentials=pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD),
        heartbeat=600,
        blocked_connection_timeout=300,
    )


def build_sample_transaction() -> Transaction:
    return Transaction(
        amount=150.75,
        card_number="1234567890123456",
        restaurant_id="REST001",
        timestamp=datetime.now(),
    )


def main() -> None:
    params = build_connection_params()
    publisher = RabbitMQPublisher(params)

    try:
        publisher.connect()
        use_case = PublishDinnerUseCase(publisher, QUEUE_NAME)
        transaction = build_sample_transaction()
        use_case.execute(transaction)
        logger.info("Transaction %s published successfully", transaction.transaction_id)
    except Exception as exc:
        logger.error("Failed to publish transaction: %s", exc)
        sys.exit(1)
    finally:
        publisher.close()


if __name__ == "__main__":
    main()
