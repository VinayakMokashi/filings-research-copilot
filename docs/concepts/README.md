# Concept guides

One guide per concept, written when its component lands. Each guide follows [_template.md](_template.md) and ends with review questions.

| # | Guide | Covers | Key reference | Phase | Status |
|---|---|---|---|---|---|
| 1 | [llm-gateway.md](llm-gateway.md) | Model roles, retries, fallbacks, token and cost accounting | LiteLLM router docs | 0 | Written |
| 2 | [xbrl-and-financial-metrics.md](xbrl-and-financial-metrics.md) | What XBRL facts are and why their tags need normalising | SEC EDGAR API docs | 1 | Written |
| 3 | [evaluation-statistics.md](evaluation-statistics.md) | Bootstrap confidence intervals and paired tests | Efron and Tibshirani, *An Introduction to the Bootstrap* (1993) | 1 | Written |
| 4 | [chunking.md](chunking.md) | Chunk size, overlap, page, token-window and semantic chunking | LangChain text-splitter docs | 2 | Written |
| 5 | [late-chunking.md](late-chunking.md) | Embedding long stretches of the document before splitting it | Günther et al., *Late Chunking* (2024) | 2 | Written |
| 6 | [hybrid-search-and-rrf.md](hybrid-search-and-rrf.md) | BM25 plus dense search, and reciprocal rank fusion | Robertson and Zaragoza (2009); Cormack et al. (2009) | 2 | Written |
| 7 | [reranking.md](reranking.md) | Bi-encoders vs cross-encoders | Nogueira and Cho, *Passage Re-ranking with BERT* (2019) | 2 | Written |
| 8 | [hnsw-and-qdrant.md](hnsw-and-qdrant.md) | How the vector index finds neighbours quickly, and when it doesn't need to | Malkov and Yashunin, HNSW (2018) | 2 | Written |
| 9 | [retrieval-metrics.md](retrieval-metrics.md) | Recall@k, hit@k, MRR, scored by page | Manning et al., *Introduction to Information Retrieval* (2008) | 2 | Written |
| 10 | [query-understanding.md](query-understanding.md) | Company, period and form as search filters | FinanceBench (Islam et al., 2023); Qdrant filtering docs | 3 | Written |
| 11 | [query-rewriting.md](query-rewriting.md) | Multi-query, HyDE, decomposition, fused | Gao et al., HyDE (2022) | 3 | Written |
| 12 | [grounded-generation.md](grounded-generation.md) | Numbered sources, citations, abstention, context budgets, the calculator | Gao et al., *Enabling LLMs to Generate Text with Citations* (2023) | 3 | Written |
| 13 | [llm-as-judge.md](llm-as-judge.md) | Judging answers with a rubric and computed comparisons, and checking the judge | Zheng et al., *Judging LLM-as-a-Judge* (2023) | 3 | Written |
| 14 | [corrective-rag.md](corrective-rag.md) | Grading the evidence, and searching more widely when it falls short | Yan et al., CRAG (2024); Asai et al., Self-RAG (2023) | 3 | Written |
| 15 | [text-to-sql-agent.md](text-to-sql-agent.md) | Table selection, guardrails, repair, and a typed answer with exact statistics | Liu et al., NL2SQL survey (2025) | 4 | Written |
| 16 | [value-linking.md](value-linking.md) | Matching names, metric values and coverage to the database, as hints | Talaei et al., CHESS (2024) | 4 | Written |
| 17 | [hybrid-answers.md](hybrid-answers.md) | Figures from a database query and explanations from the filing, in one cited answer | Zhu et al., TAT-QA (2021) | 4 | Written |
| 18 | [langgraph-orchestration.md](langgraph-orchestration.md) | State graphs, branches, loops, checkpoints, streamed events and traces | LangGraph docs | 5 | Written |
| 19 | [semantic-routing.md](semantic-routing.md) | Routing by embedding similarity or by a model, measured leaving one seed group out | Semantic Router library docs | 5 | Written |
| 20 | [validator-loop.md](validator-loop.md) | Checking every cited sentence, revising what fails, and keeping only what holds | Madaan et al., Self-Refine (2023) | 5 | Written |
| 21 | [self-consistency.md](self-consistency.md) | Sampling several answers and voting on the figure, measured and not adopted | Wang et al., Self-Consistency (2023) | 5 | Written |
| 22 | [agent-memory.md](agent-memory.md) | Follow-up rewriting, and notes about users kept across conversations | Chhikara et al., Mem0 (2025) | 5 | Written |
| 23 | [sse-streaming.md](sse-streaming.md) | Streaming an answer's events over one HTTP response | MDN, *Using server-sent events* | 6 | Written |
| 24 | [mcp-server.md](mcp-server.md) | Hosts, clients and servers; tools, resources and prompts; transports | Model Context Protocol specification | 6 | Written |
| 25 | [semantic-cache.md](semantic-cache.md) | Reusing answers: why near-duplicates were measured and rejected, and exact repeats kept | GPTCache docs | 6 | Written |
| 26 | [prompt-injection.md](prompt-injection.md) | Treating retrieved text as data: layers, a red-team set and a corpus scan | Greshake et al. (2023); OWASP Top 10 for LLM Applications | 6 | Written |
| 27 | [observability.md](observability.md) | Traces, spans, generations, token and cost metrics, latency percentiles | Langfuse docs; OpenTelemetry | 6 | Written |
| 28 | [contrastive-finetuning.md](contrastive-finetuning.md) | MNRL, in-batch and hard negatives, positive-aware mining; a domain embedder measured and not adopted | Henderson et al. (2017); Moreira et al., NV-Retriever (2024) | 7 | Written |
| 29 | [lora-classifier.md](lora-classifier.md) | LoRA adapters and distillation for a fast router | Hu et al., LoRA (2021) | 7 | Written |
| 30 | [dspy.md](dspy.md) | Optimising a prompt against a metric with MIPROv2; the HyDE prompt searched and kept | Khattab et al., DSPy (2023); Opsahl-Ong et al., MIPROv2 (2024) | 7 | Written |
| 31 | [bandit-routing.md](bandit-routing.md) | ε-greedy and UCB1 over answer models, offline replay, a cost penalty in the reward | Sutton and Barto, *Reinforcement Learning* (2018), ch. 2; Auer et al. (2002) | 7 | Written |
| 32 | [research-briefs.md](research-briefs.md) | A crew of agents for briefs: a Self-Discover plan, parallel writers, a critic, an editor; rubric grading with a second judge | Zhou et al., Self-Discover (2024) | 7 | Written |
| 33 | [cloud-run.md](cloud-run.md) | Containers, services, revisions, scaling to zero; what Cloud Run's contract changed in the code | Cloud Run docs | 8 | Written |
| 34 | [terraform-basics.md](terraform-basics.md) | Infrastructure as code, state, plans; two roots, and who owns which part of the deployment | Terraform docs | 8 | Written |
| 35 | [workload-identity-federation.md](workload-identity-federation.md) | Deploying without stored keys: GitHub's OIDC token traded for an hour of the deployer's access | Google Cloud docs, Workload Identity Federation with deployment pipelines | 8 | Written |
| 36 | [cloud-costs.md](cloud-costs.md) | Reading the bill from the billing export: gross, credits and free tiers; what stored, running and moving resources bill for; an idle month, a demo hour and an open tab | Google Cloud docs, exporting billing data to BigQuery | 8 | Written |
| 37 | [online-evaluation.md](online-evaluation.md) | Measuring the running system: a nightly run on fixed questions within one capped ledger, paired tests against the last full run, a trend; a canary, daily until 21 December 2026 and weekly since; drift checks where each signal is clean; team-draft interleaving on a search page | Sculley et al. (2015); Breck et al., the ML Test Score (2017) | 9 | Written |
| 38 | [preference-data.md](preference-data.md) | From thumbs up or down to preference pairs: each rating kept with its answer, a second answer by another arm and the reader's pick, the validator's revisions, TRL's format | Rafailov et al., DPO (2023); Ouyang et al. (2022) | 9 | Written |
