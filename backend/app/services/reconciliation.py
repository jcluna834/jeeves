"""Orchestration: glues storage, extraction, the matching engine and the database.

The engine itself is pure (services/matching); this module is the only place
that turns its proposals into rows and applies human decisions.
"""

import hashlib
import logging
import mimetypes
import threading
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

from sqlmodel import Session, select

from app.config import Settings, get_settings
from app.models import DecidedBy, Match, MatchStatus, Receipt, ReceiptStatus, Transaction, utcnow
from app.services.extraction import ExtractionError, ReceiptExtractor
from app.services.extraction.base import SUPPORTED_MEDIA_TYPES
from app.services.extraction.validation import ValidatedReceipt, validate_extraction
from app.services.fx import FxTable
from app.services.matching.engine import reconcile
from app.services.matching.scoring import score_pair
from app.services.matching.types import MatchConfig, ReceiptRecord, ReconcileResult, TxnRecord

log = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ACTIVE_STATUSES = (MatchStatus.AUTO_MATCHED, MatchStatus.NEEDS_REVIEW, MatchStatus.CONFIRMED)
SYSTEM_STATUSES = (MatchStatus.AUTO_MATCHED, MatchStatus.NEEDS_REVIEW)

# Reconciliation reads and rewrites all system proposals; background extractions
# finishing at the same time must not interleave. (Single process: a lock is enough.)
_reconcile_lock = threading.Lock()

SessionFactory = Callable[[], Session]


class ReconciliationError(Exception):
    """A request that conflicts with the current state; message is user-facing."""


class NotFound(ReconciliationError):
    pass


# --- configuration ----------------------------------------------------------------------


def match_config(settings: Settings) -> MatchConfig:
    return MatchConfig(
        auto_match_threshold=settings.auto_match_threshold,
        review_threshold=settings.review_threshold,
    )


@lru_cache
def fx_table(seed_dir: Path) -> FxTable:
    return FxTable.from_csv(seed_dir / "fx_rates.csv")


# --- conversions --------------------------------------------------------------------------


def to_txn_record(t: Transaction) -> TxnRecord:
    assert t.id is not None
    return TxnRecord(t.id, t.posted_date, t.merchant_raw, t.amount_minor, t.currency)


def to_receipt_record(r: Receipt) -> ReceiptRecord:
    assert r.id is not None
    return ReceiptRecord(
        id=r.id,
        purchase_date=r.purchase_date,
        merchant=r.merchant,
        total_minor=r.total_minor,
        currency=r.currency,
        category=r.category,
        tip_minor=r.tip_minor,
        confidence=r.confidence or {},
    )


# --- receipts: upload and extraction ---------------------------------------------------


