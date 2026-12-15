# Receipt Reconciler

Matches corporate-card transactions with employee receipts: an LLM extracts the
receipt data, and a deterministic, explainable engine decides the matches.

> Work in progress. Full documentation comes with the final version.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you):
  `curl -LsSf https://astral.sh/uv/install.sh | sh`

## Run

```bash
make setup   # install dependencies and load the demo data
make dev     # API on http://localhost:8000 (interactive docs at /docs)
make test
```

No API key is needed: without one the app runs in demo mode with cached extractions.
