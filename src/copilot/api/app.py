"""The FastAPI application (step 6.1, ADR-0020).

- `POST /v1/ask` answers one question as a stream of server-sent events: `meta` first (the
  request's id and the conversation's), then the graph's own events as they happen
  (`start` and `end` for every node, `event` for what a node reports, `error` if the run
  failed, `response` with the reply), and `done` last. Give the `thread_id` again to ask
  a follow-up, or an earlier answer's request id as `retry_of` for a second answer to its
  question (step 9.2): the question as read, on the same route, by another model setting,
  in a conversation of its own, and never from the cache.
- `POST /v1/brief` writes a research brief (step 7.6) for the request in `question`,
  streamed the same way: the brief crew's plan, sections and edit arrive as `event`s, and
  the `response` holds the brief as Markdown, its citations and its sections.
- `POST /v1/feedback` keeps a thumbs up or down, and an optional comment, on one answer,
  with the exchange it rates when the API still holds it (ADR-0035).
- `POST /v1/preference` keeps a reader's pick between an answer and its second answer.
- `POST /v1/search` returns filing passages for a query, from two rankings interleaved
  (step 9.4, ADR-0038), with no model call; `POST /v1/search/click` credits a result a
  reader opened to the ranking that placed it.
- `GET /v1/sources/{doc_name}/{page}` returns a cited filing page: its label, section and
  text.
- `GET /health` says the process is up; `GET /ready` checks what a question needs (the
  facts database, the parsed pages, Qdrant, the model key and, when used, Postgres).

Every response carries an `X-Request-ID`: the caller's, when it sends a valid one, or a new
one. One copilot run happens at a time in a process (see `copilot.api.services`); a
question that waits more than two minutes for its turn gets a busy error instead. It
waits without holding a worker thread, and its run happens in a thread of its own that
stops once the request ends, however it ends (`copilot.api.runs`). Cloud Run cuts a
request at 300 s, so a question or brief still going after `REQUEST_BUDGET_S`, its wait
included, is stopped and ends with an error that says so.

Guardrails (step 6.2): a question counts against daily quotas, per visitor and in total,
and one over either gets a 429 with `Retry-After` before any model call
(`copilot.api.quotas`); a question that never gets its turn is given back. A question
that repeats one an anonymous caller asked in a new conversation gets the stored answer
with no run and no quota (`copilot.api.cache`); briefs are stored apart from answers, so
the same words asked as a question and as a brief never share a reply. A caller who
gives no `user_id` is anonymous: nothing is noted about them, so one visitor's notes
never shape another's answers.

The API remembers the newest exchanges it served (`copilot.api.exchanges`), so a rating or
a second answer can find the answer it is about. With the answer bandit on (step 9.3,
ADR-0036), an answer one of its arms wrote may be scored by the faithfulness judge before
the stream ends, reported as a `reward` event; a request marked `X-Canary: 1`, the daily
canary's, is always scored.
"""

from __future__ import annotations

import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Generator, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import partial
from typing import Annotated, Any

import anyio
import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent

from copilot import __version__
from copilot.agents.graph import Turn
from copilot.agents.memory import ANONYMOUS
from copilot.agents.router import ROUTES, Route
from copilot.answer.bandit import FIXED
from copilot.api.cache import AnswerCache, Cached, Kind, age_seconds, reusable
from copilot.api.exchanges import exchange_record
from copilot.api.quotas import seconds_until_reset, visitor_key
from copilot.api.runs import Run, wait_for_turn
from copilot.api.schemas import (
    AskRequest,
    ClickRequest,
    FeedbackReceipt,
    FeedbackRequest,
    Health,
    PreferenceRequest,
    Readiness,
    SearchRequest,
    SearchResults,
    SourcePage,
)
from copilot.api.services import Feedback, Preference, Services, build_services
from copilot.config import Settings, get_settings
from copilot.logs import configure_logging

log = structlog.get_logger(__name__)

