from functools import lru_cache

from sqlmodel import Session

from app.config import get_settings
from app.db import engine
from app.db import get_session as get_session  # re-exported for routers
from app.services.extraction import ReceiptExtractor, build_extractor
from app.services.reconciliation import SessionFactory


def get_session_factory() -> SessionFactory:
    """Background tasks outlive the request, so they open their own sessions."""
    return lambda: Session(engine)


@lru_cache
def _extractor() -> ReceiptExtractor:
    return build_extractor(get_settings())


def get_extractor() -> ReceiptExtractor:
    return _extractor()
