"""The API from Python, for the web UI and the MCP server: questions streamed as server-sent
events, second answers and a reader's pick between two (step 9.2), feedback, cited pages
and readiness (ADR-0020).

`parse_sse` reads a stream's lines into events, skipping the keep-alive comments; a refused
question (a 429 over a quota, a 422 for a malformed one) becomes an `error` event, so a
caller handles every outcome the same way. `STEPS` names each step of a run for the people
watching it.

A question's stream gets `TOTAL_TIMEOUT_S` in all, a little more than the API allows a
request (it stops each one within 280 s, before Cloud Run cuts it at 300 s), and
`READ_TIMEOUT_S` between two lines: the API sends a keep-alive every 15 s, so a longer
silence means the connection is lost.
"""

from __future__ import annotations

import base64
import hashlib
import json
import threading
import time
from collections.abc import Callable, Generator, Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

import httpx

TOTAL_TIMEOUT_S = 300.0  # a whole answer or brief, its wait for a turn included
READ_TIMEOUT_S = 60.0  # between two lines of a stream
TOO_LONG = "The copilot took too long to answer; try again shortly."
STEPS = {
    "rewrite": "Reading the conversation",
    "understand": "Finding the companies and years",
    "route": "Choosing who answers",
    "doc": "Reading the filings",
    "data": "Querying the facts database",
    "hybrid": "Combining figures and filings",
    "smalltalk": "Replying",
    "decline": "Declining",
    "brief": "Planning and writing the brief's sections",
    "synthesise": "Assembling the answer",
    "validate": "Checking every cited sentence",
    "revise": "Revising unsupported sentences",
    "respond": "Writing the reply",
    "remember": "Finishing",
}


@dataclass(frozen=True, slots=True)
class Event:
    """One server-sent event: its name and its JSON data."""

    kind: str
    data: dict[str, Any]


def parse_sse(lines: Iterable[str]) -> Iterator[Event]:
    """Server-sent events from a stream's lines; comments, such as keep-alives, are skipped."""
    kind: str = "message"
    data: list[str] = []
    for line in lines:
        if not line:
            if data:
                yield Event(kind, json.loads("\n".join(data)))
            kind, data = "message", []
        elif line.startswith(":"):
            continue
        elif line.startswith("event:"):
            kind = line[len("event:") :].strip()
        elif line.startswith("data:"):
            data.append(line[len("data:") :].removeprefix(" "))
    if data:
        yield Event(kind, json.loads("\n".join(data)))


METADATA_IDENTITY = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity"
)


def metadata_id_token(audience: str) -> str:
    """A Google ID token for `audience`, from the metadata server of the Cloud Run
    instance this runs on, signed for the service's own account."""
    response = httpx.get(
        METADATA_IDENTITY,
        params={"audience": audience},
        headers={"Metadata-Flavor": "Google"},
        timeout=5.0,
    )
    response.raise_for_status()
    return response.text


def _expiry(token: str) -> float | None:
    """The `exp` claim of a JWT, or None if it can't be read."""
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return float(claims["exp"])
    except (IndexError, KeyError, ValueError, TypeError):
        return None