BUSY_WAIT_S = 120.0
REQUEST_BUDGET_S = 280.0  # from arrival to the last event; Cloud Run cuts a request at 300 s
TOO_LONG = (
    "This request ran out of time, its wait for a turn included, and was stopped; "
    "try again shortly."
)
GONE = "That answer is no longer held here; ask the question again."
AGAIN = "Ask for the brief again instead."  # a brief is never written as a second answer
DOC_NAME = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def create_app(services: Services | None = None, settings: Settings | None = None) -> FastAPI:
    """The application. Given `services`, it uses them instead of building the real ones."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if services is not None:
            app.state.services = services
            yield
            return
        config = settings or get_settings()
        configure_logging(config.log_level, config.log_format)
        with build_services(config) as built:
            app.state.services = built
            yield

    app = FastAPI(
        title="Filings Research Copilot",
        version=__version__,
        summary="Questions about public companies' SEC filings, answered with citations.",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_ids(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        given = request.headers.get("x-request-id", "")
        request_id = given if _REQUEST_ID.match(given) else uuid.uuid4().hex
        request.state.request_id = request_id
        request.state.started = started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        log.info(
            "http.request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return response

    @app.get("/health", tags=["health"])
    def health() -> Health:
        """The process is up, and the commit its image was built from."""
        return Health(commit=(settings or get_settings()).git_sha)

    @app.get("/ready", tags=["health"], responses={503: {"model": Readiness}})
    def ready(request: Request) -> JSONResponse:
        """Whether a question can be answered now: each check, and all of them together."""
        checks = _services(request).checks()
        ready = all(checks.values())
        body = Readiness(ready=ready, checks=checks).model_dump()
        return JSONResponse(body, status_code=200 if ready else 503)

    @app.post(
        "/v1/ask",
        response_class=EventSourceResponse,
        tags=["copilot"],
        responses={
            404: {"description": "`retry_of` names an answer no longer held."},
            429: {"description": "A daily quota is used up; see Retry-After."},
        },
    )
    async def ask(
        body: AskRequest, request: Request, admitted: Annotated[Admission, Depends(admit)]
    ) -> AsyncIterator[ServerSentEvent]:
        """Answer one question, streaming the graph's events as server-sent events."""
        async for event in _run(body, request, admitted, kind="answer"):
            yield event

    @app.post(
        "/v1/brief",
        response_class=EventSourceResponse,
        tags=["copilot"],
        responses={429: {"description": "A daily quota is used up; see Retry-After."}},
    )
    async def brief(
        body: AskRequest,
        request: Request,
        admitted: Annotated[Admission, Depends(admit_brief)],
    ) -> AsyncIterator[ServerSentEvent]:
        """Write a research brief for the request in `question`, streaming the crew's steps."""
        async for event in _run(body, request, admitted, kind="brief", route="brief"):
            yield event

    @app.post("/v1/feedback", status_code=201, tags=["copilot"])
    def feedback(body: FeedbackRequest, request: Request) -> FeedbackReceipt:
        """Keep a reader's verdict on one answer, with the exchange it rates when the API
        still holds it; for an answer the bandit learns from, it is also a reward."""
        services = _services(request)
        record = Feedback(
            body.thread_id, body.turn, body.rating, body.comment.strip(), body.request_id
        )
        exchange = services.exchanges.get(body.request_id)
        receipt = FeedbackReceipt(id=services.feedback.add(record, exchange))
        if (
            exchange is not None
            and services.bandit is not None
            and services.exchanges.claim(exchange["request_id"], "thumbs")
        ):
            try:
                services.bandit.thumbs(exchange, body.rating)
            except Exception:  # the rating is kept; a lost reward only slows the learning
                log.exception("api.reward_failed", request_id=body.request_id)
        return receipt

    @app.post(
        "/v1/preference",
        status_code=201,
        tags=["copilot"],
        responses={404: {"description": "An answer is no longer held."}},
    )
    def preference(body: PreferenceRequest, request: Request) -> FeedbackReceipt:
        """Keep a reader's pick between an answer and a second answer to its question."""
        services = _services(request)
        first, second = services.exchanges.get(body.first), services.exchanges.get(body.second)
        if first is None or second is None:
            raise HTTPException(status_code=404, detail=GONE)
        kept = Preference(body.chosen, body.comment.strip(), first, second)
        return FeedbackReceipt(id=services.preferences.add(kept))

    @app.post(
        "/v1/search",
        tags=["search"],
        responses={503: {"description": "Search isn't available here."}},
    )
    def search(body: SearchRequest, request: Request) -> SearchResults:
        """Filing passages for a query, from two rankings interleaved; no model is called."""
        services = _services(request)
        if services.search is None:
            raise HTTPException(status_code=503, detail="Search isn't available here.")
        return SearchResults.model_validate(services.search.search(body.query))

    @app.post(
        "/v1/search/click",
        status_code=204,
        tags=["search"],
        responses={404: {"description": "The search is no longer held, or has no such result."}},
    )
    def click(body: ClickRequest, request: Request) -> Response:
        """Credit a result a reader opened to the ranking that placed it."""
        services = _services(request)
        if services.search is None or not services.search.click(body.search_id, body.position):
            raise HTTPException(status_code=404, detail="That search is no longer held here.")
        return Response(status_code=204)

    @app.get(
        "/v1/sources/{doc_name}/{page}", tags=["sources"], responses={404: {"description": "None"}}
    )
    def source(
        request: Request,
        doc_name: Annotated[str, PathParam(pattern=DOC_NAME)],
        page: Annotated[int, PathParam(ge=0)],
    ) -> SourcePage:
        """A filing page as an answer cites it: 0-based, so PDF page 60 is page 59."""
        found = _services(request).page(doc_name, page)
        if found is None:
            raise HTTPException(status_code=404, detail="No such page.")
        parsed, label = found
        return SourcePage(
            doc_name=doc_name, page=page, label=label, section=parsed.section, text=parsed.text
        )

    return app


