"""Scoring of a single (receipt, transaction) pair.

Each signal returns a score in [0, 1] plus a human-readable reason, or None when
the pair is not a plausible candidate at all (a hard filter). The final score is
a weighted sum; separate "gates" decide whether a high score may be auto-matched.
"""

from dataclasses import dataclass

from app.money import format_money
from app.services.fx import FxRateUnavailable, FxTable
from app.services.matching.normalize import merchant_similarity
from app.services.matching.types import MatchConfig, PairScore, ReceiptRecord, TxnRecord

CONFIDENCE_FIELDS = ("total", "purchase_date", "merchant", "currency")


@dataclass(frozen=True)
class Signal:
    score: float
    reason: str


def amount_signal(
    receipt: ReceiptRecord, txn: TxnRecord, fx: FxTable, cfg: MatchConfig
) -> Signal | None:
    assert receipt.total_minor is not None and receipt.currency and receipt.purchase_date
    try:
        conv = fx.convert(
            receipt.total_minor, receipt.currency, txn.currency, receipt.purchase_date
        )
    except FxRateUnavailable:
        return None
    expected = conv.amount_minor
    if expected <= 0:
        return None

    diff = txn.amount_minor - expected
    rel = diff / expected
    foreign = receipt.currency != txn.currency
    fx_note = (
        f"{format_money(receipt.total_minor, receipt.currency)} ≈ "
        f"{format_money(expected, txn.currency)} at {conv.rate:.6g}; "
        if foreign
        else ""
    )
    diff_text = f"{format_money(abs(diff), txn.currency)} ({rel:+.1%})"

    if abs(diff) <= 1:  # allow one cent of rounding
        return Signal(
            1.0, f"{fx_note}amount matches ({format_money(txn.amount_minor, txn.currency)})"
        )
    if foreign and abs(rel) <= cfg.fx_spread_tolerance:
        return Signal(0.95, f"{fx_note}charge differs by {diff_text}, within typical FX spread")
    if abs(rel) <= cfg.amount_tolerance:
        return Signal(round(1 - abs(rel) * 4, 4), f"{fx_note}amount differs by {diff_text}")

    tip_eligible = (
        rel > 0
        and rel <= cfg.tip_tolerance
        and receipt.tip_minor is None
        and (receipt.category or "").lower() in cfg.tip_categories
    )
    if tip_eligible:
        return Signal(
            cfg.tip_amount_score,
            f"{fx_note}charge is {diff_text} higher than the receipt: possible tip added later",
        )
    return None


def date_signal(receipt: ReceiptRecord, txn: TxnRecord, cfg: MatchConfig) -> Signal | None:
    assert receipt.purchase_date is not None
    lag = (txn.posted_date - receipt.purchase_date).days
    if not cfg.min_posting_lag_days <= lag <= cfg.max_posting_lag_days:
        return None
    if lag == 0:
        return Signal(1.0, "same day")
    if lag < 0:
        return Signal(0.7, f"charge posted {-lag} day(s) before the receipt date (timezone?)")
    return Signal(max(0.25, 1 - 0.15 * lag), f"charge posted {lag} day(s) after purchase")


def merchant_signal(receipt: ReceiptRecord, txn: TxnRecord) -> Signal:
    similarity = merchant_similarity(receipt.merchant or "", txn.merchant)
    return Signal(
        round(similarity, 4),
        f'merchant "{receipt.merchant}" vs "{txn.merchant}": {similarity:.0%} similar',
    )


def score_pair(
    receipt: ReceiptRecord, txn: TxnRecord, fx: FxTable, cfg: MatchConfig
) -> PairScore | None:
    amount = amount_signal(receipt, txn, fx, cfg)
    if amount is None:
        return None
    when = date_signal(receipt, txn, cfg)
    if when is None:
        return None
    merchant = merchant_signal(receipt, txn)

    score = (
        cfg.weight_amount * amount.score
        + cfg.weight_merchant * merchant.score
        + cfg.weight_date * when.score
    )

    blockers: list[str] = []
    if amount.score < cfg.min_amount_score_for_auto:
        blockers.append("amounts do not agree closely enough to auto-approve")
    for name in CONFIDENCE_FIELDS:
        confidence = receipt.confidence.get(name)
        if confidence is not None and confidence < cfg.min_field_confidence:
            blockers.append(f"low extraction confidence on {name} ({confidence:.0%})")

    return PairScore(
        receipt_id=receipt.id,
        transaction_id=txn.id,
        score=round(score, 4),
        breakdown={"amount": amount.score, "merchant": merchant.score, "date": when.score},
        reasons=[
            f"Amount: {amount.reason}",
            f"Date: {when.reason}",
            f"Merchant: {merchant.reason}",
        ],
        blockers=blockers,
    )
