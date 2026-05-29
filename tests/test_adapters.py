import json
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, call

import psycopg2

from src.domain.entities import RewardAccount, Transaction
from src.adapters.repository import PostgreSQLRewardRepository
from src.adapters.messaging import RabbitMQConsumer, RabbitMQPublisher


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_cursor_mock(conn_mock):
    cursor_mock = MagicMock()
    conn_mock.cursor.return_value.__enter__ = MagicMock(return_value=cursor_mock)
    conn_mock.cursor.return_value.__exit__ = MagicMock(return_value=False)
    return cursor_mock


def _valid_payload(**overrides) -> bytes:
    data = {
        "amount": 100.0,
        "card_number": "1234567890123456",
        "restaurant_id": "REST001",
        "timestamp": "2024-01-15T12:00:00",
    }
    data.update(overrides)
    return json.dumps(data).encode("utf-8")


# ---------------------------------------------------------------------------
# PostgreSQLRewardRepository
# ---------------------------------------------------------------------------

class TestPostgreSQLRewardRepository:
    def setup_method(self):
        self.conn = MagicMock()
        self.cursor = _make_cursor_mock(self.conn)
        self.repo = PostgreSQLRewardRepository(self.conn)

    # get_by_card_number
    def test_get_returns_account_when_found(self):
        self.cursor.fetchone.return_value = ("1234567890123456", 10, 5.0)
        account = self.repo.get_by_card_number("1234567890123456")
        assert account is not None
        assert account.card_number == "1234567890123456"
        assert account.points == 10
        assert account.cashback == 5.0

    def test_get_returns_none_when_not_found(self):
        self.cursor.fetchone.return_value = None
        account = self.repo.get_by_card_number("nonexistent")
        assert account is None

    def test_get_passes_card_number_as_parameter(self):
        self.cursor.fetchone.return_value = None
        self.repo.get_by_card_number("9876543210987654")
        self.cursor.execute.assert_called_once()
        _, params = self.cursor.execute.call_args[0]
        assert params == ("9876543210987654",)

    def test_get_raises_on_db_error(self):
        self.cursor.execute.side_effect = psycopg2.Error("connection lost")
        with pytest.raises(psycopg2.Error):
            self.repo.get_by_card_number("1234567890123456")

    def test_get_casts_cashback_to_float(self):
        self.cursor.fetchone.return_value = ("1234567890123456", 5, "3.75")
        account = self.repo.get_by_card_number("1234567890123456")
        assert isinstance(account.cashback, float)

    # save
    def test_save_executes_update(self):
        account = RewardAccount("1234567890123456", points=15, cashback=7.5)
        self.repo.save(account)
        self.cursor.execute.assert_called_once()
        self.conn.commit.assert_called_once()

    def test_save_passes_correct_values(self):
        account = RewardAccount("1234567890123456", points=15, cashback=7.5)
        self.repo.save(account)
        _, params = self.cursor.execute.call_args[0]
        assert params == (15, 7.5, "1234567890123456")

    def test_save_rollback_on_db_error(self):
        self.cursor.execute.side_effect = psycopg2.Error("write failed")
        account = RewardAccount("1234567890123456")
        with pytest.raises(psycopg2.Error):
            self.repo.save(account)
        self.conn.rollback.assert_called_once()

    def test_save_does_not_commit_on_error(self):
        self.cursor.execute.side_effect = psycopg2.Error("write failed")
        account = RewardAccount("1234567890123456")
        with pytest.raises(psycopg2.Error):
            self.repo.save(account)
        self.conn.commit.assert_not_called()

    # create
    def test_create_executes_insert(self):
        account = RewardAccount("1234567890123456", points=10, cashback=5.0)
        self.repo.create(account)
        self.cursor.execute.assert_called_once()
        self.conn.commit.assert_called_once()

    def test_create_passes_correct_values(self):
        account = RewardAccount("1234567890123456", points=10, cashback=5.0)
        self.repo.create(account)
        _, params = self.cursor.execute.call_args[0]
        assert params == ("1234567890123456", 10, 5.0)

    def test_create_rollback_on_db_error(self):
        self.cursor.execute.side_effect = psycopg2.Error("insert failed")
        account = RewardAccount("1234567890123456")
        with pytest.raises(psycopg2.Error):
            self.repo.create(account)
        self.conn.rollback.assert_called_once()

    def test_create_does_not_commit_on_error(self):
        self.cursor.execute.side_effect = psycopg2.Error("insert failed")
        account = RewardAccount("1234567890123456")
        with pytest.raises(psycopg2.Error):
            self.repo.create(account)
        self.conn.commit.assert_not_called()


