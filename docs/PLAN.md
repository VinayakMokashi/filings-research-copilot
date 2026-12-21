# Build plan

| | |
|---|---|
| **Project** | Filings Research Copilot |
| **Plan written** | 2026-10-15 |
| **Status** | Finished: Phases 0 to 10 done, 15 October to 25 November 2026 |

This is the living plan. Steps are ticked as they land, every working session gets an entry in [BUILD_LOG.md](BUILD_LOG.md), and changes to the plan are recorded in the [change log](#10-change-log) with the reason. The [status tracker](#11-status-tracker) is at the bottom.

---

## 1. What we are building

An analyst copilot for public-company filings. A user asks a question in plain English and gets an answer built from two sources, with every claim cited:

- **Filing text.** 10-K and 10-Q documents, found with hybrid search and cited to the page.
- **Reported numbers.** XBRL financial facts from SEC EDGAR, queried with Text-to-SQL.

It also drafts longer research briefs with a small crew of agents, and exposes its tools to other AI applications through an MCP server. It is measured against FinanceBench, a public benchmark of questions over real filings.

| Example question | What it needs |
|---|---|
| "What was 3M's capital expenditure in FY2018?" | Numbers (data agent) |
| "What did Netflix identify as its main competitive risks?" | Narrative (doc agent) |
| "How did R&D spending move against revenue over five years, and how did management explain it?" | Both, combined and cross-checked |
| "Write a one-page brief on this company's liquidity." | Brief crew |

## 2. Definition of done

The project is finished when all of these are true:

1. **Deployable on demand.** A public HTTPS deployment on Google Cloud (Cloud Run) with per-visitor quotas and a budget alert. Its services scale to zero, and one command starts the database for a demo while another stops it ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)).
2. **Grounded.** Every answer cites the filing pages or SQL it came from, and the copilot declines when the evidence isn't there.
3. **Measured.** FinanceBench held-out results, retrieval recall@k, SQL execution accuracy, routing accuracy, latency and cost per answer, all reported with 95% confidence intervals.
4. **Trained where it pays.** The domain embedder and the LoRA router are fine-tuned and compared with their baselines on fixed eval sets; each is adopted only on a significant gain (Phase 7).
5. **Connected.** An MCP server that works from a standard MCP client such as Claude Desktop.
6. **Automated.** CI runs lint, types, tests, a secret scan and a documentation link check on every pull request, and a scheduled evaluation gates regressions on `main` ([ADR-0034](decisions/0034-nightly-evaluation.md)); deploys go through GitHub Actions with Workload Identity Federation, so no service-account keys are stored.
7. **Documented.** Build log, decision records, concept guides, runbooks, README and project page are complete.

Accuracy targets are set after the Phase 2 and Phase 3 baselines, not before. A change ships when its paired improvement is statistically significant on the dev set.

## 3. Working method

Each phase runs the same loop:

1. **Scope.** Confirm the phase's steps; they often sharpen once the previous phase is done.
2. **Build in small commits.** One purpose per commit, [Conventional Commits](https://www.conventionalcommits.org/) messages, tests passing. Phase 0 bootstraps `main` directly; from Phase 1, work lands through pull requests from `phase-N/<topic>` branches once CI passes ([ADR-0004](decisions/0004-tooling-and-workflow.md)).
3. **Test and measure.** Unit tests for code; eval runs for anything that changes quality.
4. **Document as we go.** Log entry, decision records, and a concept guide for each new component (see §4).
5. **Review.** Each phase ends with a demo, the numbers, and a list of open questions.
6. **Publish.** The project page is updated at phase milestones.

## 4. Documentation system

Everything lives in `docs/` next to the code, so it is versioned and reviewed with the code ([ADR-0002](decisions/0002-documentation-system.md)).

| What | Where | When it's written |
|---|---|---|
| Build log | [BUILD_LOG.md](BUILD_LOG.md) | Every working session: what changed, commands, results, problems, next steps |
| Decision records (ADRs) | [decisions/](decisions/README.md) | Whenever there is a choice between real alternatives |
| Concept guides | [concepts/](concepts/README.md) | When a component lands: what it is, how it works here, how it was measured |
| Data cards | [data/](data/README.md) | When a dataset is added: source, licence, size, checksum, splits |
| Eval reports | [eval/](eval/README.md) | Every experiment: setup, numbers with confidence intervals, decision |
| Runbooks | [runbooks/](runbooks/README.md) | When something becomes operable: run, deploy, roll back, tear down |
| Glossary | [glossary.md](glossary.md) | New terms as they appear |
| Project page | [site/index.html](site/index.html) | At milestones; deployed to GitHub Pages |

## 5. Prerequisites and accounts

| Item | Status | Needed by | Notes |
|---|---|---|---|
| Python 3.12, uv, git, Docker | Installed | Phase 0 | |
| GitHub CLI, authenticated | Installed | Phase 0 | |
| Groq API key | Added | Phase 0 (step 0.8) | In `.env`; verified live on 2026-10-17 |
| Cerebras API key | Added | Phase 5 | In `.env`; the same open models as Groq without the free tier's daily cap, for Phase 5's last evaluations ([ADR-0024](decisions/0024-second-provider.md)) |
| SEC EDGAR contact for the User-Agent header | Added | Phase 1 | In `.env`; sent only to sec.gov |
| Hugging Face account and token | Added | Phase 7 | In `.env`; publishes the classifier router ([ADR-0025](decisions/0025-classifier-router.md)); FinanceBench comes from GitHub |
| Langfuse Cloud (free tier) | Ready | Phase 6 | Tracing |
| Kaggle or Colab GPU (free tier) | Ready | Phase 7 | Kaggle's T4 GPUs trained the router and the embedders through the Kaggle CLI ([runbook](runbooks/training-models.md)) |
| Qdrant Cloud free cluster | Ready | Phase 8 | Holds the doc agent's 23,585 chunks, with a snapshot in Cloud Storage; a free cluster is suspended after a week without use, so the deployment reads it weekly ([ADR-0031](decisions/0031-google-cloud-topology.md)) |
| Terraform, Google Cloud CLI | Installed | Phase 8 | Terraform 1.17 and gcloud 586; the project gets a gcloud configuration of its own |
| Google Cloud project with billing, MFA and a budget alert | Ready | Phase 8 | Created 2026-11-02 with its $15 budget first; the free-trial credit ($300) ends on 2026-12-22, shared with other projects |
| Custom domain | Optional | Phase 8 | Cloud Run serves every service over HTTPS on its own address ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)) |

## 6. Technical choices

Starting points, each confirmed by an ADR when its phase lands.

