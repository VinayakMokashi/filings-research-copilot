"""A disk cache for model calls, so experiments can be re-run without spending quota again.

Free model tiers allow a few hundred thousand tokens a day, and an evaluation run asks
the same questions many times while one part of the pipeline changes. `CachedLLM` wraps
any client: a call whose model, messages and parameters have been seen before returns the
stored response (marked `cached=True`) instead of calling the model.

Entries are appended to a JSON Lines file as they arrive, so an interrupted run keeps
everything it has paid for. A line that can't be read, such as one cut short when a run
was killed mid-write (even inside a character), or JSON of another shape, is skipped,
counted and logged as a warning, and the call it held is made again.
`also_read` names other cache files to answer from without writing to them, so a run can
replay calls another run made while keeping its own new calls apart, in a file no other
process appends to.

The key includes the model the role resolves to, so changing a role's model never returns
another model's answer, and the settings the gateway always sends with that model (such as
reasoning turned off), so a reply made under other settings is never replayed. For the
same reason, a reply a fallback model served (`fallback_used`) is passed on but not kept:
under the role model's key, a later run would replay it as that model's own. Sampling at
a non-zero temperature is still cached: a cached run replays the same sample, which is
what makes it repeatable.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from copilot.llm.base import LLMClient, LLMResponse, Message, ModelRole
from copilot.llm.gateway import model_params
from copilot.logs import get_logger

log = get_logger(__name__)


def cache_key(model: str, messages: Sequence[Message], params: Mapping[str, Any]) -> str:
    payload = {
        "model": model,
        "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        "params": dict(sorted(params.items())),
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _entry(line: bytes) -> tuple[str, dict[str, Any]] | None:
    """A file line's key and stored response, or None for a line that can't be read: one
    cut short, even inside a character, or one of another shape."""
    try:
        record = json.loads(line.decode("utf-8"))
        key, response = record["key"], record["response"]
        LLMResponse(**response)  # every field a reply needs, and no other
    except (ValueError, TypeError, KeyError):  # ValueError: not UTF-8, or not JSON
        return None
    if not isinstance(key, str) or not isinstance(response, dict):
        return None
    return key, response


class CachedLLM:
    """An LLM client that answers repeated calls from a JSON Lines file."""

    def __init__(
        self,
        client: LLMClient,
        path: Path,
        models: Mapping[ModelRole, str],
        also_read: Sequence[Path] = (),
    ) -> None:
        self._client = client
        self._path = path
        self._models = dict(models)
        self._lock = threading.Lock()
        self._entries: dict[str, dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0
        self.skipped = 0
        for source in [*also_read, path]:
            self._load(source)

    def _load(self, path: Path) -> None:
        if not path.exists():
            return
        unreadable = 0
        # Bytes, decoded line by line: a line cut inside a character spoils only itself.
        with path.open("rb") as lines:
            for line in lines:
                if not line.strip():
                    continue
                entry = _entry(line)
                if entry is None:
                    unreadable += 1
                    continue
                key, response = entry
                self._entries[key] = response
        if unreadable:
            self.skipped += unreadable
            log.warning("llm.cache.unreadable", path=str(path), lines=unreadable)

    def _key(
        self,
        messages: Sequence[Message],
        role: ModelRole,
        temperature: float | None,
        max_tokens: int | None,
        extra: Mapping[str, Any],
    ) -> str:
        model = self._models.get(role, role)
        params = {
            "temperature": temperature,
            "max_tokens": max_tokens,
            **model_params(model),
            **extra,
        }
        return cache_key(model, messages, params)

    def _cached(self, key: str) -> LLMResponse | None:
        stored = self._entries.get(key)
        if stored is None:
            return None
        self.hits += 1
        return replace(LLMResponse(**stored), cached=True)

    def _store(self, key: str, response: LLMResponse) -> None:
        if response.fallback_used:  # another model's reply: see the module docstring
            return
        stored: dict[str, Any] = asdict(response)
        record = {"key": key, "response": stored}
        with self._lock:
            self._entries[key] = stored
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8", newline="\n") as out:
                out.write(json.dumps(record, ensure_ascii=False) + "\n")

    def complete(
        self,
        messages: Sequence[Message],
        *,
        role: ModelRole = "fast",
        temperature: float | None = None,
        max_tokens: int | None = None,
        **extra: Any,
    ) -> LLMResponse:
        key = self._key(messages, role, temperature, max_tokens, extra)
        cached = self._cached(key)
        if cached is not None:
            return cached
        self.misses += 1
        response = self._client.complete(
            messages, role=role, temperature=temperature, max_tokens=max_tokens, **extra
        )
        self._store(key, response)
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
        key = self._key(messages, role, temperature, max_tokens, extra)
        cached = self._cached(key)
        if cached is not None:
            return cached
        self.misses += 1
        response = await self._client.acomplete(
            messages, role=role, temperature=temperature, max_tokens=max_tokens, **extra
        )
        self._store(key, response)
        return response
