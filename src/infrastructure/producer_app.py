from __future__ import annotations

import logging
import sys
from datetime import datetime

from src.adapters.messaging import RabbitMQPublisher
from src.domain.entities import Transaction
from src.infrastructure.rabbitmq_config import QUEUE_NAME, build_connection_params
from src.use_cases.publish_dinner import PublishDinnerUseCase

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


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
