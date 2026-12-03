"""Preference pairs from what readers and the validator chose (step 9.2, ADR-0035).

A pair is one prompt with a chosen and a rejected answer: the input of preference tuning
such as DPO (Rafailov et al., 2023). Each pair is written in TRL's conversational
preference format, and its source, labeller and ids go to a metadata line beside it.

- **The prompt** is the answer prompt the copilot used: its instructions, the numbered
  sources, and the question as read. The doc agent and the hybrid each have their own
  (`copilot.answer.generate`, `copilot.answer.hybrid_v2`), and the hybrid uses its own
  only on its split path: on its doc path the doc agent writes the answer. When the two
  answers were written from different sources, their sources weren't kept (an answer from
  the cache), or a hybrid answer doesn't say its path, the prompt is the question alone,
  and the metadata says so.
- **The answers** are the texts readers saw, after the calculator filled in the figures.

Three sources:

- `retry`: a reader's pick between an answer and its second answer ("neither" makes no
  pair);
- `ratings`: an answer rated up against one rated down, for the same question as read (a
  rating a reader changed counts once, as the last one);
- `validator`: the revision that passed the validator's check against the draft that
  failed it, judged by the validator's model, not a person.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Any

from copilot.answer import generate, hybrid_v2
from copilot.answer.context import Source
from copilot.api.cache import normalise_question
from copilot.llm import Message, assistant, user

READER = "a reader"
READERS = "readers' ratings"
VALIDATOR = "the validator's model"
MAX_PAIRS_A_QUESTION = 10  # opposite ratings of one question make at most this many pairs

PromptBuilder = Callable[[str, Sequence[Source]], list[Message]]


@dataclass(frozen=True, slots=True)
class Pair:
    prompt: list[Message]
    chosen: str
    rejected: str
    source: str  # retry, ratings or validator
    labeller: str
    ids: tuple[str, ...]  # the request ids, or a run's question id
    prompt_kind: str  # "sources": the answer prompt; "question": the question alone

    def trl(self) -> dict[str, Any]:
        """The pair in TRL's conversational preference format."""
        return {
            "prompt": self.prompt,
            "chosen": [assistant(self.chosen)],
            "rejected": [assistant(self.rejected)],
        }

    def meta(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "labeller": self.labeller,
            "ids": list(self.ids),
            "prompt": self.prompt_kind,
        }


def _sources(exchange: Mapping[str, Any]) -> list[Source]:
    return [
        Source(
            int(source["number"]),
            str(source["doc_name"]),
            int(source["page"]),
            str(source["label"]),
            str(source["text"]),
            0,
        )
        for source in exchange.get("sources") or []
    ]


def _shown(sources: Sequence[Source]) -> list[tuple[int, str, int]]:
    return [(source.number, source.doc_name, source.page) for source in sources]


def _writer(kind: str | None, path: str | None) -> PromptBuilder | None:
    """The answer prompt an answer was written under: the doc agent's for its answers and
    for the hybrid's doc path (a question about one filing, which the doc agent answers),
    the hybrid's own for its split path; None when that isn't known."""
    if kind == "doc" or (kind == "hybrid" and path == "doc"):
        return generate.answer_messages
    if kind == "hybrid" and path == "split":
        return hybrid_v2.answer_messages
    return None


def prompt_for(
    question: str, kind: str | None, *exchanges: Mapping[str, Any]
) -> tuple[list[Message], str]:
    """The answer prompt behind the exchanges' answers, when they share their sources and
    the path that wrote them (`path`, for a hybrid answer) is known; otherwise the question
    alone."""
    sources = [_sources(exchange) for exchange in exchanges]
    same = bool(sources[0]) and all(_shown(s) == _shown(sources[0]) for s in sources)
    paths = {exchange.get("path") for exchange in exchanges}
    build = _writer(kind, paths.pop() if len(paths) == 1 else None)
    if same and build is not None:
        return build(question, sources[0]), "sources"
    return [user(question)], "question"


def retry_pairs(preferences: Iterable[Mapping[str, Any]]) -> list[Pair]:
    """A pair from each pick of one answer over its second answer, or the other way."""
    pairs = []
    for preference in preferences:
        chosen = preference.get("chosen")
        first, second = preference.get("first") or {}, preference.get("second") or {}
        if chosen not in ("first", "second") or not first or not second:
            continue
        good, bad = (first, second) if chosen == "first" else (second, first)
        if good.get("text") == bad.get("text"):
            continue
        question = str(first.get("standalone") or first.get("question") or "")
        prompt, kind = prompt_for(question, first.get("kind"), good, bad)
        ids = (str(good.get("request_id")), str(bad.get("request_id")))
        pairs.append(Pair(prompt, good["text"], bad["text"], "retry", READER, ids, kind))
    return pairs