# ---------------------------------------------------------------------------
# RabbitMQPublisher
# ---------------------------------------------------------------------------

class TestRabbitMQPublisher:
    def setup_method(self):
        self.params = MagicMock()

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_connect_opens_connection(self, mock_bc):
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        mock_bc.assert_called_once_with(self.params)

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_connect_opens_channel(self, mock_bc):
        mock_conn = MagicMock()
        mock_bc.return_value = mock_conn
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        mock_conn.channel.assert_called_once()

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publish_declares_queue(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_bc.return_value.channel.return_value = mock_channel
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.publish('{"test": 1}', "my_queue")
        mock_channel.queue_declare.assert_called_once_with(queue="my_queue", durable=True)

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publish_calls_basic_publish(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_bc.return_value.channel.return_value = mock_channel
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.publish('{"x": 1}', "q")
        mock_channel.basic_publish.assert_called_once()

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publish_sends_utf8_encoded_body(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_bc.return_value.channel.return_value = mock_channel
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.publish('{"x": 1}', "q")
        kwargs = mock_channel.basic_publish.call_args[1]
        assert kwargs["body"] == b'{"x": 1}'

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_close_closes_connection(self, mock_bc):
        mock_conn = MagicMock()
        mock_conn.is_closed = False
        mock_bc.return_value = mock_conn
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.close()
        mock_conn.close.assert_called_once()

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_close_skips_if_already_closed(self, mock_bc):
        mock_conn = MagicMock()
        mock_conn.is_closed = True
        mock_bc.return_value = mock_conn
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.close()
        mock_conn.close.assert_not_called()

    def test_close_without_connect_does_not_raise(self):
        pub = RabbitMQPublisher(self.params)
        pub.close()  # must not raise


# ---------------------------------------------------------------------------
# RabbitMQConsumer — parse_transaction
# ---------------------------------------------------------------------------

class TestRabbitMQConsumerParsing:
    def test_valid_payload_returns_transaction(self):
        tx = RabbitMQConsumer.parse_transaction(_valid_payload())
        assert tx.amount == 100.0
        assert tx.card_number == "1234567890123456"
        assert tx.restaurant_id == "REST001"

    def test_timestamp_parsed_to_datetime(self):
        tx = RabbitMQConsumer.parse_transaction(_valid_payload())
        assert isinstance(tx.timestamp, datetime)

    def test_invalid_json_raises_value_error(self):
        with pytest.raises(ValueError, match="Invalid transaction payload"):
            RabbitMQConsumer.parse_transaction(b"not json at all")

    def test_missing_amount_raises_value_error(self):
        payload = json.dumps(
            {"card_number": "1234567890123456", "restaurant_id": "R1", "timestamp": "2024-01-01T00:00:00"}
        ).encode()
        with pytest.raises(ValueError):
            RabbitMQConsumer.parse_transaction(payload)

    def test_missing_card_number_raises_value_error(self):
        payload = json.dumps(
            {"amount": 10.0, "restaurant_id": "R1", "timestamp": "2024-01-01T00:00:00"}
        ).encode()
        with pytest.raises(ValueError):
            RabbitMQConsumer.parse_transaction(payload)

    def test_missing_restaurant_id_raises_value_error(self):
        payload = json.dumps(
            {"amount": 10.0, "card_number": "1234567890123456", "timestamp": "2024-01-01T00:00:00"}
        ).encode()
        with pytest.raises(ValueError):
            RabbitMQConsumer.parse_transaction(payload)

    def test_missing_timestamp_raises_value_error(self):
        payload = json.dumps(
            {"amount": 10.0, "card_number": "1234567890123456", "restaurant_id": "R1"}
        ).encode()
        with pytest.raises(ValueError):
            RabbitMQConsumer.parse_transaction(payload)

    def test_invalid_timestamp_format_raises_value_error(self):
        payload = _valid_payload(timestamp="not-a-date")
        with pytest.raises(ValueError):
            RabbitMQConsumer.parse_transaction(payload)

    def test_amount_coerced_to_float(self):
        payload = _valid_payload(amount="99.5")
        tx = RabbitMQConsumer.parse_transaction(payload)
        assert isinstance(tx.amount, float)


# ---------------------------------------------------------------------------
# RabbitMQConsumer — connection / lifecycle
# ---------------------------------------------------------------------------

class TestRabbitMQConsumerLifecycle:
    def setup_method(self):
        self.params = MagicMock()
        self.queue = "test_queue"

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_connect_opens_connection(self, mock_bc):
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.connect()
        mock_bc.assert_called_once_with(self.params)

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_connect_declares_queue(self, mock_bc):
        mock_channel = MagicMock()
        mock_bc.return_value.channel.return_value = mock_channel
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.connect()
        mock_channel.queue_declare.assert_called_once_with(queue=self.queue, durable=True)

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_connect_sets_prefetch(self, mock_bc):
        mock_channel = MagicMock()
        mock_bc.return_value.channel.return_value = mock_channel
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.connect()
        mock_channel.basic_qos.assert_called_once_with(prefetch_count=1)

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_stop_consuming_calls_channel(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_bc.return_value.channel.return_value = mock_channel
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.connect()
        consumer.stop_consuming()
        mock_channel.stop_consuming.assert_called_once()

    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_close_closes_connection(self, mock_bc):
        mock_conn = MagicMock()
        mock_conn.is_closed = False
        mock_bc.return_value = mock_conn
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.connect()
        consumer.close()
        mock_conn.close.assert_called_once()

    def test_close_without_connect_does_not_raise(self):
        consumer = RabbitMQConsumer(self.params, self.queue)
        consumer.close()


# ---------------------------------------------------------------------------
# Message handler (from consumer_app)
# ---------------------------------------------------------------------------

class TestConsumerMessageHandler:
    def setup_method(self):
        self.use_case = MagicMock()
        from src.infrastructure.consumer_app import create_message_handler
        self.handler = create_message_handler(self.use_case)

    def _method_mock(self, tag: int = 1):
        m = MagicMock()
        m.delivery_tag = tag
        return m

    def test_ack_on_success(self):
        ch = MagicMock()
        self.use_case.execute.return_value = RewardAccount("1234567890123456", 10, 5.0)
        self.handler(ch, self._method_mock(), None, _valid_payload())
        ch.basic_ack.assert_called_once_with(delivery_tag=1)
        ch.basic_nack.assert_not_called()

    def test_nack_no_requeue_on_value_error(self):
        ch = MagicMock()
        self.handler(ch, self._method_mock(2), None, b"invalid json")
        ch.basic_nack.assert_called_once_with(delivery_tag=2, requeue=False)
        ch.basic_ack.assert_not_called()

    def test_nack_requeue_on_unexpected_error(self):
        ch = MagicMock()
        self.use_case.execute.side_effect = RuntimeError("db down")
        self.handler(ch, self._method_mock(3), None, _valid_payload())
        ch.basic_nack.assert_called_once_with(delivery_tag=3, requeue=True)
        ch.basic_ack.assert_not_called()

    def test_use_case_called_with_parsed_transaction(self):
        ch = MagicMock()
        self.use_case.execute.return_value = RewardAccount("1234567890123456")
        self.handler(ch, self._method_mock(), None, _valid_payload())
        tx = self.use_case.execute.call_args[0][0]
        assert isinstance(tx, Transaction)
        assert tx.amount == 100.0
