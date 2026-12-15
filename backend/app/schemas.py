"""API request/response models. Money crosses the API as decimal strings ("1249.00")."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.models import DecidedBy, MatchStatus
from app.services.extraction.base import Category

TransactionStatus = Literal["matched", "needs_review", "missing", "pending"]
ReceiptReviewStatus = Literal[
    "processing", "failed", "incomplete", "matched", "needs_review", "unmatched"
]


class TransactionOut(BaseModel):
    id: int
    external_id: str
    posted_date: date
    merchant: str
    amount: Decimal
    currency: str
    cardholder: str
    category: str | None
    status: TransactionStatus
    match_id: int | None
    receipt_id: int | None


class ReceiptOut(BaseModel):
    id: int
    file_name: str
    file_url: str
    uploaded_at: datetime
    status: ReceiptReviewStatus
    merchant: str | None
    purchase_date: date | None
    currency: str | None
    total: Decimal | None
    subtotal: Decimal | None
    tax: Decimal | None
    tip: Decimal | None
    category: str | None
    confidence: dict[str, float]
    warnings: list[str]
    error: str | None
    extractor: str | None
    edited_by_user: bool
    match_id: int | None
    transaction_id: int | None


class MatchOut(BaseModel):
    id: int
    status: MatchStatus
    score: float
    breakdown: dict[str, float]
    reasons: list[str]
    blockers: list[str]
    decided_by: DecidedBy
    decided_at: datetime | None
    receipt: ReceiptOut
    transaction: TransactionOut


class Counts(BaseModel):
    total: int
    by_status: dict[str, int]


class Spend(BaseModel):
    currency: str
    total: Decimal
    reconciled: Decimal
    reconciled_pct: float


class Summary(BaseModel):
    transactions: Counts
    receipts: Counts
    spend: Spend


class AppConfig(BaseModel):
    extractor: str
    demo_mode: bool
    as_of_date: date
    base_currency: str
    auto_match_threshold: float
    review_threshold: float
    missing_receipt_after_days: int


class ImportResultOut(BaseModel):
    created: int
    skipped_duplicates: int
    errors: list[str]


class ReceiptPatch(BaseModel):
    """Corrections from a reviewer; only the fields sent are changed."""

    merchant: str | None = Field(default=None, min_length=1)
    purchase_date: date | None = None
    currency: str | None = None
    total: Decimal | None = Field(default=None, gt=0)
    category: Category | None = None


class ManualMatchIn(BaseModel):
    receipt_id: int
    transaction_id: int


class UploadResult(BaseModel):
    receipts: list[ReceiptOut]
    duplicates: int = Field(description="Files that had already been uploaded")
    rejected: list[str] = Field(description="Files that were not accepted, with the reason")
