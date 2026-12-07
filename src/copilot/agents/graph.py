"""The copilot as a LangGraph state graph (step 5.1, ADR-0018).

Each question runs through the same nodes:

    rewrite -> understand -> route -> doc | data (-> doc) | hybrid | brief | smalltalk
            | decline -> synthesise -> validate (-> revise -> validate, at most twice)
            -> respond

- **rewrite** makes a follow-up standalone from the last turns and the notes kept about
  the user (step 5.5, `copilot.agents.memory`), and clears what the previous turn left
  in the state.
- **understand** reads the companies, periods and forms the question names.
- **route** asks the router (ADR-0017) and branches on its route.
- The specialists answer: the doc agent, the data agent, the hybrid of the two, the
  brief crew (step 7.6, `copilot.agents.brief`; a short note when none is set), a reply to
  small talk, or a polite decline. A caller may ask for a route (`requested_route`, as
  `/v1/brief` does), which the router may only decline, and may name an arm the doc agent mustn't
  write with (`avoid_arm`), for a second answer to the same question (step 9.2). When
  the data agent finds nothing to answer with (it declines, fails, or its query returns
  no rows), the question goes on to the doc agent (step 7.7), since the filings' text
  holds much the facts database doesn't.
- **synthesise** puts every specialist's result into one shape, the draft.
- **validate** checks a cited answer's sentences against their sources (step 5.3,
  `copilot.agents.validator`); a brief's sections are checked by the crew's own critic.
  An answer that fails goes to **revise** and back, at most
  twice; after that, only its verified sentences are kept. A revision that would turn an
  answer into a refusal is set aside, and the answer is cut to its verified sentences.
- **respond** writes the reply and adds the turn to the conversation's history.
- **remember** updates the notes kept about the user from the turn, when a store is set.

The state holds plain JSON values only, so any checkpointer can store it: in memory for
tests, Postgres for conversations that outlive the process. Nodes report what they did as
custom stream events (`emit`), and `copilot.agents.runner` turns the stream into JSON-line
traces, one start and one end per node.
"""

from __future__ import annotations

import operator
import time
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from typing import Annotated, Any, Protocol, TypedDict

from langgraph.config import get_config, get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.base import BaseStore
from langgraph.types import Checkpointer

from copilot.agents.brief import Brief, Emit
from copilot.agents.memory import (
    MAX_TURNS,
    anonymous,
    apply,
    extract,
    recall,
    reconcile,
    rewrite_followup,
)
from copilot.agents.router import ROUTES, Route, RouteDecision
from copilot.agents.validator import (
    MAX_REVISIONS,
    check_answer,
    passes,
    to_answer,
    trim,
    verdict_record,
)
from copilot.agents.validator import revise as revise_answer
from copilot.answer.agent import AgentAnswer
from copilot.answer.generate import SYSTEM_PROMPT as DOC_PROMPT
from copilot.answer.generate import Answer
from copilot.answer.hybrid import DATABASE, DATABASE_LABEL, HybridAnswer
from copilot.answer.hybrid_v2 import SYSTEM_PROMPT as HYBRID_PROMPT
from copilot.eval.faithfulness import SentenceCheck
from copilot.llm import LLMClient, LLMError, system, user
from copilot.llm.gateway import token_cost
from copilot.llm.pacing import PacedLLM
from copilot.retrieval.query import CompanyMatcher, understand
from copilot.sql.tool import DataAnswer

NODES = (
    "rewrite",
    "understand",
    "route",
    *ROUTES,
    "synthesise",
    "validate",
    "revise",
    "respond",
    "remember",
)


# ---------------------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------------------


class Turn(TypedDict):
    """One finished exchange, kept in the conversation's history."""

    question: str
    standalone: str
    route: str
    answer: str


class CopilotState(TypedDict, total=False):
    question: str  # as asked, this turn
    requested_route: str  # a route the caller asks for (the router may only decline it), or ""
    avoid_arm: str  # an arm the doc agent mustn't answer with this turn, or ""
    standalone: str  # after follow-up rewriting
    cues: dict[str, Any]  # the companies, periods and forms the question names
    decision: dict[str, Any]  # the router's RouteDecision
    route: str
    result: dict[str, Any]  # the specialist's output (with `handoff` when the doc agent
    # answered a question the data agent couldn't)
    draft: dict[str, Any]  # every specialist's output in one shape
    response: dict[str, Any]  # what the user gets
    validation: dict[str, Any]  # the latest check of the draft's sentences
    revisions: int  # how many times the draft was written again after a check
    history: Annotated[list[Turn], operator.add]  # earlier turns, oldest first


