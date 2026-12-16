from decimal import Decimal

import pytest

from app.money import MoneyError, format_money, from_minor, to_minor


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("1249.00", 124900),
        ("1,530.40", 153040),
        ("$87.5", 8750),
        ("0.005", 1),
        (96, 9600),
        # Colombian receipts: "." groups thousands, "," is the decimal mark.
        ("$18.500", 1850000),
        ("1.249.500", 124950000),
        ("1.249.500,50", 124950050),
        ("COP 9.800", 980000),
        ("14,5", 1450),
    ],
)
def test_to_minor(amount, expected):
    assert to_minor(amount, "COP") == expected


def test_from_minor_roundtrip():
    assert from_minor(to_minor("874.68", "USD"), "USD") == Decimal("874.68")


def test_rejects_unknown_currency_and_bad_amounts():
    with pytest.raises(MoneyError):
        to_minor("10", "XYZ")
    with pytest.raises(MoneyError):
        to_minor("ten", "COP")


def test_format_money_writes_pesos_the_colombian_way():
    assert format_money(1850000, "COP") == "COP 18.500"
    assert format_money(1850050, "COP") == "COP 18,500.50"
    assert format_money(2100, "USD") == "USD 21.00"
