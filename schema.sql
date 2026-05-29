-- Restaurant Rewards Schema
-- Run once against the target PostgreSQL database.

CREATE TABLE IF NOT EXISTS reward_accounts (
    id          SERIAL PRIMARY KEY,
    card_number VARCHAR(20)    UNIQUE NOT NULL,
    points      INTEGER        NOT NULL DEFAULT 0 CHECK (points >= 0),
    cashback    NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (cashback >= 0),
    created_at  TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reward_accounts_card
    ON reward_accounts (card_number);

-- Immutable ledger of every processed transaction (for auditing / reconciliation).
CREATE TABLE IF NOT EXISTS transaction_history (
    id                  SERIAL PRIMARY KEY,
    transaction_id      VARCHAR(36)    UNIQUE NOT NULL,
    card_number         VARCHAR(20)    NOT NULL,
    restaurant_id       VARCHAR(50)    NOT NULL,
    amount              NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    points_earned       INTEGER        NOT NULL DEFAULT 0,
    cashback_earned     NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    transaction_at      TIMESTAMPTZ    NOT NULL,
    processed_at        TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    FOREIGN KEY (card_number) REFERENCES reward_accounts (card_number)
);

CREATE INDEX IF NOT EXISTS idx_tx_history_card
    ON transaction_history (card_number);
CREATE INDEX IF NOT EXISTS idx_tx_history_at
    ON transaction_history (transaction_at);
