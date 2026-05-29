import pytest
from datetime import datetime

from src.domain.entities import RewardAccount, Transaction
from src.domain.value_objects import CardNumber, Money


# ---------------------------------------------------------------------------
# Transaction
# ---------------------------------------------------------------------------

class TestTransaction:
    def test_valid_transaction_stores_fields(self):
        ts = datetime(2024, 6, 1, 10, 0, 0)
        tx = Transaction(
            amount=200.0,
            card_number="1234567890123456",
            restaurant_id="REST001",
            timestamp=ts,
        )
        assert tx.amount == 200.0
        assert tx.card_number == "1234567890123456"
        assert tx.restaurant_id == "REST001"
        assert tx.timestamp == ts

    def test_transaction_id_auto_generated(self):
        ts = datetime.now()
        t1 = Transaction(100.0, "1234567890123456", "R1", ts)
        t2 = Transaction(200.0, "9876543210987654", "R2", ts)
        assert t1.transaction_id != t2.transaction_id

    def test_explicit_transaction_id_accepted(self):
        tx = Transaction(
            amount=50.0,
            card_number="1234567890123456",
            restaurant_id="R1",
            timestamp=datetime.now(),
            transaction_id="fixed-id",
        )
        assert tx.transaction_id == "fixed-id"

    def test_zero_amount_raises(self):
        with pytest.raises(ValueError, match="must be positive"):
            Transaction(0.0, "1234567890123456", "R1", datetime.now())

    def test_negative_amount_raises(self):
        with pytest.raises(ValueError, match="must be positive"):
            Transaction(-10.0, "1234567890123456", "R1", datetime.now())

    def test_empty_card_number_raises(self):
        with pytest.raises(ValueError, match="Card number cannot be empty"):
            Transaction(100.0, "", "R1", datetime.now())

    def test_whitespace_card_number_raises(self):
        with pytest.raises(ValueError, match="Card number cannot be empty"):
            Transaction(100.0, "   ", "R1", datetime.now())

    def test_empty_restaurant_id_raises(self):
        with pytest.raises(ValueError, match="Restaurant ID cannot be empty"):
            Transaction(100.0, "1234567890123456", "", datetime.now())

    def test_whitespace_restaurant_id_raises(self):
        with pytest.raises(ValueError, match="Restaurant ID cannot be empty"):
            Transaction(100.0, "1234567890123456", "   ", datetime.now())


# ---------------------------------------------------------------------------
# RewardAccount
# ---------------------------------------------------------------------------

class TestRewardAccount:
    def test_default_initial_state(self):
        acc = RewardAccount(card_number="1234567890123456")
        assert acc.points == 0
        assert acc.cashback == 0.0

    def test_custom_initial_state(self):
        acc = RewardAccount(card_number="1234567890123456", points=50, cashback=7.5)
        assert acc.points == 50
        assert acc.cashback == 7.5

    # calculate_reward_points
    def test_points_round_down(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_reward_points(9.99) == 0

    def test_points_exact_multiple(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_reward_points(100.0) == 10

    def test_points_partial_amount(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_reward_points(155.0) == 15

    def test_points_large_amount(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_reward_points(1000.0) == 100

    # calculate_cashback
    def test_cashback_five_percent(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_cashback(100.0) == 5.0

    def test_cashback_rounding(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_cashback(33.33) == pytest.approx(1.67, abs=0.01)

    def test_cashback_zero_amount(self):
        acc = RewardAccount(card_number="x")
        assert acc.calculate_cashback(0.0) == 0.0

    # add_points
    def test_add_points_accumulates(self):
        acc = RewardAccount(card_number="x")
        acc.add_points(10)
        acc.add_points(5)
        assert acc.points == 15

    def test_add_zero_points(self):
        acc = RewardAccount(card_number="x")
        acc.add_points(0)
        assert acc.points == 0

    def test_add_negative_points_raises(self):
        acc = RewardAccount(card_number="x")
        with pytest.raises(ValueError, match="cannot be negative"):
            acc.add_points(-1)

    # add_cashback
    def test_add_cashback_accumulates(self):
        acc = RewardAccount(card_number="x")
        acc.add_cashback(5.0)
        acc.add_cashback(3.25)
        assert acc.cashback == pytest.approx(8.25)

    def test_add_zero_cashback(self):
        acc = RewardAccount(card_number="x")
        acc.add_cashback(0.0)
        assert acc.cashback == 0.0

    def test_add_negative_cashback_raises(self):
        acc = RewardAccount(card_number="x")
        with pytest.raises(ValueError, match="cannot be negative"):
            acc.add_cashback(-0.01)


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------

class TestMoney:
    def test_valid_creation(self):
        m = Money(100.0)
        assert m.amount == 100.0
        assert m.currency == "USD"

    def test_custom_currency(self):
        m = Money(50.0, "EUR")
        assert m.currency == "EUR"

    def test_zero_amount_allowed(self):
        m = Money(0.0)
        assert m.amount == 0.0

    def test_negative_amount_raises(self):
        with pytest.raises(ValueError):
            Money(-1.0)

    def test_addition_same_currency(self):
        result = Money(100.0) + Money(50.0)
        assert result.amount == 150.0
        assert result.currency == "USD"

    def test_addition_currency_mismatch_raises(self):
        with pytest.raises(ValueError, match="different currencies"):
            Money(100.0, "USD") + Money(50.0, "EUR")

    def test_multiplication(self):
        m = Money(100.0)
        result = m * 1.5
        assert result.amount == 150.0

    def test_immutability(self):
        m = Money(100.0)
        with pytest.raises((AttributeError, TypeError)):
            m.amount = 200.0  # type: ignore[misc]


# ---------------------------------------------------------------------------
# CardNumber
# ---------------------------------------------------------------------------

class TestCardNumber:
    def test_valid_digits(self):
        card = CardNumber("1234567890123456")
        assert card.value == "1234567890123456"

    def test_valid_with_dashes(self):
        card = CardNumber("1234-5678-9012-3456")
        assert "3456" in card.masked()

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            CardNumber("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValueError):
            CardNumber("    ")

    def test_letters_raise(self):
        with pytest.raises(ValueError, match="only digits"):
            CardNumber("1234-ABCD-5678-9012")

    def test_masked_format(self):
        card = CardNumber("1234567890123456")
        assert card.masked() == "****-****-****-3456"

    def test_masked_uses_last_four_digits(self):
        card = CardNumber("9999888877776666")
        assert card.masked().endswith("6666")

    def test_immutability(self):
        card = CardNumber("1234567890123456")
        with pytest.raises((AttributeError, TypeError)):
            card.value = "0000000000000000"  # type: ignore[misc]