class GoogleIdToken(httpx.Auth):
    """Signs each request with a Google ID token for `audience` (ADR-0031: only the UI's
    and the MCP server's accounts may call the API). A token lasts an hour; a new one is
    fetched five minutes before it expires."""

    def __init__(
        self,
        audience: str,
        fetch: Callable[[str], str] = metadata_id_token,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.audience = audience
        self._fetch = fetch
        self._clock = clock
        self._token: str | None = None
        self._expires = 0.0
        self._lock = threading.Lock()

    def token(self) -> str:
        with self._lock:
            if self._token is None or self._clock() >= self._expires - 300:
                self._token = self._fetch(self.audience)
                self._expires = _expiry(self._token) or self._clock() + 3600
            return self._token

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        request.headers["Authorization"] = f"Bearer {self.token()}"
        yield request


def visitor_from_forwarded(headers: Mapping[str, str], fallback: str) -> str:
    """Who is asking, for the API's quotas: on Cloud Run, a hash of the client's address,
    so a new browser session doesn't reset a visitor's quota; elsewhere, `fallback`, the
    session's own id.

    The address is the last entry of `X-Forwarded-For`, the one Google's front end adds;
    entries a client sends come before it. Checked on Cloud Run (2026-11-02): with a
    forged entry sent, the container saw it first and the caller's address last.
    """
    forwarded = next((v for k, v in headers.items() if k.lower() == "x-forwarded-for"), "")
    address = forwarded.split(",")[-1].strip()
    if not address:
        return fallback
    return hashlib.sha256(address.encode()).hexdigest()[:32]


class PageUnavailableError(Exception):
    """A cited page the API couldn't serve just now (an outage, a refusal, a timeout, a
    failed signature), as against one it doesn't have: asking again may work."""


class CopilotClient:
    """The API at `base_url`, as one visitor: the visitor's id goes with every question.

    `id_token=True` signs every call with a Google ID token for `base_url`, as the
    deployment's private API requires.
    """

    def __init__(
        self,
        base_url: str,
        visitor_id: str,
        transport: httpx.BaseTransport | None = None,
        *,
        id_token: bool = False,
        auth: httpx.Auth | None = None,
    ) -> None:
        self.visitor_id = visitor_id
        signer = auth or (GoogleIdToken(base_url.rstrip("/")) if id_token else None)
        self._http = httpx.Client(base_url=base_url, transport=transport, timeout=30.0, auth=signer)

    def ask(
        self,
        question: str,
        thread_id: str | None = None,
        *,
        brief: bool = False,
        retry_of: str | None = None,
    ) -> Iterator[Event]:
        """The answer's events as they arrive; a refused question is one `error` event, and
        so is a stream still open after `TOTAL_TIMEOUT_S`.

        `brief=True` asks `/v1/brief` for a research brief on the request instead, and
        `retry_of` (an earlier answer's request id) a second answer to that answer's question.
        """
        body: dict[str, Any] = {"question": question}
        if thread_id:
            body["thread_id"] = thread_id
        if retry_of:
            body["retry_of"] = retry_of
        headers = {"X-Visitor-ID": self.visitor_id}
        path = "/v1/brief" if brief else "/v1/ask"
        timeout = httpx.Timeout(30.0, read=READ_TIMEOUT_S)
        deadline = time.monotonic() + TOTAL_TIMEOUT_S
        try:
            with self._http.stream(
                "POST", path, json=body, headers=headers, timeout=timeout
            ) as response:
                if response.status_code != 200:
                    response.read()
                    yield Event("error", _refusal(response))
                    return
                yield from parse_sse(_until(response.iter_lines(), deadline))
        except _OutOfTimeError:
            yield Event("error", {"error": TOO_LONG})
        except httpx.HTTPError as exc:
            yield Event("error", {"error": f"The copilot can't be reached: {type(exc).__name__}."})

    def feedback(
        self, thread_id: str, turn: int, rating: str, request_id: str | None = None
    ) -> bool:
        """Keep a thumbs up or down on one answer; whether it was kept."""
        body = {"thread_id": thread_id, "turn": turn, "rating": rating, "request_id": request_id}
        try:
            return self._http.post("/v1/feedback", json=body).status_code == 201
        except httpx.HTTPError:
            return False

    def preference(self, first: str, second: str, chosen: str) -> bool:
        """Keep a reader's pick between an answer and its second answer (`first`, `second` or
        `neither`, by request id); whether it was kept."""
        body = {"first": first, "second": second, "chosen": chosen}
        try:
            return self._http.post("/v1/preference", json=body).status_code == 201
        except httpx.HTTPError:
            return False

    def search(self, query: str) -> dict[str, Any] | None:
        """Filing passages for `query`, from two rankings interleaved, or None when search
        can't be had."""
        try:
            response = self._http.post("/v1/search", json={"query": query})
        except httpx.HTTPError:
            return None
        found: dict[str, Any] = response.json() if response.status_code == 200 else {}
        return found or None

    def click(self, search_id: str, position: int) -> bool:
        """Credit a result a reader opened; whether it was kept."""
        body = {"search_id": search_id, "position": position}
        try:
            return self._http.post("/v1/search/click", json=body).status_code == 204
        except httpx.HTTPError:
            return False

    def source(self, doc_name: str, page: int) -> dict[str, Any] | None:
        """A cited page's label, section and text, or None when the API has no such page.

        Any other failure raises `PageUnavailableError`, so a caller that keeps pages never
        keeps an outage as a page that isn't there."""
        try:
            response = self._http.get(f"/v1/sources/{doc_name}/{page}")
        except httpx.HTTPError as exc:
            raise PageUnavailableError(
                f"The page couldn't be fetched: {type(exc).__name__}."
            ) from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise PageUnavailableError(f"The API answered with HTTP {response.status_code}.")
        try:
            found: dict[str, Any] = response.json()
        except ValueError as exc:
            raise PageUnavailableError("The API's answer wasn't JSON.") from exc
        return found or None

    def ready(self) -> dict[str, Any]:
        """The API's readiness checks, or why it couldn't be asked."""
        try:
            checked: dict[str, Any] = self._http.get("/ready", timeout=5.0).json()
        except (httpx.HTTPError, ValueError) as exc:
            return {"ready": False, "checks": {}, "error": type(exc).__name__}
        return checked


class _OutOfTimeError(Exception):
    """A stream was still open at its deadline."""


def _until(lines: Iterable[str], deadline: float) -> Iterator[str]:
    """`lines` until `deadline` (a `time.monotonic()` value) passes. The API's keep-alives
    are lines too, so the deadline is checked at least every 15 s."""
    for line in lines:
        if time.monotonic() > deadline:
            raise _OutOfTimeError
        yield line


def _refusal(response: httpx.Response) -> dict[str, Any]:
    """A refused question as an error event's data, with the API's reason. A 429 without
    one came from in front of the API, such as Cloud Run turning a request away while the
    service is full, so it says the copilot is busy, not that a quota is used up."""
    detail = _detail(response)
    if response.status_code == 429:
        reason = detail or "The copilot is busy; try again shortly."
        return {"error": reason, "retry_after": response.headers.get("retry-after")}
    if response.status_code == 422:
        return {"error": "The question couldn't be accepted: it may be empty or too long."}
    if response.status_code == 404:
        return {"error": detail or "That answer is no longer held; ask the question again."}
    return {"error": f"The copilot answered with HTTP {response.status_code}."}


def _detail(response: httpx.Response) -> str:
    """The API's reason for a refusal, its JSON's `detail` text; "" for any other body."""
    try:
        body = response.json()
    except ValueError:
        return ""
    detail = body.get("detail") if isinstance(body, dict) else None
    return detail if isinstance(detail, str) else ""
