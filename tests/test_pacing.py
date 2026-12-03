"""The paced client's retries: a reply the provider refused as invalid JSON is tried again in
batch work, and once more, at once, in interactive use; other failures are tried once. And
its pauses, which threads and tasks sharing a client wait for in turn."""

from __future__ import annotations

import asyncio
import itertools
import threading
import time
from datetime import date
from typing import Any, cast

import pytest
from litellm.exceptions import AuthenticationError, BadRequestError
from litellm.router import Router
from litellm.types.utils import ModelResponse
from pydantic import SecretStr

from copilot.config import Settings
from copilot.llm import FakeLLM, LLMError, LLMGateway, LLMResponse, ModelRole, user
from copilot.llm.fallback import CappedFallback, MemorySpend
from copilot.llm.pacing import RETRY_PAUSE_S, PacedLLM

UNREADABLE = LLMError("The small model call failed: json_validate_failed", invalid_reply=True)
REFUSED = LLMError("The small model call failed: RateLimitError", rate_limited=True)
BAD_KEY = LLMError("The small model call failed: AuthenticationError")


class _Failing:
    """Fails with each of `errors` in turn, then replies."""

    def __init__(self, *errors: LLMError) -> None:
        self.errors = list(errors)
        self.calls = 0

    def complete(self, messages: Any, **kwargs: Any) -> LLMResponse:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return LLMResponse(text="{}", role="small", model="fake/small", latency_s=0.0)

    async def acomplete(self, messages: Any, **kwargs: Any) -> LLMResponse:
        return self.complete(messages, **kwargs)


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The paced client's waits, recorded instead of slept."""
    recorded: list[float] = []
    monkeypatch.setattr("copilot.llm.pacing.time.sleep", recorded.append)
    return recorded


def test_a_batch_tries_a_refused_json_reply_again(waits: list[float]) -> None:
    client = _Failing(UNREADABLE)

    response = PacedLLM(client, pause_s=0.0).complete([user("hi")], role="small")

    assert response.text == "{}"
    assert client.calls == 2
    assert waits == [RETRY_PAUSE_S]


def test_interactive_use_tries_a_refused_json_reply_once_more_at_once(
    waits: list[float],
) -> None:
    client = _Failing(UNREADABLE)

    response = PacedLLM(client, pause_s=0.0, attempts=1).complete([user("hi")], role="small")

    assert response.text == "{}"
    assert client.calls == 2
    assert waits == []


def test_interactive_use_gives_up_after_a_second_refused_json_reply(waits: list[float]) -> None:
    client = _Failing(UNREADABLE, UNREADABLE)

    with pytest.raises(LLMError) as raised:
        PacedLLM(client, pause_s=0.0, attempts=1).complete([user("hi")], role="small")

    assert raised.value.invalid_reply
    assert client.calls == 2
    assert waits == []


def test_async_interactive_use_tries_a_refused_json_reply_once_more(waits: list[float]) -> None:
    client = _Failing(UNREADABLE)
    paced = PacedLLM(client, pause_s=0.0, attempts=1)

    response = asyncio.run(paced.acomplete([user("hi")], role="small"))

    assert response.text == "{}"
    assert client.calls == 2


@pytest.mark.parametrize("attempts", [1, 4])
def test_a_bad_request_is_never_tried_again(waits: list[float], attempts: int) -> None:
    client = _Failing(BAD_KEY)

    with pytest.raises(LLMError):
        PacedLLM(client, pause_s=0.0, attempts=attempts).complete([user("hi")])

    assert client.calls == 1
    assert waits == []


def test_interactive_use_does_not_retry_a_rate_limit(waits: list[float]) -> None:
    client = _Failing(REFUSED)

    with pytest.raises(LLMError):
        PacedLLM(client, pause_s=0.0, attempts=1).complete([user("hi")])

    assert client.calls == 1
    assert waits == []


# --- Pauses, for one caller and for several sharing a client --------------------------------

PAUSE_S = 0.2  # a call's 1,000 tokens under a limit of 300,000 a minute


class _Clocked:
    """Notes when each call starts; every call uses 1,000 tokens."""

    def __init__(self) -> None:
        self.starts: list[float] = []
        self._lock = threading.Lock()

    def complete(self, messages: Any, *, role: ModelRole = "fast", **_: Any) -> LLMResponse:
        with self._lock:
            self.starts.append(time.perf_counter())
        return LLMResponse(
            text="ok",
            role=role,
            model="groq/m",
            latency_s=0.0,
            prompt_tokens=900,
            completion_tokens=100,
        )

    async def acomplete(self, messages: Any, **kwargs: Any) -> LLMResponse:
        return self.complete(messages, **kwargs)