def _services(request: Request) -> Services:
    services: Services = request.app.state.services
    return services


@dataclass
class Admission:
    """What `admit` let a request in with: a stored reply to serve, or the visitor and day
    its question was counted on; and the run it starts, once it gets its turn."""

    cached: Cached | None = None
    counted: tuple[str, date] | None = None
    run: Run[ServerSentEvent] | None = None


async def admit(request: Request, body: AskRequest) -> AsyncIterator[Admission]:
    """A stored answer to a repeated question, which costs no quota; otherwise the question
    is counted against today's quotas, or refused with a 429.

    It takes the validated body, so a malformed request is refused first and counts for
    nothing. When the request ends, however it ends (an answer, a busy reply, a visitor
    who hung up), its run is stopped, and a question that never got its turn is given back.
    """
    async with _admission(request, body, "answer") as admitted:
        yield admitted


async def admit_brief(request: Request, body: AskRequest) -> AsyncIterator[Admission]:
    """As `admit`, for a brief: its stored reply is kept apart from answers, and a brief is
    never written again from an earlier answer."""
    if body.retry_of is not None:
        raise HTTPException(status_code=422, detail=AGAIN)
    async with _admission(request, body, "brief") as admitted:
        yield admitted


@asynccontextmanager
async def _admission(request: Request, body: AskRequest, kind: Kind) -> AsyncIterator[Admission]:
    services = _services(request)
    admitted = await anyio.to_thread.run_sync(_admit, services, request, body, kind)
    try:
        yield admitted
    finally:
        if admitted.run is not None:
            admitted.run.stop()  # at its next event, if the reader went before its end
        else:
            await _give_back(services, admitted)


def _admit(services: Services, request: Request, body: AskRequest, kind: Kind) -> Admission:
    first = services.exchanges.get(body.retry_of)
    if body.retry_of is not None and first is None:
        raise HTTPException(status_code=404, detail=GONE)
    if first is not None and first.get("route") == "brief":  # its crew would run again
        raise HTTPException(status_code=422, detail=AGAIN)
    now = datetime.now(UTC)
    if services.cache is not None and cacheable(body):
        stored = services.cache.get(body.question, now, kind)
        if stored is not None and reusable(stored.response):  # it may predate today's rules
            return Admission(cached=stored)
    return Admission(counted=take_quota(services, request, now))


async def _give_back(services: Services, admitted: Admission) -> None:
    """Give a question that never got its turn back to the quotas, once."""
    counted, admitted.counted = admitted.counted, None
    if counted is None:
        return
    try:
        await anyio.to_thread.run_sync(services.quotas.refund, *counted)
    except Exception:  # the visitor keeps one question fewer today
        log.exception("api.refund_failed")