| Area | Choice | Why | Confirmed in |
|---|---|---|---|
| Packaging and tasks | uv with a lockfile, hatchling, `src/` layout, Python 3.12; `poethepoet` tasks | Fast, reproducible, same commands on every OS | [ADR-0004](decisions/0004-tooling-and-workflow.md) |
| Config | `pydantic-settings`; `.env` locally, Secret Manager on Google Cloud | Typed config, no keys in code | Phase 0 |
| LLM access | LiteLLM router behind one gateway: model roles, fallbacks, cost tracking | Provider-agnostic; one place for retries and accounting | [ADR-0005](decisions/0005-llm-gateway.md) |
| PDF parsing | `pypdfium2` page text; table-aware parsing deferred, since numbers come from XBRL | Permissive licence (PyMuPDF is AGPL); 126 of 127 dev evidence pages line up | [ADR-0009](decisions/0009-pdf-parsing.md) |
| Chunking | One chunk per page, long pages split within the page; token windows, semantic and late chunking measured against it | Ranks the evidence page first most often, and citations are exact pages | [ADR-0011](decisions/0011-retrieval-baseline.md) |
| Embeddings | `BAAI/bge-small-en-v1.5` via FastEmbed (ONNX, CPU) | Runs on a laptop CPU; fine-tuned in Phase 7 | Phase 2 |
| Keyword search | BM25 sparse vectors (FastEmbed `Qdrant/bm25`) | Exact terms such as tickers and line items | Phase 2 |
| Vector database | Qdrant: dense and sparse named vectors, payload indexes; rank fusion done in our code | Dense and keyword search on one point; free cloud tier | [ADR-0010](decisions/0010-vector-store-and-embeddings.md) |
| Reranker | None in the baseline: MiniLM-L6, jina-turbo and bge-reranker-base didn't beat dense search; re-tested after query rewriting | Measured on FinanceBench dev | [ADR-0011](decisions/0011-retrieval-baseline.md); Phase 3 |
| Numbers | SEC company facts → SQLite, built into the API image; a PostgreSQL copy in Cloud SQL for demo windows, queried with the same prompts | Figures at any hour, and the same answers on both databases, measured ([report](eval/facts-postgres.md)) | [ADR-0008](decisions/0008-xbrl-normalisation.md), [ADR-0031](decisions/0031-google-cloud-topology.md) |
| App state | Locally, Postgres (the Compose container on 127.0.0.1:5433) or memory: conversations, notes, feedback, quotas, the answer cache. On Google Cloud, Firestore for quotas, the answer cache and feedback, and conversations in memory on one API instance | Firestore is shared by every instance, survives scaling to zero and is free at this volume; Cloud SQL runs only in demo windows | Phases 5 and 6; [ADR-0031](decisions/0031-google-cloud-topology.md) |
| Data agent | text2sql-analyst, an earlier project, as a pinned dependency | Reuses a tested pipeline | Phase 4 |
| Orchestration | LangGraph state graph with a checkpointer | Routing, loops, streaming, human-in-the-loop | Phase 5 |
| API and UI | FastAPI with SSE streaming; Streamlit as a thin client | Python end to end | Phase 6 |
| MCP | Official MCP Python SDK | Works with standard MCP clients | Phase 6 |
| Observability | Langfuse Cloud traces; JSON logs | Per-step latency, tokens and cost | Phase 6 |
| Evaluation | Own harness, an LLM judge checked against human labels, bootstrap CIs, paired permutation tests | Deterministic retrieval metrics; fair comparisons | [ADR-0007](decisions/0007-evaluation-statistics.md) |
| Infrastructure | Docker Compose locally; Terraform → Cloud Run, Cloud SQL for PostgreSQL, Cloud Storage, Pub/Sub, Firestore, Secret Manager, Cloud Logging and Monitoring, Cloud Scheduler, and a VPC for the database's private address | Services that scale to zero; only the database runs in demo windows | [ADR-0016](decisions/0016-deploy-on-google-cloud.md), [ADR-0031](decisions/0031-google-cloud-topology.md) |
| CI/CD | GitHub Actions pinned to commit SHAs; a checksum-verified gitleaks scan of the full history; Dependabot updates; Google Cloud access through Workload Identity Federation | No long-lived keys; reproducible pipelines | Phases 0 and 8 |

Repository layout. Folders are created when their phase lands:

```text
filings-research-copilot/
├── src/copilot/
│   ├── config.py     # typed settings                         (Phase 0)
│   ├── logs.py       # structured logging                     (Phase 0)
│   ├── llm/          # gateway, model roles, fake for tests   (Phase 0)
│   ├── ingest/       # SEC client and universe (Phase 1); parsers, chunkers, indexer (Phase 2)
│   ├── facts/        # XBRL facts database, canonical metrics, cross-checks (Phase 1)
│   ├── retrieval/    # hybrid search, fusion, reranking       (Phase 2)
│   ├── sql/          # text2sql-analyst adapter, value linking (Phase 4)
│   ├── agents/       # LangGraph graph, router, validator     (Phase 5)
│   ├── api/          # FastAPI app, streaming, quotas, cache  (Phase 6)
│   ├── mcp/          # MCP server                             (Phase 6)
│   └── eval/         # datasets, metrics, judges, statistics  (Phase 1)
├── app/              # Streamlit UI                           (Phase 6)
├── training/         # fine-tuning scripts and notebooks      (Phase 7)
├── infra/            # Dockerfiles (Phase 6); Terraform       (Phase 8)
├── eval/             # question sets, results, summaries      (Phase 1)
├── data/             # downloads and built databases (git-ignored), except
│   └── reference/    #   small committed files: manifests, mappings (Phase 1)
├── scripts/          # one-off and operational scripts
├── tests/
└── docs/
```

---

## 7. Phases

Size is relative: S < M < L.

### Phase 0: Foundations (S)

**Goal:** a repository where every later phase lands cleanly.

- [x] 0.1 Initialise git and create the public GitHub repository (MIT licence).
- [x] 0.2 Package skeleton with uv (hatchling build, `src/copilot` layout) and a committed lockfile.
- [x] 0.3 Quality gates: ruff (lint and format), mypy in strict mode, pytest with `integration` and `eval` markers (unit tests cannot reach the network), pre-commit hooks.
- [x] 0.4 Typed settings with `pydantic-settings`, `.env.example`, structured logging with structlog.
- [x] 0.5 LLM gateway v0 on LiteLLM's router: model roles, retries, fallbacks, token and cost accounting, reasoning-tag splitting, and a fake LLM for tests.
- [x] 0.6 Docker Compose with Qdrant and Postgres, bound to 127.0.0.1, with health checks.
- [x] 0.7 CI on GitHub Actions (lint, format, types, tests, a full-history gitleaks scan), Dependabot updates, and a GitHub Pages deploy for the project page.
- [x] 0.8 Check which models the Groq key can use (`uv run poe models`), confirm the strong and fast roles, and run the live smoke test (`uv run poe smoke`).

**Done when:** checks pass locally and in CI, the Compose services are healthy, the project page is live on GitHub Pages, and the smoke test gets a reply from each role.
**Docs:** [ADR-0004](decisions/0004-tooling-and-workflow.md), [ADR-0005](decisions/0005-llm-gateway.md), guide [llm-gateway.md](concepts/llm-gateway.md), runbooks [local-setup.md](runbooks/local-setup.md) and [publishing-the-project-page.md](runbooks/publishing-the-project-page.md).
**Manual steps:** add the Groq key to `.env`. Once, after the repository is created: set Pages to deploy from GitHub Actions (see the publishing runbook).

### Phase 1: Data and evaluation sets (M)

**Goal:** fix the questions the system will be judged on before writing retrieval code.

