"""Foreign-exchange rates.

For the demo the rates come from a static CSV (data/seed/fx_rates.csv). In
production this would be the issuer's own conversion rate or a market-data feed;
the rest of the code only depends on `FxTable.convert`.
"""

import csv
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.money import from_minor, normalize_currency, to_minor


class FxRateUnavailable(LookupError):
    pass


@dataclass(frozen=True)
class Conversion:
    amount_minor: int
    rate: Decimal
    rate_date: date | None  # None when no conversion was needed


class FxTable:
    def __init__(self, rates: dict[tuple[str, str], dict[date, Decimal]]):
        # Sorted (date, rate) series per currency pair, for "latest on or before" lookups.
        self._series = {pair: sorted(by_date.items()) for pair, by_date in rates.items() if by_date}

    @classmethod
    def from_csv(cls, path: Path) -> "FxTable":
        rates: dict[tuple[str, str], dict[date, Decimal]] = {}
        with path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                pair = (normalize_currency(row["base"]), normalize_currency(row["quote"]))
                rates.setdefault(pair, {})[date.fromisoformat(row["date"])] = Decimal(row["rate"])
        return cls(rates)

    def rate(self, base: str, quote: str, on: date) -> tuple[Decimal, date]:
        """Rate to convert 1 `base` into `quote`, using the latest rate on or before `on`.

        Weekends and holidays therefore use the previous business day's rate.
        Inverse pairs are derived automatically (MXN->USD = 1 / USD->MXN).
        """
        if (base, quote) in self._series:
            rate_date, rate = self._latest(self._series[(base, quote)], on, base, quote)
            return rate, rate_date
        if (quote, base) in self._series:
            rate_date, rate = self._latest(self._series[(quote, base)], on, base, quote)
            return Decimal(1) / rate, rate_date
        raise FxRateUnavailable(f"No FX rates for {base}->{quote}")

    def convert(self, amount_minor: int, from_ccy: str, to_ccy: str, on: date) -> Conversion:
        if from_ccy == to_ccy:
            return Conversion(amount_minor, Decimal(1), None)
        rate, rate_date = self.rate(from_ccy, to_ccy, on)
        converted = to_minor(from_minor(amount_minor, from_ccy) * rate, to_ccy)
        return Conversion(converted, rate, rate_date)

    @staticmethod
    def _latest(
        series: list[tuple[date, Decimal]], on: date, base: str, quote: str
    ) -> tuple[date, Decimal]:
        idx = bisect_right(series, on, key=lambda item: item[0])
        if idx == 0:
            raise FxRateUnavailable(f"No {base}->{quote} rate on or before {on}")
        return series[idx - 1]
