from __future__ import annotations

import logging

import psycopg2
import psycopg2.extensions

logger = logging.getLogger(__name__)

DB_CONFIG: dict = {
    "host": "localhost",
    "port": 5432,
    "database": "restaurant_rewards",
    "user": "postgres",
    "password": "postgres",
}


def create_connection() -> psycopg2.extensions.connection:
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = False
        logger.info("PostgreSQL connection established to '%s'", DB_CONFIG["database"])
        return conn
    except psycopg2.OperationalError as exc:
        logger.error("Failed to connect to PostgreSQL: %s", exc)
        raise
