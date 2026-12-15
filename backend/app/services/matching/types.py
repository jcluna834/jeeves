"""Plain data types for the matching engine.

The engine works on these records instead of the ORM models, so it is pure
(no database, no network) and trivially unit-testable.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from app.models import MatchStatus


@dataclass(frozen=True)
class TxnRecord:
    id: int
    posted_date: date
    merchant: str
    amount_minor: int
    currency: str


@dataclass(frozen=True)
class ReceiptRecord:
    id: int
    purchase_date: date | None
    merchant: str | None
    total_minor: int | None
    currency: str | None
    category: str | None = None
    tip_minor: int | None = None
    # Per-field extraction confidence; keys: merchant, purchase_date, total, currency
    confidence: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class MatchConfig:
    # Weights of each signal in the final score (sum to 1).
    weight_amount: float = 0.5
    weight_merchant: float = 0.3
    weight_date: float = 0.2

    # Score thresholds.
    auto_match_threshold: float = 0.85
    review_threshold: float = 0.60

    # Gates: conditions that must hold to auto-match, regardless of the score.
    min_amount_score_for_auto: float = 0.9
    min_field_confidence: float = 0.6

    # Amount tolerances, relative to the receipt total (converted to the charge currency).
    amount_tolerance: float = 0.05  # generic small differences (rounding, misreads)
    fx_spread_tolerance: float = 0.03  # issuer FX markup on foreign-currency purchases
    tip_tolerance: float = 0.25  # charge may exceed receipt by a tip
    tip_amount_score: float = 0.6
    tip_categories: frozenset[str] = frozenset({"meals", "transport"})

    # Charges post on or after the purchase date; -1 allows for timezone differences.
    min_posting_lag_days: int = -1
    max_posting_lag_days: int = 5


@dataclass(frozen=True)
class PairScore:
    receipt_id: int
    transaction_id: int
    score: float
    breakdown: dict[str, float]
    reasons: list[str]
    # Why this pair cannot be auto-matched even with a high score (empty = no objection).
    blockers: list[str]


@dataclass(frozen=True)
class Proposal:
    receipt_id: int
    transaction_id: int
    score: float
    breakdown: dict[str, float]
    reasons: list[str]
    blockers: list[str]
    status: MatchStatus  # AUTO_MATCHED or NEEDS_REVIEW


@dataclass
class ReconcileResult:
    proposals: list[Proposal]
    unmatched_receipt_ids: list[int]  # extracted fine, but no charge fits ("orphans")
    unmatchable: dict[int, str]  # receipt id -> why it could not be evaluated