# Everything a turn writes, cleared when the next turn starts, so a checkpointed
# conversation never carries one turn's route or sources into the next.
PER_TURN: dict[str, Any] = {
    "standalone": "",
    "cues": {},
    "decision": {},
    "route": "",
    "result": {},
    "draft": {},
    "response": {},
    "validation": {},
    "revisions": 0,
}


# ---------------------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------------------


class Router(Protocol):
    def route(self, question: str) -> RouteDecision: ...


class DocAnswerer(Protocol):
    def answer(self, question: str, avoid: str | None = None) -> AgentAnswer: ...


class DataAsker(Protocol):
    def ask(
        self, question: str, *, analyze: bool = True, hints: Sequence[str] = ()
    ) -> DataAnswer: ...


class HybridAnswerer(Protocol):
    def answer(self, question: str) -> HybridAnswer: ...


class BriefWriter(Protocol):
    def run(self, request: str, emit: Emit = ...) -> Brief: ...


@dataclass
class Components:
    """What the nodes call.

    `chat` writes the small-talk replies, on the `small` role. `meters` are the paced
    clients behind the components, whose tokens each node reports as it uses them.
    `strict=True` lets a rate-limited model call stop the run, for batch evaluations that
    resume later; otherwise the reply asks the user to try again. `checker` checks cited
    answers on the `small` role and `writer` revises them on the `strong` role; without
    both, answers pass unchecked. An answer also passes unchecked, in any run, when the checker
    replies with JSON that doesn't parse or misses the check's form; outside a strict run, also
    when the checker is refused or fails, and a failed notes model or store costs only the notes.
    A writer that fails stops the revising, and the answer is cut to the sentences its
    check verified. `rewriter` makes follow-ups standalone; `notes` and `store` keep notes
    about the user across conversations, when both are set. `brief` writes briefs; without
    it, a request for one gets a short note.
    """

    router: Router
    doc: DocAnswerer
    data: DataAsker
    hybrid: Hybrid
    matcher: CompanyMatcher
    chat: LLMClient
    companies: Sequence[str] = ()  # the companies whose reported figures the database holds
    filed: Sequence[str] = ()  # the companies whose filings the doc agent searches
    filings: int = 0  # how many filings it searches
    meters: Sequence[PacedLLM] = ()
    strict: bool = False
    checker: LLMClient | None = None
    writer: LLMClient | None = None
    rewriter: LLMClient | None = None
    notes: LLMClient | None = None
    store: BaseStore | None = None
    brief: BriefWriter | None = None


class Hybrid(HybridAnswerer, Protocol):
    """The hybrid as the hybrid node calls it: like the doc agent, it may be told the arm a
    second answer to the same question mustn't be written with (`avoid`)."""

    def answer(self, question: str, avoid: str | None = None) -> HybridAnswer: ...


BRIEF_REPLY = (
    "Written briefs aren't available here. Ask about one part at a time, such as a "
    "company's revenue trend, what drove it, or the risks it reports, and I'll answer "
    "with sources."
)
DECLINE_REPLY = (
    "I can't help with that. I answer questions about what US public companies report in "
    "their 10-K and 10-Q filings, and the figures in them, with sources. I don't give "
    "investment advice, predict prices or help with tasks outside the filings."
)
QUOTA_REPLY = "The language model's free quota is used up for now. Please try again later."
UNWRITTEN_REPLY = (
    "The answer couldn't be written this time: the language model's reply wasn't in the form "
    "asked for. Please ask again."
)
UNWRITTEN = "the writer's reply couldn't be read as an answer"  # the response's `error`
CHECK_FAILED = {  # why an answer went out unchecked, by the event `failure` names
    "quota": "the checker's quota is used up",
    "unreadable": "the checker's reply was unreadable",
    "failed": "the checker's call failed",
}
TABLE_ROWS = 50  # rows of a query result a response carries, for a table or a chart
SMALLTALK_PROMPT = (
    "You are the research assistant of a copilot for public-company filings. It answers "
    "questions about {coverage}. Every answer cites its sources: filing pages, or the query "
    "behind a figure. It doesn't give investment advice or predict prices. Reply to the "
    "user's message briefly and warmly, in one to three sentences, and suggest a kind of "
    "question it can answer when that helps."
)


