"""The copilot built from settings: its agents, router, clients and checkpointer (step 5.1).

`build_components` puts together what the graph's nodes call:

- the doc agent over the evaluation corpus, the data agent with its answer written on the
  `strong` model, and hybrid answers from both (version 2: routed by need, split by a
  planner, partial when the sources are);
- the router of ADR-0017: the LLM router on the `strong` role decides, and a fallback
  decides only when the LLM call fails: the semantic router (company names and years
  masked, the nearest route centroid), or with `FRC_ROUTER_FALLBACK=classifier` the
  fine-tuned classifier in `FRC_ROUTER_MODEL_DIR` (ADR-0025);
- a client for small talk, on the `small` role, told which companies' filings the doc
  agent searches (its own list of filings) and which have only reported figures;
- the validator's checker on the `small` role, and the doc agent's client as the writer
  of revisions (step 5.3);
- memory (step 5.5): a rewriter for follow-ups on the `strong` role, and notes about the
  user on the `small` role, kept in `store` (in memory unless one is given). Batch runs
  answer independent questions, so they keep no notes;
- the brief crew (step 7.6): its planner and editor on the `strong` role, the doc agent
  and the hybrid as its writers, on the fixed arm, and the validator's checker as its
  critic;
- in the API with the answer bandit on (step 9.3), its chooser of the doc agent's answer
  arms, whose paid client's tokens count in the usage events too. Briefs never consult it:
  the bandit learns from the answers it logs, judges and rewards (ADR-0036), and a brief's
  sections are none of those.

Every component's model calls go through a disk cache of its own under data/cache/, so a
repeated question costs nothing. `batch=True` paces the calls for the free tier's
tokens-a-minute limit, retries a rate-limited call after a pause, and lets a spent quota
stop the run, as evaluations need. An interactive question runs without pauses and
without retries: the router falls back to its semantic half, and a specialist replies
that the quota is spent.

`postgres_checkpointer` keeps conversations in the Compose Postgres (127.0.0.1:5433), so
they outlive the process, and `postgres_store` keeps the notes there too.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterator
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore
from langgraph.store.postgres import PostgresStore

from copilot.agents.brief import BriefCrew
from copilot.agents.classifier import ClassifierRouter
from copilot.agents.graph import Components
from copilot.agents.router import (
    CascadeRouter,
    FirstStage,
    LLMRouter,
    SemanticRouter,
    entity_mask,
)
from copilot.answer.agent import DocAgent, build_agent
from copilot.answer.bandit import OnlineChooser
from copilot.answer.hybrid_v2 import HybridAgentV2
from copilot.config import Settings
from copilot.eval.routing import load_queries
from copilot.ingest.embed import FastEmbedDense
from copilot.ingest.universe import read_companies
from copilot.llm import LLMClient, LLMGateway
from copilot.llm.cache import CachedLLM
from copilot.llm.fallback import CappedFallback, SpendStore
from copilot.llm.gateway import paid_settings, role_models
from copilot.llm.pacing import PacedLLM
from copilot.retrieval.query import CompanyMatcher
from copilot.sql.tool import DataAgent


def model_client(
    settings: Settings,
    cache_file: str,
    *,
    batch: bool = False,
    spend: SpendStore | None = None,
) -> PacedLLM:
    """The gateway as one part of the copilot uses it: cached on disk in `cache_file`, and
    paced for the free tier in a batch run, or only counting tokens in the API.

    The deployment keeps no disk cache (`FRC_LLM_DISK_CACHE=false`): its file system is
    the instance's memory, and the API's answer cache serves exact repeats.

    With `spend`, the API's calls may fall back to the paid models (ADR-0033). The fallback
    sits outside the disk cache, so a paid reply is never replayed as the role's own, and a
    batch run never uses it: evaluations compare within one provider.
    """
    gateway = LLMGateway(settings)
    client: LLMClient = (
        CachedLLM(gateway, settings.data_dir / "cache" / cache_file, role_models(settings))
        if settings.llm_disk_cache
        else gateway
    )
    if batch:
        return PacedLLM(client, tokens_per_minute=settings.llm_tokens_per_minute)
    if spend is not None:
        paid = LLMGateway(paid_settings(settings))
        client = CappedFallback(client, paid, spend, settings.llm_paid_daily_usd)
    return PacedLLM(client, pause_s=0.0, attempts=1)  # counts tokens; no pauses or retries


def build_components(
    settings: Settings,
    *,
    batch: bool = False,
    store: BaseStore | None = None,
    spend: SpendStore | None = None,
    arms: OnlineChooser | None = None,
) -> Components:
    """The copilot's parts over the evaluation corpus; see the module docstring."""

    def client(cache_file: str) -> PacedLLM:
        return model_client(settings, cache_file, batch=batch, spend=spend)

    names = (
        "llm.jsonl",
        "sql.jsonl",
        "router.jsonl",
        "chat.jsonl",
        "validator.jsonl",
        "rewrite.jsonl",
        "notes.jsonl",
        "brief.jsonl",
    )
    doc_llm, sql_llm, router_llm, chat, checker, rewriter, notes, briefs = (
        client(name) for name in names
    )
    doc = build_agent(settings, llm=doc_llm, arms=arms)
    data = DataAgent.build(settings, sql_llm, analysis_model="strong")
    companies = read_companies()
    matcher = CompanyMatcher(
        [company.name for company in companies],
        {company.name: company.ticker for company in companies},
    )
    fallback: FirstStage
    if settings.router_fallback == "classifier":
        fallback = ClassifierRouter.load(settings.router_model_dir)
    else:
        fallback = SemanticRouter(
            FastEmbedDense(cache_dir=settings.data_dir / "models"),
            [(query.query, query.route) for query in load_queries("dev")],
            method="centroid",
            mask=entity_mask(matcher),
        )
    router = CascadeRouter(
        fallback,
        LLMRouter(router_llm, role="strong"),
        threshold=math.inf,  # the LLM router always decides; see ADR-0017
        fallback_on_error=not batch,
    )
    hybrid = HybridAgentV2(doc, data)
    meters = [doc_llm, sql_llm, router_llm, chat, checker, rewriter, notes, briefs]
    if arms is not None and isinstance(arms.llm, PacedLLM):
        meters.append(arms.llm)
    return Components(
        router=router,
        doc=doc,
        data=data,
        hybrid=hybrid,
        matcher=matcher,
        chat=chat,
        companies=[company.name for company in companies],  # the facts database's
        filed=sorted({filing.company for filing in doc.filings}),  # the filings searched
        filings=len(doc.filings),
        meters=meters,
        strict=batch,
        checker=checker,
        writer=doc_llm,
        rewriter=rewriter,
        notes=None if batch else notes,
        store=None if batch else (store if store is not None else InMemoryStore()),
        brief=brief_crew(doc, data, briefs, checker, strict=batch),
    )


def brief_crew(
    doc: DocAgent, data: DataAgent, llm: LLMClient, checker: LLMClient | None, *, strict: bool
) -> BriefCrew:
    """The brief crew, its planner and editor on `llm`, its writers the doc agent and a hybrid
    over it and `data`, both on the fixed arm (`without_arms`)."""
    fixed = without_arms(doc)
    return BriefCrew(fixed, HybridAgentV2(fixed, data), llm, llm, checker, strict=strict)


def without_arms(agent: DocAgent) -> DocAgent:
    """`agent` writing every answer on the fixed arm: the same searcher, filings and client,
    with no bandit to choose an arm, whether the API's online one or a chooser kept in a file.
    """
    if agent.arms is None:
        return agent
    fixed = copy.copy(agent)
    fixed.arms = None
    return fixed


@contextmanager
def postgres_store(settings: Settings) -> Iterator[PostgresStore]:
    """A store on the configured Postgres for notes about users, with its tables created."""
    with PostgresStore.from_conn_string(settings.database_url) as store:
        store.setup()
        yield store


@contextmanager
def postgres_checkpointer(settings: Settings) -> Iterator[PostgresSaver]:
    """A checkpointer on the configured Postgres, with its tables created if missing."""
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        saver.setup()
        yield saver
