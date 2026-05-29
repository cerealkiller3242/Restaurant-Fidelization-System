from __future__ import annotations

from typing import Optional, Protocol

from src.domain.entities import RewardAccount, Transaction


class RewardAccountRepository(Protocol):
    def get_by_card_number(self, card_number: str) -> Optional[RewardAccount]: ...

    def save(self, account: RewardAccount) -> None: ...

    def create(self, account: RewardAccount) -> None: ...


class ProcessRewardUseCase:
    def __init__(self, repository: RewardAccountRepository) -> None:
        self._repository = repository

    def execute(self, transaction: Transaction) -> RewardAccount:
        account = self._repository.get_by_card_number(transaction.card_number)

        if account is None:
            account = RewardAccount(card_number=transaction.card_number)
            account.add_points(account.calculate_reward_points(transaction.amount))
            account.add_cashback(account.calculate_cashback(transaction.amount))
            self._repository.create(account)
        else:
            account.add_points(account.calculate_reward_points(transaction.amount))
            account.add_cashback(account.calculate_cashback(transaction.amount))
            self._repository.save(account)

        return account
