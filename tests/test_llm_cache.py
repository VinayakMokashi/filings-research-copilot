"""The model-call cache: repeats come from disk, keys separate models and parameters."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
from structlog.testing import capture_logs

from copilot.llm import FakeLLM, LLMResponse, Message, ModelRole, user
from copilot.llm.cache import CachedLLM, cache_key

MODELS: dict[ModelRole, str] = {"fast": "groq/qwen", "strong": "groq/gpt-oss"}


def test_a_repeated_call_is_answered_from_the_file(tmp_path: Path) -> None:
    fake = FakeLLM(["first answer", "second answer"])
    cached = CachedLLM(fake, tmp_path / "llm.jsonl", MODELS)

    one = cached.complete([user("What was 3M's capex?")], temperature=0.0)
    two = cached.complete([user("What was 3M's capex?")], temperature=0.0)

    assert (one.text, one.cached) == ("first answer", False)
    assert (two.text, two.cached) == ("first answer", True)
    assert len(fake.calls) == 1
    assert (cached.hits, cached.misses) == (1, 1)


def test_the_cache_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "llm.jsonl"
    CachedLLM(FakeLLM(["kept"]), path, MODELS).complete([user("q")])

    again = CachedLLM(FakeLLM([]), path, MODELS).complete([user("q")])

    assert (again.text, again.cached) == ("kept", True)


def test_a_line_cut_short_is_skipped_not_fatal(tmp_path: Path) -> None:
    path = tmp_path / "llm.jsonl"
    CachedLLM(FakeLLM(["kept"]), path, MODELS).complete([user("q")])
    with path.open("a", encoding="utf-8") as out:
        out.write('{"key": "abc", "response": {"te')

    cache = CachedLLM(FakeLLM([]), path, MODELS)

    assert cache.skipped == 1
    assert cache.complete([user("q")]).text == "kept"


def test_a_line_cut_inside_a_character_is_skipped_with_a_warning(tmp_path: Path) -> None:
    path = tmp_path / "llm.jsonl"
    first_run = CachedLLM(FakeLLM(["kept", "Revenue rose 5% — on pricing"]), path, MODELS)
    first_run.complete([user("q")])
    first_run.complete([user("cut")])
    data = path.read_bytes()
    path.write_bytes(data[: data.index("—".encode()) + 1])  # killed inside the em dash

    with capture_logs() as logs:
        after_the_kill = CachedLLM(FakeLLM(["new"]), path, MODELS)
    after_the_kill.complete([user("new")])  # appended right after the cut line
    next_run = CachedLLM(FakeLLM([]), path, MODELS)
    reader = CachedLLM(FakeLLM([]), tmp_path / "own.jsonl", MODELS, also_read=[path])

    assert logs == [
        {"event": "llm.cache.unreadable", "log_level": "warning", "path": str(path), "lines": 1}
    ]
    assert (after_the_kill.skipped, next_run.skipped, reader.skipped) == (1, 1, 1)
    assert next_run.complete([user("q")]).text == "kept"
    assert reader.complete([user("q")]).text == "kept"


_REPLY = asdict(LLMResponse(text="x", role="fast", model="groq/qwen", latency_s=0.0))


@pytest.mark.parametrize(
    "line",
    [
        "[]",
        "{}",
        '"text"',
        "null",
        '{"key": "k"}',
        '{"key": "k", "response": "text"}',
        '{"key": "k", "response": {"text": "and no other field"}}',
        json.dumps({"key": "k", "response": {**_REPLY, "unknown": 1}}),
        json.dumps({"key": ["k"], "response": _REPLY}),
    ],
)
def test_a_line_of_another_shape_is_skipped(tmp_path: Path, line: str) -> None:
    path = tmp_path / "llm.jsonl"
    CachedLLM(FakeLLM(["kept"]), path, MODELS).complete([user("q")])
    with path.open("a", encoding="utf-8") as out:
        out.write(line + "\n")

    cache = CachedLLM(FakeLLM([]), path, MODELS)

    assert cache.skipped == 1
    assert cache.complete([user("q")]).text == "kept"


def test_keys_separate_messages_parameters_roles_and_models() -> None:
    base = cache_key("groq/qwen", [user("q")], {"temperature": 0.0})

    assert cache_key("groq/qwen", [user("q")], {"temperature": 0.0}) == base
    assert cache_key("groq/qwen", [user("q2")], {"temperature": 0.0}) != base
    assert cache_key("groq/qwen", [user("q")], {"temperature": 0.7}) != base
    assert cache_key("groq/gpt-oss", [user("q")], {"temperature": 0.0}) != base


def test_a_model_s_fixed_settings_are_part_of_its_key(tmp_path: Path) -> None:
    """Qwen on Cerebras is always called without reasoning, so a reply cached from a call
    without that setting isn't replayed; a model with no fixed settings keeps its old key."""
    path = tmp_path / "llm.jsonl"
    models: dict[ModelRole, str] = {"fast": "cerebras/qwen-3.8-27b", "strong": "groq/gpt-oss"}
    plain = {"temperature": None, "max_tokens": None}
    with path.open("w", encoding="utf-8") as out:
        for role, model in models.items():
            reply = LLMResponse(text=f"old {role}", role=role, model=model, latency_s=0.0)
            key = cache_key(model, [user("q")], plain)
            out.write(json.dumps({"key": key, "response": asdict(reply)}) + "\n")

    cache = CachedLLM(FakeLLM(["new fast"]), path, models)

    assert cache.complete([user("q")], role="strong").text == "old strong"
    assert cache.complete([user("q")], role="fast").text == "new fast"