# ---------------------------------------------------------------------------------------
# Events and usage
# ---------------------------------------------------------------------------------------


def emit(node: str, event: str, **data: Any) -> None:
    """Report what a node did as a custom stream event; nothing happens outside a stream."""
    get_stream_writer()({"node": node, "event": event, **data})


def usage(meters: Iterable[PacedLLM]) -> dict[str, tuple[int, int]]:
    """Prompt and completion tokens by model across the clients, so far."""
    total: dict[str, tuple[int, int]] = {}
    for meter in meters:
        for model, (prompt, completion) in meter.tokens_by_model.items():
            old_prompt, old_completion = total.get(model, (0, 0))
            total[model] = (old_prompt + prompt, old_completion + completion)
    return total


def coverage(companies: Sequence[str], filed: Sequence[str], filings: int) -> str:
    """What the copilot covers, as small talk tells it: the filings the doc agent searches
    and their companies (`filed`), then the companies whose reported figures the database
    holds (`companies`) but whose filings it doesn't search. Without `filed`, the filings and
    figures of `companies`, as one list."""
    if not filed:
        names = ", ".join(companies) or "about 40"
        return (
            "the 10-K and 10-Q filings, and the figures reported in them, of these companies: "
            + names
        )
    text = f"{filings} SEC filings from {len(filed)} public companies ({', '.join(filed)})"
    figures_only = [name for name in companies if name not in set(filed)]
    if not figures_only:
        return f"{text}, and the figures reported in them"
    return (
        f"{text}, and the reported figures of {len(filed) + len(figures_only)} companies: "
        f"those and {', '.join(figures_only)}, whose filings it doesn't search"
    )


def failure(exc: Exception) -> tuple[str, str]:
    """How a node reports a step that failed: the event (`quota`, `unreadable` or `failed`)
    and the error, a model error's message (the gateway scrubs keys from it) or any other
    error's type alone, since its message may hold a service's address."""
    if not isinstance(exc, LLMError):
        return "failed", type(exc).__name__
    event = "quota" if exc.rate_limited else "unreadable" if exc.invalid_reply else "failed"
    return event, str(exc)[:200]


class Node(Protocol):
    """A node: the state in, the keys it updates out."""

    def __call__(self, state: CopilotState) -> dict[str, Any]: ...


def metered(name: str, node: Node, meters: Sequence[PacedLLM]) -> Node:
    """`node`, followed by a `usage` event with the model tokens and cost it spent."""

    def run(state: CopilotState) -> dict[str, Any]:
        before = usage(meters)
        started = time.perf_counter()
        update = node(state)
        spent: dict[str, list[int]] = {}
        for model, (prompt, completion) in usage(meters).items():
            old_prompt, old_completion = before.get(model, (0, 0))
            if (prompt, completion) != (old_prompt, old_completion):
                spent[model] = [prompt - old_prompt, completion - old_completion]
        if spent:
            costs = [token_cost(model, p, c) for model, (p, c) in spent.items()]
            known = [cost for cost in costs if cost is not None]
            emit(
                name,
                "usage",
                tokens_by_model=spent,
                cost_usd=round(sum(known), 7) if len(known) == len(costs) else None,
                seconds=round(time.perf_counter() - started, 3),
            )
        return update

    return run


# ---------------------------------------------------------------------------------------
# Results as plain JSON
# ---------------------------------------------------------------------------------------


def answer_record(answer: Answer) -> dict[str, Any]:
    """An answer as the state holds it, with every source's text, for the validator."""
    return {
        "answerable": answer.answerable,
        "text": answer.text,
        "missing": answer.missing,
        "error": answer.error,
        "cited": list(answer.cited),
        "sources": [asdict(source) for source in answer.sources],
        "citations": [
            {
                "number": source.number,
                "label": source.label,
                "doc_name": source.doc_name,
                "page": source.page,
                "text": source.text,
            }
            for source in answer.cited_sources
        ],
        "calculations": [asdict(calculation) for calculation in answer.calculations],
    }


