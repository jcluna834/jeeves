"""Money helpers.

Amounts are stored as integers in minor units (cents) to avoid floating-point
errors; Decimal is used only at the edges (parsing input, rendering output).
"""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# ISO 4217 minor units for the currencies we handle.
MINOR_UNITS: dict[str, int] = {"COP": 2, "USD": 2, "MXN": 2, "EUR": 2}


# Currencies shown without decimals when the amount is whole.
WHOLE_UNIT_DISPLAY = {"COP"}


class MoneyError(ValueError):
    pass


def normalize_currency(code: str) -> str:
    code = code.strip().upper()
    if code not in MINOR_UNITS:
        raise MoneyError(f"Unsupported currency: {code!r}")
    return code


def parse_amount_text(text: str) -> str:
    """Normalize a printed amount to a plain decimal string.

    Colombia writes "$18.500" or "1.249.500,00" ("." groups thousands, "," is the
    decimal mark); US-style receipts write "1,249.50". Rules:
    - both separators present: the last one is the decimal mark;
    - one separator repeated ("1.249.500"): it groups thousands;
    - one separator followed by exactly 3 digits ("18.500", "1,249"): thousands,
      since none of the currencies we handle has 3 decimals;
    - otherwise it is the decimal mark ("356.80", "14,5").
    """
    text = text.replace("$", "").replace(" ", "").strip()
    for code in MINOR_UNITS:
        text = text.removeprefix(code).removesuffix(code)
    has_dot, has_comma = "." in text, "," in text
    if has_dot and has_comma:
        decimal_mark = "." if text.rfind(".") > text.rfind(",") else ","
        thousands = "," if decimal_mark == "." else "."
        return text.replace(thousands, "").replace(decimal_mark, ".")
    if has_dot or has_comma:
        sep = "." if has_dot else ","
        head, _, tail = text.rpartition(sep)
        if text.count(sep) > 1 or (len(tail) == 3 and head.lstrip("-") not in ("", "0")):
            return text.replace(sep, "")
        return f"{head}.{tail}"
    return text


def to_minor(amount: Decimal | str | int | float, currency: str) -> int:
    """Convert a major-unit amount (e.g. "$18.500" or "1,249.50") to minor units."""
    if isinstance(amount, str):
        amount = parse_amount_text(amount)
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
    """Human-readable amount, e.g. 'COP 18.500' or 'USD 21.00'.

    COP is stored with 2 minor units (ISO 4217) but cents are not used in
    practice, so whole pesos are shown the Colombian way, without decimals.
    """
    exponent = MINOR_UNITS[normalize_currency(currency)]
    value = from_minor(amount_minor, currency)
    if currency in WHOLE_UNIT_DISPLAY and value == value.to_integral_value():
        return f"{currency} {value:,.0f}".replace(",", ".")
    return f"{currency} {value:,.{exponent}f}"
