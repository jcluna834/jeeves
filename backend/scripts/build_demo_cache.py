"""Build the demo-mode extraction cache (data/demo_extractions/).

  --source scenarios  (default) write the extractions declared in receipt_scenarios.json.
                      Needs no API key; used until real extractions are recorded.
  --source claude     extract every sample image with Claude, store the real outputs
                      and print how they compare with the scenarios.

Usage (from backend/): uv run python -m scripts.build_demo_cache [--source claude]
"""

import argparse
import json

from app.config import REPO_DIR, ExtractorMode, get_settings
from app.services.extraction import build_extractor
from app.services.extraction.base import ExtractedReceipt
from app.services.extraction.demo import file_hash

SAMPLES_DIR = REPO_DIR / "data" / "sample_receipts"
DEFAULT_CONFIDENCE = 0.95
COMPARED = ("merchant", "purchase_date", "currency", "total", "tip")


def from_scenario(ext: dict) -> ExtractedReceipt:
    confidence = dict.fromkeys(
        ("merchant", "purchase_date", "total", "currency"), DEFAULT_CONFIDENCE
    )
    confidence.update(ext.get("confidence", {}))
    return ExtractedReceipt.model_validate(
        {
            "is_receipt": True,
            **{k: ext.get(k) for k in ("merchant", "purchase_date", "currency", "total")},
            **{k: ext.get(k) for k in ("subtotal", "tax", "tip", "category")},
            "confidence": confidence,
            "notes": None,
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["scenarios", "claude"], default="scenarios")
    source = parser.parse_args().source

    settings = get_settings()
    scenarios = {
        s["id"]: s
        for s in json.loads((settings.seed_dir / "receipt_scenarios.json").read_text())["receipts"]
    }
    extractor = None
    if source == "claude":
        extractor = build_extractor(
            settings.model_copy(update={"extractor_mode": ExtractorMode.CLAUDE})
        )

    out_dir = settings.demo_cache_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.json"):
        old.unlink()

    for image in sorted(SAMPLES_DIR.glob("R*.png")):
        scenario = scenarios[image.name.split("-")[0]]
        content = image.read_bytes()
        if extractor is None:
            extraction, label = from_scenario(scenario["extraction"]), "scenario"
        else:
            extraction, label = extractor.extract(content, "image/png"), extractor.name
            diffs = [
                f"{k}: {getattr(extraction, k)!r} (scenario {scenario['extraction'].get(k)!r})"
                for k in COMPARED
                if str(getattr(extraction, k)) != str(scenario["extraction"].get(k))
            ]
            print(f"{image.name}: " + ("matches scenario" if not diffs else "; ".join(diffs)))

        entry = {
            "file": image.name,
            "scenario": scenario["id"],
            "source": label,
            "extraction": extraction.model_dump(),
        }
        path = out_dir / f"{file_hash(content)}.json"
        path.write_text(json.dumps(entry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Wrote {len(list(out_dir.glob('*.json')))} cached extractions to {out_dir}")


if __name__ == "__main__":
    main()
