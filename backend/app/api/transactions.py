from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session

from app.api.deps import get_session
from app.config import Settings, get_settings
from app.schemas import ImportResultOut, TransactionOut, TransactionStatus
from app.services import views
from app.services.reconciliation import run_reconciliation
from app.services.transactions_import import import_transactions_csv

router = APIRouter(prefix="/api/transactions", tags=["transactions"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    session: SessionDep, settings: SettingsDep, status: TransactionStatus | None = None
):
    snap = views.load_snapshot(session)
    out = [views.transaction_out(t, snap, settings) for t in snap.transactions.values()]
    out.sort(key=lambda t: (t.posted_date, t.external_id), reverse=True)
    return [t for t in out if status is None or t.status == status]


@router.post("/import", response_model=ImportResultOut)
def import_csv(
    file: Annotated[UploadFile, File(description="Card issuer CSV export")],
    session: SessionDep,
    settings: SettingsDep,
):
    try:
        content = file.file.read().decode("utf-8-sig")
        result = import_transactions_csv(session, content)
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(422, f"Could not read the CSV: {exc}") from exc
    if result.created:
        run_reconciliation(session, settings)
    return ImportResultOut(
        created=result.created,
        skipped_duplicates=result.skipped_duplicates,
        errors=result.errors,
    )
