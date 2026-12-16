from decimal import Decimal

import pytest

from app.config import get_settings
from app.services.fx import FxRateUnavailable, FxTable
from tests.factories import D, fx_table


def test_same_currency_is_identity():
    conv = fx_table().convert(12345, "COP", "COP", D("2026-12-01"))
    assert (conv.amount_minor, conv.rate, conv.rate_date) == (12345, Decimal(1), None)


def test_direct_conversion():
    conv = fx_table().convert(9600, "USD", "COP", D("2026-12-01"))  # 96.00 * 3,962
    assert conv.amount_minor == 38035200


def test_weekend_uses_previous_business_day():
    conv = fx_table().convert(100, "USD", "COP", D("2026-12-06"))  # Sunday
    assert conv.rate_date == D("2026-12-04")


def test_inverse_pair_is_derived():
    conv = fx_table().convert(396200, "COP", "USD", D("2026-12-01"))  # 3,962 COP = 1 USD
    assert conv.amount_minor == 100


def test_unavailable_rates_raise():
    with pytest.raises(FxRateUnavailable):
        fx_table().convert(100, "USD", "COP", D("2026-11-30"))  # before first rate
    with pytest.raises(FxRateUnavailable):
        fx_table().convert(100, "EUR", "COP", D("2026-12-01"))  # unknown pair


def test_loads_seed_csv():
    fx = FxTable.from_csv(get_settings().seed_dir / "fx_rates.csv")
    assert fx.rate("USD", "COP", D("2026-12-15")) == (Decimal("3970"), D("2026-12-15"))
