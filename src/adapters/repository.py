from __future__ import annotations

import logging
from typing import Optional

import psycopg2
import psycopg2.extensions

from src.domain.entities import RewardAccount

logger = logging.getLogger(__name__)


class PostgreSQLRewardRepository:
    def __init__(self, conn: psycopg2.extensions.connection) -> None:
        self._conn = conn

    def get_by_card_number(self, card_number: str) -> Optional[RewardAccount]:
        try:
            with self._conn.cursor() as cursor:
                cursor.execute(
                    "SELECT card_number, points, cashback "
                    "FROM reward_accounts WHERE card_number = %s",
                    (card_number,),
                )
                row = cursor.fetchone()
            if row is None:
                return None
            return RewardAccount(
                card_number=row[0],
                points=int(row[1]),
                cashback=float(row[2]),
            )
        except psycopg2.Error as exc:
            logger.error("DB error fetching account for %s: %s", card_number, exc)
            raise

    def save(self, account: RewardAccount) -> None:
        try:
            with self._conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE reward_accounts "
                    "SET points = %s, cashback = %s, updated_at = NOW() "
                    "WHERE card_number = %s",
                    (account.points, account.cashback, account.card_number),
                )
            self._conn.commit()
        except psycopg2.Error as exc:
            self._conn.rollback()
            logger.error("DB error saving account %s: %s", account.card_number, exc)
            raise

    def create(self, account: RewardAccount) -> None:
        try:
            with self._conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO reward_accounts (card_number, points, cashback) "
                    "VALUES (%s, %s, %s) "
                    "ON CONFLICT (card_number) DO UPDATE "
                    "SET points = EXCLUDED.points, "
                    "    cashback = EXCLUDED.cashback, "
                    "    updated_at = NOW()",
                    (account.card_number, account.points, account.cashback),
                )
            self._conn.commit()
        except psycopg2.Error as exc:
            self._conn.rollback()
            logger.error("DB error creating account %s: %s", account.card_number, exc)
            raise
