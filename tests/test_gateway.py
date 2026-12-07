"""Gateway tests. LiteLLM's `mock_response` serves replies locally, so no network is used."""

from __future__ import annotations

import asyncio
import re
import traceback
from typing import Any, cast

import pytest
from litellm.exceptions import (
    APIConnectionError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from litellm.router import Router
from litellm.types.utils import ModelResponse
from pydantic import SecretStr

from copilot.config import Settings
from copilot.llm import LLMError, LLMGateway, user
from copilot.llm.gateway import (
    api_key_for,
    build_router,
    model_params,
    paid_settings,
    provider_of,
    role_models,
    token_cost,
)

# --- Happy paths through a real LiteLLM router ---------------------------------------------


def test_complete_returns_text_usage_and_model(settings: Settings) -> None:
    response = LLMGateway(settings).complete([user("hi")], mock_response="Hello there")

    assert response.text == "Hello there"
    assert response.role == "fast"
    assert response.model == settings.llm_fast_model
    assert (response.prompt_tokens, response.completion_tokens) == (10, 20)
    assert response.latency_s >= 0
    assert response.fallback_used is False


def test_strong_role_uses_the_strong_model(settings: Settings) -> None:
    response = LLMGateway(settings).complete([user("hi")], role="strong", mock_response="ok")

    assert response.model == settings.llm_strong_model


def test_inline_reasoning_is_kept_out_of_the_answer(settings: Settings) -> None:
    response = LLMGateway(settings).complete(
        [user("sql please")], mock_response="<think>join two tables</think>SELECT 1"
    )

    assert response.text == "SELECT 1"
    assert response.reasoning == "join two tables"


def test_provider_reasoning_field_is_kept(settings: Settings) -> None:
    groq_reply = ModelResponse(
        model="openai/gpt-oss-120b",
        choices=[{"message": {"role": "assistant", "content": "ready", "reasoning": "plan"}}],
    )

    response = LLMGateway(settings).complete([user("hi")], role="strong", mock_response=groq_reply)

    assert (response.text, response.reasoning) == ("ready", "plan")


def test_async_completion(settings: Settings) -> None:
    gateway = LLMGateway(settings)

    response = asyncio.run(gateway.acomplete([user("hi")], role="strong", mock_response="async ok"))

    assert response.text == "async ok"
    assert response.model == settings.llm_strong_model


def test_fallback_served_reply_is_reported(settings: Settings) -> None:
    router = Router(
        model_list=[
            {
                "model_name": "fast",
                "litellm_params": {
                    "model": "groq/qwen/qwen3.8-27b",
                    "api_key": "k",
                    "mock_response": "litellm.InternalServerError",
                },
            },
            {
                "model_name": "fallback-1",
                "litellm_params": {
                    "model": "cerebras/gpt-oss-120b",
                    "api_key": "k",
                    "mock_response": "from the fallback",
                },
            },
        ],
        fallbacks=[{"fast": ["fallback-1"]}],
        num_retries=0,
        disable_cooldowns=True,
    )

    response = LLMGateway(settings, router=router).complete([user("hi")])

    assert response.text == "from the fallback"
    assert response.model == "cerebras/gpt-oss-120b"
    assert response.fallback_used is True


# --- Responses shaped like live provider replies ---------------------------------------------


class _StubRouter:
    """Returns one fixed response, shaped like a live router call."""

    def __init__(self, raw: ModelResponse) -> None:
        self.raw = raw

    def completion(self, **_: Any) -> Any:
        return self.raw

    async def acompletion(self, **_: Any) -> Any:
        return self.raw


def _routed(served: str, deployment: str, group: str) -> ModelResponse:
    raw = ModelResponse(
        model=served, choices=[{"index": 0, "message": {"role": "assistant", "content": "ok"}}]
    )
    raw._hidden_params = {
        "litellm_model_name": deployment,
        "additional_headers": {"x-litellm-model-group": group},
    }
    return raw


def _gateway_returning(settings: Settings, raw: ModelResponse) -> LLMGateway:
    return LLMGateway(settings, router=cast(Router, _StubRouter(raw)))


def test_live_groq_reply_names_the_configured_model(settings: Settings) -> None:
    # Groq answers with its own id ("openai/gpt-oss-120b"), without the "groq/" prefix.
    raw = _routed("openai/gpt-oss-120b", settings.llm_strong_model, "strong")

    response = _gateway_returning(settings, raw).complete([user("hi")], role="strong")

    assert response.model == settings.llm_strong_model
    assert response.fallback_used is False


def test_reply_from_a_fallback_group_is_flagged(settings: Settings) -> None:
    raw = _routed("gpt-oss-120b", "cerebras/gpt-oss-120b", "fallback-1")

    response = _gateway_returning(settings, raw).complete([user("hi")], role="strong")

    assert response.model == "cerebras/gpt-oss-120b"
    assert response.fallback_used is True


def test_a_reply_without_choices_becomes_an_llm_error(settings: Settings) -> None:
    with pytest.raises(LLMError, match="no choices"):
        _gateway_returning(settings, ModelResponse(choices=[])).complete([user("hi")])


# --- Cost -------------------------------------------------------------------------------------


def test_priced_models_report_a_cost(settings: Settings) -> None:
    response = LLMGateway(settings).complete([user("hi")], mock_response="ok")

    assert response.cost_usd is not None
    assert response.cost_usd > 0


def test_models_missing_from_the_price_map_have_unknown_cost() -> None:
    settings = Settings(
        _env_file=None,
        groq_api_key=SecretStr("test-groq-key"),
        llm_fast_model="groq/not-in-the-price-map",
    )

    response = LLMGateway(settings).complete([user("hi")], mock_response="ok")

    assert response.cost_usd is None


def test_token_cost_prices_known_models_and_leaves_others_unknown(settings: Settings) -> None:
    one_call = token_cost(settings.llm_strong_model, 1000, 100)

    assert one_call is not None
    assert one_call > 0
    assert token_cost(settings.llm_strong_model, 2000, 200) == pytest.approx(2 * one_call)
    assert token_cost("groq/not-in-the-price-map", 1000, 100) is None


# --- Failures -----------------------------------------------------------------------------------


class _FailingRouter:
    """Stands in for a LiteLLM router whose retries and fallbacks are all exhausted."""

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def completion(self, **_: Any) -> Any:
        raise self.exc

    async def acompletion(self, **_: Any) -> Any:
        raise self.exc


def _gateway_failing_with(settings: Settings, exc: Exception) -> LLMGateway:
    return LLMGateway(settings, router=cast(Router, _FailingRouter(exc)))


def test_rate_limits_are_flagged(settings: Settings) -> None:
    exc = RateLimitError(message="slow down", llm_provider="groq", model="m")

    with pytest.raises(LLMError) as info:
        _gateway_failing_with(settings, exc).complete([user("hi")])

    assert info.value.rate_limited is True
    assert "RateLimitError" in str(info.value)


def test_a_reached_spend_limit_counts_as_a_spent_quota(settings: Settings) -> None:
    body = '{"error": {"message": "spend limit reached", "code": "blocked_api_access"}}'
    exc = BadRequestError(message=body, llm_provider="groq", model="m")

    with pytest.raises(LLMError) as info:
        _gateway_failing_with(settings, exc).complete([user("hi")])

    assert info.value.rate_limited is True


def test_a_reply_groq_refused_as_invalid_json_is_flagged(settings: Settings) -> None:
    body = (
        '{"error": {"message": "Failed to validate JSON.", "type": "invalid_request_error",'
        ' "code": "json_validate_failed", "failed_generation": ""}}'
    )
    exc = BadRequestError(message=body, llm_provider="groq", model="m")

    with pytest.raises(LLMError) as info:
        _gateway_failing_with(settings, exc).complete([user("hi")])

    assert info.value.invalid_reply is True
    assert info.value.rate_limited is False


def test_other_failures_become_llm_errors(settings: Settings) -> None:
    exc = APIConnectionError(message="unreachable", llm_provider="groq", model="m")

    with pytest.raises(LLMError) as info:
        asyncio.run(_gateway_failing_with(settings, exc).acomplete([user("hi")]))

    assert info.value.rate_limited is False


@pytest.mark.parametrize("asynchronous", [False, True])
def test_a_failed_call_names_the_roles_model_and_the_errors_class(
    settings: Settings, asynchronous: bool
) -> None:
    exc = APIConnectionError(message="unreachable", llm_provider="groq", model="m")
    gateway = _gateway_failing_with(settings, exc)

    def call_small() -> None:
        if asynchronous:
            asyncio.run(gateway.acomplete([user("hi")], role="small"))
        else:
            gateway.complete([user("hi")], role="small")

    with pytest.raises(LLMError) as info:
        call_small()

    assert info.value.model == settings.llm_small_model
    assert info.value.error_type == "APIConnectionError"


def test_error_messages_never_contain_api_keys(settings: Settings) -> None:
    leaked = "gsk_" + "A1b2C3d4" * 3
    exc = APIConnectionError(
        message=f"upstream echoed test-groq-key and {leaked}", llm_provider="groq", model="m"
    )

    with pytest.raises(LLMError) as info:
        _gateway_failing_with(settings, exc).complete([user("hi")])

    assert "test-groq-key" not in str(info.value)
    assert leaked not in str(info.value)
    assert "[redacted]" in str(info.value)


def _call(gateway: LLMGateway, asynchronous: bool) -> None:
    if asynchronous:
        asyncio.run(gateway.acomplete([user("hi")]))
    else:
        gateway.complete([user("hi")])


@pytest.mark.parametrize("asynchronous", [False, True])
def test_a_logged_traceback_of_a_failure_shows_no_key(
    settings: Settings, asynchronous: bool
) -> None:
    # A logged traceback prints an error's cause and context too, so the scrubbed error
    # must not carry the provider's own exception, which quotes the key here.
    leaked = "gsk_" + "A1b2C3d4" * 3
    bad_key = AuthenticationError(
        message=f"Invalid API Key: {leaked} (test-groq-key)", llm_provider="groq", model="m"
    )

    with pytest.raises(LLMError) as info:
        _call(_gateway_failing_with(settings, bad_key), asynchronous)

    logged = "".join(traceback.format_exception(info.value))
    assert info.value.__cause__ is None
    assert info.value.__context__ is None
    assert "AuthenticationError: " in logged
    assert "[redacted]" in logged
    assert "test-groq-key" not in logged
    assert not re.search(r"gsk_[A-Za-z0-9_-]{8,}", logged)


def test_repeated_failures_keep_their_real_cause(settings: Settings) -> None:
    # Without disable_cooldowns, the second call would fail with "No deployments available".
    gateway = LLMGateway(settings)
    bad_key = AuthenticationError(message="invalid api key", llm_provider="groq", model="m")

    for _ in range(2):
        with pytest.raises(LLMError, match="AuthenticationError"):
            gateway.complete([user("hi")], mock_response=bad_key)


# --- Router construction -------------------------------------------------------------------


def test_provider_and_key_lookup() -> None:
    settings = Settings(
        _env_file=None, groq_api_key=SecretStr("g"), cerebras_api_key=SecretStr("c")
    )

    assert provider_of("groq/openai/gpt-oss-120b") == "groq"
    assert provider_of("gpt-4o") == ""
    assert api_key_for("groq/openai/gpt-oss-120b", settings) == "g"
    assert api_key_for("cerebras/gpt-oss-120b", settings) == "c"
    assert api_key_for("openrouter/qwen/q3", settings) is None


def test_router_has_one_deployment_per_role_and_the_fallback_chain() -> None:
    settings = Settings(
        _env_file=None, llm_fallback_models="cerebras/gpt-oss-120b,openrouter/qwen/q3"
    )

    router = build_router(settings)

    assert [d["model_name"] for d in router.registry().all()] == [
        "strong",
        "fast",
        "small",
        "fallback-1",
        "fallback-2",
    ]
    assert router.settings().fallbacks == [
        {"strong": ["fallback-1", "fallback-2"]},
        {"fast": ["fallback-1", "fallback-2"]},
        {"small": ["fallback-1", "fallback-2"]},
    ]


def test_qwen_on_cerebras_is_called_without_reasoning() -> None:
    settings = Settings(_env_file=None, llm_fast_model="cerebras/qwen-3.8-27b")

    deployments = build_router(settings).registry().all()
    params = {d["model_name"]: d["litellm_params"] for d in deployments}

    assert params["fast"]["reasoning_effort"] == "none"
    assert "reasoning_effort" not in params["strong"]
    assert model_params("groq/qwen/qwen3.8-27b") == {}


def test_router_without_fallbacks_has_no_chain() -> None:
    router = build_router(Settings(_env_file=None))

    assert [d["model_name"] for d in router.registry().all()] == ["strong", "fast", "small"]
    assert not router.settings().fallbacks


def test_with_the_paid_fallback_on_neither_router_has_a_chain() -> None:
    # LiteLLM's chain would answer a refused call before the capped fallback could count it.
    settings = Settings(
        _env_file=None, llm_fallback_models="cerebras/gpt-oss-120b", llm_paid_daily_usd=0.5
    )

    for router in (build_router(settings), build_router(paid_settings(settings))):
        assert [d["model_name"] for d in router.registry().all()] == ["strong", "fast", "small"]
        assert not router.settings().fallbacks


def test_role_models_names_each_role_s_model() -> None:
    settings = Settings(_env_file=None, llm_small_model="groq/some-small-model")

    assert role_models(settings) == {
        "strong": "groq/openai/gpt-oss-120b",
        "fast": "groq/qwen/qwen3.8-27b",
        "small": "groq/some-small-model",
    }
