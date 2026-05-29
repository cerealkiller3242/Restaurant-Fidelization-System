from __future__ import annotations

import logging
import os

import psycopg2
import psycopg2.extensions
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def create_connection() -> psycopg2.extensions.connection:
    db_name = os.getenv("DB_NAME", "restaurant_rewards")
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=db_name,
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD"),
        )
        conn.autocommit = False
        logger.info("PostgreSQL connection established to '%s'", db_name)
        return conn
    except psycopg2.OperationalError as exc:
        logger.error("Failed to connect to PostgreSQL: %s", exc)
        raise