async def _run(
    body: AskRequest,
    request: Request,
    admitted: Admission,
    *,
    kind: Kind,
    route: Route | None = None,
) -> AsyncIterator[ServerSentEvent]:
    """One run's stream: `meta`, a stored reply or the graph's events, then `done`.

    A second answer (`retry_of`) answers the first one's question as read, on its route,
    avoiding its arm, in a new conversation. Every reply is remembered as an exchange.
    """
    services = _services(request)
    request_id: str = request.state.request_id
    canary = request.headers.get("x-canary") == "1"
    first = services.exchanges.get(body.retry_of)  # held: `_admit` checked it
    question, thread_id, avoid = body.question, body.thread_id or uuid.uuid4().hex[:12], None
    if first is not None:
        question, thread_id = str(first["standalone"]), uuid.uuid4().hex[:12]
        route = next((known for known in ROUTES if known == first.get("route")), route)
        avoid = str(first.get("arm") or FIXED)
    user_id = body.user_id or f"{ANONYMOUS}{thread_id}"
    ids = {"request_id": request_id, "thread_id": thread_id}
    yield ServerSentEvent(event="meta", data=ids)
    if admitted.cached is not None:
        async for event in _replay(services, question, admitted.cached, thread_id):
            yield event
        stored = stored_response(admitted.cached, thread_id)
        _keep(services, request_id, thread_id, stored, {}, [], canary)
        yield ServerSentEvent(event="done", data=ids)
        return
    if not await wait_for_turn(services.lock, min(BUSY_WAIT_S, _time_left(request))):
        await _give_back(services, admitted)
        busy = "The copilot is busy with another question; try again shortly."
        yield ServerSentEvent(event="error", data={"error": busy})
        yield ServerSentEvent(event="done", data=ids)
        return
    seen: dict[str, Any] = {}
    steps = partial(_steps, services, question, thread_id, user_id, request_id, seen, route, avoid)
    admitted.run = run = Run(services.lock, steps)
    run.start()  # its thread holds the lock from here, and releases it when the run stops
    try:
        async for event in run.events(within=_time_left(request)):
            yield event
    finally:
        run.stop()
    if run.timed_out:
        log.warning("api.out_of_time", request_id=request_id, thread=thread_id)
        yield ServerSentEvent(event="error", data={"error": TOO_LONG})
        yield ServerSentEvent(event="done", data=ids)
        return
    response = seen.get("response")
    if response:
        exchange = _keep(
            services,
            request_id,
            thread_id,
            response,
            seen.get("details", {}),
            seen.get("usage", []),
            canary,
            body.retry_of,
        )
        if services.cache is not None and cacheable(body) and reusable(response):
            await anyio.to_thread.run_sync(_store, services.cache, body.question, response, kind)
        if exchange is not None:
            reward = await anyio.to_thread.run_sync(_reward, services, exchange)
            if reward is not None:
                yield ServerSentEvent(event="event", data=reward)
    yield ServerSentEvent(event="done", data=ids)


def _time_left(request: Request) -> float:
    """Seconds the request may still take, counted from its arrival."""
    started: float = getattr(request.state, "started", time.perf_counter())
    return REQUEST_BUDGET_S - (time.perf_counter() - started)


def cacheable(body: AskRequest) -> bool:
    """A new conversation from an anonymous caller: its answer depends on the question alone.
    A second answer is never stored, nor served from the store."""
    return body.thread_id is None and body.user_id is None and body.retry_of is None


def _keep(
    services: Services,
    request_id: str,
    thread_id: str,
    response: dict[str, Any],
    details: dict[str, Any],
    usage: list[dict[str, Any]],
    canary: bool,
    retry_of: str | None = None,
) -> dict[str, Any] | None:
    """Remember an exchange, so a rating or a second answer can find it; None when it
    can't be kept."""
    try:
        exchange = exchange_record(
            request_id=request_id,
            thread_id=thread_id,
            response=response,
            details=details,
            events=usage,
            now=datetime.now(UTC),
            canary=canary,
            retry_of=retry_of,
        )
        services.exchanges.add(exchange)
    except Exception:  # the visitor has the answer; a rating of it just won't find it
        log.exception("api.keep_failed", request_id=request_id)
        return None
    return exchange


def _store(cache: AnswerCache, question: str, response: dict[str, Any], kind: Kind) -> None:
    """Keep an answer for the next anonymous asker of its question; one that can't be kept
    only costs that asker a run."""
    try:
        cache.put(question, response, datetime.now(UTC), kind)
    except Exception:
        log.exception("api.store_failed")


