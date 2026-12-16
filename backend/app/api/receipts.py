import mimetypes
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session

from app.api.deps import get_extractor, get_session, get_session_factory
from app.config import Settings, get_settings
from app.models import Receipt, ReceiptStatus
from app.money import MoneyError, normalize_currency, to_minor
from app.schemas import ReceiptOut, ReceiptPatch, ReceiptReviewStatus, UploadResult
from app.services import views
from app.services.extraction import ReceiptExtractor
from app.services.reconciliation import (
    ReconciliationError,
    SessionFactory,
    ingest_receipt,
    process_receipts,
    update_receipt,
)

router = APIRouter(prefix="/api/receipts", tags=["receipts"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def ingest_files(
    files: list[tuple[str, bytes, str]],
    session: Session,
    settings: Settings,
    background: BackgroundTasks,
    session_factory: SessionFactory,
    extractor: ReceiptExtractor,
) -> UploadResult:
    """Store files now, extract and reconcile in the background."""
    created: list[Receipt] = []
    duplicates, rejected = 0, []
    for name, content, media_type in files:
        try:
            receipt, is_new = ingest_receipt(
                session, name, content, media_type, settings.upload_dir
            )
        except ReconciliationError as exc:
            rejected.append(f"{name}: {exc}")
            continue
        if is_new:
            created.append(receipt)
        else:
            duplicates += 1

    if created:
        ids = [r.id for r in created if r.id is not None]
        background.add_task(process_receipts, ids, session_factory, extractor, settings)

    snap = views.load_snapshot(session)
    return UploadResult(
        receipts=[views.receipt_out(snap.receipts[r.id], snap) for r in created if r.id],
        duplicates=duplicates,
        rejected=rejected,
    )


@router.post("", response_model=UploadResult, status_code=202)
def upload_receipts(
    files: Annotated[list[UploadFile], File(description="Receipt images or PDFs")],
    session: SessionDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    session_factory: Annotated[SessionFactory, Depends(get_session_factory)],
    extractor: Annotated[ReceiptExtractor, Depends(get_extractor)],
) -> UploadResult:
    payload = []
    for f in files:
        name = f.filename or "receipt"
        media_type = f.content_type
        if not media_type or media_type == "application/octet-stream":
            media_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        payload.append((name, f.file.read(), media_type))
    return ingest_files(payload, session, settings, background, session_factory, extractor)


@router.get("", response_model=list[ReceiptOut])
def list_receipts(session: SessionDep, status: ReceiptReviewStatus | None = None):
    snap = views.load_snapshot(session)
    out = [views.receipt_out(r, snap) for r in snap.receipts.values()]
    out.sort(key=lambda r: r.uploaded_at, reverse=True)
    return [r for r in out if status is None or r.status == status]


def _get(session: Session, receipt_id: int) -> Receipt:
    receipt = session.get(Receipt, receipt_id)
    if receipt is None:
        raise HTTPException(404, f"Receipt {receipt_id} not found.")
    return receipt


@router.get("/{receipt_id}", response_model=ReceiptOut)
def get_receipt(receipt_id: int, session: SessionDep):
    _get(session, receipt_id)
    snap = views.load_snapshot(session)
    return views.receipt_out(snap.receipts[receipt_id], snap)


@router.get("/{receipt_id}/file", response_class=FileResponse)
def get_receipt_file(receipt_id: int, session: SessionDep):
    receipt = _get(session, receipt_id)
    return FileResponse(Path(receipt.file_path), media_type=receipt.content_type)


@router.patch("/{receipt_id}", response_model=ReceiptOut)
def correct_receipt(
    receipt_id: int, patch: ReceiptPatch, session: SessionDep, settings: SettingsDep
):
    receipt = _get(session, receipt_id)
    sent = patch.model_dump(exclude_unset=True)
    try:
        currency = normalize_currency(sent["currency"]) if sent.get("currency") else None
        changes = {k: v for k, v in sent.items() if k in ("merchant", "purchase_date", "category")}
        if currency:
            changes["currency"] = currency
        if sent.get("total") is not None:
            changes["total_minor"] = to_minor(sent["total"], currency or receipt.currency or "COP")
    except MoneyError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not changes:
        raise HTTPException(422, "Nothing to update.")

    update_receipt(session, receipt_id, changes, settings)
    snap = views.load_snapshot(session)
    return views.receipt_out(snap.receipts[receipt_id], snap)


@router.post("/{receipt_id}/retry", response_model=ReceiptOut, status_code=202)
def retry_extraction(
    receipt_id: int,
    session: SessionDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    session_factory: Annotated[SessionFactory, Depends(get_session_factory)],
    extractor: Annotated[ReceiptExtractor, Depends(get_extractor)],
):
    receipt = _get(session, receipt_id)
    if receipt.status != ReceiptStatus.FAILED:
        raise HTTPException(409, "Only failed extractions can be retried.")
    receipt.status, receipt.error = ReceiptStatus.PROCESSING, None
    session.add(receipt)
    session.commit()
    background.add_task(process_receipts, [receipt_id], session_factory, extractor, settings)
    snap = views.load_snapshot(session)
    return views.receipt_out(snap.receipts[receipt_id], snap)
