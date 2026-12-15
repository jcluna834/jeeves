from decimal import Decimal

import pytest

from app.money import MoneyError, from_minor, to_minor


@pytest.mark.parametrize(
    ("amount", "expected"),
    [("1249.00", 124900), ("1,530.40", 153040), ("$87.5", 8750), ("0.005", 1), (96, 9600)],
)
def test_to_minor(amount, expected):
    assert to_minor(amount, "MXN") == expected


def test_from_minor_roundtrip():
    assert from_minor(to_minor("874.68", "USD"), "USD") == Decimal("874.68")


def test_rejects_unknown_currency_and_bad_amounts():
    with pytest.raises(MoneyError):
        to_minor("10", "XYZ")
    with pytest.raises(MoneyError):
        to_minor("ten", "MXN")
