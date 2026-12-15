from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.api.deps import get_session
from app.config import Settings, get_settings
from app.models import MatchStatus
from app.schemas import ManualMatchIn, MatchOut
from app.services import views
from app.services.reconciliation import assign_manually, confirm_match, reject_match

router = APIRouter(prefix="/api/matches", tags=["matches"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _out(session: Session, match_id: int, settings: Settings) -> MatchOut:
    snap = views.load_snapshot(session)
    if match_id not in snap.matches:
        raise HTTPException(404, f"Match {match_id} not found.")
    return views.match_out(snap.matches[match_id], snap, settings)


@router.get("", response_model=list[MatchOut])
def list_matches(session: SessionDep, settings: SettingsDep, status: MatchStatus | None = None):
    """Review queue: `?status=needs_review`, lowest score first."""
    snap = views.load_snapshot(session)
    selected = [m for m in snap.matches.values() if status is None or m.status == status]
    selected.sort(key=lambda m: (m.score, m.id or 0))
    return [views.match_out(m, snap, settings) for m in selected]


@router.get("/{match_id}", response_model=MatchOut)
def get_match(match_id: int, session: SessionDep, settings: SettingsDep):
    return _out(session, match_id, settings)


@router.post("/{match_id}/confirm", response_model=MatchOut)
def confirm(match_id: int, session: SessionDep, settings: SettingsDep):
    confirm_match(session, match_id)
    return _out(session, match_id, settings)


@router.post("/{match_id}/reject", response_model=MatchOut)
def reject(match_id: int, session: SessionDep, settings: SettingsDep):
    reject_match(session, match_id, settings)
    return _out(session, match_id, settings)


@router.post("", response_model=MatchOut, status_code=201)
def assign(body: ManualMatchIn, session: SessionDep, settings: SettingsDep):
    match = assign_manually(session, body.receipt_id, body.transaction_id, settings)
    assert match.id is not None
    return _out(session, match.id, settings)
