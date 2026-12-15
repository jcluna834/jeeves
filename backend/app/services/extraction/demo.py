"""Demo-mode extractor: serves stored extractions of the sample receipts.

Lets anyone run the full app without an API key, keeps the demo deterministic
and costs nothing. Extractions are keyed by the SHA-256 of the file, so only the
exact sample files are recognized.
"""

import hashlib
import json
from pathlib import Path

from app.services.extraction.base import ExtractedReceipt, ExtractionError


def file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class DemoExtractor:
    name = "demo-cache"

    def __init__(self, cache_dir: Path):
        self._cache_dir = cache_dir

    def extract(self, content: bytes, media_type: str) -> ExtractedReceipt:
        path = self._cache_dir / f"{file_hash(content)}.json"
        if not path.exists():
            raise ExtractionError(
                "Demo mode only recognizes the sample receipts in data/sample_receipts. "
                "Set ANTHROPIC_API_KEY to extract your own receipts."
            )
        entry = json.loads(path.read_text(encoding="utf-8"))
        return ExtractedReceipt.model_validate(entry["extraction"])
