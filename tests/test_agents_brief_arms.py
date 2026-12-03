"""The brief crew writes on the doc agent's fixed arm: briefs never consult the answer bandit."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import cast

from copilot.agents.build import brief_crew, without_arms
from copilot.answer.agent import DocAgent
from copilot.answer.bandit import ARMS, Choice
from copilot.llm import FakeLLM, Message, ModelRole
from copilot.retrieval.query import CompanyMatcher, Filing
from copilot.retrieval.search import Hit, Searcher
from copilot.sql.tool import DataAgent

FILINGS = [Filing("ACME_2022_10K", "Acme", "10k", 2022)]
PAGE = "Acme names supply chain disruption as the main risk to its fiscal 2022 results."
ANSWER = "Acme names supply chain disruption as a risk [1]."
PLAN = {
    "title": "Acme in fiscal 2022",
    "sections": [
        {"heading": "Risks", "question": "What risks does Acme's 2022 10-K name?", "route": "doc"},
        {
            "heading": "Results",
            "question": "How did Acme's revenue change from 2021 to 2022, and why?",
            "route": "hybrid",  # one company, two years, a 10-K: the doc agent's path
        },
    ],
}


class Pages:
    """A searcher that finds the same page whatever the query."""

    def search(
        self,
        query: str,
        mode: str = "hybrid",
        limit: int = 20,
        doc_names: Sequence[str] | None = None,
        *,
        passage: bool = False,
    ) -> list[Hit]:
        return [Hit("p1", 1.0, "ACME_2022_10K", 0, (12,), "1A", PAGE, tokens=14)]


class Bandit:
    """An answer bandit that counts each time it is asked, and picks an arm on a paid client
    that has no reply to give."""

    def __init__(self) -> None:
        self.asked = 0
        self.paid = FakeLLM([])

    def choose(self, avoid: str | None = None) -> Choice:
        self.asked += 1
        return Choice(ARMS["fast"], "policy", self.paid)


def model() -> FakeLLM:
    """The planner, the writer and the editor, each known by its prompt."""

    def reply(messages: Sequence[Message], role: ModelRole) -> str:
        prompt = messages[0]["content"]
        if prompt.startswith("You plan research briefs"):
            return json.dumps(PLAN)
        if prompt.startswith("You edit research briefs"):
            return json.dumps({"summary": ANSWER})
        return json.dumps({"answerable": True, "answer": ANSWER, "calculations": []})

    return FakeLLM(reply)


def doc_agent(llm: FakeLLM, bandit: Bandit) -> DocAgent:
    matcher = CompanyMatcher(["Acme"], {"Acme": None})
    return DocAgent(cast(Searcher, Pages()), matcher, FILINGS, llm, rewrites=(), arms=bandit)


def test_a_brief_never_consults_the_answer_bandit_or_runs_its_arms() -> None:
    bandit, llm = Bandit(), model()
    doc = doc_agent(llm, bandit)

    written = brief_crew(doc, cast(DataAgent, None), llm, None, strict=False).run(
        "Write a brief on Acme's 2022 risks and results."
    )

    assert [section.answered for section in written.sections] == [True, True]
    assert (bandit.asked, bandit.paid.calls) == (0, [])
    assert doc.arms is bandit  # the copilot's own doc route keeps its bandit


def test_without_arms_shares_everything_but_the_bandit() -> None:
    bandit, llm = Bandit(), model()
    doc = doc_agent(llm, bandit)

    fixed = without_arms(doc)

    assert fixed.arms is None
    assert doc.arms is bandit
    assert (fixed.searcher, fixed.filings, fixed.llm) == (doc.searcher, doc.filings, doc.llm)
    assert without_arms(fixed) is fixed
