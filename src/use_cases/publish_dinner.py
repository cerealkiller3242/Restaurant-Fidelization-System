from __future__ import annotations

import json
from typing import Protocol

from src.domain.entities import Transaction


class MessagePublisher(Protocol):
    def publish(self, message: str, queue: str) -> None: ...


class PublishDinnerUseCase:
    def __init__(self, publisher: MessagePublisher, queue: str = "laboratorio_1") -> None:
        self._publisher = publisher
        self._queue = queue

    def execute(self, transaction: Transaction) -> None:
        payload = json.dumps(
            {
                "amount": transaction.amount,
                "card_number": transaction.card_number,
                "restaurant_id": transaction.restaurant_id,
                "timestamp": transaction.timestamp.isoformat(),
            }
        )
        self._publisher.publish(payload, self._queue)
