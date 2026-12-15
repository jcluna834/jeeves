.PHONY: setup dev dev-backend seed receipts demo-cache test lint format

UV ?= uv

setup:            ## Install backend deps (and Python 3.12 if missing), then load seed data
	cd backend && $(UV) sync
	$(MAKE) seed

dev: dev-backend  ## Run the app (frontend is added in a later phase)

dev-backend:      ## Run the API on http://localhost:8000 (docs at /docs)
	cd backend && $(UV) run uvicorn app.main:app --reload --port 8000

seed:             ## Reset the database and load the demo transactions
	cd backend && $(UV) run python -m app.seed --reset

receipts:         ## Re-render the sample receipt images from the scenarios
	cd backend && $(UV) run python -m scripts.generate_sample_receipts

demo-cache:       ## Record real Claude extractions of the sample receipts (needs credentials)
	cd backend && $(UV) run python -m scripts.build_demo_cache --source claude

test:
	cd backend && $(UV) run pytest -q

lint:
	cd backend && $(UV) run ruff check . && $(UV) run ruff format --check .

format:
	cd backend && $(UV) run ruff check --fix . && $(UV) run ruff format .
