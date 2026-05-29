from __future__ import annotations

import logging
import sys
from typing import Callable

import pika

from src.adapters.messaging import RabbitMQConsumer
from src.adapters.repository import PostgreSQLRewardRepository
from src.infrastructure.db_config import create_connection
from src.use_cases.process_reward import ProcessRewardUseCase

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


def create_message_handler(use_case: ProcessRewardUseCase) -> Callable:
    def handle_message(ch, method, properties, body) -> None:
        try:
            transaction = RabbitMQConsumer.parse_transaction(body)
            logger.info(
                "Processing transaction for card ***%s", transaction.card_number[-4:]
            )
            account = use_case.execute(transaction)
            logger.info(
                "Rewards updated — card ***%s: %d pts, $%.2f cashback",
                account.card_number[-4:],
                account.points,
                account.cashback,
            )
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except ValueError as exc:
            logger.error("Invalid message, discarding: %s", exc)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        except Exception as exc:
            logger.error("Unexpected error, re-queuing message: %s", exc)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

    return handle_message


def main() -> None:
    params = build_connection_params()
    consumer: RabbitMQConsumer | None = None
    db_conn = None

    try:
        db_conn = create_connection()
        repository = PostgreSQLRewardRepository(db_conn)
        use_case = ProcessRewardUseCase(repository)

        consumer = RabbitMQConsumer(params, QUEUE_NAME)
        consumer.connect()

        handler = create_message_handler(use_case)
        logger.info("Rewards consumer started — waiting for messages...")
        consumer.start_consuming(handler)

    except KeyboardInterrupt:
        logger.info("Consumer interrupted by user")
        if consumer:
            consumer.stop_consuming()
    except Exception as exc:
        logger.error("Fatal error in consumer: %s", exc)
        sys.exit(1)
    finally:
        if consumer:
            try:
                consumer.close()
            except Exception:
                pass
        if db_conn:
            try:
                db_conn.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
