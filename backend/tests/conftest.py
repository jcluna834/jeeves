import os

# Tests must never touch the developer's database or call a paid API, whatever their
# .env says. Environment variables take precedence over .env in pydantic-settings.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["EXTRACTOR_MODE"] = "demo"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["AS_OF_DATE"] = "2026-12-15"  # the demo dataset is built around this date

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel, create_engine  # noqa: E402
from sqlmodel.pool import StaticPool  # noqa: E402

from app import models  # noqa: E402, F401  (register tables)
from app.api.deps import get_extractor, get_session, get_session_factory  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.extraction.demo import DemoExtractor  # noqa: E402


@pytest.fixture
def engine():
    """Fresh in-memory database per test, shared across connections."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture
def session(engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine, tmp_path) -> Iterator[TestClient]:
    settings = get_settings().model_copy(update={"upload_dir": tmp_path / "uploads"})

    def session_override() -> Iterator[Session]:
        with Session(engine) as s:
            yield s

    app.dependency_overrides = {
        get_session: session_override,
        get_session_factory: lambda: lambda: Session(engine),
        get_settings: lambda: settings,
        get_extractor: lambda: DemoExtractor(settings.demo_cache_dir),
    }
    # TestClient runs background tasks before returning the response, so uploads are
    # fully processed when the call returns.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides = {}