def test_roles_use_their_own_model_in_the_key(tmp_path: Path) -> None:
    fake = FakeLLM(["fast reply", "strong reply"])
    cached = CachedLLM(fake, tmp_path / "llm.jsonl", MODELS)

    fast = cached.complete([user("q")], role="fast")
    strong = cached.complete([user("q")], role="strong")

    assert (fast.text, strong.text) == ("fast reply", "strong reply")


def test_async_calls_share_the_cache(tmp_path: Path) -> None:
    fake = FakeLLM(["async answer"])
    cached = CachedLLM(fake, tmp_path / "llm.jsonl", MODELS)

    first = asyncio.run(cached.acomplete([user("q")]))
    second = cached.complete([user("q")])

    assert first.text == second.text == "async answer"
    assert second.cached


class _FellBack:
    """A client whose fallback model answered every call in place of the role's model."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(
        self, messages: Sequence[Message], *, role: ModelRole = "fast", **_: Any
    ) -> LLMResponse:
        self.calls += 1
        return LLMResponse(
            text="from the fallback",
            role=role,
            model="cerebras/gpt-oss-120b",
            latency_s=0.1,
            fallback_used=True,
        )

    async def acomplete(
        self, messages: Sequence[Message], *, role: ModelRole = "fast", **extra: Any
    ) -> LLMResponse:
        return self.complete(messages, role=role, **extra)


def test_a_fallback_model_s_reply_is_never_kept_as_the_role_s(tmp_path: Path) -> None:
    path = tmp_path / "llm.jsonl"
    fell_back = _FellBack()
    cached = CachedLLM(fell_back, path, MODELS)

    first = cached.complete([user("q")], role="strong")
    second = asyncio.run(cached.acomplete([user("q")], role="strong"))
    later = CachedLLM(FakeLLM(["the strong model's own"]), path, MODELS)

    assert (first.text, first.cached, second.cached) == ("from the fallback", False, False)
    assert fell_back.calls == 2
    assert later.complete([user("q")], role="strong").text == "the strong model's own"


def test_a_cache_answers_from_another_file_without_writing_to_it(tmp_path: Path) -> None:
    shared = tmp_path / "llm.jsonl"
    CachedLLM(FakeLLM(["from the shared file"]), shared, MODELS).complete([user("old")])
    before = shared.read_bytes()
    own = tmp_path / "hyde.jsonl"
    fake = FakeLLM(["a new call"])
    cached = CachedLLM(fake, own, MODELS, also_read=[shared])

    old = cached.complete([user("old")])
    new = cached.complete([user("new")])

    assert (old.text, old.cached) == ("from the shared file", True)
    assert (new.text, new.cached) == ("a new call", False)
    assert len(fake.calls) == 1
    assert shared.read_bytes() == before  # only the run's own file grows
    assert len(own.read_text(encoding="utf-8").splitlines()) == 1
