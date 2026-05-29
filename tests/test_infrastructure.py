"""Tests for infrastructure layer: db_config, producer_app, consumer_app."""
import sys
import pytest
from unittest.mock import MagicMock, patch, call

import psycopg2
import pika.exceptions

from src.domain.entities import RewardAccount, Transaction


# ---------------------------------------------------------------------------
# db_config
# ---------------------------------------------------------------------------

class TestCreateConnection:
    @patch("src.infrastructure.db_config.psycopg2.connect")
    def test_returns_connection_on_success(self, mock_connect):
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn
        from src.infrastructure.db_config import create_connection
        conn = create_connection()
        assert conn is mock_conn

    @patch("src.infrastructure.db_config.psycopg2.connect")
    def test_sets_autocommit_false(self, mock_connect):
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn
        from src.infrastructure.db_config import create_connection
        create_connection()
        assert mock_conn.autocommit is False

    @patch("src.infrastructure.db_config.psycopg2.connect")
    def test_raises_on_operational_error(self, mock_connect):
        mock_connect.side_effect = psycopg2.OperationalError("no host")
        from src.infrastructure.db_config import create_connection
        with pytest.raises(psycopg2.OperationalError):
            create_connection()

    @patch("src.infrastructure.db_config.psycopg2.connect")
    def test_connect_called_once(self, mock_connect):
        mock_connect.return_value = MagicMock()
        from src.infrastructure.db_config import create_connection
        create_connection()
        mock_connect.assert_called_once()


# ---------------------------------------------------------------------------
# producer_app helpers
# ---------------------------------------------------------------------------

class TestProducerAppHelpers:
    def test_build_connection_params_returns_params(self):
        import pika
        from src.infrastructure.producer_app import RABBITMQ_HOST, RABBITMQ_PORT, build_connection_params
        params = build_connection_params()
        assert isinstance(params, pika.ConnectionParameters)
        assert params.host == RABBITMQ_HOST
        assert params.port == RABBITMQ_PORT

    def test_build_sample_transaction_returns_transaction(self):
        from src.infrastructure.producer_app import build_sample_transaction
        tx = build_sample_transaction()
        assert isinstance(tx, Transaction)
        assert tx.amount > 0
        assert tx.card_number
        assert tx.restaurant_id


# ---------------------------------------------------------------------------
# producer_app.main
# ---------------------------------------------------------------------------

class TestProducerAppMain:
    @patch("src.infrastructure.producer_app.PublishDinnerUseCase")
    @patch("src.infrastructure.producer_app.RabbitMQPublisher")
    @patch("src.infrastructure.producer_app.build_connection_params")
    def test_main_connects_and_publishes(self, mock_params, mock_pub_cls, mock_uc_cls):
        mock_publisher = MagicMock()
        mock_pub_cls.return_value = mock_publisher
        mock_uc = MagicMock()
        mock_uc_cls.return_value = mock_uc

        from src.infrastructure.producer_app import main
        main()

        mock_publisher.connect.assert_called_once()
        mock_uc.execute.assert_called_once()
        mock_publisher.close.assert_called_once()

    @patch("src.infrastructure.producer_app.PublishDinnerUseCase")
    @patch("src.infrastructure.producer_app.RabbitMQPublisher")
    @patch("src.infrastructure.producer_app.build_connection_params")
    def test_main_closes_publisher_on_error(self, mock_params, mock_pub_cls, mock_uc_cls):
        mock_publisher = MagicMock()
        mock_publisher.connect.side_effect = Exception("broker down")
        mock_pub_cls.return_value = mock_publisher

        from src.infrastructure.producer_app import main
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1
        mock_publisher.close.assert_called_once()

    @patch("src.infrastructure.producer_app.PublishDinnerUseCase")
    @patch("src.infrastructure.producer_app.RabbitMQPublisher")
    @patch("src.infrastructure.producer_app.build_connection_params")
    def test_main_exits_1_when_use_case_fails(self, mock_params, mock_pub_cls, mock_uc_cls):
        mock_publisher = MagicMock()
        mock_pub_cls.return_value = mock_publisher
        mock_uc = MagicMock()
        mock_uc.execute.side_effect = RuntimeError("publish failed")
        mock_uc_cls.return_value = mock_uc

        from src.infrastructure.producer_app import main
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1


# ---------------------------------------------------------------------------
# consumer_app helpers
# ---------------------------------------------------------------------------

