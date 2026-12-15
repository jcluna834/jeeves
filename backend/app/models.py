"""Database tables.

Derived states (e.g. "transaction is missing its receipt", "receipt is orphaned")
are intentionally NOT stored: they are computed from these rows so they can never
drift out of sync.
"""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class Transaction(SQLModel, table=True):
    """A corporate-card charge, as reported by the card issuer."""

    id: int | None = Field(default=None, primary_key=True)
    external_id: str = Field(unique=True, index=True)
    posted_date: date = Field(index=True)
    merchant_raw: str  # e.g. "SQ *CAFE LUNA" — exactly as on the statement
    amount_minor: int  # in `currency`, minor units
    currency: str
    cardholder: str
    category: str | None = None


class ReceiptStatus(StrEnum):
    PROCESSING = "processing"
    EXTRACTED = "extracted"
    FAILED = "failed"


class Receipt(SQLModel, table=True):
    """A receipt uploaded by an employee plus the data extracted from it."""

    id: int | None = Field(default=None, primary_key=True)
    file_name: str  # original name, for display
    file_path: str  # where we stored it
    file_hash: str = Field(unique=True, index=True)  # sha256: dedup + extraction cache key
    content_type: str
    uploaded_at: datetime = Field(default_factory=utcnow)
    status: ReceiptStatus = ReceiptStatus.PROCESSING

    # Extracted fields (nullable: extraction may fail or miss a field)
    merchant: str | None = None
    purchase_date: date | None = None
    total_minor: int | None = None
    subtotal_minor: int | None = None
    tax_minor: int | None = None
    tip_minor: int | None = None
    currency: str | None = None
    category: str | None = None

    # Per-field confidence in [0, 1], e.g. {"total": 0.95, "merchant": 0.6}
    confidence: dict[str, float] = Field(default_factory=dict, sa_column=Column(JSON))
    # Untouched extractor output, kept for auditability
    raw_extraction: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    extractor: str | None = None  # "claude:<model>" or "demo-cache"
    # Business checks that failed after extraction (see extraction/validation.py)
    warnings: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    error: str | None = None
    edited_by_user: bool = False


class MatchStatus(StrEnum):
    AUTO_MATCHED = "auto_matched"
    NEEDS_REVIEW = "needs_review"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class DecidedBy(StrEnum):
    SYSTEM = "system"
    USER = "user"


class Match(SQLModel, table=True):
    """A proposed or decided link between one receipt and one transaction.

    Rejected matches are kept (not deleted) so the engine never proposes the
    same pair again and there is an audit trail of human decisions.
    """

    id: int | None = Field(default=None, primary_key=True)
    receipt_id: int = Field(foreign_key="receipt.id", index=True)
    transaction_id: int = Field(foreign_key="transaction.id", index=True)
    score: float
    # Sub-scores per signal, e.g. {"amount": 0.9, "merchant": 0.8, "date": 1.0}
    breakdown: dict[str, float] = Field(default_factory=dict, sa_column=Column(JSON))
    # Human-readable explanations shown in the review UI
    reasons: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    # Why it was not auto-matched (empty for auto matches)
    blockers: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    status: MatchStatus
    decided_by: DecidedBy = DecidedBy.SYSTEM
    created_at: datetime = Field(default_factory=utcnow)
    decided_at: datetime | None = None
