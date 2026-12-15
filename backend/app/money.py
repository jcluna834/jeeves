"""Money helpers.

Amounts are stored as integers in minor units (cents) to avoid floating-point
errors; Decimal is used only at the edges (parsing input, rendering output).
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# ISO 4217 minor units for the currencies we handle.
MINOR_UNITS: dict[str, int] = {"MXN": 2, "USD": 2, "COP": 2, "EUR": 2}


class MoneyError(ValueError):
    pass


def normalize_currency(code: str) -> str:
    code = code.strip().upper()
    if code not in MINOR_UNITS:
        raise MoneyError(f"Unsupported currency: {code!r}")
    return code


def to_minor(amount: Decimal | str | int | float, currency: str) -> int:
    """Convert a major-unit amount (e.g. "1,249.50") to minor units (124950)."""
    if isinstance(amount, str):
        amount = amount.replace(",", "").replace("$", "").strip()
    try:
        value = Decimal(str(amount))
    except InvalidOperation as exc:
        raise MoneyError(f"Invalid amount: {amount!r}") from exc
    exponent = MINOR_UNITS[normalize_currency(currency)]
    return int((value * 10**exponent).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def from_minor(amount_minor: int, currency: str) -> Decimal:
    exponent = MINOR_UNITS[normalize_currency(currency)]
    return Decimal(amount_minor).scaleb(-exponent)


def format_money(amount_minor: int, currency: str) -> str:
    """Human-readable amount, e.g. 'MXN 1,249.00'."""
    exponent = MINOR_UNITS[normalize_currency(currency)]
    return f"{currency} {from_minor(amount_minor, currency):,.{exponent}f}"
