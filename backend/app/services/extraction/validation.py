"""Second line of defense after the LLM.

Structured outputs guarantee the *shape* of the answer; they cannot guarantee it
is *right*. Here we parse the values and run business sanity checks. Nothing is
silently "fixed": a failed check lowers the confidence of the field involved,
which in turn keeps the receipt out of auto-matching (see the matching gates).
"""

from dataclasses import dataclass, field
from datetime import date

from app.money import MoneyError, normalize_currency, to_minor
from app.services.extraction.base import ExtractedReceipt

LOW_CONFIDENCE = 0.3
ARITHMETIC_TOLERANCE = 0.01  # 1% of the total


@dataclass
class ValidatedReceipt:
    merchant: str | None
    purchase_date: date | None
    currency: str | None
    total_minor: int | None
    subtotal_minor: int | None
    tax_minor: int | None
    tip_minor: int | None
    category: str
    confidence: dict[str, float]
    warnings: list[str] = field(default_factory=list)


def validate_extraction(raw: ExtractedReceipt, today: date) -> ValidatedReceipt:
    confidence = {
        k: round(min(max(v, 0.0), 1.0), 2) for k, v in raw.confidence.model_dump().items()
    }
    warnings: list[str] = []

    def distrust(name: str, message: str) -> None:
        warnings.append(message)
        confidence[name] = min(confidence.get(name, 1.0), LOW_CONFIDENCE)

    if not raw.is_receipt:
        warnings.append("the document does not look like a receipt")
        confidence = dict.fromkeys(confidence, 0.0)

    # Currency
    currency: str | None = None
    if raw.currency:
        try:
            currency = normalize_currency(raw.currency)
        except MoneyError:
            distrust("currency", f"unsupported currency {raw.currency!r}")
    else:
        distrust("currency", "currency not found")

    # Date
    purchase_date: date | None = None
    if raw.purchase_date:
        try:
            purchase_date = date.fromisoformat(raw.purchase_date)
        except ValueError:
            distrust("purchase_date", f"unreadable date {raw.purchase_date!r}")
        else:
            if purchase_date > today:
                distrust("purchase_date", f"purchase date {purchase_date} is in the future")
    else:
        distrust("purchase_date", "purchase date not found")

    # Amounts (need a currency to know the minor units; base-currency-like 2 decimals otherwise)
    def amount(name: str, value: str | None) -> int | None:
        if value is None:
            return None
        try:
            return to_minor(value, currency or "COP")
        except MoneyError:
            warnings.append(f"unreadable {name} {value!r}")
            return None

    total = amount("total", raw.total)
    subtotal = amount("subtotal", raw.subtotal)
    tax = amount("tax", raw.tax)
    tip = amount("tip", raw.tip)

    if total is None:
        distrust("total", "total not found")
    elif total <= 0:
        distrust("total", "total is not a positive amount")
    elif subtotal is not None:
        expected = subtotal + (tax or 0) + (tip or 0)
        if abs(expected - total) > max(1, total * ARITHMETIC_TOLERANCE):
            distrust("total", "subtotal + tax + tip does not add up to the total")

    if not raw.merchant:
        distrust("merchant", "merchant not found")

    return ValidatedReceipt(
        merchant=raw.merchant.strip() if raw.merchant else None,
        purchase_date=purchase_date,
        currency=currency,
        total_minor=total if total and total > 0 else None,
        subtotal_minor=subtotal,
        tax_minor=tax,
        tip_minor=tip,
        category=raw.category,
        confidence=confidence,
        warnings=warnings,
    )
