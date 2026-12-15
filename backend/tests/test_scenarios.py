"""Golden test: the whole demo dataset must reconcile as designed.

Each receipt in data/seed/receipt_scenarios.json documents the case it covers
and its intended outcome; this test keeps the engine honest against all of them.
"""

import json
from datetime import date

import pytest

from app.config import get_settings
from app.models import MatchStatus
from app.money import to_minor
from app.services.fx import FxTable
from app.services.matching.engine import ReceiptDeadline, receipt_deadline, reconcile
from app.services.matching.types import ReceiptRecord, TxnRecord
from app.services.transactions_import import parse_row

SEED = get_settings().seed_dir
SCENARIOS = json.loads((SEED / "receipt_scenarios.json").read_text(encoding="utf-8"))
AS_OF = date(2026, 12, 15)


def load_transactions() -> dict[str, TxnRecord]:
    import csv

    with (SEED / "transactions.csv").open(encoding="utf-8") as fh:
        rows = [parse_row(row) for row in csv.DictReader(fh)]
    return {
        t.external_id: TxnRecord(i, t.posted_date, t.merchant_raw, t.amount_minor, t.currency)
        for i, t in enumerate(rows, start=1)
    }


def to_record(index: int, ext: dict) -> ReceiptRecord:
    currency = ext["currency"]
    return ReceiptRecord(
        id=index,
        purchase_date=date.fromisoformat(ext["purchase_date"]),
        merchant=ext["merchant"],
        total_minor=to_minor(ext["total"], currency),
        currency=currency,
        category=ext.get("category"),
        tip_minor=to_minor(ext["tip"], currency) if ext.get("tip") else None,
        confidence=ext.get("confidence", {}),
    )


TXNS = load_transactions()
TXN_EXTERNAL_ID = {t.id: ext_id for ext_id, t in TXNS.items()}
RECEIPTS = {i: s for i, s in enumerate(SCENARIOS["receipts"], start=1)}
RESULT = reconcile(
    [to_record(i, s["extraction"]) for i, s in RECEIPTS.items()],
    TXNS.values(),
    FxTable.from_csv(SEED / "fx_rates.csv"),
)
PROPOSALS = {p.receipt_id: p for p in RESULT.proposals}


@pytest.mark.parametrize("index", RECEIPTS, ids=[s["id"] for s in RECEIPTS.values()])
def test_receipt_outcome(index):
    expected = RECEIPTS[index]["expected"]
    proposal = PROPOSALS.get(index)

    if expected["outcome"] == "orphan":
        assert proposal is None
        assert index in RESULT.unmatched_receipt_ids
        return

    assert proposal is not None, "expected a match, got none"
    assert TXN_EXTERNAL_ID[proposal.transaction_id] == expected["transaction"]
    assert proposal.status == MatchStatus(expected["outcome"]), proposal.reasons + proposal.blockers


def test_transactions_without_receipt():
    matched = {p.transaction_id for p in RESULT.proposals}
    by_status: dict[str, list[str]] = {"missing": [], "pending": []}
    for ext_id, t in TXNS.items():
        if t.id not in matched:
            by_status[receipt_deadline(t.posted_date, AS_OF, 7).value].append(ext_id)

    assert by_status == {
        ReceiptDeadline.MISSING.value: SCENARIOS["expected_without_receipt"]["missing"],
        ReceiptDeadline.PENDING.value: SCENARIOS["expected_without_receipt"]["pending"],
    }
