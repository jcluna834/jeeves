"""Read side: derive the statuses the UI shows from the stored rows.

These states are computed, never stored, so they cannot drift out of sync
(e.g. "missing receipt" depends on the reference date).
"""

from collections import Counter
from dataclasses import dataclass

from sqlmodel import Session, select

from app.config import Settings
from app.models import Match, MatchStatus, Receipt, ReceiptStatus, Transaction
from app.money import from_minor
from app.schemas import (
    Counts,
    MatchOut,
    ReceiptOut,
    ReceiptReviewStatus,
    Spend,
    Summary,
    TransactionOut,
    TransactionStatus,
)
from app.services.matching.engine import receipt_deadline
from app.services.reconciliation import ACTIVE_STATUSES

MATCHED = (MatchStatus.AUTO_MATCHED, MatchStatus.CONFIRMED)


@dataclass
class Snapshot:
    transactions: dict[int, Transaction]
    receipts: dict[int, Receipt]
    matches: dict[int, Match]
    active_by_receipt: dict[int, Match]
    active_by_txn: dict[int, Match]


def load_snapshot(session: Session) -> Snapshot:
    # Small datasets: load everything and derive in Python. With real volumes these
    # would become SQL queries with pagination.
    matches = {m.id: m for m in session.exec(select(Match)).all() if m.id is not None}
    active = [m for m in matches.values() if m.status in ACTIVE_STATUSES]
    return Snapshot(
        transactions={t.id: t for t in session.exec(select(Transaction)).all() if t.id},
        receipts={r.id: r for r in session.exec(select(Receipt)).all() if r.id},
        matches=matches,
        active_by_receipt={m.receipt_id: m for m in active},
        active_by_txn={m.transaction_id: m for m in active},
    )


def transaction_status(
    t: Transaction, match: Match | None, settings: Settings
) -> TransactionStatus:
    if match is not None:
        return "matched" if match.status in MATCHED else "needs_review"
    deadline = receipt_deadline(
        t.posted_date, settings.effective_as_of, settings.missing_receipt_after_days
    )
    return deadline.value  # "missing" | "pending"


def receipt_status(r: Receipt, match: Match | None) -> ReceiptReviewStatus:
    if r.status == ReceiptStatus.PROCESSING:
        return "processing"
    if r.status == ReceiptStatus.FAILED:
        return "failed"
    if match is not None:
        return "matched" if match.status in MATCHED else "needs_review"
    if r.total_minor is None or r.purchase_date is None or r.currency is None:
        return "incomplete"
    return "unmatched"


def _money(amount_minor: int | None, currency: str | None):
    if amount_minor is None or currency is None:
        return None
    return from_minor(amount_minor, currency)


def transaction_out(t: Transaction, snap: Snapshot, settings: Settings) -> TransactionOut:
    assert t.id is not None
    match = snap.active_by_txn.get(t.id)
    return TransactionOut(
        id=t.id,
        external_id=t.external_id,
        posted_date=t.posted_date,
        merchant=t.merchant_raw,
        amount=from_minor(t.amount_minor, t.currency),
        currency=t.currency,
        cardholder=t.cardholder,
        category=t.category,
        status=transaction_status(t, match, settings),
        match_id=match.id if match else None,
        receipt_id=match.receipt_id if match else None,
    )


def receipt_out(r: Receipt, snap: Snapshot) -> ReceiptOut:
    assert r.id is not None
    match = snap.active_by_receipt.get(r.id)
    return ReceiptOut(
        id=r.id,
        file_name=r.file_name,
        file_url=f"/api/receipts/{r.id}/file",
        uploaded_at=r.uploaded_at,
        status=receipt_status(r, match),
        merchant=r.merchant,
        purchase_date=r.purchase_date,
        currency=r.currency,
        total=_money(r.total_minor, r.currency),
        subtotal=_money(r.subtotal_minor, r.currency),
        tax=_money(r.tax_minor, r.currency),
        tip=_money(r.tip_minor, r.currency),
        category=r.category,
        confidence=r.confidence or {},
        warnings=r.warnings or [],
        error=r.error,
        extractor=r.extractor,
        edited_by_user=r.edited_by_user,
        match_id=match.id if match else None,
        transaction_id=match.transaction_id if match else None,
    )


def match_out(m: Match, snap: Snapshot, settings: Settings) -> MatchOut:
    assert m.id is not None
    return MatchOut(
        id=m.id,
        status=m.status,
        score=m.score,
        breakdown=m.breakdown or {},
        reasons=m.reasons or [],
        blockers=m.blockers or [],
        decided_by=m.decided_by,
        decided_at=m.decided_at,
        receipt=receipt_out(snap.receipts[m.receipt_id], snap),
        transaction=transaction_out(snap.transactions[m.transaction_id], snap, settings),
    )


def summary(snap: Snapshot, settings: Settings) -> Summary:
    txn_statuses = Counter(
        transaction_status(t, snap.active_by_txn.get(t.id or 0), settings)
        for t in snap.transactions.values()
    )
    receipt_statuses = Counter(
        receipt_status(r, snap.active_by_receipt.get(r.id or 0)) for r in snap.receipts.values()
    )

    # Spend in the base currency (the issuer settles everything in it).
    base = settings.base_currency
    in_base = [t for t in snap.transactions.values() if t.currency == base]
    total = sum(t.amount_minor for t in in_base)
    reconciled = sum(
        t.amount_minor
        for t in in_base
        if t.id in snap.active_by_txn and snap.active_by_txn[t.id].status in MATCHED
    )
    return Summary(
        transactions=Counts(total=len(snap.transactions), by_status=dict(txn_statuses)),
        receipts=Counts(total=len(snap.receipts), by_status=dict(receipt_statuses)),
        spend=Spend(
            currency=base,
            total=from_minor(total, base),
            reconciled=from_minor(reconciled, base),
            reconciled_pct=round(reconciled / total, 4) if total else 0.0,
        ),
    )
