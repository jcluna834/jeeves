# Receipt Reconciler

Matches corporate-card transactions with employee receipts: an LLM extracts the
receipt data, and a deterministic, explainable engine decides the matches.

> Work in progress. Full documentation comes with the final version.

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you):
  `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [Node.js](https://nodejs.org/) 20 or newer

## Run

```bash
make setup   # install dependencies and load the demo data
make dev     # web app on http://localhost:5173, API on http://localhost:8000
make test
```

Open http://localhost:5173 and click **Load sample receipts**.

No API key is needed: without one the app runs in demo mode with cached extractions.

### Try the API directly

Open http://localhost:8000/docs and run, in order:

1. `POST /api/demo/reset`: loads 22 demo card transactions.
2. `POST /api/demo/load-samples`: uploads the 16 sample receipts in `data/sample_receipts/`.
3. `GET /api/summary`: what got reconciled.
4. `GET /api/matches?status=needs_review`: the review queue, with reasons.
5. `POST /api/matches/{id}/confirm` or `/reject`, `PATCH /api/receipts/{id}` to fix a field.
