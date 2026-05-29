# Restaurant Fidelization System

Event-driven loyalty rewards platform built with Clean Architecture.

---

## Data Flow

```
┌────────────────────┐      JSON event       ┌─────────────────┐
│  producer_app.py   │ ──────────────────────▶│   RabbitMQ      │
│  (Restaurant POS)  │   queue: laboratorio_1 │  213.199.42.57  │
└────────────────────┘                        └────────┬────────┘
                                                       │ AMQP delivery
                                                       ▼
                                              ┌─────────────────┐
                                              │ consumer_app.py │
                                              │ (Rewards daemon)│
                                              └────────┬────────┘
                                                       │ ProcessRewardUseCase
                                                       ▼
                                              ┌─────────────────┐
                                              │   PostgreSQL    │
                                              │ reward_accounts │
                                              └─────────────────┘
```

### Step-by-step

1. **producer_app.py** builds a `Transaction` entity and delegates to
   `PublishDinnerUseCase`, which serialises it to JSON and calls
   `RabbitMQPublisher.publish()` → message lands in `laboratorio_1`.

2. **RabbitMQ** persists the message (`delivery_mode=2`) until the consumer
   acknowledges it — guaranteeing at-least-once delivery.

3. **consumer_app.py** runs as a long-lived daemon. For every delivery,
   `RabbitMQConsumer.parse_transaction()` deserialises the bytes back into a
   `Transaction` entity (infrastructure concern kept in the adapter layer).

4. `ProcessRewardUseCase.execute()` applies business rules (1 pt / $10,
   5 % cashback) entirely in the domain layer — no DB or broker dependency.

5. `PostgreSQLRewardRepository` either creates or updates the
   `reward_accounts` row and commits the transaction. On success the message
   is `basic_ack`'d; on transient failure it is `basic_nack`'d with
   `requeue=True`.

### Why this maintains low coupling and high cohesion

| Layer | Knows about | Does NOT know about |
|---|---|---|
| Domain | Business rules only | DB, broker, JSON |
| Use Cases | Domain entities + interfaces | pika, psycopg2 |
| Adapters | pika / psycopg2 | Use case internals |
| Infrastructure | Wire-up + config | Business logic |

Each layer depends only inward (Dependency Rule). Swapping RabbitMQ for
Kafka, or PostgreSQL for MySQL, only requires replacing the adapter
implementations — not a single line of domain or use-case code changes.

---

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# Initialise the database (requires a running PostgreSQL instance)
psql -U postgres -d restaurant_rewards -f schema.sql
```

### Run the producer (publish one sample transaction)

```bash
python -m src.infrastructure.producer_app
```

### Run the consumer (long-running daemon)

```bash
python -m src.infrastructure.consumer_app
```

---

## Tests & Coverage

```bash
# Run tests with coverage
pytest --cov=src --cov-report=term-missing --cov-report=xml

# coverage.xml is consumed by SonarQube
```

All infrastructure dependencies (RabbitMQ, PostgreSQL) are mocked — the
suite runs with no live services required and targets >= 85% coverage.

---

## Project Structure

```
src/
├── domain/          # Entities + value objects (pure Python, zero deps)
├── use_cases/       # Business orchestration + port interfaces
├── adapters/        # pika & psycopg2 concrete implementations
└── infrastructure/  # App entry points + DB connection factory
tests/               # pytest suite (100% mock-based)
schema.sql           # PostgreSQL DDL
sonar-project.properties
requirements.txt
```