class TestConsumerAppHelpers:
    def test_build_connection_params_returns_params(self):
        import pika
        from src.infrastructure.consumer_app import RABBITMQ_HOST, build_connection_params
        params = build_connection_params()
        assert isinstance(params, pika.ConnectionParameters)
        assert params.host == RABBITMQ_HOST


# ---------------------------------------------------------------------------
# consumer_app.main
# ---------------------------------------------------------------------------

class TestConsumerAppMain:
    @patch("src.infrastructure.consumer_app.RabbitMQConsumer")
    @patch("src.infrastructure.consumer_app.ProcessRewardUseCase")
    @patch("src.infrastructure.consumer_app.PostgreSQLRewardRepository")
    @patch("src.infrastructure.consumer_app.create_connection")
    @patch("src.infrastructure.consumer_app.build_connection_params")
    def test_main_starts_consuming(
        self, mock_params, mock_create_conn, mock_repo_cls, mock_uc_cls, mock_consumer_cls
    ):
        mock_consumer = MagicMock()
        mock_consumer_cls.return_value = mock_consumer

        from src.infrastructure.consumer_app import main
        main()

        mock_consumer.connect.assert_called_once()
        mock_consumer.start_consuming.assert_called_once()

    @patch("src.infrastructure.consumer_app.RabbitMQConsumer")
    @patch("src.infrastructure.consumer_app.ProcessRewardUseCase")
    @patch("src.infrastructure.consumer_app.PostgreSQLRewardRepository")
    @patch("src.infrastructure.consumer_app.create_connection")
    @patch("src.infrastructure.consumer_app.build_connection_params")
    def test_main_closes_resources_after_consuming(
        self, mock_params, mock_create_conn, mock_repo_cls, mock_uc_cls, mock_consumer_cls
    ):
        mock_consumer = MagicMock()
        mock_consumer_cls.return_value = mock_consumer
        mock_db = MagicMock()
        mock_create_conn.return_value = mock_db

        from src.infrastructure.consumer_app import main
        main()

        mock_consumer.close.assert_called_once()
        mock_db.close.assert_called_once()

    @patch("src.infrastructure.consumer_app.RabbitMQConsumer")
    @patch("src.infrastructure.consumer_app.ProcessRewardUseCase")
    @patch("src.infrastructure.consumer_app.PostgreSQLRewardRepository")
    @patch("src.infrastructure.consumer_app.create_connection")
    @patch("src.infrastructure.consumer_app.build_connection_params")
    def test_main_handles_keyboard_interrupt(
        self, mock_params, mock_create_conn, mock_repo_cls, mock_uc_cls, mock_consumer_cls
    ):
        mock_consumer = MagicMock()
        mock_consumer.start_consuming.side_effect = KeyboardInterrupt()
        mock_consumer_cls.return_value = mock_consumer

        from src.infrastructure.consumer_app import main
        main()  # must not raise

        mock_consumer.stop_consuming.assert_called_once()

    @patch("src.infrastructure.consumer_app.RabbitMQConsumer")
    @patch("src.infrastructure.consumer_app.ProcessRewardUseCase")
    @patch("src.infrastructure.consumer_app.PostgreSQLRewardRepository")
    @patch("src.infrastructure.consumer_app.create_connection")
    @patch("src.infrastructure.consumer_app.build_connection_params")
    def test_main_exits_1_on_fatal_error(
        self, mock_params, mock_create_conn, mock_repo_cls, mock_uc_cls, mock_consumer_cls
    ):
        mock_create_conn.side_effect = Exception("db down")

        from src.infrastructure.consumer_app import main
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1

    @patch("src.infrastructure.consumer_app.RabbitMQConsumer")
    @patch("src.infrastructure.consumer_app.ProcessRewardUseCase")
    @patch("src.infrastructure.consumer_app.PostgreSQLRewardRepository")
    @patch("src.infrastructure.consumer_app.create_connection")
    @patch("src.infrastructure.consumer_app.build_connection_params")
    def test_main_survives_close_exceptions(
        self, mock_params, mock_create_conn, mock_repo_cls, mock_uc_cls, mock_consumer_cls
    ):
        mock_consumer = MagicMock()
        mock_consumer.close.side_effect = Exception("close failed")
        mock_consumer_cls.return_value = mock_consumer
        mock_db = MagicMock()
        mock_db.close.side_effect = Exception("db close failed")
        mock_create_conn.return_value = mock_db

        from src.infrastructure.consumer_app import main
        main()  # must not raise despite close failures


