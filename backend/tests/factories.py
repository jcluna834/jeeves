"""Small builders so tests only spell out the fields they care about."""

from datetime import date
from decimal import Decimal

from app.money import to_minor
from app.services.fx import FxTable
from app.services.matching.types import ReceiptRecord, TxnRecord

D = date.fromisoformat


def txn(id: int, posted: str, merchant: str, amount: str, currency: str = "MXN") -> TxnRecord:
    return TxnRecord(id, D(posted), merchant, to_minor(amount, currency), currency)


def receipt(
    id: int,
    purchased: str,
    merchant: str,
    total: str,
    currency: str = "MXN",
    category: str | None = None,
    tip: str | None = None,
    confidence: dict[str, float] | None = None,
) -> ReceiptRecord:
    return ReceiptRecord(
        id=id,
        purchase_date=D(purchased),
        merchant=merchant,
        total_minor=to_minor(total, currency),
        currency=currency,
        category=category,
        tip_minor=to_minor(tip, currency) if tip else None,
        confidence=confidence or {},
    )


def fx_table() -> FxTable:
    return FxTable(
        {
            ("USD", "MXN"): {
                D("2026-12-01"): Decimal("19.12"),
                D("2026-12-04"): Decimal("19.18"),
            }
        }
    )