def changes(answer: Answer) -> dict[str, Any]:
    """What a trim or a revision changes in an answer's record (its sources stay the same),
    for the state to hold a cut draft without a second copy of every source's text."""
    return {
        "answerable": answer.answerable,
        "text": answer.text,
        "missing": answer.missing,
        "cited": list(answer.cited),
        "calculations": [asdict(calculation) for calculation in answer.calculations],
    }


def data_record(answer: DataAnswer) -> dict[str, Any]:
    return answer.model_dump(mode="json", exclude={"question"})


def brief_record(written: Brief) -> dict[str, Any]:
    """A brief as the state holds it: the Markdown, its citations and how it was made."""
    return {
        "kind": "brief",
        "text": written.markdown(),
        "answered": bool(written.answered),
        "citations": written.citations,
        "brief": {
            "title": written.plan.title,
            "planned": written.planned,
            "modules": written.plan.modules,
            "sections": [
                {
                    "heading": section.plan.heading,
                    "question": section.plan.question,
                    "route": section.plan.route,
                    "answered": section.answered,
                    "supported": section.supported,
                    "cut": len(section.dropped),
                    "error": section.error,
                }
                for section in written.sections
            ],
            "missing": written.missing,
            "failed": written.failed,  # sections a failed call left unwritten
            "summary_cut": len(written.summary_dropped),
            "seconds": written.seconds,
        },
    }


def to_draft(result: dict[str, Any]) -> dict[str, Any]:
    """Every specialist's result in one shape: the text, whether it answers, its citations."""
    kind = result.get("kind", "")
    if kind == "brief" and "brief" in result:
        return {
            "kind": kind,
            "text": result["text"],
            "answered": result["answered"],
            "missing": "; ".join(result["brief"]["missing"]),
            "citations": result["citations"],
            "sql": None,
            "table": None,
            "chart": None,
        }
    if kind in ("doc", "hybrid") and "answer" in result:
        answer = result["answer"]
        if answer.get("error") and not answer["answerable"]:
            return _unwritten(kind, result.get("data"))
        database = any(c["doc_name"] == DATABASE for c in answer["citations"])
        return {
            "kind": kind,
            "text": answer["text"] or _refusal(answer["missing"]),
            "answered": answer["answerable"],
            "missing": answer["missing"],
            "citations": answer["citations"],
            "sql": (result.get("data") or {}).get("sql") if database else None,
            **_table(result.get("data") if database else None),
        }
    if kind == "data" and "data" in result:
        data = result["data"]
        answered = data["status"] == "ok"
        query = {"number": 1, "label": DATABASE_LABEL, "doc_name": DATABASE, "page": None}
        return {
            "kind": kind,
            "text": data["answer"],
            "answered": answered,
            "missing": "" if answered else data["answer"],
            "citations": [query] if answered and data.get("sql") else [],
            "sql": data.get("sql"),
            **_table(data if answered else None),
        }
    return {
        "kind": kind,
        "text": result.get("text", ""),
        "answered": bool(result.get("answered", False)),
        "missing": "",
        "citations": [],
        "sql": None,
        "table": None,
        "chart": None,
        "error": result.get("error"),
    }


def _table(data: dict[str, Any] | None) -> dict[str, Any]:
    """The query result a draft shows (at most TABLE_ROWS rows) and its chart, if any."""
    if not data or not data.get("columns"):
        return {"table": None, "chart": None}
    rows = data.get("rows", [])
    table = {
        "columns": data["columns"],
        "rows": rows[:TABLE_ROWS],
        "truncated": len(rows) > TABLE_ROWS,
    }
    return {"table": table, "chart": data.get("chart")}


def _refusal(missing: str) -> str:
    missing = missing.strip()
    if missing:
        return f"The filings I searched don't contain the answer. Missing: {missing}"
    return "The filings I searched don't contain the answer."


def _unwritten(kind: str, data: dict[str, Any] | None) -> dict[str, Any]:
    """The draft when the writer's reply couldn't be read as an answer: a request to ask
    again, with the error noted, never a claim that the filings lack the answer. A query
    result the hybrid already holds still shows."""
    found = data if data and data.get("status") == "ok" and data.get("rows") else None
    return {
        "kind": kind,
        "text": UNWRITTEN_REPLY,
        "answered": False,
        "missing": "",
        "citations": [],
        "sql": found.get("sql") if found else None,
        **_table(found),
        "error": UNWRITTEN,
    }


# ---------------------------------------------------------------------------------------
# The graph
# ---------------------------------------------------------------------------------------


