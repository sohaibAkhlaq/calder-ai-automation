from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .classifier import classifier
from .database import DB_PATH, create_ticket, get_connection, init_db
from .logger import logger
from .mock_responses import build_response, simulate_email_send


BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_CSV = BASE_DIR / "data" / "sample_tickets.csv"


def reset_database() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
        logger.info("Deleted existing database at %s", DB_PATH)


def existing_ticket_count() -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM tickets").fetchone()
        return int(row["total"])


def seed_database(reset: bool = False, csv_path: Path = SAMPLE_CSV) -> int:
    if reset:
        reset_database()

    init_db()
    if existing_ticket_count() > 0 and not reset:
        logger.info("Database already contains tickets. Skipping seed.")
        return 0

    if not csv_path.exists():
        raise FileNotFoundError(f"Sample CSV not found: {csv_path}")

    created = 0
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            text = (row.get("text") or row.get("message") or "").strip()
            if not text:
                continue

            email = (row.get("customer_email") or row.get("email") or "demo@example.com").strip()
            result = classifier.classify(text)
            classification = {
                "category": result.category,
                "confidence": result.confidence,
                "sentiment": result.sentiment,
                "urgency": result.urgency,
                "tags": result.tags,
                "scores": result.scores,
            }
            ticket = create_ticket(
                text=text,
                customer_email=email,
                classification=classification,
                response_text="",
                response_time_ms=25,
            )
            response_text = build_response(result.category, ticket["ticket_id"], result.tags)
            with get_connection() as conn:
                conn.execute(
                    "UPDATE responses SET response_text = ? WHERE ticket_id = ?",
                    (response_text, ticket["ticket_id"]),
                )
            simulate_email_send(email, ticket["ticket_id"], response_text)
            created += 1

    logger.info("Seeded %s sample tickets.", created)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Calder automation database.")
    parser.add_argument("--reset", action="store_true", help="Delete and recreate the database before seeding.")
    parser.add_argument("--csv", type=Path, default=SAMPLE_CSV, help="Path to a CSV file with sample tickets.")
    args = parser.parse_args()
    created = seed_database(reset=args.reset, csv_path=args.csv)
    print(f"Seed complete. Created {created} tickets. Database: {DB_PATH}")


if __name__ == "__main__":
    main()
