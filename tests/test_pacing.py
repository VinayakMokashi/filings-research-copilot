"""The paced client's retries: a reply the provider refused as invalid JSON is tried again in
batch work, and once more, at once, in interactive use; other failures are tried once."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, cast

import pytest
from litellm.exceptions import AuthenticationError, BadRequestError
from litellm.router import Router
from litellm.types.utils import ModelResponse
from pydantic import SecretStr

from copilot.config import Settings
from copilot.llm import FakeLLM, LLMError, LLMGateway, LLMResponse, user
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
