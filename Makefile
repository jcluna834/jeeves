.PHONY: setup check-tools dev dev-backend dev-frontend seed receipts demo-cache api-types test lint format

# Find uv even in a terminal opened before installing it (the installer puts it in
# ~/.local/bin and only updates PATH for new shells).
UV ?= $(shell command -v uv 2>/dev/null || ls $(HOME)/.local/bin/uv 2>/dev/null)

check-tools:
	@test -n "$(UV)" || { echo "uv is not installed. Install it with:"; \
		echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }
	@command -v npm >/dev/null || { echo "Node.js 20+ is required: https://nodejs.org/"; exit 1; }

setup: check-tools ## Install backend (and Python 3.12 if missing) and frontend deps, load demo data
	cd backend && $(UV) sync
	cd frontend && npm install --no-fund --no-audit
	$(MAKE) seed

dev: check-tools ## Run API + web app; open http://localhost:5173 (Ctrl-C stops both)
	$(MAKE) -j2 dev-backend dev-frontend

dev-backend:      ## Run the API on http://localhost:8000 (docs at /docs)
	cd backend && $(UV) run uvicorn app.main:app --reload --port 8000

dev-frontend:     ## Run the web app on http://localhost:5173 (proxies /api to :8000)
	cd frontend && npm run dev

seed:             ## Reset the database and load the demo transactions
	cd backend && $(UV) run python -m app.seed --reset

receipts:         ## Re-render the sample receipt images from the scenarios
	cd backend && $(UV) run python -m scripts.generate_sample_receipts

demo-cache:       ## Record real Claude extractions of the sample receipts (needs credentials)
	cd backend && $(UV) run python -m scripts.build_demo_cache --source claude

api-types:        ## Regenerate frontend types from the backend's OpenAPI schema
	cd backend && $(UV) run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))" > ../frontend/openapi.json
	cd frontend && npx --yes openapi-typescript@7 openapi.json -o src/api/schema.d.ts

test:
	cd backend && $(UV) run pytest -q
	cd frontend && npm run build

lint:
	cd backend && $(UV) run ruff check . && $(UV) run ruff format --check .
	cd frontend && npm run lint

format:
	cd backend && $(UV) run ruff check --fix . && $(UV) run ruff format .
