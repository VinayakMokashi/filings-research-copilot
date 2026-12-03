"""Answers to repeated questions, served again without a run (step 6.2).

A question asked again, word for word once case, spacing and quote marks are evened out,
gets the stored answer: no model call, and nothing counted against the quotas. Only
answers that are safe to reuse are kept and served:

- **a new conversation from an anonymous caller,** since a follow-up depends on its
  conversation and a named user's question may be rewritten from their notes;
- **an answer the copilot actually gave, whole,** never a refusal, a decline or a "try
  again later", nor an answer with a part missing for a passing reason: a brief with a
  section that failed, a filing answer the validator couldn't check, or a data answer
  whose written analysis failed. A stored answer is checked again before it is served;
- **younger than the time to live** (`FRC_API_CACHE_DAYS`, seven days; 0 turns the cache
  off).

Questions are matched exactly, not by embedding similarity. On the routing set's pairs, a
question with its measure swapped ("operating income" for "revenue") was more similar to
the original than the original's own paraphrases at every threshold that let paraphrases
through, so a similarity cache would serve one measure's answer to another's question
(`poe eval-semantic-cache`, and the semantic cache guide). Briefs are kept apart from
answers, under keys no question can have (`cache_key`).
"""

from __future__ import annotations

import json
import re
import threading
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

import psycopg
from psycopg.types.json import Jsonb

_SPACE = re.compile(r"\s+")
# text2sql-analyst's whole answer when its written analysis failed (quota or a bad reply)
_STAND_IN = re.compile(r"Here are the results \(\d+ rows\)\.")
_QUOTES = str.maketrans(
    {
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
    }
)


Kind = Literal["answer", "brief"]  # what a stored reply is: an answer to a question, or a brief


def normalise_question(question: str) -> str:
    """The question as the cache matches it: case, spacing, quote marks and ends evened out."""
    text = unicodedata.normalize("NFKC", question).translate(_QUOTES).casefold()
    return _SPACE.sub(" ", text).strip().rstrip("?!. ").strip()


def cache_key(question: str, kind: Kind = "answer") -> str:
    """What a reply is stored under: an answer under its question as matched, and a brief
    under its request as matched after a line that says so. Matching turns every line
    break into a space, so no question's key is ever a brief's."""
    matched = normalise_question(question)
    return matched if kind == "answer" else f"{kind}\n{matched}"


@dataclass(frozen=True, slots=True)
class Cached:
    question: str
    response: dict[str, Any]
    created: datetime


class AnswerCache(Protocol):
    def get(self, question: str, now: datetime, kind: Kind = "answer") -> Cached | None: ...

    def put(
        self, question: str, response: dict[str, Any], now: datetime, kind: Kind = "answer"
    ) -> None: ...


def reusable(response: dict[str, Any]) -> bool:
    """Whether a response may be served again: a whole answer, not a refusal or an error."""
    answered = bool(response.get("answered")) and not response.get("error")
    return answered and not incomplete(response)


def incomplete(response: dict[str, Any]) -> bool:
    """Whether an answer lacks a part that a run at another time would likely have: a brief
    section whose call or check failed; a check by the validator that was refused or came
    back unreadable, which the response shows only as a filing answer left unchecked (in
    the API, every answer the doc or hybrid agent writes is checked when the checker
    answers); or a data answer whose written analysis failed, which is then
    text2sql-analyst's stand-in."""
    validation = response.get("validation") or {}
    brief = response.get("brief") or {}
    if validation.get("error") or any(s.get("error") for s in brief.get("sections") or []):
        return True
    from_filings = response.get("route") in ("doc", "hybrid") or bool(response.get("handoff"))
    if from_filings and not validation.get("checked"):
        return True
    text = str(response.get("text") or "")
    return response.get("route") == "data" and _STAND_IN.fullmatch(text) is not None


class MemoryCache:
    """Answers kept in the process, for tests and for runs without Postgres."""

    def __init__(self, ttl: timedelta) -> None:
        self.ttl = ttl
        self.entries: dict[str, Cached] = {}
        self._lock = threading.Lock()

    def get(self, question: str, now: datetime, kind: Kind = "answer") -> Cached | None:
        with self._lock:
            found = self.entries.get(cache_key(question, kind))
        return found if found is not None and now - found.created < self.ttl else None

    def put(
        self, question: str, response: dict[str, Any], now: datetime, kind: Kind = "answer"
    ) -> None:
        with self._lock:
            self.entries[cache_key(question, kind)] = Cached(question, response, now)


class PostgresCache:
    """Answers in a Postgres table, so a restart keeps them."""

    SCHEMA = """
        CREATE TABLE IF NOT EXISTS answer_cache (
            key TEXT PRIMARY KEY,
            question TEXT NOT NULL,
            response JSONB NOT NULL,
            created TIMESTAMPTZ NOT NULL
        )
    """

    def __init__(self, connection: psycopg.Connection[Any], ttl: timedelta) -> None:
        self.connection = connection
        self.ttl = ttl
        self._lock = threading.Lock()
        with self._lock:
            self.connection.execute(self.SCHEMA)

    def get(self, question: str, now: datetime, kind: Kind = "answer") -> Cached | None:
        with self._lock:
            row = self.connection.execute(
                "SELECT question, response, created FROM answer_cache "
                "WHERE key = %s AND created > %s",
                (cache_key(question, kind), now - self.ttl),
            ).fetchone()
        if row is None:
            return None
        response = row[1] if isinstance(row[1], dict) else json.loads(row[1])
        return Cached(str(row[0]), response, row[2])

    def put(
        self, question: str, response: dict[str, Any], now: datetime, kind: Kind = "answer"
    ) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT INTO answer_cache (key, question, response, created) "
                "VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (key) DO UPDATE SET question = EXCLUDED.question, "
                "response = EXCLUDED.response, created = EXCLUDED.created",
                (cache_key(question, kind), question, Jsonb(response), now),
            )


def age_seconds(cached: Cached, now: datetime) -> int:
    return int((now - cached.created.astimezone(UTC)).total_seconds())
