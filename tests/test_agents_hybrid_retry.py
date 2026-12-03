"""A second answer on the hybrid route avoids the first one's arm, as on the doc route."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import cast

from copilot.agents.graph import Components
from copilot.agents.router import RouteDecision
from copilot.agents.runner import Copilot
from copilot.answer.agent import DocAgent
from copilot.answer.bandit import ARMS, Choice
from copilot.answer.hybrid_v2 import HybridAgentV2
from copilot.llm import FakeLLM
from copilot.retrieval.query import CompanyMatcher, Filing
from copilot.retrieval.search import Hit, Searcher
from copilot.sql.tool import DataAgent

FILINGS = [Filing("ACME_2022_10K", "Acme", "10k", 2022)]
MATCHER = CompanyMatcher(["Acme"], {"Acme": None})
PAGE = "Acme's revenue rose in fiscal 2022 on higher demand for its products."
TWO_YEARS = "How did Acme's revenue change from 2021 to 2022, and why?"  # the 10-K's own path
ANSWER = {"answerable": True, "answer": "Revenue rose on higher demand [1].", "calculations": []}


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
        return [Hit("p1", 1.0, "ACME_2022_10K", 0, (30,), "7", PAGE, tokens=14)]


class Bandit:
    """An answer bandit that records the arm each answer must avoid: a first answer gets
    `strong`, a second one `fast`."""

    def __init__(self) -> None:
        self.avoided: list[str | None] = []

    def choose(self, avoid: str | None = None) -> Choice:
        self.avoided.append(avoid)
        if avoid is not None:
            return Choice(ARMS["fast"], "retry")
        return Choice(ARMS["strong"], "policy")


class Router:
    def route(self, question: str) -> RouteDecision:
        return RouteDecision(route="hybrid", router="fixed", reason="test")


def hybrid(bandit: Bandit) -> HybridAgentV2:
    llm = FakeLLM(lambda messages, role: json.dumps(ANSWER))
    doc = DocAgent(cast(Searcher, Pages()), MATCHER, FILINGS, llm, rewrites=(), arms=bandit)
    return HybridAgentV2(doc, cast(DataAgent, None))  # the doc agent's path asks no data


def test_the_hybrid_s_doc_path_avoids_the_arm_it_is_told_to() -> None:
    bandit = Bandit()
    agent = hybrid(bandit)

    again = agent.answer(TWO_YEARS, avoid="strong")
    first = agent.answer(TWO_YEARS)

    assert bandit.avoided == ["strong", None]
    assert (again.path, again.arm) == ("doc", "fast")
    assert (first.path, first.arm) == ("doc", "strong")


def test_a_second_hybrid_answer_avoids_the_first_one_s_arm() -> None:
    bandit = Bandit()
    agent = hybrid(bandit)
    parts = Components(
        router=Router(),
        doc=agent.doc,
        data=cast(DataAgent, None),
        hybrid=agent,
        matcher=MATCHER,
        chat=FakeLLM([]),
    )
    pilot = Copilot(parts)

    again = pilot.ask(TWO_YEARS, thread_id="t", route="hybrid", avoid_arm="strong")
    later = pilot.ask(TWO_YEARS, thread_id="u")

    assert bandit.avoided == ["strong", None]
    assert (again["route"], again["arm"]) == ("hybrid", "fast")
    assert later["arm"] == "strong"
