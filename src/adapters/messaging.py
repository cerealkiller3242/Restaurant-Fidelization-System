from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Callable, Optional

import pika
import pika.exceptions

from src.domain.entities import Transaction

logger = logging.getLogger(__name__)


class RabbitMQPublisher:
    def __init__(self, connection_params: pika.ConnectionParameters) -> None:
        self._params = connection_params
        self._connection: Optional[pika.BlockingConnection] = None
        self._channel: Optional[pika.adapters.blocking_connection.BlockingChannel] = None

    def connect(self) -> None:
        try:
            self._connection = pika.BlockingConnection(self._params)
            self._channel = self._connection.channel()
            logger.info("RabbitMQ publisher connected")
        except pika.exceptions.AMQPConnectionError as exc:
            logger.error("Failed to connect to RabbitMQ: %s", exc)
            raise

    def publish(self, message: str, queue: str) -> None:
        try:
            if self._channel is None or self._channel.is_closed:
                self.connect()
            self._channel.queue_declare(queue=queue, durable=True)
            self._channel.basic_publish(
                exchange="",
                routing_key=queue,
                body=message.encode("utf-8"),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                ),
            )
            logger.info("Published to '%s': %s", queue, message)
        except pika.exceptions.AMQPError as exc:
            logger.error("Failed to publish message: %s", exc)
            raise

    def close(self) -> None:
        try:
            if self._connection and not self._connection.is_closed:
                self._connection.close()
                logger.info("RabbitMQ publisher connection closed")
        except pika.exceptions.AMQPError as exc:
            logger.error("Error closing publisher connection: %s", exc)


class RabbitMQConsumer:
    def __init__(self, connection_params: pika.ConnectionParameters, queue: str) -> None:
        self._params = connection_params
        self._queue = queue
        self._connection: Optional[pika.BlockingConnection] = None
        self._channel: Optional[pika.adapters.blocking_connection.BlockingChannel] = None

    def connect(self) -> None:
        try:
            self._connection = pika.BlockingConnection(self._params)
            self._channel = self._connection.channel()
            self._channel.queue_declare(queue=self._queue, durable=True)
            self._channel.basic_qos(prefetch_count=1)
            logger.info("RabbitMQ consumer connected, listening on '%s'", self._queue)
        except pika.exceptions.AMQPConnectionError as exc:
            logger.error("Failed to connect to RabbitMQ: %s", exc)
            raise

    def start_consuming(self, callback: Callable) -> None:
        try:
            if self._channel is None or self._channel.is_closed:
                self.connect()
            self._channel.basic_consume(
                queue=self._queue,
                on_message_callback=callback,
                auto_ack=False,
            )
            logger.info("Consumer started, waiting for messages on '%s'", self._queue)
            self._channel.start_consuming()
        except pika.exceptions.AMQPError as exc:
            logger.error("Error while consuming: %s", exc)
            raise

    def stop_consuming(self) -> None:
        try:
            if self._channel and not self._channel.is_closed:
                self._channel.stop_consuming()
                logger.info("Consumer stopped")
        except pika.exceptions.AMQPError as exc:
            logger.error("Error stopping consumer: %s", exc)

    def close(self) -> None:
        try:
            if self._connection and not self._connection.is_closed:
                self._connection.close()
                logger.info("RabbitMQ consumer connection closed")
        except pika.exceptions.AMQPError as exc:
            logger.error("Error closing consumer connection: %s", exc)

    @staticmethod
    def parse_transaction(body: bytes) -> Transaction:
        try:
            data = json.loads(body.decode("utf-8"))
            return Transaction(
                amount=float(data["amount"]),
                card_number=str(data["card_number"]),
                restaurant_id=str(data["restaurant_id"]),
                timestamp=datetime.fromisoformat(data["timestamp"]),
            )
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            raise ValueError(f"Invalid transaction payload: {exc}") from exc
