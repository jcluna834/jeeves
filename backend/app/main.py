from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import dashboard, matches, receipts, transactions
from app.config import get_settings
from app.db import create_db_and_tables
from app.services.reconciliation import NotFound, ReconciliationError


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    get_settings().upload_dir.mkdir(parents=True, exist_ok=True)
    yield


settings = get_settings()
app = FastAPI(
    title="Receipt Reconciler",
    version="0.1.0",
    description="Matches corporate-card transactions with employee receipts.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ReconciliationError)
def handle_domain_error(_: Request, exc: ReconciliationError) -> JSONResponse:
    status = 404 if isinstance(exc, NotFound) else 409
    return JSONResponse(status_code=status, content={"detail": str(exc)})


for module in (dashboard, transactions, receipts, matches):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
