"""Daily question quotas: counting, giving back, limits, the reset time and visitor ids."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

import pytest
from google.cloud.firestore import Increment
from starlette.requests import Request

from copilot.api.firestore import FirestoreQuotas
from copilot.api.quotas import MemoryQuotas, PostgresQuotas, seconds_until_reset, visitor_key
from copilot.config import get_settings
from copilot.eval.canary import VISITOR as CANARY

DAY = date(2026, 10, 26)


def request(headers: dict[str, str], host: str = "203.0.113.7") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": (host, 50000)})


def test_memory_quotas_count_per_visitor_per_day() -> None:
    quotas = MemoryQuotas()

    assert [quotas.take("a", DAY, 2, 10).allowed for _ in range(3)] == [True, True, False]
    assert quotas.take("a", DAY, 2, 10).over == "visitor"
    assert quotas.take("a", date(2026, 10, 27), 2, 10).allowed  # a new day
    assert quotas.take("b", DAY, 2, 3).allowed
    assert quotas.take("c", DAY, 2, 3).over == "total"  # a, a and b on DAY already


def test_a_question_given_back_frees_its_place_for_the_visitor_and_everyone() -> None:
    quotas = MemoryQuotas()
    assert quotas.take("a", DAY, 1, 1).allowed
    assert quotas.take("b", DAY, 1, 1).over == "total"

    quotas.refund("a", DAY)
    quotas.refund("a", date(2026, 10, 27))  # nothing was counted that day

    assert quotas.take("b", DAY, 1, 1).allowed
    assert quotas.take("a", DAY, 1, 2).allowed
    assert quotas.counts == {("a", DAY): 1, ("b", DAY): 1}


class _Snapshot:
    def __init__(self, data: dict[str, Any] | None) -> None:
        self.exists = data is not None
        self._data = data

    def to_dict(self) -> dict[str, Any] | None:
        return self._data


class _Document:
    def __init__(self, db: FakeFirestore, path: str) -> None:
        self.db, self.path = db, path

    def get(self) -> _Snapshot:
        return _Snapshot(self.db.docs.get(self.path))

    def collection(self, name: str) -> _Collection:
        return _Collection(self.db, f"{self.path}/{name}")


class _Collection:
    def __init__(self, db: FakeFirestore, path: str) -> None:
        self.db, self.path = db, path

    def document(self, doc_id: str) -> _Document:
        return _Document(self.db, f"{self.path}/{doc_id}")


class _Batch:
    def __init__(self, db: FakeFirestore) -> None:
        self.db = db
        self.writes: list[tuple[str, Mapping[str, Any]]] = []

    def set(self, doc: _Document, data: Mapping[str, Any], merge: bool = False) -> None:
        assert merge
        self.writes.append((doc.path, data))

    def commit(self) -> None:
        for path, data in self.writes:
            current = self.db.docs.setdefault(path, {})
            for key, value in data.items():
                is_step = isinstance(value, Increment)
                current[key] = current.get(key, 0) + value.value if is_step else value


class FakeFirestore:
    """Documents by path, written in batches with Firestore's `Increment`."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, Any]] = {}

    def collection(self, name: str) -> _Collection:
        return _Collection(self, name)

    def batch(self) -> _Batch:
        return _Batch(self)


def test_firestore_quotas_give_a_question_back_to_both_counters() -> None:
    db = FakeFirestore()
    quotas = FirestoreQuotas(db)
    assert quotas.take("a", DAY, per_visitor=1, total=5).allowed

    quotas.refund("a", DAY)

    assert db.docs["quotas/2026-10-26"]["questions"] == 0
    assert db.docs["quotas/2026-10-26/visitors/a"]["questions"] == 0
    assert quotas.take("a", DAY, per_visitor=1, total=5).allowed  # its place is free again


def test_quotas_reset_at_midnight_utc() -> None:
    assert seconds_until_reset(datetime(2026, 10, 26, 23, 59, 30, tzinfo=UTC)) == 30
    assert seconds_until_reset(datetime(2026, 10, 26, 0, 0, 0, tzinfo=UTC)) == 86_400


def test_visitors_are_hashed_and_a_bad_header_falls_back_to_the_address() -> None:
    by_header = visitor_key(request({"X-Visitor-ID": "visitor-0001"}))

    assert by_header == visitor_key(request({"X-Visitor-ID": "visitor-0001"}, host="198.51.100.1"))
    assert "visitor" not in by_header
    assert len(by_header) == 16
    assert visitor_key(request({"X-Visitor-ID": "short"})) == visitor_key(request({}))


def test_the_canary_counts_as_a_visitor_of_its_own_wherever_it_calls_from() -> None:
    canary = visitor_key(request({"X-Visitor-ID": CANARY}))

    assert canary == visitor_key(request({"X-Visitor-ID": CANARY}, host="198.51.100.1"))
    assert canary != visitor_key(request({}))  # not the address it calls from
    assert visitor_key(request({"X-Visitor-ID": "canary2"})) == visitor_key(request({}))


@pytest.mark.integration
def test_postgres_quotas_survive_a_new_connection() -> None:
    psycopg = pytest.importorskip("psycopg")
    settings = get_settings()
    visitor, day = f"test-{uuid.uuid4().hex[:8]}", date(2001, 1, 1)
    try:
        with psycopg.connect(settings.database_url, autocommit=True) as first:
            assert PostgresQuotas(first).take(visitor, day, 1, 1000).allowed
        with psycopg.connect(settings.database_url, autocommit=True) as second:
            assert PostgresQuotas(second).take(visitor, day, 1, 1000).over == "visitor"
            PostgresQuotas(second).refund(visitor, day)
            assert PostgresQuotas(second).take(visitor, day, 1, 1000).allowed
    finally:
        with psycopg.connect(settings.database_url, autocommit=True) as cleanup:
            cleanup.execute("DELETE FROM question_quota WHERE visitor = %s", (visitor,))
