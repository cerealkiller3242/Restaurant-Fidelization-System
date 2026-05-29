import json
import pytest
from datetime import datetime
from unittest.mock import MagicMock, call

from src.domain.entities import RewardAccount, Transaction
from src.use_cases.process_reward import ProcessRewardUseCase
from src.use_cases.publish_dinner import PublishDinnerUseCase


# ---------------------------------------------------------------------------
# ProcessRewardUseCase
# ---------------------------------------------------------------------------

class TestProcessRewardUseCase:
    def setup_method(self):
        self.repo = MagicMock()
        self.use_case = ProcessRewardUseCase(self.repo)

    def _tx(self, amount: float = 100.0) -> Transaction:
        return Transaction(
            amount=amount,
            card_number="1234567890123456",
            restaurant_id="REST001",
            timestamp=datetime(2024, 1, 15, 12, 0, 0),
        )

    # --- new account ---

    def test_creates_account_when_not_found(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx())
        self.repo.create.assert_called_once()
        self.repo.save.assert_not_called()

    def test_new_account_points_calculated(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(100.0))
        assert account.points == 10  # 100 / 10

    def test_new_account_cashback_calculated(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(100.0))
        assert account.cashback == pytest.approx(5.0)  # 100 * 5%

    def test_new_account_card_number_matches(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx())
        assert account.card_number == "1234567890123456"

    def test_new_account_zero_points_below_threshold(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(9.99))
        assert account.points == 0

    def test_new_account_cashback_below_threshold(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(9.99))
        assert account.cashback == pytest.approx(0.50, abs=0.01)

    # --- existing account ---

    def test_updates_existing_account(self):
        existing = RewardAccount(card_number="1234567890123456", points=20, cashback=10.0)
        self.repo.get_by_card_number.return_value = existing
        account = self.use_case.execute(self._tx(100.0))
        self.repo.save.assert_called_once()
        self.repo.create.assert_not_called()

    def test_existing_account_points_accumulate(self):
        existing = RewardAccount(card_number="1234567890123456", points=20, cashback=10.0)
        self.repo.get_by_card_number.return_value = existing
        account = self.use_case.execute(self._tx(100.0))
        assert account.points == 30  # 20 + 10

    def test_existing_account_cashback_accumulates(self):
        existing = RewardAccount(card_number="1234567890123456", points=20, cashback=10.0)
        self.repo.get_by_card_number.return_value = existing
        account = self.use_case.execute(self._tx(100.0))
        assert account.cashback == pytest.approx(15.0)  # 10 + 5

    # --- repository call verification ---

    def test_repository_queried_with_correct_card(self):
        self.repo.get_by_card_number.return_value = None
        self.use_case.execute(self._tx())
        self.repo.get_by_card_number.assert_called_once_with("1234567890123456")

    def test_returned_account_is_same_object_as_saved(self):
        existing = RewardAccount(card_number="1234567890123456", points=0, cashback=0.0)
        self.repo.get_by_card_number.return_value = existing
        account = self.use_case.execute(self._tx())
        self.repo.save.assert_called_once_with(account)

    def test_large_transaction_points(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(1000.0))
        assert account.points == 100

    def test_large_transaction_cashback(self):
        self.repo.get_by_card_number.return_value = None
        account = self.use_case.execute(self._tx(1000.0))
        assert account.cashback == pytest.approx(50.0)


# ---------------------------------------------------------------------------
# PublishDinnerUseCase
# ---------------------------------------------------------------------------

class TestPublishDinnerUseCase:
    def setup_method(self):
        self.publisher = MagicMock()
        self.queue = "laboratorio_1"
        self.use_case = PublishDinnerUseCase(self.publisher, self.queue)

    def _tx(self) -> Transaction:
        return Transaction(
            amount=150.75,
            card_number="1234567890123456",
            restaurant_id="REST001",
            timestamp=datetime(2024, 1, 15, 12, 0, 0),
        )

    def test_publisher_called_once(self):
        self.use_case.execute(self._tx())
        self.publisher.publish.assert_called_once()

    def test_publishes_to_correct_queue(self):
        self.use_case.execute(self._tx())
        _, queue_arg = self.publisher.publish.call_args[0]
        assert queue_arg == self.queue

    def test_message_contains_amount(self):
        self.use_case.execute(self._tx())
        body = json.loads(self.publisher.publish.call_args[0][0])
        assert body["amount"] == 150.75

    def test_message_contains_card_number(self):
        self.use_case.execute(self._tx())
        body = json.loads(self.publisher.publish.call_args[0][0])
        assert body["card_number"] == "1234567890123456"

    def test_message_contains_restaurant_id(self):
        self.use_case.execute(self._tx())
        body = json.loads(self.publisher.publish.call_args[0][0])
        assert body["restaurant_id"] == "REST001"

    def test_message_timestamp_is_iso(self):
        self.use_case.execute(self._tx())
        body = json.loads(self.publisher.publish.call_args[0][0])
        # Must not raise
        parsed = datetime.fromisoformat(body["timestamp"])
        assert parsed.year == 2024

    def test_default_queue_is_laboratorio_1(self):
        uc = PublishDinnerUseCase(self.publisher)
        uc.execute(self._tx())
        _, queue_arg = self.publisher.publish.call_args[0]
        assert queue_arg == "laboratorio_1"

    def test_custom_queue_name(self):
        uc = PublishDinnerUseCase(self.publisher, "my_queue")
        uc.execute(self._tx())
        _, queue_arg = self.publisher.publish.call_args[0]
        assert queue_arg == "my_queue"

    def test_message_is_valid_json(self):
        self.use_case.execute(self._tx())
        raw = self.publisher.publish.call_args[0][0]
        parsed = json.loads(raw)
        assert isinstance(parsed, dict)
