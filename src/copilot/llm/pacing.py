"""Pacing for batch jobs on free model tiers: space out calls, retry rate limits, add up usage.

Groq's free tier allows about 8,000 tokens a minute per model. A batch of a hundred calls
sent back to back runs into that limit within seconds, so `PacedLLM` waits after every
call that actually reached the model (cache hits cost nothing and don't wait): a fixed
pause, or, when it knows the limit, the time the limit takes to earn back the tokens the
call used, whichever is longer. An answer call of 4,000 tokens under a limit of 8,000 a
minute waits 30 seconds; a short rewrite waits the fixed pause. It also retries a
rate-limited call after a growing pause, and a call whose JSON reply the provider refused
(`LLMError.invalid_reply`), and adds up the latency and tokens of the calls it makes, in
all and by model, so a run can report what it cost. A run's spent budget
(`BudgetSpentError`) is never retried: no wait lifts it. Nor is any other failure, such as
a bad key or request. Interactive use asks for one attempt: a quick fallback or apology
beats minutes of waiting for a quota. A refused JSON reply is the exception: it is the
model's slip on one call, so even then it is tried once more, at once.

Threads and tasks that share a client which pauses take turns: one call, with its retries
and its pause, runs before the next one starts, so the brief crew's parallel writers keep
to the limit as one thread would. A client that doesn't pause (interactive use) lets its
calls run at once. The counts are kept under a lock, since threads share a client.
"""

from __future__ import annotations

import asyncio
import itertools
import threading
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import AbstractContextManager, asynccontextmanager, nullcontext
from typing import Any

from copilot.llm.base import BudgetSpentError, LLMClient, LLMError, LLMResponse, Message, ModelRole

ATTEMPTS = 4
RETRY_PAUSE_S = 30.0
TURN_POLL_S = 0.05  # how often a task waiting for its turn looks again


def _retry_pause(exc: LLMError, attempt: int, attempts: int) -> float | None:
    """Seconds to wait before trying a failed call again, or None to give up.

    A rate limit, or a reply the provider refused as JSON that doesn't parse, is tried up to
    `attempts` times, after a growing pause. With one attempt (interactive use), the refused
    reply still gets one more try, at once. Nothing else is tried again.
    """
    if isinstance(exc, BudgetSpentError) or not (exc.rate_limited or exc.invalid_reply):
        return None
    if attempt < attempts:
        return RETRY_PAUSE_S * attempt
    if exc.invalid_reply and attempt == 1:
        return 0.0
    return None


class PacedLLM:
    """Wraps a client for batch work; see the module docstring."""

    def __init__(
        self,
        client: LLMClient,
        pause_s: float = 3.0,
        tokens_per_minute: int | None = None,
        attempts: int = ATTEMPTS,
    ) -> None:
        self._client = client
        self._pause_s = pause_s
        self._tokens_per_minute = tokens_per_minute
        self._attempts = max(1, attempts)
        self.calls = 0
        self.latency_s = 0.0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.tokens_by_model: dict[str, tuple[int, int]] = {}  # model: (prompt, completion)
        self._lock = threading.Lock()
        pauses = pause_s > 0 or tokens_per_minute is not None
        self._one_at_a_time = threading.Lock() if pauses else None

    def _turn(self) -> AbstractContextManager[object]:
        """A thread's turn to call, held for the call, its retries and its pause, so that
        threads sharing a client that pauses wait for each other's pauses."""
        return self._one_at_a_time if self._one_at_a_time is not None else nullcontext()

    @asynccontextmanager
    async def _aturn(self) -> AsyncIterator[None]:
        """`_turn` for a task, waited for without blocking its event loop."""
        turns = self._one_at_a_time
        if turns is None:
            yield
            return
        while not turns.acquire(blocking=False):
            await asyncio.sleep(TURN_POLL_S)
        try:
            yield
        finally:
            turns.release()

    def reset(self) -> None:
        self.calls, self.latency_s, self.prompt_tokens, self.completion_tokens = 0, 0.0, 0, 0
        self.tokens_by_model = {}

    def pause_after(self, response: LLMResponse) -> float:
        """Seconds to wait after a call; see the module docstring."""
        if response.cached:
            return 0.0
        tokens = (response.prompt_tokens or 0) + (response.completion_tokens or 0)
        limit = self._tokens_per_minute
        return max(self._pause_s, 60.0 * tokens / limit if limit else 0.0)

    def _count(self, response: LLMResponse) -> None:
        with self._lock:
            self.calls += 1
            self.latency_s += response.latency_s
            self.prompt_tokens += response.prompt_tokens or 0
            self.completion_tokens += response.completion_tokens or 0
            prompt, completion = self.tokens_by_model.get(response.model, (0, 0))
            self.tokens_by_model[response.model] = (
                prompt + (response.prompt_tokens or 0),
                completion + (response.completion_tokens or 0),
            )

    def complete(
        self,
        messages: Sequence[Message],
        *,
        role: ModelRole = "fast",
        temperature: float | None = None,
        max_tokens: int | None = None,
        **extra: Any,
    ) -> LLMResponse:
        with self._turn():
            for attempt in itertools.count(1):
                try:
                    response = self._client.complete(
                        messages, role=role, temperature=temperature, max_tokens=max_tokens, **extra
                    )
                    break
                except LLMError as exc:
                    wait = _retry_pause(exc, attempt, self._attempts)
                    if wait is None:
                        raise
                    if wait:
                        time.sleep(wait)
            self._count(response)
            if pause := self.pause_after(response):
                time.sleep(pause)
        return response

    async def acomplete(
        self,
        messages: Sequence[Message],
        *,
        role: ModelRole = "fast",
        temperature: float | None = None,
        max_tokens: int | None = None,
        **extra: Any,
    ) -> LLMResponse:
        async with self._aturn():
            for attempt in itertools.count(1):
                try:
                    response = await self._client.acomplete(
                        messages, role=role, temperature=temperature, max_tokens=max_tokens, **extra
                    )
                    break
                except LLMError as exc:
                    wait = _retry_pause(exc, attempt, self._attempts)
                    if wait is None:
                        raise
                    if wait:
                        await asyncio.sleep(wait)
            self._count(response)
            if pause := self.pause_after(response):
                await asyncio.sleep(pause)
        return response
