"""Edge-case tests for session_repository (#1253) and token_family_repository (#1254).

The SQLAlchemy session is mocked so the tests stay isolated from any database.
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.repositories.session_repository import SessionRepository
from app.repositories.token_family_repository import TokenFamilyRepository


def _db(first=None, all_=None):
    db = MagicMock()
    query = db.query.return_value.filter.return_value
    query.first.return_value = first
    query.all.return_value = all_ or []
    query.order_by.return_value.all.return_value = all_ or []
    return db


def test_create_session_persists_and_returns_row():
    db = _db()
    session = SessionRepository(db).create_session("a", "r", "e@x.io", "fam", 1, datetime(2030, 1, 1))
    assert session.access_token == "a" and session.family_id == "fam"
    db.add.assert_called_once_with(session)
    db.commit.assert_called_once()


def test_delete_missing_session_is_a_no_op():
    db = _db(first=None)
    SessionRepository(db).delete_session("missing")
    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_delete_sessions_by_family_counts_and_handles_empty():
    rows = [object(), object()]
    db = _db(all_=rows)
    assert SessionRepository(db).delete_sessions_by_family("fam") == 2
    assert db.delete.call_count == 2
    assert SessionRepository(_db(all_=[])).delete_sessions_by_email("nobody@x.io") == 0


def test_create_family_starts_uncompromised_at_sequence_zero():
    family = TokenFamilyRepository(_db()).create_family("fam", "e@x.io")
    assert family.current_sequence == 0 and family.compromised is False


def test_increment_and_compromise_existing_family():
    family = SimpleNamespace(current_sequence=3, compromised=False, updated_at=None)
    repo = TokenFamilyRepository(_db(first=family))
    assert repo.increment_sequence("fam").current_sequence == 4
    assert repo.compromise_family("fam").compromised is True


def test_missing_family_returns_none_without_commit():
    db = _db(first=None)
    repo = TokenFamilyRepository(db)
    assert repo.increment_sequence("x") is None and repo.compromise_family("x") is None
    db.commit.assert_not_called()