def ingest_receipt(
    session: Session, file_name: str, content: bytes, media_type: str, upload_dir: Path
) -> tuple[Receipt, bool]:
    """Store an uploaded file. Returns (receipt, created); re-uploads are deduplicated."""
    if media_type not in SUPPORTED_MEDIA_TYPES:
        raise ReconciliationError(f"Unsupported file type {media_type!r}: use JPG, PNG or PDF.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ReconciliationError("File is larger than 10 MB.")

    digest = hashlib.sha256(content).hexdigest()
    existing = session.exec(select(Receipt).where(Receipt.file_hash == digest)).first()
    if existing:
        return existing, False

    upload_dir.mkdir(parents=True, exist_ok=True)
    path = upload_dir / f"{digest}{mimetypes.guess_extension(media_type) or ''}"
    path.write_bytes(content)
    receipt = Receipt(
        file_name=file_name, file_path=str(path), file_hash=digest, content_type=media_type
    )
    session.add(receipt)
    session.commit()
    session.refresh(receipt)
    return receipt, True


def apply_extraction(receipt: Receipt, validated: ValidatedReceipt) -> None:
    receipt.merchant = validated.merchant
    receipt.purchase_date = validated.purchase_date
    receipt.currency = validated.currency
    receipt.total_minor = validated.total_minor
    receipt.subtotal_minor = validated.subtotal_minor
    receipt.tax_minor = validated.tax_minor
    receipt.tip_minor = validated.tip_minor
    receipt.category = validated.category
    receipt.confidence = validated.confidence
    receipt.warnings = validated.warnings


def process_receipts(
    receipt_ids: list[int],
    session_factory: SessionFactory,
    extractor: ReceiptExtractor,
    settings: Settings,
) -> None:
    """Extract each receipt, then reconcile once. Runs as a background task."""
    for receipt_id in receipt_ids:
        with session_factory() as session:
            receipt = session.get(Receipt, receipt_id)
            if receipt is None:
                continue
            try:
                raw = extractor.extract(Path(receipt.file_path).read_bytes(), receipt.content_type)
                apply_extraction(receipt, validate_extraction(raw, today=settings.effective_as_of))
                receipt.raw_extraction = raw.model_dump()
                receipt.status, receipt.error = ReceiptStatus.EXTRACTED, None
            except ExtractionError as exc:
                receipt.status, receipt.error = ReceiptStatus.FAILED, str(exc)
            except Exception:  # never leave a receipt stuck in "processing"
                log.exception("Unexpected error extracting receipt %s", receipt_id)
                receipt.status, receipt.error = ReceiptStatus.FAILED, "Unexpected error."
            receipt.extractor = extractor.name
            session.add(receipt)
            session.commit()

    with session_factory() as session:
        run_reconciliation(session, settings)


# --- reconciliation ----------------------------------------------------------------------


def run_reconciliation(session: Session, settings: Settings | None = None) -> ReconcileResult:
    """Recompute every system proposal, keeping human decisions untouched.

    System rows for pairs that are proposed again are updated in place (stable ids
    for the UI); the rest are deleted.
    """
    settings = settings or get_settings()
    with _reconcile_lock:
        matches = session.exec(select(Match)).all()
        confirmed = {
            (m.receipt_id, m.transaction_id) for m in matches if m.status == MatchStatus.CONFIRMED
        }
        rejected = {
            (m.receipt_id, m.transaction_id) for m in matches if m.status == MatchStatus.REJECTED
        }
        system_rows = {
            (m.receipt_id, m.transaction_id): m for m in matches if m.status in SYSTEM_STATUSES
        }

        receipts = session.exec(
            select(Receipt).where(Receipt.status == ReceiptStatus.EXTRACTED)
        ).all()
        transactions = session.exec(select(Transaction)).all()
        result = reconcile(
            [to_receipt_record(r) for r in receipts],
            [to_txn_record(t) for t in transactions],
            fx_table(settings.seed_dir),
            match_config(settings),
            confirmed=confirmed,
            rejected=rejected,
        )

        for proposal in result.proposals:
            key = (proposal.receipt_id, proposal.transaction_id)
            row = system_rows.pop(key, None) or Match(
                receipt_id=proposal.receipt_id,
                transaction_id=proposal.transaction_id,
                score=proposal.score,
                status=proposal.status,
            )
            row.score = proposal.score
            row.breakdown = proposal.breakdown
            row.reasons = proposal.reasons
            row.blockers = proposal.blockers
            row.status = proposal.status
            session.add(row)
        for stale in system_rows.values():
            session.delete(stale)
        session.commit()
        return result


# --- human decisions ---------------------------------------------------------------------


def _get_match(session: Session, match_id: int) -> Match:
    match = session.get(Match, match_id)
    if match is None:
        raise NotFound(f"Match {match_id} not found.")
    return match


def confirm_match(session: Session, match_id: int) -> Match:
    match = _get_match(session, match_id)
    if match.status not in SYSTEM_STATUSES:
        raise ReconciliationError(
            f"Only proposed matches can be confirmed (this one is {match.status})."
        )
    match.status, match.decided_by, match.decided_at = (
        MatchStatus.CONFIRMED,
        DecidedBy.USER,
        utcnow(),
    )
    session.add(match)
    session.commit()
    session.refresh(match)
    return match


def reject_match(session: Session, match_id: int, settings: Settings | None = None) -> Match:
    """Reject a proposal (or undo a confirmation). The pair is never proposed again."""
    match = _get_match(session, match_id)
    if match.status == MatchStatus.REJECTED:
        raise ReconciliationError("This match is already rejected.")
    match.status, match.decided_by, match.decided_at = (
        MatchStatus.REJECTED,
        DecidedBy.USER,
        utcnow(),
    )
    session.add(match)
    session.commit()
    run_reconciliation(session, settings)  # the receipt may fit another charge
    session.refresh(match)
    return match


def assign_manually(
    session: Session, receipt_id: int, transaction_id: int, settings: Settings | None = None
) -> Match:
    settings = settings or get_settings()
    receipt = session.get(Receipt, receipt_id)
    txn = session.get(Transaction, transaction_id)
    if receipt is None or txn is None:
        raise NotFound("Receipt or transaction not found.")
    if receipt.status != ReceiptStatus.EXTRACTED:
        raise ReconciliationError("Only extracted receipts can be assigned.")

    involved = session.exec(
        select(Match).where(
            (Match.receipt_id == receipt_id) | (Match.transaction_id == transaction_id)
        )
    ).all()
    if any(m.status == MatchStatus.CONFIRMED for m in involved):
        raise ReconciliationError(
            "The receipt or the transaction already has a confirmed match; reject it first."
        )
    for m in involved:
        if m.status in SYSTEM_STATUSES:
            session.delete(m)

    pair = None
    if receipt.total_minor and receipt.purchase_date and receipt.currency:
        pair = score_pair(
            to_receipt_record(receipt),
            to_txn_record(txn),
            fx_table(settings.seed_dir),
            match_config(settings),
        )
    # A previously rejected row for this same pair is reused, so the pair keeps one history.
    previously_rejected = next(
        (
            m
            for m in involved
            if (m.receipt_id, m.transaction_id) == (receipt_id, transaction_id)
            and m.status == MatchStatus.REJECTED
        ),
        None,
    )
    match = previously_rejected or Match(
        receipt_id=receipt_id,
        transaction_id=transaction_id,
        score=0.0,
        status=MatchStatus.CONFIRMED,
    )
    match.score = pair.score if pair else 0.0
    match.breakdown = pair.breakdown if pair else {}
    match.reasons = ["Assigned manually by a reviewer"] + (pair.reasons if pair else [])
    match.blockers = []
    match.status, match.decided_by, match.decided_at = (
        MatchStatus.CONFIRMED,
        DecidedBy.USER,
        utcnow(),
    )
    session.add(match)
    session.commit()
    run_reconciliation(session, settings)
    session.refresh(match)
    return match


EDITABLE_FIELDS = {
    "merchant": "merchant",
    "purchase_date": "purchase_date",
    "currency": "currency",
    "total_minor": "total",
    "category": "category",
}


def update_receipt(
    session: Session, receipt_id: int, changes: dict, settings: Settings | None = None
) -> Receipt:
    """A reviewer corrects extracted fields; corrected fields become fully trusted."""
    receipt = session.get(Receipt, receipt_id)
    if receipt is None:
        raise NotFound(f"Receipt {receipt_id} not found.")
    if receipt.status != ReceiptStatus.EXTRACTED:
        raise ReconciliationError("Only extracted receipts can be edited.")

    confidence = dict(receipt.confidence or {})
    for field, value in changes.items():
        setattr(receipt, field, value)
        confidence[EDITABLE_FIELDS[field]] = 1.0
    receipt.confidence = confidence
    receipt.edited_by_user = True
    session.add(receipt)
    session.commit()
    run_reconciliation(session, settings)
    session.refresh(receipt)
    return receipt
