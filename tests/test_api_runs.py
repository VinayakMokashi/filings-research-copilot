"""One copilot run at a time, over real connections: the API served by uvicorn on a local
port, with visitors who hang up mid-run, queue up behind a run, or find the copilot busy."""

from __future__ import annotations

import gc
import socket
import threading
import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

from copilot.api import app as api
from copilot.api.quotas import MemoryQuotas
from copilot.api.runs import Run, wait_for_turn
from copilot.api.services import MemoryFeedback, Services
from copilot.ingest.pdf import Page, write_pages

QUESTION = "What did Acme spend on new plants in fiscal 2022?"
TICK_S = 0.05


class Ticking:
    """A run that reports progress every `TICK_S`, as the brief crew does, then answers;
    it notes whether it was stopped before its answer."""

    def __init__(self, ticks: int = 200) -> None:
        self.ticks = ticks
        self.runs = 0
        self.stopped_early = threading.Event()

    def record(self, thread_id: str, turn: Any) -> None:
        pass

    def details(self, thread_id: str) -> dict[str, Any]:
        return {}

    def stream(
        self,
        question: str,
        *,
        thread_id: str,
        user_id: str = "default",
        route: str | None = None,
        avoid_arm: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        self.runs += 1
        base = {"thread": thread_id, "turn": 1}
        answered = False
        try:
            yield base | {"type": "start", "node": "doc"}
            for tick in range(self.ticks):
                time.sleep(TICK_S)
                yield base | {"type": "event", "event": "progress", "tick": tick}
            answered = True
            reply = {"question": question, "standalone": question, "route": "doc"}
            yield base | {"type": "response", "text": "Acme spent $420 million.", **reply}
        finally:
            if not answered:
                self.stopped_early.set()


def make_services(tmp_path: Path, copilot: Ticking) -> Services:
    pages = tmp_path / "pages"
    page = Page("ACME_2022_10K", 0, "Acme built two plants.", None, ())
    write_pages([page], pages / "ACME_2022_10K.jsonl")
    return Services(
        copilot=copilot,
        feedback=MemoryFeedback(),
        pages_dir=pages,
        checks=lambda: {"llm_key": True},
    )


@contextmanager
def serving(services: Services) -> Iterator[str]:
    """The API served by uvicorn in a thread, on a free local port; its base URL."""
    app = api.create_app(services)
    config = uvicorn.Config(app, log_config=None, log_level="warning", timeout_graceful_shutdown=5)
    server = uvicorn.Server(config)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        assert soon(lambda: server.started, within=10.0), "the server didn't start"
        host, port = sock.getsockname()
        yield f"http://{host}:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10.0)
        sock.close()


def soon(condition: Callable[[], bool], within: float) -> bool:
    """Whether `condition` holds within `within` seconds, checked every 10 ms."""
    deadline = time.monotonic() + within
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)
    return True


def ask_until(http: httpx.Client, needle: str, visitor: str = "visitor-0001") -> None:
    """Ask, read the stream until a line holds `needle`, then hang up, as a closed tab does."""
    headers = {"X-Visitor-ID": visitor}
    with http.stream("POST", "/v1/ask", json={"question": QUESTION}, headers=headers) as reply:
        for line in reply.iter_lines():
            if needle in line:
                return
    raise AssertionError(f"the stream ended before {needle!r}")


def kinds(http: httpx.Client, visitor: str) -> list[str]:
    """A whole question's event names."""
    reply = http.post("/v1/ask", json={"question": QUESTION}, headers={"X-Visitor-ID": visitor})
    if reply.status_code != 200:
        return [f"HTTP {reply.status_code}"]
    lines = reply.text.splitlines()
    return [line.split(":", 1)[1].strip() for line in lines if line.startswith("event:")]


def test_a_visitor_who_hangs_up_frees_the_turn_at_the_runs_next_event(tmp_path: Path) -> None:
    copilot = Ticking()
    services = make_services(tmp_path, copilot)
    gc.disable()  # the turn must come back without the garbage collector's help
    try:
        with serving(services) as url, httpx.Client(base_url=url, timeout=10.0) as http:
            ask_until(http, '"progress"')
            hung_up = time.monotonic()
            freed = soon(lambda: not services.lock.locked(), within=3.0)
            took = time.monotonic() - hung_up
            copilot.ticks = 1
            after = kinds(http, "visitor-0002")
    finally:
        gc.enable()

    assert freed
    assert took < 1.0
    assert copilot.stopped_early.is_set()  # the run stopped; it didn't go on to its answer
    assert after[-2:] == ["response", "done"]  # the next visitor's question ran at once


def test_visitors_waiting_for_their_turn_hold_no_worker_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    services = make_services(tmp_path, Ticking(ticks=1))
    monkeypatch.setattr(api, "BUSY_WAIT_S", 8.0)
    waiting = 50  # more than the 40 worker threads every sync endpoint shares
    services.lock.acquire()  # a long run has the turn
    try:
        with serving(services) as url:
            queued, timings = anyio.run(crowd, url, waiting)
    finally:
        services.lock.release()

    assert queued == waiting
    assert timings["/health"] < 1.0
    assert timings["/v1/sources/ACME_2022_10K/0"] < 1.0


