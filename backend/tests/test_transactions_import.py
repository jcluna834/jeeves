from datetime import date

import pytest
from sqlmodel import select

from app.config import get_settings
from app.models import Transaction
from app.services.transactions_import import import_transactions_csv

HEADER = "external_id,posted_date,merchant,amount,currency,cardholder,category\n"


def test_imports_seed_file(session):
    content = (get_settings().seed_dir / "transactions.csv").read_text(encoding="utf-8")
    result = import_transactions_csv(session, content)

    assert result.errors == []
    assert result.created == 22
    txn = session.exec(select(Transaction).where(Transaction.external_id == "TXN-0007")).one()
    assert txn.amount_minor == 38605700
    assert txn.posted_date == date(2026, 12, 2)


def test_import_is_idempotent(session):
    content = HEADER + "T-1,2026-12-01,EXITO,10000,COP,Ana,\n"
    import_transactions_csv(session, content)
    result = import_transactions_csv(session, content)
    assert (result.created, result.skipped_duplicates) == (0, 1)


def test_bad_rows_are_reported_not_fatal(session):
    content = (
        HEADER
        + "T-1,2026-12-01,EXITO,10000,COP,Ana,\n"
        + "T-2,not-a-date,EXITO,10000,COP,Ana,\n"
        + "T-3,2026-12-01,EXITO,10000,XYZ,Ana,\n"
    )
    result = import_transactions_csv(session, content)
    assert result.created == 1
    assert [e.split(":")[0] for e in result.errors] == ["line 3", "line 4"]


def test_missing_columns_rejected(session):
    with pytest.raises(ValueError, match="missing columns"):
        import_transactions_csv(session, "external_id,amount\nT-1,10\n")
