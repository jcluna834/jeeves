from datetime import date
from types import SimpleNamespace

import pytest

from app.config import REPO_DIR, ExtractorMode, get_settings
from app.models import MatchStatus
from app.services.extraction import build_extractor
from app.services.extraction.base import ExtractedReceipt, ExtractionError
from app.services.extraction.claude import ClaudeExtractor
from app.services.extraction.demo import DemoExtractor
from app.services.extraction.validation import LOW_CONFIDENCE, validate_extraction
from app.services.fx import FxTable
from app.services.matching.engine import reconcile
from app.services.matching.types import ReceiptRecord
from tests.test_scenarios import RECEIPTS, TXN_EXTERNAL_ID, TXNS

TODAY = date(2026, 12, 15)
SAMPLES = sorted((REPO_DIR / "data" / "sample_receipts").glob("R*.png"))


def extracted(**overrides) -> ExtractedReceipt:
    data = {
        "is_receipt": True,
        "merchant": "EXITO",
        "purchase_date": "2026-12-10",
        "currency": "COP",
        "total": "116.00",
        "subtotal": "100.00",
        "tax": "16.00",
        "tip": None,
        "category": "Supplies",
        "confidence": {"merchant": 0.9, "purchase_date": 0.9, "total": 0.9, "currency": 0.9},
        "notes": None,
    }
    return ExtractedReceipt.model_validate(data | overrides)


class TestValidation:
    def test_clean_receipt(self):
        v = validate_extraction(extracted(), TODAY)
        assert (v.total_minor, v.subtotal_minor, v.tax_minor) == (11600, 10000, 1600)
        assert v.purchase_date == date(2026, 12, 10)
        assert v.warnings == []
        assert v.confidence["total"] == 0.9

    def test_amounts_that_do_not_add_up_lower_total_confidence(self):
        v = validate_extraction(extracted(total="150.00"), TODAY)
        assert v.confidence["total"] == LOW_CONFIDENCE
        assert "does not add up" in v.warnings[0]

    def test_future_date_is_distrusted(self):
        v = validate_extraction(extracted(purchase_date="2027-01-10"), TODAY)
        assert v.confidence["purchase_date"] == LOW_CONFIDENCE

    @pytest.mark.parametrize(
        ("field", "value"),
        [("purchase_date", "10/12/2026"), ("currency", "PESOS"), ("total", None)],
    )
    def test_unusable_fields_become_null_and_low_confidence(self, field, value):
        v = validate_extraction(extracted(**{field: value}), TODAY)
        target = {"purchase_date": v.purchase_date, "currency": v.currency, "total": v.total_minor}
        assert target[field] is None
        assert v.confidence[field] == LOW_CONFIDENCE

    def test_not_a_receipt_zeroes_confidence(self):
        v = validate_extraction(extracted(is_receipt=False), TODAY)
        assert set(v.confidence.values()) == {0.0}


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.calls: list[dict] = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def fake_client(stop_reason="end_turn", parsed=None):
    messages = FakeMessages(SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed))
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


class TestClaudeExtractor:
    def test_sends_image_with_schema_and_fallback(self):
        client, messages = fake_client(parsed=extracted())
        result = ClaudeExtractor("claude-opus-5-5", client).extract(b"png-bytes", "image/png")

        assert result.merchant == "EXITO"
        call = messages.calls[0]
        assert call["model"] == "claude-opus-5-5"
        assert call["output_format"] is ExtractedReceipt
        assert call["fallbacks"] == "default"
        assert call["messages"][0]["content"][0]["type"] == "image"

    def test_pdf_is_sent_as_document(self):
        client, messages = fake_client(parsed=extracted())
        ClaudeExtractor("m", client).extract(b"%PDF", "application/pdf")
        assert messages.calls[0]["messages"][0]["content"][0]["type"] == "document"

    @pytest.mark.parametrize(
        ("stop_reason", "parsed", "message"),
        [
            ("refusal", None, "declined"),
            ("max_tokens", None, "cut off"),
            ("end_turn", None, "valid"),
        ],
    )
    def test_unusable_responses_raise(self, stop_reason, parsed, message):
        client, _ = fake_client(stop_reason, parsed)
        with pytest.raises(ExtractionError, match=message):
            ClaudeExtractor("m", client).extract(b"x", "image/png")

    def test_rejects_unsupported_file_types(self):
        client, messages = fake_client(parsed=extracted())
        with pytest.raises(ExtractionError, match="Unsupported"):
            ClaudeExtractor("m", client).extract(b"x", "text/plain")
        assert messages.calls == []


class TestDemoMode:
    def test_unknown_file_is_rejected_with_a_helpful_message(self):
        with pytest.raises(ExtractionError, match="ANTHROPIC_API_KEY"):
            DemoExtractor(get_settings().demo_cache_dir).extract(b"my own receipt", "image/png")

    @pytest.mark.parametrize(
        ("mode", "key", "expected"),
        [
            (ExtractorMode.AUTO, None, "demo-cache"),
            (ExtractorMode.AUTO, "sk-test", "claude:claude-opus-5-5"),
            (ExtractorMode.DEMO, "sk-test", "demo-cache"),
        ],
    )
    def test_build_extractor(self, mode, key, expected):
        settings = get_settings().model_copy(
            update={"extractor_mode": mode, "anthropic_api_key": key}
        )
        assert build_extractor(settings).name == expected

    def test_every_sample_image_reconciles_as_designed(self):
        """End to end: image -> demo extractor -> validation -> matching engine."""
        assert len(SAMPLES) == len(RECEIPTS)
        extractor = DemoExtractor(get_settings().demo_cache_dir)
        index_by_id = {s["id"]: i for i, s in RECEIPTS.items()}

        records = []
        for path in SAMPLES:
            v = validate_extraction(extractor.extract(path.read_bytes(), "image/png"), TODAY)
            records.append(
                ReceiptRecord(
                    id=index_by_id[path.name.split("-")[0]],
                    purchase_date=v.purchase_date,
                    merchant=v.merchant,
                    total_minor=v.total_minor,
                    currency=v.currency,
                    category=v.category,
                    tip_minor=v.tip_minor,
                    confidence=v.confidence,
                )
            )

        fx = FxTable.from_csv(get_settings().seed_dir / "fx_rates.csv")
        result = reconcile(records, TXNS.values(), fx)
        got = {
            p.receipt_id: (TXN_EXTERNAL_ID[p.transaction_id], p.status) for p in result.proposals
        }
        for index, scenario in RECEIPTS.items():
            expected = scenario["expected"]
            if expected["outcome"] == "orphan":
                assert index in result.unmatched_receipt_ids, scenario["id"]
            else:
                status = MatchStatus(expected["outcome"])
                assert got[index] == (expected["transaction"], status), scenario["id"]
