"""The canary's script (scripts/canary.py, ADR-0036): a day of questions to a stand-in API,
and the commit the live API says it runs, kept beside the commit of the checkout that asked.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

from copilot.eval.routing import RoutingQuery

ROOT = Path(__file__).resolve().parents[1]
QUESTION = RoutingQuery(
    id="r001",
    query="What risks does Acme Corp name in its annual report?",
    route="doc",
    seed="s01",
    origin="seed",
    split="dev",
)
LIVE, CHECKOUT = "1" * 40, "2" * 40  # invented commits


def script(name: str) -> ModuleType:
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stream(*events: tuple[str, dict[str, Any]]) -> str:
    return "".join(f"event: {kind}\ndata: {json.dumps(data)}\n\n" for kind, data in events)


ANSWERED = stream(
    ("meta", {"request_id": "r1", "thread_id": "t1"}),
    ("event", {"event": "route", "route": "doc"}),
    ("response", {"answered": True, "route": "doc", "arm": "fast", "cached": False}),
    ("done", {}),
)


def run_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, health: httpx.Response
) -> tuple[int, dict[str, Any], list[str]]:
    """The canary's main on one question, against a stand-in API whose /health replies
    `health`. Returns the exit code, the day's canary.json and the requests made."""
    module = script("canary")
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        if request.url.path == "/health":
            return health
        return httpx.Response(200, text=ANSWERED, headers={"content-type": "text/event-stream"})

    real = httpx.Client
    monkeypatch.setattr(
        module.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(module, "load_queries", lambda split: [QUESTION])
    monkeypatch.setenv("GITHUB_SHA", CHECKOUT)
    monkeypatch.delenv("CANARY_ID_TOKEN", raising=False)
    out = tmp_path / "canary"

    code = module.main(
        ["--api-url", "http://api", "--date", "2026-12-03", "--per-day", "1", "--out", str(out)]
    )
    return code, json.loads((out / "canary.json").read_text(encoding="utf-8")), seen


def test_a_day_keeps_the_commit_the_live_api_runs_beside_the_checkouts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    health = httpx.Response(200, json={"status": "ok", "commit": LIVE})

    code, day, seen = run_day(tmp_path, monkeypatch, health)

    assert code == 0
    assert (day["commit"], day["api_commit"]) == (CHECKOUT, LIVE)
    kept = json.loads((tmp_path / "canary" / "history.json").read_text(encoding="utf-8"))
    assert kept["api_commit"] == LIVE
    assert "rows" not in kept
    # Asked once the questions are done, so a cold start still falls on the first question
    assert seen == ["POST /v1/ask", "GET /health"]


@pytest.mark.parametrize(
    "health",
    [
        httpx.Response(503, text="Service Unavailable"),
        httpx.Response(200, text="<html>not the API</html>"),
        httpx.Response(200, json=["not", "an", "object"]),
        httpx.Response(200, json={"status": "ok"}),
    ],
)
def test_a_health_that_cant_be_read_costs_the_day_nothing(
    health: httpx.Response, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, day, _ = run_day(tmp_path, monkeypatch, health)

    assert code == 0
    assert day["api_commit"] is None
    assert day["summary"]["ok"] == 1
