from datetime import datetime

import pytest

from src.domain.entities import RewardAccount, Transaction


@pytest.fixture
def sample_transaction() -> Transaction:
    return Transaction(
        amount=100.0,
        card_number="1234567890123456",
        restaurant_id="REST001",
        timestamp=datetime(2024, 1, 15, 12, 0, 0),
    )


@pytest.fixture
def sample_account() -> RewardAccount:
    return RewardAccount(
        card_number="1234567890123456",
        points=0,
        cashback=0.0,
    )


@pytest.fixture
def existing_account() -> RewardAccount:
    return RewardAccount(
        card_number="1234567890123456",
        points=20,
        cashback=10.0,
    )
