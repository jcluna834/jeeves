"""Global one-to-one assignment of receipts to transactions.

A receipt can pay for at most one charge and vice versa. Picking each
receipt's best candidate independently can assign two receipts to the same
charge (two Uber rides on the same day), and a greedy "best score first" pass
can leave a receipt unmatched when a slightly worse choice would explain both.
We solve it as a maximum-weight bipartite matching (Hungarian algorithm).
"""

from collections.abc import Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment

from app.services.matching.types import PairScore


def assign_one_to_one(candidates: Sequence[PairScore]) -> list[PairScore]:
    if not candidates:
        return []

    receipt_ids = sorted({c.receipt_id for c in candidates})
    txn_ids = sorted({c.transaction_id for c in candidates})
    row = {rid: i for i, rid in enumerate(receipt_ids)}
    col = {tid: j for j, tid in enumerate(txn_ids)}

    # Non-candidate cells weigh 0, so the solver never prefers them over a real pair;
    # they are dropped from the result below.
    weights = np.zeros((len(receipt_ids), len(txn_ids)))
    by_cell: dict[tuple[int, int], PairScore] = {}
    for c in candidates:
        cell = (row[c.receipt_id], col[c.transaction_id])
        weights[cell] = c.score
        by_cell[cell] = c

    rows, cols = linear_sum_assignment(weights, maximize=True)
    chosen = [by_cell[(r, c)] for r, c in zip(rows, cols, strict=True) if (r, c) in by_cell]
    return sorted(chosen, key=lambda p: p.receipt_id)
