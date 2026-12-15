"""Import card transactions from the issuer's CSV export."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date

from sqlmodel import Session, select

from app.models import Transaction
from app.money import MoneyError, normalize_currency, to_minor

REQUIRED_COLUMNS = {"external_id", "posted_date", "merchant", "amount", "currency", "cardholder"}


@dataclass
class ImportResult:
    created: int = 0
    skipped_duplicates: int = 0
    errors: list[str] = field(default_factory=list)


def parse_row(row: dict[str, str]) -> Transaction:
    currency = normalize_currency(row["currency"])
    return Transaction(
        external_id=row["external_id"].strip(),
        posted_date=date.fromisoformat(row["posted_date"].strip()),
        merchant_raw=row["merchant"].strip(),
        amount_minor=to_minor(row["amount"], currency),
        currency=currency,
        cardholder=row["cardholder"].strip(),
        category=(row.get("category") or "").strip() or None,
    )


def import_transactions_csv(session: Session, content: str) -> ImportResult:
    """Validate and insert rows. Idempotent: rows whose external_id exists are skipped.

    A bad row does not abort the import; it is reported with its line number.
    """
    reader = csv.DictReader(io.StringIO(content))
    missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")

    result = ImportResult()
    existing = set(session.exec(select(Transaction.external_id)).all())

    for line_no, row in enumerate(reader, start=2):  # line 1 is the header
        try:
            txn = parse_row(row)
        except (MoneyError, ValueError, KeyError) as exc:
            result.errors.append(f"line {line_no}: {exc}")
            continue
        if txn.external_id in existing:
            result.skipped_duplicates += 1
            continue
        session.add(txn)
        existing.add(txn.external_id)
        result.created += 1

    session.commit()
    return result