- [x] 1.1 Download the FinanceBench public sample (questions, answers, evidence pages, PDFs); check its licence; write a data card.
- [x] 1.2 Split it into dev (100) and held-out test (50), grouped by company and stratified by question type ([ADR-0006](decisions/0006-evaluation-splits.md)). Record the test-set checksum before any tuning; the test set is only opened at milestones.
- [x] 1.3 Build the company universe from FinanceBench's companies; map names to tickers and CIKs with SEC's `company_tickers.json`. All 40 companies in its document list are matched: 32 by normalised name, 6 by ticker and 2 delisted ones by CIK ([companies.csv](../data/reference/companies.csv)).
- [x] 1.4 Fetch XBRL company facts (declared User-Agent, at most 10 requests per second); normalise into `companies`, `filings` and `facts` tables ([ADR-0008](decisions/0008-xbrl-normalisation.md), [data card](data/sec-company-facts.md)).
- [x] 1.5 Build a `metrics` table that maps canonical metrics (revenue, net income, capex, R&D and so on) to the tags each company actually uses; test a sample against FinanceBench answers. 28 metrics; all 33 dev metrics questions, as formulas, match exactly ([report](../eval/results/facts/financebench-dev-checks.md)).
- [x] 1.6 Write a data dictionary and table descriptions for the SQL agent ([dictionary](data/facts-dictionary.md); [descriptions](../data/reference/facts_descriptions.json) in text2sql-analyst's format).
- [x] 1.7 SQL eval set: 42 questions, 32 with verified gold SQL and 10 unanswerable, split into dev (28) and held-out test (14) ([data card](data/sql-set.md)).
- [x] 1.8 Routing eval set: 198 labelled queries across six routes (66 hand-written seeds plus two reviewed paraphrases each), split by seed into dev (138) and held-out test (60); data card [routing-set.md](data/routing-set.md).
- [x] 1.9 Eval harness: loaders, metrics (recall@k, hit@k, MRR), bootstrap CIs, paired permutation and McNemar tests, Holm adjustment, result writers ([ADR-0007](decisions/0007-evaluation-statistics.md)). Execution and routing accuracy plug in with their eval sets (1.7, 1.8).

**Done when:** every dataset has a data card and checksum, the facts tables pass their cross-checks, and the harness scores dummy predictions.
**Docs:** ADRs on eval-first splits ([ADR-0006](decisions/0006-evaluation-splits.md)), evaluation statistics ([ADR-0007](decisions/0007-evaluation-statistics.md)) and XBRL normalisation ([ADR-0008](decisions/0008-xbrl-normalisation.md)); guides [xbrl-and-financial-metrics.md](concepts/xbrl-and-financial-metrics.md) and [evaluation-statistics.md](concepts/evaluation-statistics.md); data cards [financebench.md](data/financebench.md), [routing-set.md](data/routing-set.md), [sec-company-facts.md](data/sec-company-facts.md) and [sql-set.md](data/sql-set.md); runbook [running-evaluations.md](runbooks/running-evaluations.md).
**Manual steps:** spot-check 20 random metric values against the filings ([sheet](data/facts-spot-check.md); done: the owner reported no discrepancies on 2026-10-17); add the SEC contact to `.env` (done).

### Phase 2: Ingestion and retrieval baseline (L)

**Goal:** choose the retrieval setup by measurement.

- [x] 2.1 Parse PDFs to page text with page numbers; strip running headers and footers; tag pages with their 10-K item (1A, 7, 8 and so on). pypdfium2 ([ADR-0009](decisions/0009-pdf-parsing.md)); 126 of 127 dev evidence pages line up.
- [x] 2.2 Pluggable chunkers: token-recursive with overlap, page-level, semantic, late chunking. Every chunk keeps company, year, form, section and page span.
- [x] 2.3 Index into Qdrant: dense and BM25 sparse vectors, payload indexes, recorded HNSW settings, idempotent upserts keyed by content hash. Ingestion runs as jobs (a local runner now, a Pub/Sub-fed worker in Phase 8). [ADR-0010](decisions/0010-vector-store-and-embeddings.md).
- [x] 2.4 Retrieval variants: dense, BM25, hybrid (RRF), then cross-encoder reranking, then neighbouring chunks. None beat dense search on FinanceBench dev ([report](eval/retrieval-baseline.md)).
- [x] 2.5 Evaluate on FinanceBench dev evidence pages: page recall@5/10/20 and MRR, changing one thing at a time, with confidence intervals and latency ([report](eval/retrieval-baseline.md)).
- [x] 2.6 Pick the baseline configuration. Generate synthetic question→chunk pairs from training documents only, for Phase 7. Baseline: dense search over page chunks ([ADR-0011](decisions/0011-retrieval-baseline.md)); 1,006 pairs from 195 training filings ([data card](data/synthetic-pairs.md)).

**Done when:** a retrieval report shows the chosen setup and its significant gain over dense-only search, or explains why there isn't one.
**Docs:** ADRs on parser ([ADR-0009](decisions/0009-pdf-parsing.md)), vector store ([ADR-0010](decisions/0010-vector-store-and-embeddings.md)) and the retrieval baseline ([ADR-0011](decisions/0011-retrieval-baseline.md)); guides [chunking.md](concepts/chunking.md), [late-chunking.md](concepts/late-chunking.md), [hybrid-search-and-rrf.md](concepts/hybrid-search-and-rrf.md), [reranking.md](concepts/reranking.md), [hnsw-and-qdrant.md](concepts/hnsw-and-qdrant.md), [retrieval-metrics.md](concepts/retrieval-metrics.md); runbook [ingesting-filings.md](runbooks/ingesting-filings.md); [retrieval report](eval/retrieval-baseline.md).

### Phase 3: Doc agent with cited answers (M)

**Goal:** correct, cited answers from filing text, or an honest refusal.

- [x] 3.1 Query understanding: company, fiscal period and form become Qdrant filters. Rule-based; across all filings, recall@10 rises from 0.415 to 0.570 ([guide](concepts/query-understanding.md)).
- [x] 3.2 Query rewriting: multi-query, HyDE and decomposition, run in parallel and fused. All three: recall@10 0.722 against 0.570 without ([ADR-0012](decisions/0012-query-understanding-and-rewriting.md)).
- [x] 3.3 Context building: numbered sources in fused rank order, packed to 3,000 tokens; an evidence page makes the context for 68% of dev questions. Reranking (ADR-0012) and completing split pages were tested and left out ([ADR-0013](decisions/0013-answer-format.md)).
- [x] 3.4 Grounded generation with numbered sources and inline citations; the answer call judges whether the sources suffice, and abstains with what is missing after one retry aimed at the gap ([grounded generation](concepts/grounded-generation.md), [corrective RAG](concepts/corrective-rag.md)).
- [x] 3.5 Calculator tool: the model writes the expression and a safe evaluator computes it; the results fill placeholders in the answer.
- [x] 3.6 LLM judge for answer correctness: a Qwen judge with a written rubric and code-computed comparisons of figures. Checked against 41 reference labels from a stronger model (a Claude model), not by hand: 41 of 41 agree, and the second judge (gpt-oss-20b) 38 of 41 ([ADR-0014](decisions/0014-answer-judge.md)). A person check of about 20 answers is still open.
- [x] 3.7 Dev evaluation: 65% of dev questions answered correctly (0.56 to 0.74) by the Qwen judge, 88% of figure questions; 63% of answers supported sentence by sentence by their citations, citation precision 0.93; 6% refused; model latency 2.3 s at p50 and 5.5 s at p95; about $0.0011 a question at list prices. Error analysis: definitions, completeness and the choice of filing cause more errors than retrieval ([report](eval/doc-agent-dev.md)).

**Done when:** dev results with confidence intervals and the top error categories are documented.
**Docs:** ADRs on answer format and judge design; guides `query-rewriting.md`, `grounded-generation.md`, `llm-as-judge.md`, `corrective-rag.md`.

### Phase 4: Data agent with Text-to-SQL (M)

**Goal:** reliable numbers from XBRL facts.

- [x] 4.1 Add text2sql-analyst as a pinned dependency: improved upstream first (optional extras, an all-tables retriever, hints), pinned at 2b89c30, with every table of the facts schema offered and the models on the gateway. Baseline execution accuracy 0.61 (0.43 to 0.79) on the dev SQL set ([ADR-0015](decisions/0015-reuse-text2sql-analyst.md)).
- [x] 4.2 Value linking: the companies a question names (names, aliases, tickers) with their CIK and coverage, every company and every metric value, and definitions of combined measures, as hints. Execution accuracy on the dev SQL set rises from 0.61 to 1.00 (exact 95% interval 0.88 to 1.00). The generic parts went upstream as `text2sql.linking` ([guide](concepts/value-linking.md)).
- [x] 4.3 Fiscal-calendar handling: hints that `fiscal_year` is the company's own label for its year and that values are annual and as first reported, and each named company's fiscal-year coverage, so out-of-range years are declined. Quarterly values aren't in the facts tables yet, so quarter questions are declined.
- [x] 4.4 Wrap the pipeline as a tool with a typed result: `DataAgent.ask` returns a `DataAnswer` with the status, SQL, rows, exact statistics per measure column (with the rows of the extremes), a chart spec and the written answer; `poe ask-data` puts one question to it ([guide](concepts/text-to-sql-agent.md)).
- [x] 4.5 FinanceBench's 33 dev metrics questions answered by the data agent and graded by the doc agent's judges: 32 of 33 correct (exact 95% interval 0.84 to 1.00) against the doc agent's 29, and right wherever the doc agent is. The one miss is a rounding question about the reference ([report](eval/data-agent-financebench.md)). Execution accuracy and error analysis on the SQL set came with 4.1 and 4.2; its test split opens when the phase closes.
- [x] 4.6 Prototype hybrid answers that combine numbers with narrative: the data agent's query result and the doc agent's pages as numbered sources for one cited answer. On 13 questions of our own it answered 10 with every expected figure and explained 9, as the doc agent alone did; it alone had the figures for years no filing in the corpus holds, and it refused three questions whose figures it had but whose explanation retrieval missed ([report](eval/hybrid-prototype.md)).

**Done when:** execution accuracy is reported with a confidence interval, and the hybrid prototype handles 10 hand-picked questions.
**Docs:** ADR on reusing text2sql-analyst; guides `text-to-sql-agent.md`, `value-linking.md`.

### Phase 5: Orchestration with LangGraph (L)

**Goal:** one copilot that routes, combines, checks and remembers.

- [x] 5.1 The graph: rewrite follow-up → understand → route → doc / data / hybrid / brief / small talk / decline → synthesise → validate → respond, with streamed events. A LangGraph state graph with JSON state, a checkpointer (in memory, or Postgres for conversations), and every node's start and end streamed and kept as JSON-line traces; `poe ask` runs one question through it ([ADR-0018](decisions/0018-graph-design.md), [guide](concepts/langgraph-orchestration.md)). Follow-up rewriting arrives with step 5.5 and the validator with step 5.3. The hybrid node is hybrid answers version 2: routed by need, the question split between the agents, partial answers and a retry; it answers all 13 hybrid-set questions with every expected figure ([report](eval/hybrid-v2.md)).
- [x] 5.2 Router v1: an LLM router (also the teacher for Phase 7) and a semantic router over labelled examples; compare accuracy, latency and cost. On routing dev the LLM router on gpt-oss-120b routes all 138 questions correctly (exact 95% interval 0.974 to 1.000), at $0.00019 and 0.5 s a question; gpt-oss-20b scores 0.964 and Qwen3.8 27B 1.000 at four times the cost. The semantic router, evaluated with each seed group left out of its examples, scores 0.391 as first designed and 0.739 with companies and years masked and route centroids; it is the LLM router's fallback ([ADR-0017](decisions/0017-routing.md), [report](eval/routing.md)). On the held-out test split, opened once at Phase 5's milestone, the LLM router routes all 60 questions correctly (exact 0.940 to 1.000) and the semantic router scores 0.800.
- [x] 5.3 Validator loop: claim-level faithfulness check, retry with feedback at most twice, then abstain. The check runs on gpt-oss-20b, apart from the writer and the judges; on the doc agent's dev answers, faithful answers rise from 0.63 to 0.85 (p = 0.0001) and correctness moves from 0.65 to 0.61 (p = 0.28), the loss falling on domain-relevant questions whose judgements the sources don't state; $0.0008 an answer ([ADR-0019](decisions/0019-validator-loop.md), [report](eval/validator-dev.md)).
- [x] 5.4 Self-consistency for numeric answers, kept only if the gain justifies the cost. Measured and not adopted: a vote of three (the doc agent's answer and two samples at temperature 0.7) left every verdict on the 33 dev figure questions as it was (0.879 both ways, p = 1.00), at 2.8 times the answer's cost; the answers it gets wrong are wrong the same way every time ([report](eval/self-consistency.md), [guide](concepts/self-consistency.md)).
- [x] 5.5 Memory: conversation state in a checkpointer; long-term memory in the Mem0 style (extract, compare, then add, update, delete or skip). Follow-ups are rewritten into standalone questions from the last three turns and the user's notes; notes about the user live in a LangGraph store, in Postgres for conversations. On a memory set of our own, every one of 20 turns resolves, and the second notes prompt keeps only what users say about themselves (15 of 15 checks, against 7 of 15 for the first) ([guide](concepts/agent-memory.md), [data card](data/memory-set.md)).
- [x] 5.6 End-to-end dev evaluation plus agent metrics (steps per task, tool success rate, cost per task). The copilot answers 49 of the 100 dev questions correctly, against 65 for the doc agent alone on the same provider and judges (p = 0.0003). The data agent answers 31 of the 33 figure questions, and the doc and hybrid answers are fully supported by their citations 76% of the time against 43%. But analyst questions sent to the data agent and the validator's trimming cost more than that gains. 8.7 steps a question, every tool call succeeding, $0.0047 a question ([report](eval/copilot-dev.md)); step 7.7 takes up the fixes.

**Done when:** end-to-end dev results are in and every node shows up in a trace.
**Docs:** ADRs on graph design and routing; guides `langgraph-orchestration.md`, `semantic-routing.md`, `validator-loop.md`, `self-consistency.md`, `agent-memory.md`.

### Phase 6: API, UI, MCP and observability (M)

**Goal:** something people and other AI tools can use.

- [x] 6.1 FastAPI: `/v1/ask` (SSE), `/v1/feedback`, `/v1/sources/{doc_name}/{page}`, health and readiness endpoints; request IDs; OpenAPI docs. The answer streams as server-sent events (`meta`, the graph's events, `done`), with input limits and one run at a time per process; `/v1/brief` moves to Phase 7 with the brief crew ([ADR-0020](decisions/0020-api-and-streaming.md), [guide](concepts/sse-streaming.md)).
- [x] 6.2 Guardrails: persistent per-visitor quotas, input limits, a semantic cache, filing text passed as quoted data, a read-only database role. Daily question quotas per visitor and in total (a 429 before any model call); questions checked before any run; anonymous callers keep no notes; instruction-like sentences quoted out of retrieved sources (none of 53,901 corpus pages flagged); and an answer cache for exact repeats, since on routing-set pairs a semantic cache scored measure swaps above paraphrases at every usable threshold. The facts database is read-only already; the Postgres role arrives with step 8.8 ([prompt injection](concepts/prompt-injection.md), [semantic caching](concepts/semantic-cache.md)).
- [x] 6.3 Streamlit UI: streaming chat, a citation drawer with page previews, charts, SQL details, "interpreted as" for follow-ups, feedback buttons, a trace view and an eval dashboard. Built over the API: the current step while it works, the answer with how a follow-up was read, a query's chart and table, each source (a filing page's text opens in place; the database shows its SQL), the steps with their times, thumbs up or down, and a results page with the headline numbers and their intervals.
- [x] 6.4 MCP server: tools (`search_filings`, `query_financials`, `ask_copilot`), filing pages as resources, a company-comparison prompt; tested in an MCP client such as Claude Desktop. Built with search and figures answered in the server, with no model calls, and questions sent through the API ([ADR-0021](decisions/0021-mcp-server.md)); tested through the SDK's client over stdio and in an MCP host, with a Claude Desktop configuration in the runbook.
- [x] 6.5 Langfuse traces (a span per node, with tokens and cost) and latency metrics. The API's runs become Langfuse traces built from the graph's own events, with a span per node and a generation per model call carrying its tokens and cost ([ADR-0023](decisions/0023-observability.md)); `poe latency-report` gives the median and 95th percentile by route and node from trace files.
- [x] 6.6 Dockerfiles for the api, ui and mcp services, and the full stack in Docker Compose. One multi-stage Dockerfile builds the `api` image, which also runs the MCP server, and the `ui` image; the data is mounted, not built in ([ADR-0022](decisions/0022-containers.md)); `poe stack-up` starts the five services and waits until they are healthy.

**Done when:** the full local demo runs from one Compose command, the MCP server works in an MCP client, and traces appear in Langfuse.
**Docs:** ADRs on API/streaming and observability; guides `sse-streaming.md`, `mcp-server.md`, `semantic-cache.md`, `prompt-injection.md`, `observability.md`.

### Phase 7: Fine-tuning and optimisation (L)

**Goal:** make it better and cheaper, and prove each change.

Every experiment gets a before/after on fixed eval sets, an eval report and an adopt-or-reject ADR.

- [x] 7.1 Domain embedder: MNRL with hard negatives on the synthetic pairs (training documents only), trained on a free GPU; ONNX export; published on Hugging Face if adopted. Done: trained on a Kaggle GPU from a private dataset, in two versions; neither ranks FinanceBench's evidence pages significantly better in the doc agent's search (recall@10 0.747 and 0.742 against 0.722), and both rank worse across all filings, so bge-small stays and nothing was published ([report](eval/domain-embedder.md), [ADR-0027](decisions/0027-domain-embedder.md)).
- [x] 7.2 LoRA router: a BERT-family classifier with LoRA (CPU is enough), compared with the semantic and LLM routers. Done: trained on a Kaggle GPU, 0.913 on routing dev and 0.950 on test, against 0.739 and 0.800 for the semantic router; adopted as the LLM router's fallback behind a setting, and published on Hugging Face ([report](eval/lora-router.md), [ADR-0025](decisions/0025-classifier-router.md)).
- [x] 7.3 DSPy optimisation of one prompt (answer synthesis or HyDE), adopted only on a significant gain. Done: MIPROv2 searched HyDE's instruction on synthetic questions about training filings and returned the hand-written one, which no proposal beat on held-out filings (0.498 reciprocal rank against 0.497), so the prompt stays and nothing went to dev ([report](eval/dspy-hyde.md), [ADR-0028](decisions/0028-dspy-hyde.md)).
- [ ] 7.4 Stretch: a fine-tuned reranker, or a small distilled query-rewriter served on CPU. Not attempted: Phase 7's time went to steps 7.1 to 7.7, and Phase 8 has to deploy before the cloud credit runs out; step 7.1's lesson (synthetic questions about the filings don't transfer to people's questions) would apply to a reranker trained the same way.
- [x] 7.5 Bandit model routing: replay eval logs offline with decaying ε (reward = judge score minus a cost penalty), then a feature flag online. Done: three answer settings on one provider answered the dev questions from the same sources (0.65, 0.63 and 0.61 correct, none significantly different); replayed over 2,000 orders, ε-greedy and UCB1 earned less than the best fixed arm at every cost penalty, so the copilot keeps a fixed answer model, and the bandit stays behind `FRC_ANSWER_POLICY` for Phase 9's rewards ([report](eval/bandit-routing.md), [ADR-0029](decisions/0029-bandit-routing.md)).
- [x] 7.6 Brief crew: a Self-Discover plan, parallel section writers, an editor and a critic; optionally a jury of small models with a judge; rubric evaluation. Done: a plan of two to five sections from an analyst's modules, the doc agent and the hybrid writing them in parallel, the validator's checker as the critic and an editor's summary, behind `POST /v1/brief`; on 12 brief requests of the project's own it covers 0.86 of rubric items with 0.92 of sentences supported, against 0.66 and 0.76 for the doc agent answering in one shot (+0.20, not significant on 12 briefs), with more than twice the sources, at $0.015 a brief; a second judge agrees on 95% of items ([report](eval/brief-crew.md), [ADR-0030](decisions/0030-brief-crew.md)).
- [x] 7.7 Copilot version 2, from the end-to-end evaluation of step 5.6: a question the data agent declines goes on to the doc agent; analyst questions stay off the data route; an answer may keep a judgement of its own, labelled apart from the cited facts. Measured against version 1 on the same dev questions ([report](eval/copilot-dev.md)). Done: correct 0.65 against version 1's 0.49 and the doc agent's 0.65, faithful 0.82 on the doc and hybrid answers against the doc agent's 0.49 ([report](eval/copilot-v2.md), [ADR-0026](decisions/0026-copilot-v2.md)).

**Done when:** each experiment has its report and ADR, and adopted models run behind flags.
**Docs:** guides `contrastive-finetuning.md`, `lora-classifier.md`, `dspy.md`, `bandit-routing.md`, `research-briefs.md`.

### Phase 8: Production deployment on Google Cloud (L)

**Goal:** a production-shaped deployment whose services scale to zero, with the database running only for demos ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)).

