"""The answer cache: what counts as the same question, and what may be kept."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from copilot.api.cache import (
    MemoryCache,
    PostgresCache,
    cache_key,
    normalise_question,
    reusable,
)
from copilot.api.firestore import _answer_id
from copilot.config import get_settings

NOW = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)
REPLY = {"text": "Capex was $1,577 million [1].", "answered": True}


def test_questions_match_once_case_spacing_quotes_and_ends_are_evened_out() -> None:
    plain = normalise_question("What was 3M's capital expenditure in 2018?")

    assert (
        normalise_question(
            "  what was 3M\N{RIGHT SINGLE QUOTATION MARK}s capital   expenditure in 2018 "
        )
        == plain
    )
    assert normalise_question("What was 3M's capital expenditure in 2019?") != plain


def test_only_answers_are_reusable() -> None:
    assert reusable(REPLY)
    assert not reusable({"text": "Please try again later.", "answered": False})
    assert not reusable(REPLY | {"error": "the run failed"})


CHECKED = {"checked": True, "faithful": True, "revisions": 0}
FILINGS = {"text": "Acme spent $420 million [1].", "answered": True, "route": "doc"}
SECTION = {"heading": "Results", "answered": True, "error": None}


def test_an_answer_with_a_part_missing_is_not_reusable() -> None:
    brief = {"text": "# Acme in 2022", "answered": True, "route": "brief"}
    failed = SECTION | {"heading": "Risks", "answered": False, "error": "RateLimitError"}
    data = {"text": "Acme's revenue rose 8% in fiscal 2022.", "answered": True, "route": "data"}

    assert reusable(FILINGS | {"validation": CHECKED})
    assert not reusable(FILINGS | {"validation": {"checked": False}})  # the check failed
    assert not reusable(FILINGS | {"validation": {"checked": False, "error": "quota"}})
    assert not reusable(FILINGS | {"route": "hybrid", "validation": {"checked": False}})
    handed_on = FILINGS | {"route": "data", "handoff": {"from": "data"}}
    assert not reusable(handed_on | {"validation": {"checked": False}})
    assert reusable(brief | {"brief": {"sections": [SECTION]}})
    assert not reusable(brief | {"brief": {"sections": [SECTION, failed]}})
    assert reusable(data | {"validation": {"checked": False}})  # data answers aren't checked
    assert not reusable(data | {"text": "Here are the results (3 rows)."})
    assert reusable({"text": "Hello!", "answered": True, "route": "smalltalk"})


def test_a_brief_is_stored_under_a_key_no_question_can_have() -> None:
    request = "Write a brief on Acme's 2022 results"
    cache = MemoryCache(timedelta(days=7))
    cache.put(f"[Brief] {request}", REPLY, NOW)  # asked as a question

    assert cache.get(request, NOW, "brief") is None
    assert cache_key(f"[brief] {request}") != cache_key(request, "brief")
    assert cache_key(f"brief\n{request}") != cache_key(request, "brief")
    assert cache_key(request) == normalise_question(request)  # answers keep their keys
    question_id = hashlib.sha256(normalise_question(request).encode()).hexdigest()
    assert _answer_id(request) == question_id  # and so do their Firestore documents
    assert _answer_id(request, "brief") != question_id


def test_a_stored_answer_expires() -> None:
    cache = MemoryCache(timedelta(days=7))
    cache.put("What was 3M's capex?", REPLY, NOW)

    assert cache.get("what was 3m's capex", NOW + timedelta(days=6)) is not None
    assert cache.get("What was 3M's capex?", NOW + timedelta(days=7)) is None


@pytest.mark.integration
def test_postgres_keeps_answers_across_connections() -> None:
    psycopg = pytest.importorskip("psycopg")
    settings = get_settings()
    question = f"Test question {uuid.uuid4().hex[:8]}?"
    try:
        with psycopg.connect(settings.database_url, autocommit=True) as first:
            PostgresCache(first, timedelta(days=7)).put(question, REPLY, NOW)
        with psycopg.connect(settings.database_url, autocommit=True) as second:
            found = PostgresCache(second, timedelta(days=7)).get(question.lower(), NOW)
            assert found is not None
            assert found.response == REPLY
    finally:
        with psycopg.connect(settings.database_url, autocommit=True) as cleanup:
            cleanup.execute(
                "DELETE FROM answer_cache WHERE key = %s", (normalise_question(question),)
            )