async def crowd(url: str, waiting: int) -> tuple[int, dict[str, float]]:
    """`waiting` questions queued for their turn, then a health check and a cited page:
    how many were queued, and how long each of the two took."""
    limits = httpx.Limits(max_connections=waiting + 10)
    queued = 0
    all_queued = anyio.Event()
    timings: dict[str, float] = {}
    async with httpx.AsyncClient(base_url=url, timeout=20.0, limits=limits) as http:

        async def ask(visitor: str) -> None:
            nonlocal queued
            headers = {"X-Visitor-ID": visitor}
            body = {"question": QUESTION}
            async with http.stream("POST", "/v1/ask", json=body, headers=headers) as reply:
                async for line in reply.aiter_lines():
                    if line == "event: meta":
                        queued += 1
                        if queued == waiting:
                            all_queued.set()

        async with anyio.create_task_group() as group:
            for number in range(waiting):
                group.start_soon(ask, f"visitor-{number:04d}")
            with anyio.move_on_after(5.0):
                await all_queued.wait()
            for path in ("/health", "/v1/sources/ACME_2022_10K/0"):
                started = time.perf_counter()
                assert (await http.get(path)).status_code == 200
                timings[path] = time.perf_counter() - started
            group.cancel_scope.cancel()  # the queued visitors hang up
    return queued, timings


def test_a_question_that_never_gets_its_turn_costs_no_quota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copilot = Ticking(ticks=30)
    services = make_services(tmp_path, copilot)
    services.per_visitor, services.total = 1, 3
    quotas = services.quotas
    assert isinstance(quotas, MemoryQuotas)
    monkeypatch.setattr(api, "BUSY_WAIT_S", 0.3)
    with serving(services) as url, httpx.Client(base_url=url, timeout=10.0) as http:
        running = threading.Thread(target=kinds, args=(http, "visitor-aaaa"))
        running.start()  # a run of about 1.5 s has the turn
        assert soon(services.lock.locked, within=3.0)
        busy = kinds(http, "visitor-bbbb")
        ask_until(http, "event: meta", visitor="visitor-cccc")  # leaves while waiting
        running.join()
        assert soon(lambda: sum(quotas.counts.values()) == 1, within=3.0)
        copilot.ticks = 1
        again = kinds(http, "visitor-bbbb")
        left = kinds(http, "visitor-cccc")

    assert busy == ["meta", "error", "done"]
    assert again[-2:] == ["response", "done"]  # the busy reply left its question
    assert left[-2:] == ["response", "done"]  # and so did leaving before the turn came
    assert sum(quotas.counts.values()) == 3  # one question each, the total included


def test_a_brief_out_of_time_ends_with_a_message_before_cloud_run_would_cut_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copilot = Ticking()  # 10 s of progress before its answer
    services = make_services(tmp_path, copilot)
    monkeypatch.setattr(api, "REQUEST_BUDGET_S", 0.8)
    services.lock.acquire()
    threading.Timer(0.3, services.lock.release).start()  # another run ends 0.3 s in
    started = time.monotonic()
    with TestClient(api.create_app(services)) as client:
        reply = client.post("/v1/brief", json={"question": "A brief on Acme's 2022."})
    took = time.monotonic() - started

    events = [line for line in reply.text.splitlines() if line.startswith(("event:", "data:"))]
    assert events[-4:-2] == ["event: error", f'data: {{"error": "{api.TOO_LONG}"}}']
    assert events[-2] == "event: done"
    assert took < 2.0  # the wait counted: 0.3 s of it, then 0.5 s of the run
    assert soon(lambda: not services.lock.locked(), within=1.0)  # the run stopped too
    assert copilot.stopped_early.is_set()


def test_waiting_for_the_turn_takes_it_once_it_is_free() -> None:
    lock = threading.Lock()
    lock.acquire()
    threading.Timer(0.2, lock.release).start()

    assert anyio.run(wait_for_turn, lock, 5.0)
    assert lock.locked()
    assert not anyio.run(wait_for_turn, lock, 0.1)  # held: nobody gives it back
    lock.release()


def test_a_run_holds_the_lock_until_it_stops_and_then_closes_its_steps() -> None:
    lock = threading.Lock()
    closed = threading.Event()

    def steps() -> Generator[int]:
        try:
            for number in range(1000):
                time.sleep(0.01)
                yield number
        finally:
            closed.set()

    async def read_three() -> list[int]:
        assert lock.acquire(blocking=False)
        run = Run(lock, steps)
        run.start()
        seen: list[int] = []
        async for number in run.events():
            seen.append(number)
            if len(seen) == 3:
                break
        run.stop()
        return seen

    assert anyio.run(read_three) == [0, 1, 2]
    assert soon(lambda: not lock.locked(), within=1.0)
    assert closed.is_set()