- [x] 8.1 Install Terraform and the Google Cloud CLI. Create the budget alert before any other resource; MFA on the account; Workload Identity Federation for GitHub Actions. Done on 2026-11-02: the project's $15 budget, before credits, came before any other resource; 2-Step Verification is on; GitHub deploys through workload identity federation, limited to this repository's `main`.
- [x] 8.2 Slim, non-root container images, with the data built into the API image from a versioned bundle; Trivy scans every build in CI, and Artifact Registry's scanning runs once, in the security pass, since it costs $0.26 an image ([ADR-0031](decisions/0031-google-cloud-topology.md)).
- [x] 8.3 Terraform: Cloud Run services (api, ui, mcp), a Cloud Run worker fed by Pub/Sub with a dead-letter topic, Cloud SQL for PostgreSQL on a private address (a VPC with private services access for the database), Cloud Storage for filings and backups, Firestore for quotas, the answer cache and feedback, Secret Manager, Cloud Scheduler (a weekly keep-alive, a nightly database stop), Cloud Logging and Monitoring with dashboards and alerts, and one least-privilege service account per service.
- [x] 8.4 Move the facts tables to Postgres and add a Postgres executor for the data agent; ingest into Qdrant Cloud and keep collection snapshots in Cloud Storage. Locally: the same answers on PostgreSQL as on SQLite, with the model's prompts unchanged and facts.db kept in the image as the fallback ([report](eval/facts-postgres.md)).
- [x] 8.5 `demo-up` and `demo-down` start and stop the database; a scheduled job stops it if it is left running past a time limit. On the live instance: a start took 10 min 27 s, a stop 42 s, and the nightly job stopped it within a minute; during the window the data agent's queries ran on PostgreSQL ([report](eval/deployment.md)).
- [x] 8.6 CD: build and push, deploy, smoke tests; roll back to the previous Cloud Run revision when needed. Five deploys on 2026-11-02. Two failed safely (a missing file, and Cloud Run's front end answering `/healthz` itself), and both changed the pipeline: a start check before any rollout, and `/health` and `/ready`. A rollback by hand took 10 s ([report](eval/deployment.md)).
- [x] 8.7 Load test with Locust and size the services from the results. 30 visitors for 10 minutes: 3,540 requests, none failed, cached answers in 49 ms at the median and 130 ms at the 99th percentile, one API instance at 6% CPU and half its memory; the sizes stay ([report](eval/deployment.md)).
- [x] 8.8 Security pass: least-privilege service accounts, a read-only SQL user, dependency and image scans. The deployer may roll out the four services only, the scheduler holds a two-permission role, and the default Compute account lost Editor; the SQL reader, checked on the instance, may only read; Trivy found no fixable HIGH or CRITICAL; the registry's own scan was skipped (gcloud's on-demand scan doesn't run on Windows) ([report](eval/deployment.md)).
- [x] 8.9 Measure and document the cost of an idle month and of one demo, inside the free-trial credit's 90 days. Measured from the billing export:
  - an idle month costs about $2.10 before credits, $2.07 of it the stopped database's storage;
  - a demo hour costs $0.014;
  - an open UI page costs $0.09 an hour of Cloud Run time;
  - the deploy's start check no longer downloads the image it built, which had cost $0.04 a deploy.

  ([report](eval/deployment.md#costs))

**Done when:** the public URLs work, dashboards and alerts work, `demo-up` and `demo-down` start and stop the database, and an idle month costs close to nothing.
**Docs:** ADRs on the Google Cloud topology ([ADR-0031](decisions/0031-google-cloud-topology.md)) and CI/CD; runbooks for demo-up, demo-down, rollback, key rotation and provider outages; guides `cloud-run.md`, `terraform-basics.md`, `workload-identity-federation.md`, `cloud-costs.md`.
**Manual steps:** a Google Cloud project with billing enabled; a domain, only if a custom one is wanted.

### Phase 9: Online evaluation and feedback (M)

**Goal:** keep quality visible over time.

- [x] 9.0 An idle limit in the web UI, from step 8.9's costs: after 15 minutes without input, the page leaves for a static "Paused" page, which closes its websocket, so a forgotten tab stops keeping the UI's CPU billed. Done: on the live UI, a page left without input held its websocket for 900.7 s, then loaded the paused page and opened no other, so a forgotten tab bills about $0.023 once instead of about $2.20 a day ([report](eval/deployment.md#an-open-tab)).
- [x] 9.1 A nightly eval job in GitHub Actions, keyless, on Cerebras in Phase 7's evaluation setup, within a hard cap of $0.40 a night and $1.20 on Sundays ([ADR-0034](decisions/0034-nightly-evaluation.md)). Done: every night from 12 November ran within its cap, the slices at $0.335 to $0.362. The first complete full night (22 November, $0.756) became the baseline, correct 0.66 (0.57 to 0.75) as in copilot v2's dev run, and 23 November's slice drew the first verdict: no drop ([report](eval/nightly.md)):
  - every night, a fixed slice of 32 FinanceBench dev questions, and the routing and SQL sets' dev splits;
  - on Sundays, all 100 dev questions instead of the slice;
  - metrics only, never question or answer text, with a trend chart on the project page;
  - a regression (a paired test against the last full run) fails the run and opens an issue;
  - the first full night (15 November) stopped at question 71 of 100, most likely on Groq's daily quota for the small model. A night now waits out a spent quota for up to three hours; the full night of 22 November waited twice and finished, so the small role stays on Groq's free tier ([report](eval/nightly.md#decision-the-small-role-stays-on-groq)).
- [x] 9.2 Feedback stored as preference pairs (chosen vs rejected) for future preference tuning ([ADR-0035](decisions/0035-preference-pairs.md)). Done: on the live API, a rating kept its exchange, a second answer came from another arm in a new conversation, and the pick kept both; the export found 37 validator pairs in local runs, and none from readers yet ([guide](concepts/preference-data.md)):
  - a rating keeps the exchange it rates (the question as read, the answer, its sources, the arm, the validator's verdict), and the UI says so;
  - after a thumbs down, "Try another answer" writes a fresh answer with another arm, and the visitor's pick makes a pair;
  - `poe export-preferences` writes TRL's preference format from retries, opposite ratings and the validator's revisions, each pair labelled with its source.
- [x] 9.3 Bandit routing online, with a cost guardrail: its own cap of $0.25 a day, after which answers return to the fixed model; compared with the fixed arm, with intervals, after two weeks, shortened to one on 15 November ([ADR-0036](decisions/0036-bandit-online.md#amendment-15-november-a-week-instead-of-two)). Done: over the canary's judged answers from 15 to 22 November, the policy earned 0.93 (0.86 to 0.98) and the fixed arm 0.85 (0.76 to 0.94), a difference that can't be told from none (p = 0.25), so by the rule the bandit stays on. The policy settled on Qwen, the judge's own model and the dearer one: with cost counted at λ = 100, the fixed arm would win ([report](eval/bandit-online.md)):
  - a coin flip sends each paid answer to the fixed arm or to the policy, so the comparison is between randomized groups;
  - rewards from thumbs, and from the faithfulness judge on half of the visitors' bandit answers and every canary answer;
  - a daily canary asks ten of the project's own doc questions through the live API (twenty on the weekdays of 16 to 20 November), inside the same cap. It has three slots a day, since GitHub can drop a scheduled run, and keeps one day; its first day, 15 November, was asked by hand.
- [x] 9.4 Stretch, built last: a search page that interleaves two retrievers and logs clicks ([ADR-0038](decisions/0038-interleaved-search.md)). Done: on the live API, a search interleaved dense and hybrid search by team draft, a click was credited to its ranking once, and Firestore kept the teams and the click but not the query; the check's document was deleted. Readers' counts stay illustrative at this traffic ([report](eval/interleaving.md)).
- [x] 9.5 Drift checks on retrieval scores, refusal rate and latency ([ADR-0037](decisions/0037-drift-checks.md)). Built and deployed on 15 November: each night's and each canary day's history carries them. Done: the first comparisons with the default windows, on 23 November, found no drift in retrieval similarity, refusals or the canary's latency ([report](eval/drift.md)).

**Done when:** the nightly trend is visible and feedback is being stored.
**Docs:** ADR-0034 to ADR-0038; guides `online-evaluation.md`, `preference-data.md`, `bandit-routing.md`.
**Money:** the nightly eval at most about $15 a month, the bandit at most $0.25 a day with its canary inside that, and the paid fallback at most $0.50 a day, all billed by Cerebras; Google Cloud unchanged. Measured in November to the 23rd: $6.17 on Cerebras, of which the nights $5.03, the bandit $0.70 and the paid fallback $0.44.

### Phase 10: Showcase and polish (M)

**Goal:** a finished, verifiable project.

- [x] 10.0 FinanceBench's held-out test split, opened once for the final copilot and the doc agent alone: correct 0.68 (0.56 to 0.80) and 0.66 (0.52 to 0.78), paired difference +0.02 (−0.08 to +0.12, p = 1.00) ([report](eval/financebench-test.md)).
- [x] 10.1 Final README: architecture, results with confidence intervals, limitations, cost per demo ([README](../README.md)).
- [x] 10.2 Demo video recorded during a demo window; screenshots. A script drives headless Chrome through one question on the live UI ([project page](https://vinayakmokashi.github.io/filings-research-copilot/#demo)).
- [x] 10.3 Project page updated with measured numbers and links, each number linked to its report.
- [x] 10.4 A technical write-up of what worked and what didn't ([write-up](WRITEUP.md)).
- [x] 10.5 Documentation review: every concept guide complete with review questions; all links checked, on every pull request since ([`scripts/check_links.py`](../scripts/check_links.py)).

**Done when:** every number on the README and project page links to the eval report that produced it.

---

## 8. Open decisions

No decisions are open.

Already decided: public repository with an MIT licence ([ADR-0004](decisions/0004-tooling-and-workflow.md)); the deployment runs on Google Cloud, with services that scale to zero and the database in demo windows, and Cloud Run serves HTTPS itself, so a custom domain is optional ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)); the SEC contact is the owner's name and email, kept in `.env`.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Free-tier rate limits on Groq | LiteLLM fallbacks, an answer cache for exact repeats, per-visitor quotas, and a second provider for the same open models ([ADR-0024](decisions/0024-second-provider.md)) |
| LLM output varies between runs | Repeated eval runs and confidence intervals |
| Models may have seen FinanceBench or well-known filings in training | Held-out split; synthetic questions on recent filings; memorisation noted alongside results |
| XBRL tags differ across companies | A canonical `metrics` mapping with tests |
| PDF tables flatten badly | Table-aware parsing experiment; numbers come from XBRL instead |
| Development machine has no CUDA GPU | Train on Kaggle or Colab GPUs; serve small models on CPU with ONNX |
| Cloud costs | Budget alert first; Cloud Run scales to zero; the database runs only in demo windows, with a scheduled stop; Phase 8's measurements run inside the free-trial credit. Measured: about $2.10 an idle month before credits ([report](eval/deployment.md#costs)) |
| An open UI page bills Cloud Run's CPU while its websocket lasts, about $0.09 an hour, and Streamlit reconnects after the 3,600 s timeout | An idle limit (step 9.0): after 15 minutes without input the page leaves for a static one, which holds no websocket; measured on the live UI, a forgotten tab now bills 900.7 s once, about $0.023 ([report](eval/deployment.md#an-open-tab)) |
| Qdrant Cloud free clusters may pause when idle | Collection snapshots in Cloud Storage; restore during `demo-up` |
| FinanceBench licence | Used for evaluation only; licence checked in Phase 1 |
| Scope | Each phase delivers standalone value; stretch items are marked |

## 10. Change log

| Date | Change | Why |
|---|---|---|
| 2026-10-15 | Plan created | [ADR-0001](decisions/0001-choose-filings-research-copilot.md) |
| 2026-10-15 | AWS runs in demo windows; Phase 8 split into persistent and demo layers | [ADR-0003](decisions/0003-aws-demo-windows.md) |
| 2026-10-15 | Postgres container published on host port 5433 | A local PostgreSQL install already held 5432 |
| 2026-10-15 | Project page deployed with GitHub Pages | A stable public URL |
| 2026-10-15 | HTTPS needs a domain or CloudFront (decided in Phase 8) | ACM cannot issue certificates for the load balancer's AWS-owned address |
| 2026-10-15 | Definition of done item 4: fine-tuned components are adopted only on a significant gain | Matches the rule that every change must earn its place |
| 2026-10-15 | Local services bound to 127.0.0.1; Postgres documented as app state | Pre-push review |
| 2026-10-17 | FinanceBench split grouped by company as well as stratified by question type | Keeps every test company's filings out of tuning and Phase 7 training ([ADR-0006](decisions/0006-evaluation-splits.md)) |
| 2026-10-17 | Table-aware PDF parsing deferred | Reported numbers come from XBRL; pdfium's page text lines up with the evidence pages ([ADR-0009](decisions/0009-pdf-parsing.md)) |
| 2026-10-18 | Retrieval baseline is dense search over page chunks; hybrid search and reranking are re-tested in Phase 3 after query rewriting | Neither beat dense search on FinanceBench's templated questions ([ADR-0011](decisions/0011-retrieval-baseline.md)) |
| 2026-10-19 | Step 3.4's relevance check is the answer call's own verdict, and the one retry searches for what a refusal names as missing | A grading call per source would add about eight calls a question on the free tier ([ADR-0013](decisions/0013-answer-format.md)) |
| 2026-10-23 | Step 3.6's judge is checked against labels from a stronger model instead of labels by hand | The labels came from a Claude model; judge numbers carry that caveat, and a person check of about 20 answers stays open ([ADR-0014](decisions/0014-answer-judge.md)) |
| 2026-10-23 | Step 4.5 measures the data agent on FinanceBench's metrics questions, graded like the doc agent's answers | The SQL set's accuracy and errors were measured in steps 4.1 and 4.2; comparing the two agents needs the same questions and the same judge |
| 2026-10-23 | Phase 8 moves from AWS to Google Cloud | The builder already uses Google Cloud and has its free-trial credit, and Cloud Run scales to zero, so only the database needs demo windows ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)) |
| 2026-10-24 | The open decision on HTTPS is closed, and the prerequisites and risks drop their AWS terms | Cloud Run serves HTTPS on its own addresses ([ADR-0016](decisions/0016-deploy-on-google-cloud.md)); these lines still described the AWS plan |
| 2026-10-24 | The gateway gains a third model role, `small`, and step 5.2's router runs on `strong` | The `fast` model costs the most per token; the strong model routed every dev question correctly, where the small one missed five ([ADR-0017](decisions/0017-routing.md)) |
| 2026-10-24 | Step 5.1's graph holds plain JSON state, and its trace is the graph's own event stream until Langfuse (Phase 6) | Any checkpointer can store JSON, and every node's start and end is then on record ([ADR-0018](decisions/0018-graph-design.md)) |
| 2026-10-25 | Step 5.3's checker runs on the `small` role, not the evaluation's judge | A loop that rewrites answers until the grader approves would raise measured faithfulness by construction ([ADR-0019](decisions/0019-validator-loop.md)) |
| 2026-10-25 | Step 5.5's notes keep only what users say about themselves | The first prompt turned questions into notes ("Follows Coca-Cola." after a question about its net income); a note the user never stated misleads every later rewrite ([guide](concepts/agent-memory.md)) |
| 2026-10-26 | `/v1/brief` moves from step 6.1 to Phase 7 | Briefs come from Phase 7's brief crew; until then a request for a brief goes through `/v1/ask`, whose router sends it to the brief note ([ADR-0020](decisions/0020-api-and-streaming.md)) |
| 2026-10-26 | Step 6.2 quotes instructions out of retrieved sources instead of delimiting every source in the answer prompt | A new answer prompt would change every cached answer and need every evaluation since Phase 3 run again; the delimited prompt waits for Phase 7's prompt optimisation ([guide](concepts/prompt-injection.md)) |
| 2026-10-26 | Step 6.2's cache serves exact repeats, not similar questions | On routing-set pairs, a question with its measure swapped was more similar to the original than the original's own paraphrases at every threshold that let paraphrases through, so a semantic cache would serve one measure's answer to another's question ([guide](concepts/semantic-cache.md)) |
| 2026-10-26 | Step 6.4's MCP server sends questions through the API instead of running its own copilot, and is checked in an MCP host that can be scripted | Questions spend model quota, which only the API guards with quotas, a cache and one run at a time ([ADR-0021](decisions/0021-mcp-server.md)); a host run from a script gives a check that can be repeated, and the runbook carries Claude Desktop's configuration |
| 2026-10-27 | Phase 5's last evaluations run the strong and fast roles on Cerebras, with each judge checked against its Groq verdicts first | Groq's free tier allows about 200,000 tokens a day for each model and its paid plan wasn't taking sign-ups; Cerebras serves the same open weights, and with its Qwen's reasoning switched off, its judges agree with Groq's on 99 of 100 verdicts ([ADR-0024](decisions/0024-second-provider.md)) |
| 2026-10-27 | Step 7.7 added: a copilot version 2 | The end-to-end evaluation found the copilot losing to the doc agent alone on analyst questions, for three causes it can measure a fix for: questions the data agent declines, analyst questions sent to it, and judgements the validator removes ([report](eval/copilot-dev.md)) |
| 2026-10-27 | Step 7.2 trains on Kaggle, not the CPU, and its classifier becomes the fallback rather than the router | The laptop has too little free memory to train; the classifier beats the semantic fallback on both splits but trails the LLM router, which costs a small share of an answer ([ADR-0025](decisions/0025-classifier-router.md)) |
| 2026-10-27 | Step 7.7 done: the copilot's version 2 adopted, with a handoff from the data agent to the doc agent, router prompt r2 and the validator's version 2 | It recovered 16 of the 19 dev questions version 1 lost to the doc agent; the rules were written from those losses, so the test split, opened once when the copilot is final, measures how they generalise ([ADR-0026](decisions/0026-copilot-v2.md)) |
| 2026-10-28 | Step 7.1 done: the fine-tuned embedders not adopted, and not published | Neither was significantly better in the doc agent's search on dev, and both were worse across all filings; the training data come from FinanceBench's filings, read on Kaggle from a private dataset ([ADR-0027](decisions/0027-domain-embedder.md)) |
| 2026-10-28 | Step 7.3 done: the HyDE prompt kept as written | DSPy's MIPROv2 found no better instruction on held-out training filings; worked examples were left out because they would carry the synthetic questions, which come from FinanceBench's filings ([ADR-0028](decisions/0028-dspy-hyde.md)) |
| 2026-10-28 | Step 7.5 done: answers keep one fixed model, and the bandit waits behind a setting | On 100 dev questions both learners earned less than the best fixed arm at every cost penalty; arms are model settings on Cerebras, since gpt-oss-20b runs only on Groq's quota-bound free tier ([ADR-0029](decisions/0029-bandit-routing.md)) |
| 2026-10-28 | Step 7.6 done: briefs come from the crew, through `POST /v1/brief` | The brief route answered with a note until now; the crew answers every request and covers more than a one-shot answer, though 12 briefs can't make its lead significant ([ADR-0030](decisions/0030-brief-crew.md)) |
| 2026-10-28 | Phase 7 closed, with step 7.4 not attempted | Every other step has its report and ADR: the LoRA router, the copilot's version 2 and the brief crew adopted; the domain embedder, the DSPy prompt search and bandit routing measured and not adopted. Phase 8 must deploy before the free-trial credit expires on 2026-12-22 |
| 2026-10-28 | Phase 8's topology: the facts built into the API image and copied to Cloud SQL for demo windows; Firestore for quotas, the answer cache and feedback; a private API behind a public UI and MCP server; the database on a private address; Trivy in CI instead of registry scans on every push | Figures must work outside demo windows; a stopped instance's public IPv4 address costs $7.30 a month; registry scans cost $0.26 an image ([ADR-0031](decisions/0031-google-cloud-topology.md)) |
| 2026-10-28 | Step 8.4's executor keeps the model writing SQLite and compiles each query on facts.db before PostgreSQL runs it | The prompts were evaluated on SQLite, and sqlglot's parser accepted a query SQLite rejects ([report](eval/facts-postgres.md)) |
| 2026-11-02 | The deployment is live; the API falls back to Cerebras, capped at $0.50 a day, when Groq refuses | The owner's choice ([ADR-0033](decisions/0033-capped-paid-fallback.md)): Groq's per-minute limit could turn a visitor away with the day's quota unspent |
| 2026-11-02 | Health endpoints renamed `/health` and `/ready` | Cloud Run's front end answers `/healthz` itself ([report](eval/deployment.md)) |
| 2026-11-02 | Artifact Registry's one-off scan skipped | gcloud's on-demand scan doesn't run on Windows, and automatic scanning would rescan every push; Trivy scans every build ([report](eval/deployment.md)) |
| 2026-11-10 | `demo-up` and `demo-down` wait for Cloud SQL's operation to end, not for the instance's state | The state read RUNNABLE six seconds into a ten-minute start ([runbook](runbooks/demo-windows.md)) |
| 2026-11-10 | The deploy's start check runs the image the build loaded into the runner | Pulling it back from the registry cost $0.04 of internet egress a deploy ([report](eval/deployment.md#a-deploy)) |
| 2026-11-10 | Step 8.9 done, and Phase 8 closed | The billing export measured about $2.10 for an idle month before credits, $0.014 for a demo hour and $0.09 an hour for an open UI page; ADR-0031's estimate was $3 to $4 ([report](eval/deployment.md#costs)) |
| 2026-11-11 | Step 9.0 added: an idle limit in the web UI | An open page keeps the UI's CPU billed while its websocket lasts, and Streamlit reconnects after Cloud Run's timeout, so a forgotten tab could cost about $2.20 a day ([report](eval/deployment.md#an-open-tab)) |
| 2026-11-11 | Step 9.1 runs in GitHub Actions on Cerebras, within $0.40 a night and $1.20 on Sundays, on a 40-question slice with the full dev set on Sundays | Keyless and free to run for a public repository; Phase 7's evaluation setup keeps each night comparable with copilot v2's dev results and leaves Groq's free quota to visitors ([ADR-0034](decisions/0034-nightly-evaluation.md)) |
| 2026-11-11 | Step 9.3's bandit may spend up to $0.25 a day on Cerebras, and step 9.4 comes last | The owner's choice: a bandit can only learn from answers it pays for, with its own cap like the paid fallback's ([ADR-0033](decisions/0033-capped-paid-fallback.md)); the search page makes no model calls and needs traffic to show anything |
| 2026-11-11 | Step 9.1's slice is 32 questions, not 40 | One night of 40, measured by hand from an empty cache, cost $0.378 of its $0.40 cap, too close to it; at 32 a night should cost about $0.33 ([report](eval/nightly.md)) |
| 2026-11-15 | Step 9.2 keeps each rated answer with what produced it, adds "Try another answer", and exports pairs from three sources | A rating without its answer can't train anything; visitors' pairs will be few at this traffic, so the validator's revisions add pairs, labelled as judged by a model ([ADR-0035](decisions/0035-preference-pairs.md)) |
| 2026-11-15 | Step 9.3 compares the bandit with a randomized fixed arm, and a daily canary feeds it | The live API answered 3 questions from 3 to 15 November and received no rating, so two weeks of visitors would leave nothing to compare; the owner approved the canary inside the bandit's cap ([ADR-0036](decisions/0036-bandit-online.md)) |
| 2026-11-15 | A night runs a step a model stopped again, every ten minutes for up to three hours, and the first baseline moves to the full night of 22 November | The first full night stopped at question 71 of 100, most likely on Groq's daily quota for the small model, which a full night needs most of; waiting keeps the same models, where production's fallback would switch the small role to another ([report](eval/nightly.md#the-first-full-night-was-cut-short)) |
| 2026-11-15 | Step 9.5's drift checks and step 9.4's search page deployed; step 9.4 done | Each drift signal is read where it is clean ([ADR-0037](decisions/0037-drift-checks.md)); the search page makes no model calls and keeps no query, and its counts stay illustrative at this traffic ([ADR-0038](decisions/0038-interleaved-search.md)) |
| 2026-11-15 | Step 9.2 done, and step 9.3's bandit switched on with its canary until 28 November | Checked on the live API: a rating kept its exchange, a second answer came from another arm in a new conversation, and the pick kept both; a canary trial of two judged answers cost the bandit $0.0103 ([ADR-0036](decisions/0036-bandit-online.md)) |
| 2026-11-15 | The canary has three slots a day and keeps one day; in the API, an answer whose check came back unreadable goes out unchecked | GitHub never started the canary's first scheduled run. On its first day, asked by hand, one answer of ten failed because Groq refused the checker's reply as invalid JSON. A strict nightly run survives that by resuming; the live API failed the reader's answer ([ADR-0019](decisions/0019-validator-loop.md), [ADR-0036](decisions/0036-bandit-online.md)) |
| 2026-11-15 | Step 9.3's comparison closes after one week, 15 to 22 November, with the canary asking twenty questions on the weekdays of 16 to 20 November | The owner's choice, made after the canary's first day and before any comparison: 130 questions in a week against 140 in two, inside the same cap, so Phase 9 can close on 23 November. The weekend stays at ten, for the Sunday full night's share of Groq's quota ([ADR-0036](decisions/0036-bandit-online.md#amendment-15-november-a-week-instead-of-two)) |
| 2026-11-23 | Step 9.1 done: the first baseline and the first verdict, and the nights' small role stays on Groq | The full night of 22 November answered all 100 questions after two ten-minute waits, for $0.756 of its $1.20, and 23 November's slice found no drop. The waiting works, and Groq serves production's own small model ([report](eval/nightly.md#decision-the-small-role-stays-on-groq)) |
| 2026-11-23 | Step 9.3 done: the bandit stays on, and the canary goes back to ten questions a day | By ADR-0036's rule, set before the data: on the canary's judged answers the policy earned 0.93 against the fixed arm's 0.85, a difference that can't be told from none (p = 0.25). With cost counted at λ = 100 the fixed arm would win, and the judge shares the model the policy chose ([report](eval/bandit-online.md)) |
| 2026-11-23 | Step 9.5 done | The default windows' first comparisons found no drift in retrieval similarity, refusals or the canary's latency ([report](eval/drift.md)) |
| 2026-11-23 | Phase 9 closed | The nightly trend is on the project page, ratings are kept with their answers as preference pairs, and the bandit, the canary, the drift checks and the search page run on the live service. No reader asked, rated or searched during the phase, so the online signals so far come from the project's own questions |
| 2026-11-24 | Step 10.0 added: FinanceBench's test split opened once, for the final copilot and the doc agent alone, within $0.75 | The held-out measure the evaluation table promised; the dev runs' setup and judges, so test and dev compare ([report](eval/financebench-test.md)) |
| 2026-11-24 | Definition of done, item 6: the evaluation gate is the scheduled evaluation's regression test, not a step on every pull request | A model run needs provider keys, which a public repository's pull requests from forks can't use, and money each time; the scheduled run tests every change on `main` against the baseline and opens an issue on a significant drop ([ADR-0034](decisions/0034-nightly-evaluation.md)). CI checks the documentation's links instead |
| 2026-11-24 | The person check of the judge stays open | The owner's choice: the judge's reference labels come from a stronger model, and every report says so ([ADR-0014](decisions/0014-answer-judge.md)) |
| 2026-11-25 | After Phase 10 the evaluation runs every Sunday, as a full run, instead of every night | The owner's choice at the close: with the build finished, a full run a week is the finer test, at about $3.30 a month against about $12 ([ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-25-november-a-full-run-every-sunday-after-phase-10)) |
| 2026-11-25 | Phase 10 closed, and the project finished | The README, the project page and the write-up report measured numbers, each linked to its report; the demo was recorded on the live service, where it found a fault no test had caught: cited pages couldn't open on the live UI, fixed with a test and deployed with the test results |
| 2026-12-06 | The nights' small role moves to Cerebras's gpt-oss-120b, and a full run by hand becomes the baseline | The fallback approved on 16 November for a second full night cut short: the full run of 6 December stopped at question 34 of 100 when a model call kept failing ([report](eval/nightly.md#a-second-full-night-cut-short-6-december), [ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-6-december-2026-the-small-role-on-cerebras)) |
| 2026-12-07 | The night's first three shares rise to 55%, 62% and 70% of the cap; a failed step keeps its model and error type; an unreadable check no longer stops a batch run | The new baseline's answers spent $0.546 of their $0.60, and the scheduled run it replaced recorded only that "a model call kept failing". An unreadable reply stops every attempt at the same question, so the run lets the answer go on unchecked, as the API does, and counts it ([report](eval/nightly.md#more-room-for-the-answers-7-december), [ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-7-december-2026-more-room-for-the-answers-and-why-a-step-failed)) |
| 2026-12-07 | The demo recorded on 3 December stays as it is, with its answer's error noted | Its answer gives one part of Boeing's R&D rise as the company's; the check can't catch a figure that matches its page in a different scope. The owner chose to record the error rather than remove, re-record or fix it now ([validator guide](concepts/validator-loop.md#pitfalls-we-hit)) |
| 2026-12-21 | Maintenance mode: the evaluation runs by hand only, the answer bandit goes off, the canary asks once a week, and Dependabot opens no routine version updates | The build's result is fixed, and the last two weekly runs repeated it (0.66 correct). The bandit's comparison ended on 23 November and no readers came. The prepaid credit needed a top-up by 7 January. The live demo stays, with a weekly end-to-end check, for about $2.65 a month on Google Cloud ([ADR-0039](decisions/0039-maintenance-mode.md)) |

## 11. Status tracker

| Phase | Status | Started | Finished |
|---|---|---|---|
| 0 Foundations | Done | 2026-10-15 | 2026-10-17 |
| 1 Data and evaluation sets | Done | 2026-10-17 | 2026-10-17 |
| 2 Ingestion and retrieval baseline | Done | 2026-10-17 | 2026-10-18 |
| 3 Doc agent | Done | 2026-10-19 | 2026-10-23 |
| 4 Data agent | Done | 2026-10-23 | 2026-10-23 |
| 5 Orchestration | Done | 2026-10-24 | 2026-10-27 |
| 6 API, UI, MCP, observability | Done | 2026-10-26 | 2026-10-27 |
| 7 Fine-tuning and optimisation | Done | 2026-10-27 | 2026-10-28 |
| 8 Google Cloud deployment | Done | 2026-10-28 | 2026-11-10 |
| 9 Online evaluation | Done | 2026-11-11 | 2026-11-23 |
| 10 Showcase and polish | Done | 2026-11-24 | 2026-11-25 |
