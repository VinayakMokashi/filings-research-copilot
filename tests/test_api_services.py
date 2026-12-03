"""How the API's services are built from settings, with stand-ins for the database and the
copilot, so no service is needed."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from copilot.api import services as built
from copilot.api.cache import PostgresCache
from copilot.api.quotas import PostgresQuotas
from copilot.api.services import PostgresFeedback, PostgresPreferences, build_services
from copilot.config import Settings


class FakeConnection:
    """Takes statements and keeps them; opens and closes as `psycopg.connect`'s does."""

    def __init__(self) -> None:
        self.statements: list[str] = []

    def __enter__(self) -> FakeConnection:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, query: str, params: Any = None) -> FakeConnection:
        self.statements.append(query)
        return self


def test_each_postgres_store_has_a_connection_of_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[FakeConnection] = []

    def connect(url: str, **options: Any) -> FakeConnection:
        opened.append(FakeConnection())
        return opened[-1]

    monkeypatch.setattr(psycopg, "connect", connect)
    monkeypatch.setattr(built, "postgres_checkpointer", lambda settings: nullcontext(None))
    monkeypatch.setattr(built, "postgres_store", lambda settings: nullcontext(None))
    parts = SimpleNamespace(doc=None)  # no doc agent: no search page
    monkeypatch.setattr(built, "build_components", lambda settings, **given: parts)
    monkeypatch.setattr(built, "Copilot", lambda parts, checkpointer, trace: None)
    settings = Settings(_env_file=None, api_state="postgres", data_dir=tmp_path)

    with build_services(settings) as services:
        feedback, preferences = services.feedback, services.preferences
        quotas, cache = services.quotas, services.cache

    assert isinstance(feedback, PostgresFeedback)
    assert isinstance(preferences, PostgresPreferences)
    assert isinstance(quotas, PostgresQuotas)
    assert isinstance(cache, PostgresCache)
    used = [feedback.connection, preferences.connection, quotas.connection, cache.connection]
    assert [id(each) for each in used] == [id(each) for each in opened]
    assert len(opened) == 4  # the quota store's transaction holds its statements alone
