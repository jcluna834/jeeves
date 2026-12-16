from dataclasses import replace

from app.models import MatchStatus
from app.services.matching.assignment import assign_one_to_one
from app.services.matching.engine import ReceiptDeadline, receipt_deadline, reconcile
from app.services.matching.types import PairScore
from tests.factories import D, fx_table, receipt, txn

FX = fx_table()


def pair(r: int, t: int, score: float) -> PairScore:
    return PairScore(r, t, score, {}, [], [])


def matched(result) -> dict[int, int]:
    return {p.receipt_id: p.transaction_id for p in result.proposals}


class TestAssignment:
    def test_each_side_used_at_most_once(self):
        chosen = assign_one_to_one([pair(1, 10, 0.9), pair(2, 10, 0.8), pair(2, 11, 0.7)])
        assert {(p.receipt_id, p.transaction_id) for p in chosen} == {(1, 10), (2, 11)}

    def test_global_optimum_beats_greedy(self):
        # Greedy takes (1,10)=0.95 first and leaves receipt 2 unmatched (total 0.95).
        # The optimum matches both: (1,11)+(2,10) = 1.70.
        chosen = assign_one_to_one([pair(1, 10, 0.95), pair(1, 11, 0.85), pair(2, 10, 0.85)])
        assert {(p.receipt_id, p.transaction_id) for p in chosen} == {(1, 11), (2, 10)}

    def test_empty(self):
        assert assign_one_to_one([]) == []


class TestReconcile:
    def test_same_day_rides_are_not_mixed_up(self):
        receipts = [
            receipt(1, "2026-12-01", "Uber", "112.00"),
            receipt(2, "2026-12-01", "Uber", "118.00"),
        ]
        txns = [
            txn(10, "2026-12-01", "UBER *TRIP", "118.00"),
            txn(11, "2026-12-01", "UBER *TRIP", "112.00"),
        ]
        assert matched(reconcile(receipts, txns, FX)) == {1: 11, 2: 10}

    def test_rejected_pair_is_never_proposed_again(self):
        receipts = [receipt(1, "2026-12-01", "EXITO", "50000")]
        txns = [txn(10, "2026-12-01", "EXITO", "50000")]
        result = reconcile(receipts, txns, FX, rejected=[(1, 10)])
        assert result.proposals == []
        assert result.unmatched_receipt_ids == [1]

    def test_confirmed_pair_is_locked(self):
        # Receipt 2 would fit transaction 10 too, but a human already gave it to receipt 1.
        receipts = [
            receipt(1, "2026-12-01", "EXITO", "50000"),
            receipt(2, "2026-12-01", "EXITO", "50000"),
        ]
        txns = [txn(10, "2026-12-01", "EXITO", "50000")]
        result = reconcile(receipts, txns, FX, confirmed=[(1, 10)])
        assert result.proposals == []
        assert result.unmatched_receipt_ids == [2]

    def test_receipt_missing_fields_is_unmatchable(self):
        r = replace(receipt(1, "2026-12-01", "EXITO", "50000"), total_minor=None)
        result = reconcile([r], [txn(10, "2026-12-01", "EXITO", "50000")], FX)
        assert result.unmatchable == {1: "missing extracted fields: total"}

    def test_exact_amount_with_unrelated_merchant_goes_to_review(self):
        # The money agrees, so a human should look, but it must never auto-match.
        r = receipt(1, "2026-12-01", "Droguería Cruz Verde", "38700", category="Health")
        t = txn(10, "2026-12-05", "EXITO", "38700")
        [proposal] = reconcile([r], [t], FX).proposals
        assert proposal.status == MatchStatus.NEEDS_REVIEW

    def test_weak_candidates_are_not_proposed(self):
        # Amount 2% off + unrelated merchant + 4-day lag = 0.57, below the review threshold.
        r = receipt(1, "2026-12-01", "Droguería Cruz Verde", "38700", category="Health")
        t = txn(10, "2026-12-05", "EXITO", "39474")
        result = reconcile([r], [t], FX)
        assert result.proposals == []
        assert result.unmatched_receipt_ids == [1]

    def test_status_follows_threshold_and_gates(self):
        receipts = [
            receipt(1, "2026-12-01", "EXITO", "50000"),
            receipt(2, "2026-12-01", "EXITO", "60000", confidence={"total": 0.3}),
        ]
        txns = [txn(10, "2026-12-01", "EXITO", "50000"), txn(11, "2026-12-01", "EXITO", "60000")]
        statuses = {p.receipt_id: p.status for p in reconcile(receipts, txns, FX).proposals}
        assert statuses == {1: MatchStatus.AUTO_MATCHED, 2: MatchStatus.NEEDS_REVIEW}


def test_receipt_deadline():
    as_of = D("2026-12-15")
    assert receipt_deadline(D("2026-12-08"), as_of, 7) == ReceiptDeadline.PENDING
    assert receipt_deadline(D("2026-12-07"), as_of, 7) == ReceiptDeadline.MISSING