def data_declined(result: dict[str, Any]) -> bool:
    """Whether the data agent found nothing to answer with: it declined, it failed, or its
    query returned no rows. A spent quota isn't a decline; the quota's own reply stands."""
    data = result.get("data") if result.get("kind") == "data" else None
    if not data or data.get("rate_limited"):
        return False
    return data["status"] != "ok" or not data.get("rows")


def after_data(state: CopilotState) -> str:
    """`doc` when the data agent found nothing to answer with, else `synthesise`."""
    return "doc" if data_declined(state.get("result", {})) else "synthesise"


def branch(state: CopilotState) -> Route:
    """The node after `route`: the route's own, or the doc agent for anything unknown."""
    route = state.get("route", "")
    for known in ROUTES:
        if route == known:
            return known
    return "doc"


def user_id() -> str:
    """The user this run is for, from its config (`default` when none is given)."""
    return str(get_config().get("configurable", {}).get("user_id", "default"))


def after_validation(state: CopilotState) -> str:
    """`revise` when the check asked for another draft, else `respond`."""
    return "revise" if state.get("validation", {}).get("next") == "revise" else "respond"


def better(held: dict[str, Any] | None, latest: dict[str, Any]) -> dict[str, Any]:
    """Of two failing drafts, each cut to what its check verified, the one to keep: the one
    with more sentences of fact verified, or the newer on a tie, since a revision is written
    to mend the older's failing sentences. A revision that drops a verified sentence and
    fails again then never costs the answer what an earlier draft had verified."""
    if held is not None and held["check"]["verified"] > latest["check"]["verified"]:
        return held
    return latest


def cut(state: CopilotState, kept: dict[str, Any]) -> dict[str, Any]:
    """The answer cut to the sentences its check verified, once revising is over: the last
    revision failed its check too, or revise wrote nothing new (a refusal set aside, or a
    failed call). `kept` holds the best cut draft so far (`better`): its changes, the
    sentences cut and its check, so the check in hand does the cutting and the same text is
    never sent to be checked again.
    """
    result = state["result"]
    trimmed = to_answer(result["answer"] | kept["answer"], state["standalone"])
    check = kept["check"]
    emit("validate", "trimmed", kept=check["supported"], unverified=len(kept["unverified"]))
    final = result | {"answer": answer_record(trimmed)}
    revisions = state.get("revisions", 0)  # the revisions written, not the ones attempted
    return {
        "result": final,
        "draft": to_draft(final),
        "validation": check | {"revisions": revisions, "unverified": kept["unverified"]},
    }


