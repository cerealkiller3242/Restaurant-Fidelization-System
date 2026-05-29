from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Transaction:
    amount: float
    card_number: str
    restaurant_id: str
    timestamp: datetime
    transaction_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError("Transaction amount must be positive")
        if not self.card_number or not self.card_number.strip():
            raise ValueError("Card number cannot be empty")
        if not self.restaurant_id or not self.restaurant_id.strip():
            raise ValueError("Restaurant ID cannot be empty")


@dataclass
class RewardAccount:
    card_number: str
    points: int = 0
    cashback: float = 0.0

    def calculate_reward_points(self, amount: float) -> int:
        """1 point per $10 spent."""
        return int(amount // 10)

    def calculate_cashback(self, amount: float) -> float:
        """5% cashback on every transaction."""
        return round(amount * 0.05, 2)

    def add_points(self, points: int) -> None:
        if points < 0:
            raise ValueError("Points to add cannot be negative")
        self.points += points

    def add_cashback(self, amount: float) -> None:
        if amount < 0:
            raise ValueError("Cashback amount cannot be negative")
        self.cashback = round(self.cashback + amount, 2)
