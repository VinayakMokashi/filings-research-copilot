"""The API client: server-sent events read from a stream, refusals, time limits, feedback
and pages."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator

import httpx
import pytest

from copilot.api import client as api_client
from copilot.api.client import CopilotClient, Event, parse_sse

STREAM = (
    'event: meta\ndata: {"request_id": "r1", "thread_id": "t1"}\n\n'
    ": ping\n\n"
    'event: start\nid: 1\ndata: {"node": "route"}\n\n'
    "event: response\nid: 2\n"
    'data: {"text": "Capex was $1,577 million [1].",\ndata:  "answered": true}\n\n'
    'event: done\ndata: {"thread_id": "t1"}\n\n'
)


def client(handler: httpx.MockTransport) -> CopilotClient:
    return CopilotClient("http://api", "visitor-0001", transport=handler)


def test_parse_sse_reads_events_and_skips_comments() -> None:
    events = list(parse_sse(STREAM.split("\n")))

    assert [e.kind for e in events] == ["meta", "start", "response", "done"]
    assert events[2].data == {"text": "Capex was $1,577 million [1].", "answered": True}


def test_a_question_streams_its_events_with_the_visitor_id() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        seen["visitor"] = request.headers["x-visitor-id"]
        return httpx.Response(200, text=STREAM, headers={"content-type": "text/event-stream"})

    events = list(client(httpx.MockTransport(handler)).ask("What was 3M's capex?", "t1"))

    assert events[0] == Event("meta", {"request_id": "r1", "thread_id": "t1"})
    assert seen == {
        "body": {"question": "What was 3M's capex?", "thread_id": "t1"},
        "visitor": "visitor-0001",
    }


def test_refusals_and_outages_become_one_error_event() -> None:
    over = httpx.MockTransport(
        lambda r: httpx.Response(
            429, json={"detail": "Quota used up."}, headers={"Retry-After": "60"}
        )
    )
    bad = httpx.MockTransport(lambda r: httpx.Response(422, json={"detail": []}))

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    assert list(client(over).ask("q")) == [
        Event("error", {"error": "Quota used up.", "retry_after": "60"})
    ]
    assert "empty or too long" in next(iter(client(bad).ask(""))).data["error"]
    unreachable = next(iter(client(httpx.MockTransport(down)).ask("q")))
    assert "can't be reached" in unreachable.data["error"]


def test_a_429_from_in_front_of_the_api_says_busy_not_quota() -> None:
    bare = httpx.MockTransport(lambda r: httpx.Response(429, text="Rate exceeded."))
    other_json = httpx.MockTransport(lambda r: httpx.Response(429, json=["rate", "exceeded"]))

    for transport in (bare, other_json):
        (refused,) = list(client(transport).ask("What was 3M's capex?"))
        assert refused.kind == "error"
        assert "busy" in refused.data["error"]
        assert "quota" not in refused.data["error"]


def test_a_stream_gets_a_time_limit_in_all_and_between_two_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api_client, "TOTAL_TIMEOUT_S", 0.3)
    timeouts: list[dict[str, float]] = []

    def pings() -> Iterator[bytes]:  # an answer that never comes, with keep-alives meanwhile
        yield b'event: meta\ndata: {"request_id": "r1", "thread_id": "t1"}\n\n'
        for _ in range(50):
            time.sleep(0.05)
            yield b": ping\n\n"

    def handler(request: httpx.Request) -> httpx.Response:
        timeouts.append(request.extensions["timeout"])
        return httpx.Response(200, content=pings(), headers={"content-type": "text/event-stream"})

    started = time.monotonic()
    events = list(client(httpx.MockTransport(handler)).ask("What was 3M's capex?", brief=True))

    assert events == [
        Event("meta", {"request_id": "r1", "thread_id": "t1"}),
        Event("error", {"error": api_client.TOO_LONG}),
    ]
    assert time.monotonic() - started < 1.5  # not the 2.5 s the keep-alives would last
    assert timeouts[0]["read"] == api_client.READ_TIMEOUT_S


def test_feedback_pages_and_readiness() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/feedback":
            return httpx.Response(201, json={"id": 7})
        if request.url.path == "/v1/sources/3M_2018_10K/59":
            return httpx.Response(200, json={"label": "3M, PDF page 60", "text": "Capex..."})
        if request.url.path == "/ready":
            return httpx.Response(503, json={"ready": False, "checks": {"qdrant": False}})
        return httpx.Response(404, json={"detail": "No such page."})

    api = client(httpx.MockTransport(handler))

    assert api.feedback("t1", 1, "up", "r1") is True
    assert api.source("3M_2018_10K", 59) == {"label": "3M, PDF page 60", "text": "Capex..."}
    assert api.source("3M_2018_10K", 999) is None
    assert api.ready() == {"ready": False, "checks": {"qdrant": False}}


def test_a_brief_goes_to_the_brief_endpoint() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, text=STREAM, headers={"content-type": "text/event-stream"})

    list(client(httpx.MockTransport(handler)).ask("Brief on 3M's 2022.", brief=True))
    list(client(httpx.MockTransport(handler)).ask("What was 3M's capex?"))

    assert paths == ["/v1/brief", "/v1/ask"]


def test_a_second_answer_and_a_pick() -> None:
    seen: list[tuple[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, json.loads(request.content)))
        if request.url.path == "/v1/preference":
            return httpx.Response(201, json={"id": 1})
        if "long-gone" in request.content.decode():
            return httpx.Response(404, json={"detail": "That answer is no longer held here."})
        return httpx.Response(200, text=STREAM, headers={"content-type": "text/event-stream"})

    api = client(httpx.MockTransport(handler))
    list(api.ask("What was 3M's capex?", retry_of="r1"))
    gone = list(api.ask("What was 3M's capex?", retry_of="long-gone"))

    assert api.preference("r1", "r2", "second") is True
    assert seen[0] == ("/v1/ask", {"question": "What was 3M's capex?", "retry_of": "r1"})
    assert gone == [Event("error", {"error": "That answer is no longer held here."})]
    assert seen[-1] == ("/v1/preference", {"first": "r1", "second": "r2", "chosen": "second"})

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    assert client(httpx.MockTransport(down)).preference("r1", "r2", "first") is False


def test_a_search_and_a_click() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/search":
            return httpx.Response(200, json={"search_id": "s1", "filings": None, "results": []})
        return httpx.Response(204)

    api = client(httpx.MockTransport(handler))

    assert api.search("3M PFAS") == {"search_id": "s1", "filings": None, "results": []}
    assert api.click("s1", 0) is True
    unavailable = client(httpx.MockTransport(lambda r: httpx.Response(503, json={})))
    assert unavailable.search("3M PFAS") is None
