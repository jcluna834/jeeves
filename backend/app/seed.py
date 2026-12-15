"""Load the demo dataset.

Usage: uv run python -m app.seed [--reset]
"""

import argparse
import shutil

from sqlmodel import Session

from app.config import get_settings
from app.db import create_db_and_tables, drop_db_and_tables, engine
from app.services.transactions_import import import_transactions_csv


def seed(reset: bool = False) -> None:
    settings = get_settings()
    if reset:
        drop_db_and_tables()
        shutil.rmtree(settings.upload_dir, ignore_errors=True)
    create_db_and_tables()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    csv_path = settings.seed_dir / "transactions.csv"
    with Session(engine) as session:
        result = import_transactions_csv(session, csv_path.read_text(encoding="utf-8"))

    print(
        f"Seeded {result.created} transactions "
        f"({result.skipped_duplicates} already present, {len(result.errors)} errors)."
    )
    for error in result.errors:
        print(f"  - {error}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="drop all data before seeding")
    seed(reset=parser.parse_args().reset)
