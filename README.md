# Receipt Reconciler

Matches corporate-card charges with the receipts employees upload, so finance only
looks at the cases that actually need a person.

An LLM (Claude) reads each receipt image or PDF into structured data. A deterministic,
explainable engine then decides which card charge it belongs to, and either
reconciles it automatically or sends it to a review queue with the reasons.

- Write-up (problem, decisions, trade-offs, AI usage): [docs/WRITEUP.md](docs/WRITEUP.md)

## Why this problem

Every month, a company on corporate cards has hundreds of charges like
`BOLD*CAFE LUNA  COP 14.500` and a pile of receipt photos. Someone in finance pairs
them by hand: the statement says `TERPEL ES 4521` while the receipt says
*EDS Lomas del Valle*, a dinner was charged with a tip the receipt doesn't
show, a SaaS invoice is in USD and the charge in COP. Missing receipts are a tax
problem (in Colombia, a purchase without its factura electrónica is not deductible
and its IVA can't be claimed). This is the
day-to-day of a spend-management product like Jeeves.

## Run it

Requirements:

- [uv](https://docs.astral.sh/uv/), which also installs Python 3.12 for the project:
  `curl -LsSf https://astral.sh/uv/install.sh | sh`
- [Node.js](https://nodejs.org/) 20 or newer

```bash
make setup   # install backend + frontend dependencies, load the demo data
make dev     # web app on http://localhost:5173, API on http://localhost:8000
```

Open http://localhost:5173 and click **Load sample receipts**.

**No API key is needed.** Without credentials the app runs in *demo mode*: the 16
sample receipts in `data/sample_receipts/` replay stored extractions (looked up by
the file's SHA-256), so the whole flow works offline, for free and deterministically.

### Live mode (extract your own receipts with Claude)

Copy `backend/.env.example` to `backend/.env` and either set `ANTHROPIC_API_KEY`,
or run `ant auth login` once and set `EXTRACTOR_MODE=claude`. Restart `make dev`;
the header badge switches from *Demo mode* to *Live*.

`data/extra_receipts/` has five more receipts (PNG and PDF) that are **not** in the
demo cache, made for trying live extraction: four belong to charges that have no
receipt yet (one is a USD invoice) and one matches no charge at all. Photograph one
from the screen with a phone to try a real-world capture.

### Other commands

```bash
make test        # backend tests + frontend type-check and build
make lint        # ruff + oxlint
make seed        # reset the database to the demo transactions
make demo-cache  # re-record the demo extractions with real Claude calls (needs credentials)
make api-types   # regenerate the frontend's TypeScript types from the OpenAPI schema
```

The API is documented interactively at http://localhost:8000/docs.

## A two-minute tour

1. **Dashboard.** After loading the samples: 70% of spend reconciled, 12 charges
   matched automatically, 3 to review, 3 charges missing a receipt (older than 7
   days), 1 receipt with no charge. Click a matched charge to see why it matched.
2. **Review queue.** Each case shows the receipt image next to the charge, a score
   per signal with its reason, and what stopped auto-approval:
   - gas station receipt vs `TERPEL ES 4521`: amount and date agree, the name
     doesn't. Confirm it.
   - restaurant charged more than the receipt (unwritten tip). Confirm or reject;
     a rejected pair is never proposed again.
   - blurry receipt read with 45% confidence on the total. Use *Correct fields*,
     set the total to 35680, and it reconciles by itself.
3. **Receipts.** The pharmacy receipt has no charge (paid with a personal card).
   Assign it manually, or leave it for a reimbursement flow.

The reference date is pinned to 2026-12-15 (`AS_OF_DATE`) so the demo data always
produces the same result.

## How it works

```
 receipt (image/PDF) ──► extractor ──► validation ──► matching engine ──► matches
                         Claude or      business       score, gates,       auto / review
                         demo cache     rules          assignment          + reasons
 card charges (CSV) ─────────────────────────────────────────┘
                                                                   ▲
                                         human decisions ──────────┘ (confirm, reject,
                                                                      correct, assign)
```

**The LLM extracts, code decides.** Claude only turns a document into a typed
`ExtractedReceipt` (merchant, date, total, currency, tip, category, plus a
confidence per key field), enforced with structured outputs. Everything after that
is plain Python that can be unit tested and audited.

**Validation** ([validation.py](backend/app/services/extraction/validation.py))
checks the extraction against business rules (subtotal + tax + tip = total, date
not in the future, known currency). A failed check lowers that field's confidence
and adds a warning; it never silently "fixes" the data.

**Matching** ([services/matching/](backend/app/services/matching/)):

| Signal | Weight | Rule |
|---|---|---|
| Amount | 50% | exact match after FX conversion; tolerates the bank's FX spread (≤3%) and, only for meals and transport, an unwritten tip (≤25%) |
| Merchant | 30% | fuzzy similarity after normalization: strips processor prefixes (`BOLD*`, `WOMPI*`), legal suffixes (`S.A.S.`, `Ltda.`), store numbers, domains |
| Date | 20% | charges post on the purchase day or up to 5 days later, never earlier |

- Score ≥ 0.85 auto-matches; 0.60 to 0.85 goes to review; below that, no proposal.
- **Gates** block auto-approval regardless of score: amounts that don't really
  agree, or low extraction confidence (< 60%) on a key field. An exact amount with
  an unrelated merchant goes to review rather than being dropped.
- Receipts and charges are paired with the **Hungarian algorithm** (one receipt per
  charge, best total score), not greedily.
- **Human decisions win**: confirmed pairs are locked, rejected pairs are never
  proposed again, corrected fields get full confidence and re-run matching.

**Money** is stored as integer minor units (cents) and handled with `Decimal`;
never floats. The base currency is COP (`BASE_CURRENCY`, so another country is a
setting, not a rewrite); COP is shown without cents. Receipts print amounts the
Colombian way (`$18.500`, `1.249.500,50`) and the parser handles both that and US
style. FX uses a static USD→COP table for the demo (`data/seed/fx_rates.csv`).

**Statuses** (missing, needs review, orphan…) are derived when read, not stored, so
they can never go stale.

## Project layout

```
backend/                FastAPI + SQLModel (SQLite)
  app/api/              REST endpoints (receipts, transactions, matches, dashboard)
  app/services/
    extraction/         Claude extractor, demo extractor, validation
    matching/           normalize, scoring, assignment, engine (pure functions)
    reconciliation.py   orchestration: ingest → extract → match → human decisions
    views.py            derived statuses and summary
  scripts/              sample receipt generators, demo cache builder
  tests/                unit, golden-scenario and API tests
frontend/               React + TypeScript + Vite + Tailwind + TanStack Query
data/seed/              demo transactions, FX rates, the 16 receipt scenarios
data/sample_receipts/   receipts used by demo mode
data/demo_extractions/  stored extractions, keyed by file hash
data/extra_receipts/    receipts for trying live mode
```

## Tests

`make test` runs 118 backend tests without network access or a paid API:

- unit tests for money, FX, normalization, scoring and assignment;
- a **golden test** that reconciles the 16 designed receipt scenarios
  (`data/seed/receipt_scenarios.json`) and fails naming the case that changed;
- extraction tests with a fake Claude client (refusals, truncated output, bad JSON);
- API tests for the full workflow on an in-memory database.

## Limitations

Built for a 3-day challenge; deliberately out of scope:

- authentication, multiple companies and roles;
- a real card feed or bank integration (charges come from a CSV);
- factura electrónica validation against the DIAN;
- live FX rates;
- background jobs run in-process with a lock, so it assumes a single API process.

See [docs/WRITEUP.md](docs/WRITEUP.md) for what I'd do next.
