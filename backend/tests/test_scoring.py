import pytest

from app.services.matching.scoring import amount_signal, date_signal, score_pair
from app.services.matching.types import MatchConfig
from tests.factories import fx_table, receipt, txn

CFG = MatchConfig()
FX = fx_table()


def amount(r, t):
    return amount_signal(r, t, FX, CFG)


class TestAmount:
    def test_exact(self):
        s = amount(receipt(1, "2026-12-01", "X", "100.00"), txn(1, "2026-12-01", "X", "100.00"))
        assert s.score == 1.0

    def test_one_cent_rounding_is_exact(self):
        s = amount(receipt(1, "2026-12-01", "X", "100.00"), txn(1, "2026-12-01", "X", "100.01"))
        assert s.score == 1.0

    def test_small_difference_decays(self):
        s = amount(receipt(1, "2026-12-01", "X", "100.00"), txn(1, "2026-12-01", "X", "102.00"))
        assert s.score == pytest.approx(0.92)

    def test_foreign_currency_within_fx_spread(self):
        # USD 96.00 * 19.12 = MXN 1,835.52; issuer charged 1.5% more.
        s = amount(
            receipt(1, "2026-12-01", "AWS", "96.00", currency="USD"),
            txn(1, "2026-12-02", "AWS", "1863.05"),
        )
        assert s.score == 0.95
        assert "FX spread" in s.reason

    def test_tip_on_a_meal_is_a_candidate(self):
        s = amount(
            receipt(1, "2026-12-04", "Rest", "850.00", category="Meals"),
            txn(1, "2026-12-04", "Rest", "977.50"),
        )
        assert s.score == CFG.tip_amount_score
        assert "tip" in s.reason

    @pytest.mark.parametrize(
        ("category", "tip"),
        [("Supplies", None), ("Meals", "50.00")],  # no tips on supplies; tip already itemized
    )
    def test_tip_band_does_not_apply(self, category, tip):
        r = receipt(1, "2026-12-04", "X", "850.00", category=category, tip=tip)
        assert amount(r, txn(1, "2026-12-04", "X", "977.50")) is None

    def test_too_different_is_filtered_out(self):
        assert (
            amount(receipt(1, "2026-12-01", "X", "100.00"), txn(1, "2026-12-01", "X", "80.00"))
            is None
        )


class TestDate:
    @pytest.mark.parametrize(
        ("posted", "expected"),
        [("2026-12-07", 1.0), ("2026-12-08", 0.85), ("2026-12-09", 0.7), ("2026-12-06", 0.7)],
    )
    def test_lag_scores(self, posted, expected):
        s = date_signal(receipt(1, "2026-12-07", "X", "1"), txn(1, posted, "X", "1"), CFG)
        assert s.score == pytest.approx(expected)

    @pytest.mark.parametrize("posted", ["2026-12-05", "2026-12-13"])
    def test_outside_window_is_filtered_out(self, posted):
        assert (
            date_signal(receipt(1, "2026-12-07", "X", "1"), txn(1, posted, "X", "1"), CFG) is None
        )


class TestGates:
    def test_perfect_pair_has_no_blockers(self):
        p = score_pair(
            receipt(1, "2026-12-10", "OXXO Insurgentes", "87.50"),
            txn(1, "2026-12-10", "OXXO INSURGENTES 1234", "87.50"),
            FX,
            CFG,
        )
        assert p.score == 1.0
        assert p.blockers == []

    def test_low_confidence_blocks_auto_match(self):
        p = score_pair(
            receipt(1, "2026-12-10", "OXXO", "87.50", confidence={"total": 0.4}),
            txn(1, "2026-12-10", "OXXO", "87.50"),
            FX,
            CFG,
        )
        assert p.score == 1.0
        assert p.blockers == ["low extraction confidence on total (40%)"]

    def test_amount_mismatch_blocks_auto_match(self):
        p = score_pair(
            receipt(1, "2026-12-04", "Los Arcos", "850.00", category="Meals"),
            txn(1, "2026-12-04", "LOS ARCOS", "977.50"),
            FX,
            CFG,
        )
        assert p.blockers == ["amounts do not agree closely enough to auto-approve"]
