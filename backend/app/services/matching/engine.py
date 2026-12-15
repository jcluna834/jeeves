"""Reconciliation engine: receipts + transactions in, match proposals out.

Pure function of its inputs: no database, no LLM. Human decisions are passed in
and always respected:
  * confirmed pairs are locked: neither side is proposed again;
  * rejected pairs are never proposed again.
"""

from collections.abc import Iterable
from datetime import date
from enum import StrEnum

from app.models import MatchStatus
from app.services.fx import FxTable
from app.services.matching.assignment import assign_one_to_one
from app.services.matching.scoring import score_pair
from app.services.matching.types import (
    MatchConfig,
    PairScore,
    Proposal,
    ReceiptRecord,
    ReconcileResult,
    TxnRecord,
)

Pair = tuple[int, int]  # (receipt_id, transaction_id)


def reconcile(
    receipts: Iterable[ReceiptRecord],
    transactions: Iterable[TxnRecord],
    fx: FxTable,
    cfg: MatchConfig | None = None,
    *,
    confirmed: Iterable[Pair] = (),
    rejected: Iterable[Pair] = (),
) -> ReconcileResult:
    cfg = cfg or MatchConfig()
    confirmed, rejected = set(confirmed), set(rejected)
    locked_receipts = {r for r, _ in confirmed}
    locked_txns = {t for _, t in confirmed}

    open_receipts: list[ReceiptRecord] = []
    unmatchable: dict[int, str] = {}
    for receipt in receipts:
        if receipt.id in locked_receipts:
            continue
        missing = [
            name
            for name, value in (
                ("total", receipt.total_minor),
                ("date", receipt.purchase_date),
                ("currency", receipt.currency),
            )
            if value is None
        ]
        if missing:
            unmatchable[receipt.id] = f"missing extracted fields: {', '.join(missing)}"
        else:
            open_receipts.append(receipt)

    open_txns = [t for t in transactions if t.id not in locked_txns]

    candidates: list[PairScore] = []
    for receipt in open_receipts:
        for txn in open_txns:
            if (receipt.id, txn.id) in rejected:
                continue
            pair = score_pair(receipt, txn, fx, cfg)
            if pair is not None and pair.score >= cfg.review_threshold:
                candidates.append(pair)

    proposals = [_to_proposal(p, cfg) for p in assign_one_to_one(candidates)]
    matched = {p.receipt_id for p in proposals}
    return ReconcileResult(
        proposals=proposals,
        unmatched_receipt_ids=[r.id for r in open_receipts if r.id not in matched],
        unmatchable=unmatchable,
    )


def _to_proposal(pair: PairScore, cfg: MatchConfig) -> Proposal:
    blockers = list(pair.blockers)
    if pair.score < cfg.auto_match_threshold:
        reason = f"score {pair.score:.2f} is below auto-match threshold"
        blockers.insert(0, f"{reason} ({cfg.auto_match_threshold:.2f})")
    return Proposal(
        receipt_id=pair.receipt_id,
        transaction_id=pair.transaction_id,
        score=pair.score,
        breakdown=pair.breakdown,
        reasons=pair.reasons,
        blockers=blockers,
        status=MatchStatus.NEEDS_REVIEW if blockers else MatchStatus.AUTO_MATCHED,
    )


class ReceiptDeadline(StrEnum):
    PENDING = "pending"  # no receipt yet, still within the grace period
    MISSING = "missing"  # no receipt and the grace period is over: chase the employee


def receipt_deadline(posted_date: date, as_of: date, grace_days: int) -> ReceiptDeadline:
    """Status of a transaction that has no receipt matched to it."""
    overdue = (as_of - posted_date).days > grace_days
    return ReceiptDeadline.MISSING if overdue else ReceiptDeadline.PENDING
