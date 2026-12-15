import shutil
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlmodel import Session, delete

from app.api.deps import get_extractor, get_session, get_session_factory
from app.api.receipts import ingest_files
from app.config import Settings, get_settings
from app.models import Match, Receipt, Transaction
from app.schemas import AppConfig, Summary, UploadResult
from app.services import views
from app.services.extraction import ReceiptExtractor
from app.services.extraction.demo import DemoExtractor
from app.services.reconciliation import SessionFactory, run_reconciliation
from app.services.transactions_import import import_transactions_csv

router = APIRouter(prefix="/api", tags=["dashboard"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
ExtractorDep = Annotated[ReceiptExtractor, Depends(get_extractor)]


@router.get("/config", response_model=AppConfig)
def config(settings: SettingsDep, extractor: ExtractorDep):
    return AppConfig(
        extractor=extractor.name,
        demo_mode=isinstance(extractor, DemoExtractor),
        as_of_date=settings.effective_as_of,
        base_currency=settings.base_currency,
        auto_match_threshold=settings.auto_match_threshold,
        review_threshold=settings.review_threshold,
        missing_receipt_after_days=settings.missing_receipt_after_days,
    )


@router.get("/summary", response_model=Summary)
def get_summary(session: SessionDep, settings: SettingsDep):
    return views.summary(views.load_snapshot(session), settings)


@router.post("/reconcile", response_model=Summary)
def reconcile_now(session: SessionDep, settings: SettingsDep):
    run_reconciliation(session, settings)
    return views.summary(views.load_snapshot(session), settings)


@router.post("/demo/reset", response_model=Summary, tags=["demo"])
def reset_demo(session: SessionDep, settings: SettingsDep):
    """Wipe all data and reload the demo transactions (no receipts)."""
    for table in (Match, Receipt, Transaction):
        session.exec(delete(table))
    session.commit()
    shutil.rmtree(settings.upload_dir, ignore_errors=True)
    csv = (settings.seed_dir / "transactions.csv").read_text(encoding="utf-8")
    import_transactions_csv(session, csv)
    return views.summary(views.load_snapshot(session), settings)


@router.post("/demo/load-samples", response_model=UploadResult, status_code=202, tags=["demo"])
def load_sample_receipts(
    session: SessionDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    session_factory: Annotated[SessionFactory, Depends(get_session_factory)],
    extractor: ExtractorDep,
):
    """Upload the bundled sample receipts, as if an employee had sent them."""
    files = [
        (path.name, path.read_bytes(), "image/png")
        for path in sorted(settings.sample_receipts_dir.glob("*.png"))
    ]
    return ingest_files(files, session, settings, background, session_factory, extractor)
