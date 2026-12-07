"""Generate fake JSON Lines logs for a pretend payment service.

Uses only the Python standard library. Run from the project root:
    python sample_service/generate_logs.py
"""

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUTPUT_DIR = Path("data/logs")
SERVICE = "payment-service"
START = datetime(2026, 11, 3, 9, 0, tzinfo=timezone.utc)
DURATION_MINUTES = 120
NORMAL_EVENTS_PER_MINUTE = 5

# Each entry is (level, component, message template).
NORMAL_MESSAGES = [
    ("INFO", "api", "POST /payments 201 in {ms}ms"),
    ("INFO", "gateway", "Card authorized for order {order} amount={amount} USD"),
    ("INFO", "db", "Saved payment record for order {order}"),
    ("WARN", "fraud", "Fraud score {score} above review threshold for order {order}"),
]

# Each failure has a trigger (the hidden cause), error messages repeated for
# a while, and a resolution message when it ends.
FAILURES = [
    {
        "name": "db_pool_exhausted",
        "start_minute": 20,
        "duration_minutes": 8,
        "events_per_minute": 12,
        "trigger": ("INFO", "jobs", "Started settlement report job (opens 18 db connections)"),
        "messages": [
            ("ERROR", "db", "Timeout acquiring connection from pool (size=20, in_use=20, waited=5000ms)"),
            ("ERROR", "api", "POST /payments 503 in {ms}ms: database unavailable"),
        ],
        "resolution": ("INFO", "jobs", "Settlement report job finished, db connections released"),
    },
    {
        "name": "gateway_timeout",
        "start_minute": 55,
        "duration_minutes": 6,
        "events_per_minute": 10,
        "trigger": ("WARN", "gateway", "Card gateway latency p95=2800ms (normal ~300ms)"),
        "messages": [
            ("ERROR", "gateway", "Card gateway request timed out after 3000ms for order {order}"),
            ("WARN", "gateway", "Retrying card gateway call (attempt {attempt}/3) for order {order}"),
        ],
        "resolution": ("INFO", "gateway", "Card gateway latency back to normal (p95=310ms)"),
    },
    {
        "name": "bad_deploy_missing_field",
        "start_minute": 90,
        "duration_minutes": 10,
        "events_per_minute": 15,
        "trigger": ("INFO", "deploy", "Deployed payment-service release v2.4.0"),
        "messages": [
            ("ERROR", "api", "KeyError: 'currency' in build_charge_request (release v2.4.0)"),
            ("ERROR", "api", "POST /payments 500 in {ms}ms: internal error"),
        ],
        "resolution": ("INFO", "deploy", "Rolled back payment-service to release v2.3.9"),
    },
]


def fill(template: str) -> str:
    """Replace {placeholders} in a message template with random values."""
    return template.format(
        ms=random.randint(40, 900),
        order=f"ord-{random.randint(10000, 99999)}",
        amount=f"{random.uniform(5, 500):.2f}",
        score=random.randint(70, 99),
        attempt=random.randint(1, 3),
    )


def make_record(time: datetime, level: str, component: str, template: str) -> dict:
    """Build one log record as a dictionary."""
    return {
        "timestamp": time.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "level": level,
        "service": SERVICE,
        "component": component,
        "request_id": f"req-{random.randint(0, 0xFFFFFF):06x}",
        "message": fill(template),
    }


def random_time_in_minute(minute: int) -> datetime:
    """Return a random moment inside the given minute after START."""
    return START + timedelta(minutes=minute, seconds=random.uniform(0, 60))


def generate() -> list[dict]:
    """Create normal traffic plus every failure, sorted by time."""
    records = []

    for minute in range(DURATION_MINUTES):
        for _ in range(NORMAL_EVENTS_PER_MINUTE):
            level, component, template = random.choice(NORMAL_MESSAGES)
            records.append(make_record(random_time_in_minute(minute), level, component, template))

    for failure in FAILURES:
        first = failure["start_minute"]
        last = first + failure["duration_minutes"]

        level, component, template = failure["trigger"]
        records.append(make_record(START + timedelta(minutes=first), level, component, template))

        for minute in range(first, last):
            for _ in range(failure["events_per_minute"]):
                level, component, template = random.choice(failure["messages"])
                records.append(make_record(random_time_in_minute(minute), level, component, template))

        level, component, template = failure["resolution"]
        records.append(make_record(START + timedelta(minutes=last), level, component, template))

    records.sort(key=lambda record: record["timestamp"])
    return records


def main() -> None:
    random.seed(42)  # same seed -> same logs every run
    records = generate()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"{SERVICE}-{START:%Y-%m-%d}.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record) + "\n")

    errors = sum(1 for record in records if record["level"] == "ERROR")
    print(f"Wrote {len(records)} log lines ({errors} errors) to {out_path}")


if __name__ == "__main__":
    main()