def _details(services: Services, thread_id: str) -> dict[str, Any]:
    """The run's state beyond its response; nothing when it can't be read."""
    try:
        return services.copilot.details(thread_id)
    except Exception:
        log.exception("api.details_failed", thread=thread_id)
        return {}


def _reward(services: Services, exchange: dict[str, Any]) -> dict[str, Any] | None:
    """The bandit's log, judge and reward for an answer one of its arms wrote."""
    if services.bandit is None:
        return None
    try:
        return services.bandit.after_answer(exchange)
    except Exception:  # the visitor has the answer; a lost reward only slows the learning
        log.exception("api.reward_failed", request_id=exchange["request_id"])
        return None


def take_quota(services: Services, request: Request, now: datetime) -> tuple[str, date]:
    """Count the question against today's quotas, or refuse it with a 429; the visitor and
    the day it was counted on."""
    visitor, day = visitor_key(request), now.date()
    verdict = services.quotas.take(visitor, day, services.per_visitor, services.total)
    if not verdict.allowed:
        whose = "your" if verdict.over == "visitor" else "everyone's"
        raise HTTPException(
            status_code=429,
            detail=f"Today's quota of questions ({whose}) is used up; it resets at midnight UTC.",
            headers={"Retry-After": str(seconds_until_reset(now))},
        )
    return visitor, day


def stored_response(cached: Cached, thread_id: str) -> dict[str, Any]:
    """A stored answer as the response event of a new conversation's first turn."""
    return cached.response | {"type": "response", "thread": thread_id, "turn": 1, "cached": True}


async def _replay(
    services: Services, question: str, cached: Cached, thread_id: str
) -> AsyncIterator[ServerSentEvent]:
    """A stored answer as events, added to the conversation so a follow-up can build on it."""
    now = datetime.now(UTC)
    hit = {"type": "event", "event": "cache", "question": cached.question}
    yield ServerSentEvent(event="event", data=hit | {"age_s": age_seconds(cached, now)}, id="1")
    stored = cached.response
    turn: Turn = {
        "question": question,
        "standalone": str(stored.get("standalone") or question),
        "route": str(stored.get("route", "")),
        "answer": str(stored.get("text", "")),
    }
    try:
        await anyio.to_thread.run_sync(services.copilot.record, thread_id, turn)
    except Exception:
        log.exception("api.record_failed", thread=thread_id)
    yield ServerSentEvent(event="response", data=stored_response(cached, thread_id), id="2")


def _steps(
    services: Services,
    question: str,
    thread_id: str,
    user_id: str,
    request_id: str,
    seen: dict[str, Any],
    route: Route | None = None,
    avoid_arm: str | None = None,
) -> Generator[ServerSentEvent]:
    """What a run does while it holds the lock: the graph's events, then, once a response
    has come, the run's details, left in `seen` under `details`."""
    yield from _events(services, question, thread_id, user_id, request_id, seen, route, avoid_arm)
    if "response" in seen:
        seen["details"] = _details(services, thread_id)


def _events(
    services: Services,
    question: str,
    thread_id: str,
    user_id: str,
    request_id: str,
    seen: dict[str, Any],
    route: Route | None = None,
    avoid_arm: str | None = None,
) -> Generator[ServerSentEvent]:
    """The run's events as server-sent events; a failure ends the stream with an error.

    The response, when one comes, is also left in `seen` under `response`, and the nodes'
    usage events under `usage`. Closing this closes the graph's stream at once, which
    stops the run.
    """
    sent_error = False
    events: Iterator[dict[str, Any]] = iter(())
    try:
        events = services.copilot.stream(
            question, thread_id=thread_id, user_id=user_id, route=route, avoid_arm=avoid_arm
        )
        for number, item in enumerate(events, start=1):
            sent_error = sent_error or item.get("type") == "error"
            if item.get("type") == "response":
                seen["response"] = item
            elif item.get("event") == "usage":
                seen.setdefault("usage", []).append(item)
            yield ServerSentEvent(event=str(item.get("type", "event")), data=item, id=str(number))
    except Exception:
        log.exception("api.ask_failed", request_id=request_id, thread=thread_id)
        if not sent_error:  # the runner sends its own error event when the graph fails
            yield ServerSentEvent(event="error", data={"error": "The copilot failed."})
    finally:
        close = getattr(events, "close", None)
        if close is not None:
            close()