def _gaps(starts: list[float]) -> list[float]:
    return [later - earlier for earlier, later in itertools.pairwise(sorted(starts))]


def test_a_lone_caller_waits_for_its_call_s_tokens_to_be_earned_back(
    waits: list[float],
) -> None:
    paced = PacedLLM(_Clocked(), pause_s=3.0, tokens_per_minute=8_000)

    paced.complete([user("q")])

    assert waits == [7.5]  # 1,000 tokens at 8,000 a minute


def test_threads_sharing_a_paced_client_wait_their_turn() -> None:
    model = _Clocked()
    paced = PacedLLM(model, pause_s=0.0, tokens_per_minute=300_000)
    writers = [threading.Thread(target=paced.complete, args=([user("q")],)) for _ in range(4)]

    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()

    gaps = _gaps(model.starts)
    assert len(gaps) == 3
    assert min(gaps) >= 0.75 * PAUSE_S


def test_tasks_sharing_a_paced_client_wait_their_turn() -> None:
    model = _Clocked()
    paced = PacedLLM(model, pause_s=0.0, tokens_per_minute=300_000)

    async def together() -> None:
        await asyncio.gather(*(paced.acomplete([user("q")]) for _ in range(3)))

    asyncio.run(together())

    gaps = _gaps(model.starts)
    assert len(gaps) == 2
    assert min(gaps) >= 0.75 * PAUSE_S


def test_a_client_that_does_not_pause_lets_calls_run_at_once() -> None:
    # Interactive use: the brief crew's writers don't wait for each other.
    meeting = threading.Barrier(4, timeout=5)

    class _Meeting:
        def complete(self, messages: Any, *, role: ModelRole = "fast", **_: Any) -> LLMResponse:
            meeting.wait()  # returns once all four calls are in flight
            return LLMResponse(text="ok", role=role, model="groq/m", latency_s=0.0)

        async def acomplete(self, messages: Any, **kwargs: Any) -> LLMResponse:
            return self.complete(messages, **kwargs)

    paced = PacedLLM(_Meeting(), pause_s=0.0, attempts=1)
    failures: list[BaseException] = []

    def ask() -> None:
        try:
            paced.complete([user("q")])
        except threading.BrokenBarrierError as exc:
            failures.append(exc)

    writers = [threading.Thread(target=ask) for _ in range(4)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()

    assert failures == []


# --- On the API's stack: the paced client, the paid fallback, then the gateway -----------------


class _Router:
    """Stands in for LiteLLM's router: raises each of `errors` in turn, then replies."""

    def __init__(self, *errors: Exception) -> None:
        self.errors = list(errors)
        self.calls = 0

    def completion(self, **_: Any) -> Any:
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        message = {"role": "assistant", "content": '{"supported": true}'}
        return ModelResponse(model="openai/gpt-oss-20b", choices=[{"index": 0, "message": message}])


def _api_client(router: _Router, paid: FakeLLM, spend: MemorySpend) -> PacedLLM:
    settings = Settings(_env_file=None, groq_api_key=SecretStr("test-groq-key"))
    groq = LLMGateway(settings, router=cast(Router, router))
    capped = CappedFallback(groq, paid, spend, 0.5, today=lambda: date(2026, 12, 2))
    return PacedLLM(capped, pause_s=0.0, attempts=1)


def test_a_visitor_s_refused_json_reply_is_asked_of_groq_again_not_the_paid_model(
    waits: list[float],
) -> None:
    body = '{"error": {"type": "invalid_request_error", "code": "json_validate_failed"}}'
    router = _Router(BadRequestError(message=body, llm_provider="groq", model="m"))
    paid, spend = FakeLLM(["a paid reply"]), MemorySpend()

    response = _api_client(router, paid, spend).complete([user("check")], role="small")

    assert response.text == '{"supported": true}'
    assert router.calls == 2
    assert paid.calls == []
    assert spend.by_day == {}


@pytest.mark.parametrize(
    "error",
    [
        AuthenticationError(message="Invalid API Key", llm_provider="groq", model="m"),
        BadRequestError(
            message='{"error": {"code": "invalid_request_error"}}', llm_provider="groq", model="m"
        ),
    ],
)
def test_a_visitor_s_bad_request_is_made_once(waits: list[float], error: Exception) -> None:
    router = _Router(error)
    paid = FakeLLM(["a paid reply"])

    with pytest.raises(LLMError):
        _api_client(router, paid, MemorySpend()).complete([user("check")])

    assert router.calls == 1
    assert paid.calls == []