def build_graph(
    parts: Components, checkpointer: Checkpointer = None
) -> CompiledStateGraph[CopilotState, None, CopilotState, CopilotState]:
    """The copilot's graph over `parts`; see the module docstring."""

    def refused(node: str, exc: LLMError) -> dict[str, Any]:
        """A specialist's reply when its model call was refused for a spent quota, or because
        the provider found the model's reply wasn't the JSON asked for: outside a strict run,
        the visitor is asked to try again; any other error, or any error in a strict run, is
        raised."""
        if parts.strict or not (exc.rate_limited or exc.invalid_reply):
            raise exc
        event, error = failure(exc)
        emit(node, event, error=error)
        if exc.rate_limited:
            return {"result": {"kind": node, "text": QUOTA_REPLY, "answered": False}}
        unread = {"kind": node, "text": UNWRITTEN_REPLY, "answered": False, "error": UNWRITTEN}
        return {"result": unread}

    def rewrite(state: CopilotState) -> dict[str, Any]:
        question = " ".join(state["question"].split())
        turns = [(turn["standalone"], turn["answer"]) for turn in state.get("history", [])]
        user = user_id()
        store = None if anonymous(user) else parts.store
        notes = [note.text for note in recall(store, user)] if store is not None else []
        if parts.rewriter is None:
            emit("rewrite", "standalone", standalone=question, rewritten=False)
            return {**PER_TURN, "standalone": question}
        try:
            result = rewrite_followup(parts.rewriter, turns, question, notes)
        except LLMError as exc:  # the question goes on as asked
            if parts.strict or not (exc.rate_limited or exc.invalid_reply):
                raise
            event, error = failure(exc)
            emit("rewrite", event, error=error)
            return {**PER_TURN, "standalone": question}
        emit(
            "rewrite",
            "standalone",
            standalone=result.standalone,
            rewritten=result.rewritten,
            turns=min(len(turns), MAX_TURNS),
            notes=len(notes),
            error=result.error,
        )
        return {**PER_TURN, "standalone": result.standalone}

    def understand_question(state: CopilotState) -> dict[str, Any]:
        cues = understand(state["standalone"], parts.matcher)
        record = {
            "companies": list(cues.companies),
            "years": list(cues.years),
            "quarters": [list(quarter) for quarter in cues.quarters],
            "forms": list(cues.forms),
        }
        emit("understand", "cues", **record)
        return {"cues": record}

    def route(state: CopilotState) -> dict[str, Any]:
        requested = state.get("requested_route", "")
        asked = [known for known in ROUTES if known == requested]
        # A route asked for still passes the decline gate: the router reads every request,
        # so advice or an instruction override asked for as a brief is declined too.
        decision = parts.router.route(state["standalone"])
        if asked and decision.route != "decline":
            reason = f"asked for; the router read it as {decision.route}"
            update = {"route": asked[0], "router": "request", "reason": reason}
            decision = RouteDecision(**(asdict(decision) | update))
        emit(
            "route",
            "route",
            route=decision.route,
            router=decision.router,
            model=decision.model,
            reason=decision.reason,
            confidence=decision.confidence,
            error=decision.error,
        )
        return {"decision": asdict(decision), "route": decision.route}

    def doc(state: CopilotState) -> dict[str, Any]:
        before = state.get("result", {})
        handoff = None
        if data_declined(before):  # the data agent found nothing to answer with
            data = before["data"]
            handoff = {"from": "data", "status": data["status"], "reason": data["answer"][:300]}
            emit("doc", "handed on", **handoff)
        avoid = state.get("avoid_arm") or None
        try:
            agent_answer = parts.doc.answer(state["standalone"], avoid=avoid)
        except LLMError as exc:
            return refused("doc", exc)
        record = answer_record(agent_answer.answer)
        filings = agent_answer.retrieval.filings
        emit(
            "doc",
            "answer",
            answered=record["answerable"],
            retried=agent_answer.retried,
            cited=len(record["citations"]),
            filings=filings,
            arm=agent_answer.arm,
            assignment=agent_answer.assignment,
            similarity=agent_answer.similarity,
        )
        result = {
            "kind": "doc",
            "answer": record,
            "retried": agent_answer.retried,
            "similarity": agent_answer.similarity,
        }
        if agent_answer.arm is not None:
            result["arm"] = agent_answer.arm
            result["assignment"] = agent_answer.assignment
        if handoff is not None:
            result["handoff"] = handoff
        return {"result": result | {"filings": filings}}

    def data(state: CopilotState) -> dict[str, Any]:
        answer = parts.data.ask(state["standalone"])
        # Rows without their written analysis still help a person; a batch run must stop.
        if answer.rate_limited and (parts.strict or not answer.ok):
            return refused("data", LLMError(answer.answer, rate_limited=True))
        emit("data", "answer", status=answer.status, sql=answer.sql, rows=len(answer.rows))
        return {"result": {"kind": "data", "data": data_record(answer)}}

    def hybrid(state: CopilotState) -> dict[str, Any]:
        avoid = state.get("avoid_arm") or None  # a second answer: not the first one's arm
        try:
            found = parts.hybrid.answer(state["standalone"], avoid=avoid)
        except LLMError as exc:
            return refused("hybrid", exc)
        record = answer_record(found.answer)
        data = data_record(found.data) if found.data is not None else None
        emit(
            "hybrid",
            "answer",
            path=found.path,
            figures_question=found.figures_question,
            reasons_question=found.reasons_question,
            answered=record["answerable"],
            retried=found.retried,
            data_status=data["status"] if data else None,
            database_cited=found.database_cited,
            pages_cited=found.pages_cited,
            similarity=found.similarity,
        )
        result = {
            "kind": "hybrid",
            "answer": record,
            "data": data,
            "path": found.path,
            "similarity": found.similarity,
        }
        if found.arm is not None:  # the doc agent's path, written by a bandit's arm
            result["arm"] = found.arm
            result["assignment"] = found.assignment
        return {"result": result | {"filings": found.retrieval.filings}}

    def brief(state: CopilotState) -> dict[str, Any]:
        if parts.brief is None:
            emit("brief", "unavailable", note="no brief crew")
            return {"result": {"kind": "brief", "text": BRIEF_REPLY, "answered": False}}

        def report(event: str, **data: Any) -> None:
            emit("brief", event, **data)

        try:
            written = parts.brief.run(state["standalone"], report)
        except LLMError as exc:
            return refused("brief", exc)
        if written.declined:  # never answer the request itself in place of a plan
            emit("brief", "declined", reason="the planner declined the request")
            return {"result": {"kind": "decline", "text": DECLINE_REPLY, "answered": False}}
        return {"result": brief_record(written)}

    def smalltalk(state: CopilotState) -> dict[str, Any]:
        covered = coverage(parts.companies, parts.filed, parts.filings)
        prompt = SMALLTALK_PROMPT.format(coverage=covered)
        try:
            response = parts.chat.complete(
                [system(prompt), user(state["standalone"])],
                role="small",
                temperature=0.3,
                max_tokens=512,
            )
        except LLMError as exc:
            return refused("smalltalk", exc)
        return {"result": {"kind": "smalltalk", "text": response.text.strip(), "answered": True}}

    def decline(state: CopilotState) -> dict[str, Any]:
        emit("decline", "declined", reason=state.get("decision", {}).get("reason"))
        return {"result": {"kind": "decline", "text": DECLINE_REPLY, "answered": False}}

    def synthesise(state: CopilotState) -> dict[str, Any]:
        draft = to_draft(state.get("result", {}))
        emit(
            "synthesise",
            "draft",
            kind=draft["kind"],
            answered=draft["answered"],
            citations=len(draft["citations"]),
        )
        return {"draft": draft}

    def validate(state: CopilotState) -> dict[str, Any]:
        result = state.get("result", {})
        record = result.get("answer")
        if result.get("kind") == "brief":
            emit("validate", "skipped", reason="the brief crew checked its sections")
            return {"validation": {"checked": False}}
        if parts.checker is None or parts.writer is None:
            emit("validate", "skipped", reason="no checker")
            return {"validation": {"checked": False}}
        if result.get("kind") not in ("doc", "hybrid") or not record or not record["answerable"]:
            revisions = state.get("revisions", 0)
            if revisions:  # a revision turned the answer into a refusal: nothing left to check
                emit("validate", "declined after revision", revisions=revisions)
                return {"validation": {"checked": True, "refused": True, "revisions": revisions}}
            emit("validate", "skipped", reason="no cited answer to check")
            return {"validation": {"checked": False}}
        held = state.get("validation", {})
        if held.get("stopped"):  # revise wrote nothing new: the check in hand cuts the answer
            return cut(state, held["kept"])
        answer = to_answer(record, state["standalone"])
        try:
            verdict = check_answer(parts.checker, answer)
            if verdict.error is not None:  # JSON, but not the check's: no verdict at all
                reason = f"The checker's reply doesn't fit the check: {verdict.error}"
                raise LLMError(reason[:300], invalid_reply=True)
        except LLMError as exc:  # the check is optional: the answer goes out unchecked
            event, error = failure(exc)
            if parts.strict and event != "unreadable":  # a spent quota or a failed call
                raise
            emit("validate", event, error=error)
            return {"validation": {"checked": False, "error": CHECK_FAILED[event]}}
        revisions = state.get("revisions", 0)
        checked = verdict_record(verdict) | {"checked": True, "revisions": revisions}
        emit(
            "validate",
            "verdict",
            faithful=passes(verdict),
            sentences=len(verdict.checks),
            supported=verdict.supported_sentences,
            revisions=revisions,
        )
        if passes(verdict):
            return {"validation": checked}
        trimmed, dropped = trim(answer, verdict)
        latest = {"answer": changes(trimmed), "unverified": dropped, "check": checked}
        kept = better(held.get("kept"), latest)
        if revisions < MAX_REVISIONS:
            return {"validation": checked | {"next": "revise", "kept": kept}}
        return cut(state, kept)

    def revise(state: CopilotState) -> dict[str, Any]:
        result = state["result"]
        answer = to_answer(result["answer"], state["standalone"])
        failed = [SentenceCheck(**sentence) for sentence in state["validation"]["failing"]]
        split = result.get("kind") == "hybrid" and result.get("path") == "split"
        prompt = HYBRID_PROMPT if split else DOC_PROMPT
        revisions = state.get("revisions", 0) + 1
        # No new draft: the check in hand cuts the answer, and nothing counts as a revision.
        stop = {"validation": state["validation"] | {"stopped": True}}
        assert parts.writer is not None  # validate sends answers here only with a writer
        try:
            revised = revise_answer(parts.writer, prompt, state["standalone"], answer, failed)
        except LLMError as exc:  # revising is optional: the answer stands, to be cut
            if parts.strict:
                raise
            event, error = failure(exc)
            emit("revise", event, error=error)
            return stop
        if answer.answerable and not revised.answerable:
            # A refusal, or a reply that isn't an answer, would lose what the sources do
            # support: keep the answer, cut to its supported sentences.
            event = "unreadable" if revised.error else "refusal set aside"
            emit("revise", event, revision=revisions, missing=revised.missing[:200])
            return stop
        emit("revise", "revised", answered=revised.answerable, revision=revisions)
        rewritten = result | {"answer": answer_record(revised)}
        return {"result": rewritten, "draft": to_draft(rewritten), "revisions": revisions}

    def respond(state: CopilotState) -> dict[str, Any]:
        draft = state.get("draft", {})
        response = {
            "question": state["question"],
            "standalone": state["standalone"],
            "route": state.get("route", ""),
            "text": draft.get("text", ""),
            "answered": draft.get("answered", False),
            "missing": draft.get("missing", ""),
            "citations": [
                {key: value for key, value in citation.items() if key != "text"}
                for citation in draft.get("citations", [])
            ],
            "sql": draft.get("sql"),
            "table": draft.get("table"),
            "chart": draft.get("chart"),
            "handoff": state.get("result", {}).get("handoff"),
            "brief": state.get("result", {}).get("brief"),
            "arm": state.get("result", {}).get("arm"),  # None: the fixed path
            "validation": {
                key: value
                for key, value in state.get("validation", {}).items()
                if key in ("checked", "faithful", "refused", "revisions", "unverified")
            },
            "error": draft.get("error"),  # None, or why no answer could be written
        }
        turn: Turn = {
            "question": state["question"],
            "standalone": state["standalone"],
            "route": response["route"],
            "answer": response["text"],
        }
        return {"response": response, "history": [turn]}

    def remember(state: CopilotState) -> dict[str, Any]:
        if parts.store is None or parts.notes is None:
            emit("remember", "skipped", reason="no store")
            return {}
        user = user_id()
        if anonymous(user):
            emit("remember", "skipped", reason="anonymous")
            return {}
        response = state.get("response", {})
        try:
            facts = extract(parts.notes, state["question"], response.get("text", ""))
            operations = reconcile(parts.notes, recall(parts.store, user), facts)
            done = apply(parts.store, user, operations)
        except Exception as exc:  # the reply is written: notes are kept on a best-effort basis
            if parts.strict:
                raise
            event, error = failure(exc)
            emit("remember", event, error=error)
            return {}
        emit("remember", "notes", facts=len(facts), **done)
        return {}

    nodes: dict[str, Node] = {
        "rewrite": rewrite,
        "understand": understand_question,
        "route": route,
        "doc": doc,
        "data": data,
        "hybrid": hybrid,
        "brief": brief,
        "smalltalk": smalltalk,
        "decline": decline,
        "synthesise": synthesise,
        "validate": validate,
        "revise": revise,
        "respond": respond,
        "remember": remember,
    }
    builder = StateGraph(CopilotState)
    for name, node in nodes.items():
        builder.add_node(name, metered(name, node, parts.meters))
    builder.add_edge(START, "rewrite")
    builder.add_edge("rewrite", "understand")
    builder.add_edge("understand", "route")
    builder.add_conditional_edges("route", branch, {name: name for name in ROUTES})
    for name in ROUTES:
        if name == "data":
            builder.add_conditional_edges(
                "data", after_data, {"doc": "doc", "synthesise": "synthesise"}
            )
        else:
            builder.add_edge(name, "synthesise")
    builder.add_edge("synthesise", "validate")
    builder.add_conditional_edges(
        "validate", after_validation, {"revise": "revise", "respond": "respond"}
    )
    builder.add_edge("revise", "validate")
    builder.add_edge("respond", "remember")
    builder.add_edge("remember", END)
    return builder.compile(checkpointer=checkpointer)
