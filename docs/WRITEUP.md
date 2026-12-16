# Receipt Reconciler: write-up

## The problem

Companies on corporate cards close every month by pairing hundreds of charges with
receipt photos. It's manual and error-prone because the two sides rarely look alike:
the statement says `TERPEL ES 4521` and the receipt *EDS Lomas del Valle*; a
dinner is charged with a tip the receipt doesn't show; a SaaS invoice is in USD and
the charge in COP. In Colombia a purchase without its factura electrónica is not
deductible and its IVA can't be claimed, so the gaps cost real money. I picked it because it is the core of a spend-management
product like Jeeves, and a good fit for AI as long as the AI doesn't make the financial
decision.

## Approach

**The LLM extracts, code decides.** Claude (vision + structured outputs) turns a
receipt image or PDF into a typed record with a confidence per key field. Everything
after that is deterministic Python: validation, scoring, assignment and statuses.
Each match carries a score per signal (amount 50%, merchant 30%, date 20%) with a
plain-language reason, and the UI is built around a review queue rather than a list
of results.

## Key decisions and trade-offs

- **Deterministic matching over asking the LLM "do these match?"** It is testable,
  free, instant and auditable, which matters for money. The cost is hand-tuned rules
  (merchant normalization, tolerances) that a model would handle more flexibly; I
  accepted that and made every rule visible in the score breakdown.
- **Precision over automation.** Gates block auto-approval when amounts don't really
  agree or the extraction is unsure (e.g. a blurry total read at 45% confidence),
  even with a high score. An exact amount with an unknown merchant goes to review
  instead of being discarded: a person looking at it is cheaper than a lost match.
- **Global assignment (Hungarian algorithm)** instead of greedy matching, so two
  similar receipts (two Ubers the same day) don't steal each other's charge.
- **Human decisions are sticky.** Confirmed pairs are locked, rejected pairs are never
  proposed again, corrected fields get full confidence and re-run matching.
- **Demo mode.** Reviewers shouldn't need an API key: sample receipts replay stored
  extractions keyed by file hash. It also makes the demo and the tests deterministic.
  Live mode turns on with a key.
- **Scope cuts:** no auth or multi-tenancy, charges from a CSV instead of a card
  feed, SQLite and in-process background tasks (single process), no factura electrónica validation. Built for Colombia (COP, IVA/INC, local
  number formats), but the base currency is a setting.

## How I used AI tools

I built it with **Claude Code** as a pair programmer. I chose the problem and the
architecture, then worked phase by phase (data model, matching engine, extraction,
API, UI), reviewing each phase before committing it. Claude Code was most useful for
scaffolding, the 118 tests and the UI; I made it write the matching engine against a
**golden test of 16 designed scenarios** first (tip, USD + spread, posting lag,
processor prefixes, blurry receipt, orphan…), so every later change was checked
against the expected outcomes rather than against "looks right". It also drove the app in
a browser to verify each flow. In the product, **Claude Opus 5.5** does the extraction, with
schema-enforced output and handling for refusals and truncated responses.

## What I'd do next

1. **Learn from corrections:** turn confirmed pairs into merchant aliases per company
   (`TERPEL ES 4521` = *EDS Lomas del Valle*).
2. **Close the loop with employees:** notify on missing receipts (Slack/WhatsApp/email)
   and let them reply with a photo.
3. **Real integrations:** card-transaction feed and live FX, factura electrónica
   validation with the DIAN, export to the accounting system.
4. **Production hardening:** auth and roles, Postgres, a job queue, an audit log of
   every decision, and an evaluation set of real receipts to measure extraction
   accuracy per field before tuning thresholds.
5. **Policy checks** on the same pipeline (weekend meals, alcohol, category limits).