# ---------------------------------------------------------------------------
# Additional messaging error-path coverage
# ---------------------------------------------------------------------------

class TestMessagingErrorPaths:
    def setup_method(self):
        self.params = MagicMock()

    # Publisher — connect raises AMQPConnectionError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publisher_connect_raises_amqp_error(self, mock_bc):
        mock_bc.side_effect = pika.exceptions.AMQPConnectionError("refused")
        from src.adapters.messaging import RabbitMQPublisher
        pub = RabbitMQPublisher(self.params)
        with pytest.raises(pika.exceptions.AMQPConnectionError):
            pub.connect()

    # Publisher — publish raises AMQPError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publisher_publish_raises_amqp_error(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_channel.basic_publish.side_effect = pika.exceptions.AMQPError("channel closed")
        mock_bc.return_value.channel.return_value = mock_channel
        from src.adapters.messaging import RabbitMQPublisher
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        with pytest.raises(pika.exceptions.AMQPError):
            pub.publish('{}', "q")

    # Publisher — publish auto-reconnects when channel is closed
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publisher_reconnects_when_channel_closed(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = True
        mock_bc.return_value.channel.return_value = mock_channel
        from src.adapters.messaging import RabbitMQPublisher
        pub = RabbitMQPublisher(self.params)
        pub._channel = mock_channel  # inject closed channel directly
        pub.publish('{}', "q")       # should reconnect and succeed
        mock_channel.basic_publish.assert_called_once()

    # Publisher — close exception swallowed
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_publisher_close_swallows_amqp_error(self, mock_bc):
        mock_conn = MagicMock()
        mock_conn.is_closed = False
        mock_conn.close.side_effect = pika.exceptions.AMQPError("oops")
        mock_bc.return_value = mock_conn
        from src.adapters.messaging import RabbitMQPublisher
        pub = RabbitMQPublisher(self.params)
        pub.connect()
        pub.close()  # must not raise

    # Consumer — connect raises AMQPConnectionError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_consumer_connect_raises_amqp_error(self, mock_bc):
        mock_bc.side_effect = pika.exceptions.AMQPConnectionError("refused")
        from src.adapters.messaging import RabbitMQConsumer
        consumer = RabbitMQConsumer(self.params, "q")
        with pytest.raises(pika.exceptions.AMQPConnectionError):
            consumer.connect()

    # Consumer — start_consuming raises AMQPError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_consumer_start_consuming_raises_amqp_error(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_channel.start_consuming.side_effect = pika.exceptions.AMQPError("error")
        mock_bc.return_value.channel.return_value = mock_channel
        from src.adapters.messaging import RabbitMQConsumer
        consumer = RabbitMQConsumer(self.params, "q")
        consumer.connect()
        with pytest.raises(pika.exceptions.AMQPError):
            consumer.start_consuming(MagicMock())

    # Consumer — stop_consuming swallows AMQPError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_consumer_stop_consuming_swallows_amqp_error(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_channel.stop_consuming.side_effect = pika.exceptions.AMQPError("oops")
        mock_bc.return_value.channel.return_value = mock_channel
        from src.adapters.messaging import RabbitMQConsumer
        consumer = RabbitMQConsumer(self.params, "q")
        consumer.connect()
        consumer.stop_consuming()  # must not raise

    # Consumer — close swallows AMQPError
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_consumer_close_swallows_amqp_error(self, mock_bc):
        mock_conn = MagicMock()
        mock_conn.is_closed = False
        mock_conn.close.side_effect = pika.exceptions.AMQPError("oops")
        mock_bc.return_value = mock_conn
        from src.adapters.messaging import RabbitMQConsumer
        consumer = RabbitMQConsumer(self.params, "q")
        consumer.connect()
        consumer.close()  # must not raise

    # Consumer — start_consuming reconnects when channel is None
    @patch("src.adapters.messaging.pika.BlockingConnection")
    def test_consumer_start_consuming_reconnects_when_channel_none(self, mock_bc):
        mock_channel = MagicMock()
        mock_channel.is_closed = False
        mock_bc.return_value.channel.return_value = mock_channel
        from src.adapters.messaging import RabbitMQConsumer
        consumer = RabbitMQConsumer(self.params, "q")
        # do NOT call connect() — channel is None
        consumer.start_consuming(MagicMock())
        mock_channel.basic_consume.assert_called_once()
        mock_channel.start_consuming.assert_called_once()
