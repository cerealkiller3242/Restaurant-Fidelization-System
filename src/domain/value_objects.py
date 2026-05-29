from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    amount: float
    currency: str = "USD"

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("Money amount cannot be negative")

    def __add__(self, other: Money) -> Money:
        if self.currency != other.currency:
            raise ValueError("Cannot add money with different currencies")
        return Money(round(self.amount + other.amount, 2), self.currency)

    def __mul__(self, factor: float) -> Money:
        return Money(round(self.amount * factor, 2), self.currency)


@dataclass(frozen=True)
class CardNumber:
    value: str

    def __post_init__(self) -> None:
        if not self.value or not self.value.strip():
            raise ValueError("Card number cannot be empty")
        cleaned = self.value.replace("-", "").replace(" ", "")
        if not cleaned.isdigit():
            raise ValueError("Card number must contain only digits")

    def masked(self) -> str:
        digits_only = self.value.replace("-", "").replace(" ", "")
        return f"****-****-****-{digits_only[-4:]}"