def _rated(rating: Mapping[str, Any]) -> str | None:
    """The request whose answer a rating rates, from the rating or the exchange it keeps."""
    exchange = rating.get("exchange")
    found = rating.get("request_id") or (
        exchange.get("request_id") if isinstance(exchange, Mapping) else None
    )
    return str(found) if found else None


def _stored(rating: Mapping[str, Any]) -> str:
    """When a rating was stored, as text in time order ("2026-12-03 12:00:05+00:00")."""
    return str(rating.get("created") or "")


def latest_ratings(feedback: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Each answer's last rating, in the order given: a reader who changes a rating sends
    it again for the same request, and only the last one stands. Ratings are ordered by
    when they were stored (`created`, a time or its text, as a copy keeps it), and as given
    when that doesn't tell them apart; a rating that names no request stands alone."""
    ratings = list(feedback)
    last: dict[str, int] = {}
    for position, rating in enumerate(ratings):
        request = _rated(rating)
        if request is None:
            continue
        held = last.get(request)
        if held is None or _stored(rating) >= _stored(ratings[held]):
            last[request] = position
    kept = set(last.values())
    return [rating for n, rating in enumerate(ratings) if _rated(rating) is None or n in kept]


def rating_pairs(feedback: Iterable[Mapping[str, Any]]) -> list[Pair]:
    """Pairs from answers rated up and down for the same question as read, at most
    `MAX_PAIRS_A_QUESTION` a question; a changed rating counts once, as the last one."""
    by_question: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
    for rating in latest_ratings(feedback):
        exchange = rating.get("exchange")
        if not exchange or rating.get("rating") not in ("up", "down"):
            continue
        key = normalise_question(str(exchange.get("standalone") or ""))
        by_question.setdefault(key, {"up": [], "down": []})[rating["rating"]].append(exchange)
    pairs = []
    for rated in by_question.values():
        made = 0
        for good, bad in product(rated["up"], rated["down"]):
            if made == MAX_PAIRS_A_QUESTION or good.get("text") == bad.get("text"):
                continue
            prompt, kind = prompt_for(str(good["standalone"]), good.get("kind"), good, bad)
            ids = (str(good.get("request_id")), str(bad.get("request_id")))
            pairs.append(Pair(prompt, good["text"], bad["text"], "ratings", READERS, ids, kind))
            made += 1
    return pairs


def validator_pair(
    question: str,
    kind: str | None,
    final: Mapping[str, Any],
    draft: str | None,
    ids: tuple[str, ...],
) -> Pair | None:
    """The revision that passed the validator's check over the draft it sent back."""
    validation = final.get("validation") or {}
    passed = validation.get("checked") and validation.get("faithful")
    if not draft or not passed or draft == final.get("text"):
        return None
    prompt, prompt_kind = prompt_for(question, kind, final)
    return Pair(prompt, str(final["text"]), draft, "validator", VALIDATOR, ids, prompt_kind)


def exchange_validator_pairs(feedback: Iterable[Mapping[str, Any]]) -> list[Pair]:
    """Validator pairs from the exchanges kept with ratings, whatever their rating, one for
    each answer however often it was rated."""
    pairs = []
    for rating in latest_ratings(feedback):
        exchange = rating.get("exchange") or {}
        if exchange.get("revisions"):
            pair = validator_pair(
                str(exchange.get("standalone") or ""),
                exchange.get("kind"),
                exchange,
                exchange.get("draft"),
                (str(exchange.get("request_id")),),
            )
            if pair is not None:
                pairs.append(pair)
    return pairs


def run_validator_pairs(
    answers: Mapping[str, Mapping[str, Any]],
    drafts: Mapping[str, Mapping[str, Any]],
    questions: Mapping[str, str],
) -> list[Pair]:
    """Validator pairs from a local evaluation run of the copilot: its answers, its drafts
    before validation and its questions, by id."""
    pairs = []
    for question_id, final in answers.items():
        draft = drafts.get(question_id)
        if not final.get("revisions") or draft is None or question_id not in questions:
            continue
        pair = validator_pair(
            questions[question_id], final.get("kind"), final, draft.get("text"), (question_id,)
        )
        if pair is not None:
            pairs.append(pair)
    return pairs
