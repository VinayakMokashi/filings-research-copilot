# Build log

A dated journal of every working session, newest first. Each entry uses this template:

```markdown
### YYYY-MM-DD · Phase N · Short title
- **Goal:**
- **Done:**
- **Commands:**
- **Results:**
- **Problems and fixes:**
- **Decisions:** (links to ADRs)
- **Next:**
```

---

### 2026-12-21 · Maintenance · The first weekly canary, asked by hand
- **Goal:** keep 21 December, the canary's first Monday, in its record, and settle how the finished project is looked after.
- **Done:**
  - By 16:10 UTC GitHub had started none of the Monday's three slots. The new schedule reached `main` at 10:07 UTC, after the first two were due. The morning's trial of two questions keeps nothing, so the day's ten were asked by hand, as the runbook says ([A Monday with no canary](runbooks/bandit-and-canary.md#a-monday-with-no-canary)).
  - The owner will look the project over about once a month. A `canary-failure` issue or a budget alert starts a session sooner.
- **Commands:** `gh run list --workflow canary.yml`; `gh workflow run canary.yml`; `gh workflow list --all`.
- **Results:** Actions run 50843401500 asked the day's ten from 16:14 to 16:17 UTC: all ten requests succeeded and nine were answered, all on the doc route, with no arm and no judge. The median took 9.2 s and the slowest 48.9 s, with no drift in time or similarity. The day is kept on `eval-history` (`e52474d`). Every workflow is active, and no issue is open.
- **Problems and fixes:** none.
- **Decisions:** the owner's: a look once a month.
- **Next:** the canary on Mondays from 28 December, and the keepalive on 1 January.

### 2026-12-21 · Maintenance · Maintenance mode: the evaluation by hand, the bandit off, a weekly canary
- **Goal:** the owner asked whether the project needs to keep running now that it is finished, and chose to stop the paid testing and keep the live demo with a cheap check ([ADR-0039](decisions/0039-maintenance-mode.md)).
- **Done:**
  - **The two weekly runs since 7 December,** read from `eval-history`. On 13 December, 0.66 correct for $0.833, the first run tested on correct: +0.03 on 6 December's 0.63, p = 1.00 after Holm. On 20 December, 0.66 for $0.813. Both were complete, with no regression and no drift, and the answers step spent $0.548 and $0.534 of its new $0.66 share ([report](eval/nightly.md#the-last-weekly-runs-13-and-20-december)).
  - **The bandit's later window,** 23 November to 20 December, from its log with no model calls: on the canary's judged answers the policy scored 0.93 against the control's 0.83, +0.10 (+0.03 to +0.18), p = 0.012, on questions that repeat ([report](eval/bandit-online.md#four-weeks-after-23-november-to-20-december)).
  - **Dependabot's five open pull requests in one batch, with one deploy** (#176): setup-uv 10.4.2, ruff-pre-commit 0.17.7, the python image's digest, uv 0.14.0, and twelve Python updates, LangGraph 1.3.2, LiteLLM 1.113.1 and FastAPI 0.167.0 among them. Routine version updates have been off since (`open-pull-requests-limit: 0`), and security updates still come. A group pull request that opened minutes after the merge, before the setting applied, was closed (#177).
  - **The switch-off** (#178): the evaluation runs by hand only, the canary asks once a week, on Mondays, and the bandit's cap is 0. The prod apply changed only the API's `FRC_BANDIT_DAILY_USD`, from 0.25 to 0: revision `api-00030-zp9` at 10:13 UTC, on the same image.
  - **The docs:** ADR-0039 and amendments to ADR-0034 and ADR-0036, the two reports, the runbooks, two concept guides, the README, the write-up, `TODO.md`, the plan and the project page. A second pass changed the last lines that still gave the old schedule as current: the project page's note on the stack, a step of the deploy runbook, the guides' index and one guide, the canary's failure label, a comment in the evaluation's workflow, and the canary script's and its tests' docstrings. The package's own docstrings still say "daily": changing them would redeploy for a comment.
- **Commands:** `poe bandit-report --since 2026-11-23 --until 2026-12-21 --name four-weeks-after`; `poe check`; the deploy's smoke tests and a live check with one question; the prod plan and apply for the bandit's cap; a canary trial of two questions.
- **Results:** the batch's deploy passed its smoke tests at 10:05 UTC, and the live API answered a fresh question on `b49697f` (30 events in 9.3 s). After the apply it answered another without the bandit (29 events in 10.4 s), and a canary trial of two questions answered both on the doc route, with no arm and no judge. `poe check`: 1,081 passed.
- **Problems and fixes:** the bandit report ran through `poe`, whose tasks run `uv run` themselves, so the local environment was synced to the batch's new lock file; `UV_NO_SYNC=1` keeps a local environment as it is.
- **Decisions:** the owner's: maintenance mode ([ADR-0039](decisions/0039-maintenance-mode.md)).
- **Next:** nothing scheduled. A `canary-failure` issue, a security pull request or a budget alert starts a session.

### 2026-12-07 · Maintenance · The demo's speed, the test report's systems, and a scope error in the 3 December recording
- **Goal:** three findings from a check of the project page against the repository: the demo video's caption, a line of the held-out test report, and the answer in the demo recorded on 3 December.
- **Done:**
  - **The caption's speed.** The project page said the 25 November video shows the wait for the answer "four times faster". Matching the video's frames to the recording's shows the middle of the wait played at twice the speed: the 25-second wait takes about 14 seconds on screen, and the rest plays in real time. The caption says so now, within its line.
  - **The test report's systems.** Its setup said the agents were unchanged since `fb4158f`, which stopped being true on 3 December. It now says the systems were built at `fb4158f`, before the code fixes of 3 December 2026 that the live service has run since `a3a25d6`.
  - **The 3 December recording's answer** gives the $94 million rise in the R&D of Boeing's unallocated items (the 2022 10-K's PDF page 26) as the company's, whose R&D rose $603 million (PDF page 28). The parsed pages confirm both figures. The recorded trace shows the hybrid split the question, with a reasons half that dropped the 2018-to-2022 frame, and searched a second time. A replay on the laptop shows why: the first search finds neither page, so the writer says the reason is missing, and the second search, across Boeing's filings, brings both pages to the writer, which chose page 28 that time. The check passes the recorded answer, since each sentence matches the page it cites. The 25 November recording's answer took its reason for the rise from the same page.
  - The owner chose to record the error and keep the footage: the validator guide's pitfalls and the footage's line in `TODO.md` note it. No fix was made.
- **Commands:** `ffprobe` and frame matching on `docs/site/media/demo.mp4` against the 25 November recording's frames; a dense search for the reasons question (no model calls); one replay of the question through the hybrid on Groq's free tier; the FinanceBench overlap check on the new lines.
- **Results:** in the video, the question is sent at 8.7 s and the answer appears at 22.3 s, against 8.7 s and 33.0 s in the recording, and the two stay 10.7 s apart to the end, so the middle of the wait (20.7 s) took about 10 s. For the reasons question alone, the two pages rank 19th and 23rd of 60 chunks, outside the 3,000-token context.
- **Problems and fixes:** none.
- **Decisions:** the owner's: keep the 3 December recording as it is, with its error noted; no fix for now.
- **Next:** the weekly run of 13 December.

### 2026-12-07 · Maintenance · More room for the answers, and why a step failed
- **Goal:** the three changes the owner approved on 7 December, in one pull request and one deploy before the weekly run of 13 December: more room for a night's answers, a failed step's model and error type in the public record, and a check whose reply can't be read no longer stopping a batch run.
- **Done:**
  - The night's shares: answers 50% to 55% of the cap, the judge 57% to 62% and the faithfulness check 65% to 70%. Routing and SQL keep 82% and 100%, and the full run its $1.20 (`copilot.eval.nightly.steps`).
  - `LLMError` names the role's model and the class of the provider's error (`model`, `error_type`), which the gateway sets. Each step prints the two on one line as a model call stops it (`copilot.eval.report.stopped_by`), never the message. `nightly.failure` reads that line from the last attempt's output and keeps each value only when it reads as a plain model id or class name. A failed step's record, the run's printed lines and the job summary's new "Why it failed" column show them.
  - In a strict run, the `validate` node lets an answer whose check's reply can't be read go on unchecked, as the API does; a spent quota or a failed call still stops the run. A night's rows say whether each cited answer went out unchecked, and its summary and job summary count them (`unchecked`).
  - `run_copilot.py`'s `--lenient` text says what it still adds. ADR-0019 and ADR-0034 have amendments, and the nightly report [a new section](eval/nightly.md#more-room-for-the-answers-7-december); the runbook and the validator, online-evaluation and gateway guides say what changed.
- **Commands:** `uv run --no-sync poe check`; `uvx --from actionlint-py actionlint`; the job summary's jq expressions run on the 6 December nights' records with `gh api --jq`.
- **Results:** 1,081 tests pass (1,075 before), mypy is clean on 284 files, and actionlint passes. Merged as #167 (`1591f9a` to `751eabb`); the deploy (CI run 47741389535) passed its smoke tests at 03:27 UTC, and the live API reports `751eabb` and is ready on every check. With the new shares, answers that reach their $0.66 cap still leave the judge and the faithfulness check the room they had ($0.084 and about $0.113), against their highest costs in the three complete full runs ($0.067 and $0.090).
- **Problems and fixes:** a new test's byte offsets came out wrong on Windows, which writes text with CRLF line ends; the test writes its log with `
` line ends.
- **Decisions:** [ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-7-december-2026-more-room-for-the-answers-and-why-a-step-failed) and [ADR-0019's](decisions/0019-validator-loop.md#amendment-7-december-2026-an-unreadable-check-no-longer-stops-an-evaluation). The nights' answer check stays on the writer's own model, gpt-oss-120b.
- **Next:** the weekly run of 13 December, the first with these changes and the first tested on correct, against the 6 December baseline.

### 2026-12-06 · Maintenance · The weekly run cut short, and the small role on Cerebras
- **Goal:** get this week's full run, the first graded by the fixed judge and the next baseline, after the run started by hand at 02:11 UTC was cut short.
- **Done:**
  - That run (Actions run 47596851556, at `1ec4d87`) answered 33 of the 100 questions. Its answers step then failed at the 34th on all 18 attempts in three hours, with "a model call kept failing". The other steps finished, and the night was kept as partial, with no verdict.
  - The step's log stays on the runner, so the failing call's error isn't recorded. Groq's status page showed no incident, and the question passed when replayed on the laptop with the night's models. A night's disk cache makes a call that fails because of its prompt fail on every attempt; a long outage would read the same.
  - The fallback the owner approved on 16 November for a second full night cut short now applies: the small role runs on Cerebras's gpt-oss-120b (#164), and a full run by hand became the new baseline.
  - Dependabot's updates were merged while that run went, and deployed together: uv 0.13.12 (#161), and httpx 0.29.0 and LiteLLM 1.111.0 (#160).
  - The report has [a new section](eval/nightly.md#a-second-full-night-cut-short-6-december), and ADR-0034 an amendment. The runbook, the online-evaluation guide, ADR-0036, the project page and the plan's decisions say where the small role runs now.
- **Commands:** `gh run view 47596851556`; `gh workflow run nightly.yml -f set=full`; `gh pr merge --rebase` for #164, #161 and #160.
- **Results:**
  - The run by hand (Actions run 47615474873, at `e12ffb3`) answered all 100 questions in 1 hour 19 minutes, without a wait, for $0.829 of $1.20 (estimated: about $0.82). Its answers step spent $0.546 of its $0.60 share.
  - Correct 0.63 (0.54 to 0.72), answered 0.92, faithful 0.80 on 56 answers, routing accuracy 0.99, SQL accuracy 1.00. Against 29 November: no drop on answered, routing or SQL, and no verdict on correct. It is the baseline now (`eval-history` `b31b7e3`).
  - The deploy (CI run 47615509391, at `c98f8a4`) passed its smoke tests at 06:10 UTC. The API reports that commit and is ready on every check, and the MCP server's `search_filings` returns passages.
- **Problems and fixes:** the cause of the failing call can't be confirmed from the public record. The fallback doesn't depend on it: it applies to any second full night cut short.
- **Decisions:** [ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-6-december-2026-the-small-role-on-cerebras): every model a night calls is Cerebras's, about $3.60 a month.
- **Next:** the weekly run of 13 December, the first tested on correct against this baseline. Its answers step has about a tenth of its share to spare.

### 2026-12-06 · Maintenance · The Qdrant Cloud keys replaced
- **Goal:** replace the cluster's API keys after a security notice from Qdrant Cloud (4 December), which advised rotating them and checking the data, and make sure nothing in the collection changed.
- **Done:**
  - The owner deleted the old keys in Qdrant Cloud's console as a precaution, before new ones existed. That included a cluster-management key left over from the cluster's creation. From then on the cluster refused every request with HTTP 403. The live demo's doc and hybrid questions couldn't search, and the API's `/ready` failed; SQL questions still worked.
  - The weekly run was disabled by hand before its Sunday start, so it couldn't record a false regression against an index it couldn't reach.
  - Two new keys (read-only and read-write, each expiring after a year) became new versions of `qdrant-read-api-key` and `qdrant-write-api-key`. A Deploy run by hand gave every service a new revision that reads them. Version 1 of both secrets is disabled.
  - The collection was compared with the local copy it was built from, and its 2 November snapshot was checked.
  - The weekly run was enabled again and run by hand. It is still that week's full run.
  - The deploy runbook has a new section, [Replacing the Qdrant Cloud keys](runbooks/deploy.md#replacing-the-qdrant-cloud-keys): new keys first, the deploy, then the old keys deleted, plus what to do if they may have leaked.
- **Commands:** `gcloud secrets versions add`; `gh workflow run deploy.yml`; `gh workflow disable nightly.yml`, later `gh workflow enable nightly.yml` and `gh workflow run nightly.yml -f set=full`; `gcloud secrets versions disable 1`.
- **Results:**
  - The outage was found at 01:43 UTC on 6 December. Deploy run 47596238648 at `1ec4d87` passed its smoke tests at 02:08 UTC. The API's `/ready` reports Qdrant as OK again, and the MCP server's `search_filings` returns passages.
  - The new read-only key is refused a write.
  - The cluster holds only `fb_page_bge-small`, with 23,585 points: the same ids as the local chunk files, and identical payloads. One SHA-256 over every id and payload matches on both sides.
  - 256 passages, picked at random and re-embedded, gave the same dense vectors (cosine 1.000000) and identical sparse ones.
  - The vector settings, the HNSW settings and the five payload indexes match the index card.
  - The snapshot in the backups bucket hasn't changed since it was written on 2 November.
- **Problems and fixes:** deleting the old keys before creating new ones kept search down until the deploy. The runbook's section creates the new keys first, unless the old ones may have leaked.
- **Decisions:** none new.
- **Next:** the weekly run's result, the new baseline. Then Dependabot's two updates, batched into one deploy.

### 2026-12-04 · Maintenance · The schedules kept on past GitHub's 60 days
- **Goal:** keep the weekly run and the canary going through quiet months. GitHub turns off a public repository's scheduled workflows after 60 days without activity in it, and the last commit to `main` was on 3 December.
- **Done:**
  - `keepalive.yml` ("Keep the schedules on", #158) enables the weekly run, the canary and itself again through the API on the 1st and the 15th of each month, which starts the 60 days again.
  - It enables the workflows that are on and those GitHub turned off for inactivity. One turned off by hand stays off, such as the canary when the bandit is off.
  - Its job holds `actions: write` alone. Three tests check that it names every scheduled workflow, holds no more than that permission, and enables nothing turned off by hand.
  - The nightly runbook has a new section, [When GitHub turns the schedules off](runbooks/nightly-eval.md#when-github-turns-the-schedules-off).
- **Commands:** `gh workflow run keepalive.yml`; `gh workflow list --all`.
- **Results:**
  - CI passed on the pull request and on `main` (`b8c16a2`). The deploy was skipped, since the images didn't change.
  - The first run, by hand, enabled all three again (Actions run 47184155983).
- **Problems and fixes:** strict mypy refused the test's lookup of the key `on` on a `dict[str, Any]` (YAML 1.1 reads that key as true). The parsed workflow is now typed with keys of any type.
- **Decisions:** the owner approved merging Dependabot's pull requests once they are reviewed, without asking each time. [ADR-0034 is amended](decisions/0034-nightly-evaluation.md#amendment-4-december-2026-kept-on-past-githubs-60-days).
- **Next:** the weekly run of 6 December, the first scored by the fixed judge, sets the new baseline.

### 2026-12-03 · Maintenance · A whole-project review, and its fixes
- **Goal:** review every part of the finished project (the code, the live service and every published figure), then fix what the owner approved.
- **Done:**
  - **The review (2 and 3 December):** the code in six parts, from the LLM gateway and the API to the UI and the MCP server, the Terraform, the workflows and the evaluation code: 121 findings, each with a repro. Every live feature was tried once and every published figure traced to its run. Fresh demo footage and the trace of one live question were recorded in a demo window (#153).
  - **Terraform (#154, no deploy):**
    - Each GitHub identity is bound to its own workflow file (the token's `job_workflow_ref`), so only `deploy.yml` can deploy.
    - The registry keeps three deploys, not one, and the budget is $10 a month.
    - Prod: a plan warns while a service's traffic is pinned, the nightly database stop retries, and ingestion retries thirty times and alerts on each dead letter.
    - Bootstrap was applied after the merge and prod right after the deploy. A one-question canary trial and a weekly-run trial capped at $0.02 proved the new bindings, and the deploy proved the deployer's.
  - **A spend cap on Cloud Run:** $5 a month before credits, made with the Budget API, since Terraform's provider can't manage caps yet ([deploy runbook](runbooks/deploy.md#the-cloud-run-spend-cap)).
  - **Workflows and evaluation scripts (#155, no deploy):**
    - Rollbacks restore the exact split that served, on a cancel too, and a deploy refuses a commit older than the live one.
    - The deploy filter compares with the last successful deploy, and CI runs the UI's script in its image.
    - `id-token` is granted only where needed, and the history checkouts keep no credentials.
    - A re-run of the weekly run stays that week's full run, and judge agreement counts only answers both judges judged.
  - **The code (#156, one deploy, 69 commits):**
    - The API's turn is freed when a visitor hangs up and is waited for without a worker thread, and a busy reply costs no quota. Every request ends with a message before Cloud Run's cut, and incomplete answers aren't cached.
    - A checker or writer reply that misses its schema no longer turns an answer into a refusal. Briefs pass the decline gate and never use the bandit's paid arms.
    - "Q2 10-Q" is no longer read as 2010, "$3M" no longer as 3M, and calculated figures are no longer dropped.
    - The UI keeps an answer through a click or a page switch and keeps a changed rating.
    - The judge keeps figures' signs and scales, and the faithfulness check is prompt 2. The nightly counts handed-on answers in faithful and records what graded it.
    - 821 tests before, 1,068 after.
  - **Docs (this batch):** the corrected figures below, the infrastructure's docs, and the docs of every changed behaviour. The four judge-agreement results were recomputed by the fixed comparison (no model calls).
- **Commands:** `uv run poe check`; `terraform plan` and `apply` (bootstrap, then prod right after the rollout); `gh workflow run canary.yml -f questions=1`; `gh workflow run nightly.yml -f set=slice -f budget=0.02`; `uv run poe compare-judges` for the four comparisons.
- **Results:**
  - **The deploy** (CI run 47108668052) passed its live-commit check, rollout and smoke tests. The live API runs `a3a25d6` and is ready on all six checks. A doc answer came back checked and faithful, and the web UI answered a hybrid question end to end in a headless browser.
  - **Published figures corrected:**
    - Judge agreement across providers is 93 of 94 verdicts (kappa 0.98), not 99 of 100, and the other three comparisons' kappas are 0.93, 0.86 and 0.64.
    - The brief jury agrees on 46 of the one shot's 47 graded items (kappa 0.94) and scores the crew 0.92 against 0.86 per brief.
    - Version 2 revised 8 dev answers twice, not 9 (revised 0.27), and the measured night's p95 is 88 s.
    - The README's 14.6 s canary latency covers 21 and 22 November.
    - The test report states its faithfulness definition; counted as dev counts, it gives 28 answers, 0.75 against 0.57, p = 0.067.
- **Problems and fixes:**
  - The fixes were made in parallel worktrees, and `git stash`, which every worktree shares, once moved uncommitted edits between them. They were caught, restored, and the stash wasn't used again.
  - A hybrid answer in the live check said "a decrease of 367 billion" for a $367 million change: the model wrote a scale word after a figure it computed in millions, and the check passed it. This batch doesn't change that; it is noted for a later fix.
- **Decisions:** the live demo stays up after the credit ends on 22 December. The bandit, the canary and the paid fallback's $0.50 cap stay as they are for now. The budget is $10, with a $5 spend cap on Cloud Run. ADR-0031, ADR-0032 and ADR-0034 are amended.
- **Next:** the weekly run of 6 December is the first scored by the fixed judge, so it draws no verdict on correct and becomes the baseline. The credit ends on 22 December.

### 2026-11-29 · Maintenance · The buckets' age rules, the router's prompt named, and LiteLLM 1.110.2
- **Goal:** three fixes the owner approved on 29 November:
  - the data bucket's age rule, before it deletes the only data bundle;
  - the router's first prompt named wherever its held-out result is quoted;
  - Dependabot's #148.
- **Done:**
  - **The buckets (#150, no deploy):**
    - The data bucket's 90-day rule would have deleted the only data bundle, uploaded on 2 November, around 31 January 2027. After that every deploy would fail, and the weekly evaluation too once its Actions cache lapsed.
    - The backups bucket's 180-day rule would have deleted the only Qdrant snapshot and facts dump around 1 May 2027.
    - Both rules are gone, and superseded copies are now deleted by hand ([deploy runbook](runbooks/deploy.md)). `TODO.md`'s item is ticked.
  - **The router's prompt (#151):** the held-out 60 of 60 and the dev 138 of 138 belong to prompt r1; the deployed r2 has been run on dev only.
    - The UI's results page names r1 and adds r2's dev run.
    - [The LoRA router report](eval/lora-router.md), [the LoRA guide](concepts/lora-classifier.md), [ADR-0025](decisions/0025-classifier-router.md), [the model card](models/router-card.md) and the training module's docstring name r1.
    - [The routing report](eval/routing.md) opens with a note on both prompts.
    - The project page's results paragraph names the first prompt, and its date moves to 29 November.
    - The card on Hugging Face was updated to match, card only.
  - **Dependabot's #148, in the same deploy:** LangGraph 1.2.24 and LiteLLM 1.110.2, cherry-picked with its authorship. Dependabot closed #148 itself.
- **Commands:**
  - `terraform plan` and `apply` in `infra/terraform/bootstrap` and `infra/terraform/envs/prod`, from a clean worktree of `main`;
  - `git cherry-pick` of #148's commit, then `uvx uv@0.13.10 sync --locked`;
  - `uv run poe check`: ruff, format and mypy clean; 821 passed, 7 deselected.
- **Results:**
  - **Terraform:** each root's plan held one change, the bucket's lifecycle rule, and neither bucket has one now.
  - **The deploy:** it rolled out at 21:13 UTC on 28 November (02:43 IST on the 29th), and the live check passed on commit `610dda8`.
  - **A live question** went through the whole graph on the new LiteLLM: nine model calls across the three roles on Groq, none failing, no paid fallback.
- **Problems and fixes:** the first live question was answered from the answer cache, since it repeated one from 27 November word for word, so a reworded question tested the new router.
- **Decisions:** the two buckets keep their objects with no age rule. About 260 MB costs well under a cent a month, and each copy may be the only one a deploy or a restore can read.
- **Next:** the whole-project review.

### 2026-11-28 · Maintenance · Docs accuracy pass
- **Goal:** make every figure in the README, `docs/WRITEUP.md`, `docs/PLAN.md` and the project page match a logged result.
- **Done:**
  - Coverage: the doc agent searches the 84 filings FinanceBench's questions are about, from 32 companies, not the 361 in FinanceBench's wider corpus.
  - Routing: the 60 of 60 held-out and 138 of 138 dev results belong to router prompt r1; the deployed prompt r2 has been run on dev only. Updated in the README, the write-up and the project page's router popover.
  - Costs: the README says which figures come from committed logs and which from the billing export, which isn't committed. The weekly evaluation quotes $0.756 for the first complete run (22 November), linked to its log on `eval-history`. The idle month reads "$2.10 once the credit ends, $2.07 of it storage".
  - "Before any code was written" is now "before any retrieval code was written".
  - The repository description no longer says "(in development)".
  - New `TODO.md`: cost guards for when the upgrade credit ends on 22 December 2026.
- **Commands:** `git push` only. CI passed; the deploy job was skipped because no image contents changed; the project page redeployed for the popover change.
- **Results:** every figure touched now matches `eval/results/` or the `eval-history` branch.
- **Problems and fixes:** the first `TODO.md` said the account still needed a paid upgrade. It was upgraded on 10 November, so the note was corrected.
- **Decisions:** none.
- **Next:** unchanged.

### 2026-11-27 · Maintenance · Six dependency updates, one deploy, and LiteLLM's new router

- **Goal:** merge Dependabot's six updates after the owner's go-ahead, with one deploy for the two that change the images.
- **Done:**
  - **Four that don't deploy,** merged at once: the ruff hook 0.17.6 (#141), setup-uv 10.4.0 in the workflows (#145), and the Google provider 8.12.0 in both Terraform roots (#142, #144). Plans of both roots with the new provider showed no changes.
  - **Two that do:** the uv image 0.13.10 (#143) and five Python packages (#146: FastAPI 0.165.0, LangGraph 1.2.23, LiteLLM 1.110.1, Pydantic 2.14.4, ruff 0.17.6) were cherry-picked into #147 with two fixes, so production deployed once. It rolled out at 15:36 UTC; the live check passed, and a live question went through the whole graph on the new router: nine model calls across the three roles, none failing.
  - Dependabot's one open alert, #48 (`diskcache`, through DSPy in the `dev` group, with no patched release), is unchanged; the images don't carry it.
- **Commands:**
  - `terraform plan` in `infra/terraform/bootstrap` and `infra/terraform/envs/prod` on each provider update's branch;
  - `git cherry-pick` of #143's and #146's commits, then `uvx uv@0.13.10 sync --locked`;
  - `uv run poe check`: ruff, format and mypy clean; 821 passed, 7 deselected.
- **Problems and fixes:**
  - **LiteLLM 1.110 rebuilt its router on a new core,** and #146's checks failed twice:
    - mypy read the router's constructor as returning `Any`, so `build_router` annotates its result;
    - the private retry-pause method one test patched is gone, so the test patches `time.sleep`, which the router's sync retries call.

    The retries themselves were probed before the fix and are unchanged: three attempts without the paid fallback, one with it.
- **Decisions:** none new. The owner approved the six updates.

### 2026-11-25 · Phase 10 · The held-out test, one deploy, the demo, and the close

- **Goal:** finish the test split, deploy the UI's fixes with its results, record the demo on the live service, and close the project: README, project page, write-up, documentation review, and the weekly schedule.
- **Done:**
  - **The test split** ([report](eval/financebench-test.md)). On the 50 held-out questions, from 12 companies never used in tuning, the copilot answered 0.68 (0.56 to 0.80) and the doc agent alone 0.66 (0.52 to 0.78): a paired difference of +0.02 (−0.08 to +0.12, p = 1.00). Both match their dev scores, and the copilot splits the same way as on dev: the data agent won figure questions (16 of 17 against 13), and analyst questions gave a little back. Its text answers were faithful more often than the doc agent's (0.74 against 0.56 on the same 27), short of significance (p = 0.06). The split cost $0.44 of its $0.75, and it is spent.
  - **One deploy (#139)** carried the test results and the UI's fixes: cited pages and search results open on the live service again, a chart's years read as years, and the results page lists the copilot's own rows first, the held-out test above dev. It rolled out at 08:06 UTC with its smoke tests, and the live check passed on commit `9bfe895`.
  - **The demo**, recorded on the live UI during a demo window (about 16 minutes of database, under half a cent): a script drove headless Chrome through one question of the project's own: Boeing's research and development expense from 2018 to 2022, and what its 2022 10-K says drove the 2022 increase. The answer came in 25 seconds with the five years from the facts database, the 10-K's reason, a chart, the SQL, and a cited page that now opens. Neither the answer nor the cited page shares a figure with FinanceBench's answers about Boeing; the one number in common, 737, is the airplane's name. The project page has the video and six stills, and the README a GIF.
  - **The weekly schedule.** At the close the scheduled evaluation moved from nightly slices to a full run every Sunday, about $3.30 a month ([ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-25-november-a-full-run-every-sunday-after-phase-10)). The canary, the bandit and the paid fallback keep their caps.
  - **Docs:** the README (results with intervals, each linked; architecture; limitations; costs), the project page (status, the held-out result, the demo, every number linked to its report, the stale text of earlier phases), the write-up ([what worked and what didn't](WRITEUP.md)), PLAN (Phase 10 done; the definition of done's item 6), the runbook and guide on the schedule, and the documentation review: two concept guides brought to the template, and a dead link replaced by the book's DOI.
- **Commands:**
  - `uv run poe run-copilot --run copilot-v2 --split test --allow-test`, in parts with `--ids`, then `--lenient` for one question; `judge-answers` and `check-faithfulness` for the copilot, its drafts and the doc agent;
  - `uv run poe compare-runs` on the test runs, and two-sample tests of test against dev;
  - `uv run poe demo-up` and `demo-down` around the recording; `uv run poe check`; `uv run poe check-links`.
- **Results:** 821 tests pass; the documentation's 1,654 links and anchors resolve; the video runs 59 s in 997 KB.
- **Problems and fixes:**
  - **A check that never came back readable.** One test question's revised answer drew "Failed to validate JSON" from Groq twelve times over three strict runs, at temperature 0, so a strict run could never finish it. `run_copilot.py --lenient` answers such a question as the API does, letting the answer pass unchecked; its run got a readable reply on a retry, so all 50 answers were checked as usual.
  - **An interval quoted from the wrong order.** The first draft of the test report computed the copilot's interval with the questions sorted by id, and quoted 0.54 to 0.80; the run's own summary, which resamples in the split's order, says 0.56 to 0.80. Every document now quotes the runs' summaries; the paired tests were the same either way.
  - **The video was too large for the repository.** At the first quality setting the MP4 was 1.5 MB, and the pre-commit hook refuses a file over 1,024 KB; a lower setting (CRF 32) keeps the text sharp in 997 KB.
- **Decisions:** [ADR-0034's amendment](decisions/0034-nightly-evaluation.md#amendment-25-november-a-full-run-every-sunday-after-phase-10) (a full run every Sunday); PLAN's change log (the definition of done's item 6; the judge's person check stays open).
- **Next:** nothing planned. The live service keeps running within its caps: the Sunday evaluation, the daily canary and the bandit, and the paid fallback. Google Cloud's trial credit ends on 22 December, after which an idle month costs about $2.10.

---

### 2026-11-24 · Phase 10 · The showcase's plan, the test split opened, and a bug only a recorded demo found

- **Goal:** start Phase 10: plan the showcase with the owner, open FinanceBench's held-out test split once, script the demo recording, and check every documentation link.
- **Done:**
  - **The plan.** The owner chose, in one list:
    - the test split for the final copilot and the doc agent alone, paired, within a hard cap of $0.75;
    - the judge's person check stays an open limitation;
    - a scripted, silent demo recording;
    - after the showcase, a full evaluation every Sunday instead of nightly slices.

    The test uses the nightly's setup and the dev runs' judges, so test and dev compare.
  - **The test split, opened (#137, no deploy).** The four evaluation scripts take `--split test`, and refuse it without `--allow-test`, with exit code 2 and nothing written. The copilot's run went in two halves on two days, so Groq's free quota for the small role still covered the nights. The doc agent answered all 50 on the first day.
  - **The link check (#138, no deploy).** `scripts/check_links.py` checks every relative link and anchor in the Markdown files and the project page, with GitHub's heading slugs, and maps this repository's GitHub addresses to its files. CI runs it on every pull request, offline; `--external` fetches each web address once. It found no broken link among 1,549 in 345 files.
  - **The demo, scripted.** Headless Chrome, driven over the DevTools protocol, asks the live UI a question during a demo window and records the screen, then saves stills of the answer, its chart, sources, SQL, a cited page and the results page. A second script checks that the demo answer shares no figure with FinanceBench's answers for the company, since the benchmark's text stays out of the repository.
  - **The bug it found.** On the live UI a cited page never opened: "The page couldn't be loaded", since 2 November. The UI fetched pages without signing its call to the private API, which refused it. Local runs have no private API, so no test had seen it. The fix signs the call as the chat does, with a test.
- **Commands:**
  - `uv run poe check`, and `uv run python scripts/check_links.py --external`;
  - `uv run poe run-copilot`, `answer-questions`, `judge-answers` and `check-faithfulness`, each with `--split test --allow-test`, in steps under one budget ledger (`FRC_LLM_BUDGET_USD`, `FRC_LLM_BUDGET_FILE`);
  - `uv run poe demo-up` and `demo-down` around the recording (about 25 minutes of database, about $0.005).
- **Results:**
  - The night of 24 November: no drop against the baseline (0.625 against 0.656 on the same 32 questions, p = 1.0), and no drift after onnxruntime 1.32.
  - The test split's first day cost $0.36 of its $0.75.
- **Problems and fixes:**
  - **The page bug,** above.
  - **A chart's years read "2,018".** The chart took the years as numbers; it now plots them as labels, with readable axis titles.
  - **Streamlit's labels start with an icon's name** in the page's text, so the recorder matches labels by their end; a toggle ignores a scripted click, so it sends real mouse events.
  - **Stanford's IR book site** refused connections from two networks; the guide links the book's DOI instead.
- **Decisions:**
  - Definition of done, item 6: CI has no evaluation gate on pull requests, since model runs need secrets that a public repository's pull requests can't get. The nightly regression gate does that job, and PLAN's change log says so.
  - The write-up lives in the repository.
- **Next:** the copilot's other 25 test questions, the judges, the report and one deploy; the demo's final recording; the README, the project page, the write-up and the review.

---

### 2026-11-23 · Phase 9 · The close: the first baseline, the bandit's week, and no drift

- **Goal:** close Phase 9: read the first complete full night and the first verdict, compare the bandit with its fixed arm after the canary's week, run drift's first comparisons with the default windows, count the search page, and tick the plan.
- **Done:**
  - **The nightly (9.1).** The full night of 22 November answered all 100 dev questions after two ten-minute waits (#119), for $0.756 of its $1.20, and became the baseline: correct 0.66 (0.57 to 0.75), as in copilot v2's dev run. 23 November's slice drew the first verdict: no drop on any of the four tests. The full night finished, so the paid Cerebras approved on 16 November for that case wasn't needed, and the nights' small role stays on Groq, the model production runs ([report](eval/nightly.md)).
  - **The bandit (9.3).** Over 119 judged answers from 15 to 22 November, the policy earned 0.930 (0.860 to 0.982), from `fast` on 52 of its 57 answers, and the control 0.855 (0.758 to 0.935): +0.075 (−0.039 to +0.188), p = 0.25. By ADR-0036's rule the bandit stays on. Two caveats go with it: at ADR-0029's cost penalty (λ = 100) the control wins, −0.210 (p = 0.02), and the judge shares its model, Qwen, with the arm the policy chose ([report](eval/bandit-online.md)).
  - **The canary (ci, no deploy)** goes back to ten questions a day: the case for 16 to 20 November is gone from "Choose the day".
  - **Drift (9.5):** the default windows' first comparisons found no drift in retrieval similarity, refusals or the canary's latency ([report](eval/drift.md)).
  - **The search page (9.4):** no readers' searches. The API answered no visitor's question all week either: its request log holds only the canary's.
  - **Dependabot.** #129 (the ruff hook) merged. #130 (uv 0.13.9) and #131 (FastAPI, LangGraph, LiteLLM 1.109.1, pypdfium2, ruff) were cherry-picked into #132 with a test fix and the close's results, so production deployed once, at 09:00 UTC; the live check passed, and a one-question canary trial passed on it. #128 (Python 3.15 in the images) was closed, since onnxruntime publishes no wheel for 3.15, and Dependabot now skips the base image's Python minor versions.
  - **After the close,** with the owner's go-ahead, two more Dependabot updates were merged, each deployed and checked live:
    - #134, the Python 3.12 base image's latest digest, deployed at 09:56 UTC;
    - #135 (FastAPI 0.163.1, LangGraph 1.2.22, langgraph-checkpoint-postgres 3.2.1, numpy 2.5.5, onnxruntime 1.32.0, pydantic-settings 2.16.3), deployed at 10:08 UTC.

    onnxruntime computes the query embeddings, so retrieval similarity may shift slightly from 23 November. A drift the checks show from then is this update's, not the collection's.
  - **Docs:** the reports `eval/nightly.md`, `eval/bandit-online.md` (new), `eval/drift.md` and `eval/interleaving.md`; the evidence of ADR-0034, ADR-0036, ADR-0037 and ADR-0038; the bandit guide and runbook; PLAN (9.1, 9.3 and 9.5 ticked; Phase 9 done); the README; the project page's Phase 9 block, "On the live service".
- **Commands:**
  - `uv run poe bandit-report --since 2026-11-15 --until 2026-11-23 --name one-week`, `uv run poe drift-check` and `uv run poe interleaving-report --name to-date`, with the `frc` configuration;
  - the API's `llm.spend` and `llm.paid_fallback` log events, summed by day;
  - LiteLLM's prices and context limits for the gateway's five models, printed under 1.108.1 and 1.109.1;
  - the "Choose the day" script under `bash -e`, with `date` and `jq` stubbed (13 cases), and actionlint;
  - `uv run poe check`, on both dependency sets.
- **Results:**
  - 803 tests passed on both dependency sets.
  - LiteLLM 1.109.1 prices the five models as 1.108.1 did, so the caps count as before.
  - The bandit's busiest day cost $0.129 of its $0.25.
  - Cerebras billed $6.17 in November to the 23rd: the nights $5.03, the bandit $0.70 and the paid fallback $0.44.
- **Problems and fixes:**
  - **LiteLLM 1.109 deprecates `Router.model_list` and `Router.fallbacks`.** The old attributes type as `_T?`, which failed mypy on #131, so the tests now read `registry().all()` and `settings().fallbacks`. The project's own code only builds the router and calls it.
  - **The days' `quotas` documents expire.** The bandit's spend for 15 to 19 November came from the API's `llm.spend` events instead; for 20 to 22 November, the two agree.
  - **Two costs that differ.** The bandit log's `cost_usd` is the whole answer at list prices, Groq's free calls included. So it runs above `bandit_usd`, which counts only the paid calls the cap limits.
  - **The page's table called the cut-short night "cut short by its cap".** Groq's quota stopped it, not the cap. The table now says "cut short", and marks the baseline and the nights that drew a verdict.
- **Decisions:** [ADR-0036's evidence](decisions/0036-bandit-online.md#evidence-so-far) (the bandit stays on); [ADR-0034's consequences](decisions/0034-nightly-evaluation.md#consequences) (the nights' small role stays on Groq).
- **Next:** Phase 10, the showcase: the final README, a demo video, the project page with measured numbers and links, a technical write-up, and a documentation review.

---

### 2026-11-16 · Phase 9 · A late slot asked the next day's canary on the wrong quota

- **Goal:** find why eleven of 16 November's twenty canary questions failed (#126), and stop it before the next days of twenty.
- **Done:**
  - **The cause.** GitHub started 15 November's last slot (12:17 UTC) at 18:48 UTC, six and a half hours late and after midnight IST. "Choose the day" took the IST date, so the run asked 16 November's twenty questions. But the API's quotas count from midnight UTC, and the canary's visitor (`canary`) may ask twenty a day. 15 November's ten questions and a one-question trial had used eleven, so the run's first nine came back and the other eleven got HTTP 429 before any model call.
  - **The fix (#127, no deploy):** the canary's day is the date in UTC, in "Choose the day" and in `scripts/canary.py`'s default. The slots (04:17, 08:17 and 12:17 UTC) fall on the same date in IST, and a slot started late still asks for its own date.
  - **The day stays as kept:** nine answers, all judged, eight faithful; groups policy 5, control 4. Asking it again would have counted nine answers twice in the comparison, so it wasn't. Its answers came at 00:18 IST rather than the usual hour, and the first took 77 s, most likely a cold start.
  - **Docs:** the runbook (a day is a date in UTC; on a day of twenty a trial would use the canary's quota; the second failure), ADR-0036's evidence and consequences, the bandit guide.
- **Commands:**
  - the "Choose the day" script under `bash -e`, with `date` stubbed to answer only `date -u`;
  - `uvx --from actionlint-py actionlint .github/workflows/canary.yml`;
  - `uv run poe check`.
- **Results:** the script chose the same days and numbers as before, now from the UTC date; actionlint was clean; the checks passed.
- **Problems and fixes:** the cause above. A run late in the evening, by hand or by a slot, can no longer ask the next day's questions on the day's quota.
- **Decisions:** none new; [ADR-0036's evidence](decisions/0036-bandit-online.md#evidence-so-far) records the lost questions.
- **Next:** the days of twenty from 17 November, at the usual hour; the full night of 22 November; the close from 23 November.

---

### 2026-11-15 · Phase 9 · The bandit's comparison shortened to a week

- **Goal:** close Phase 9 sooner. Only the bandit's two weeks held the close to 29 November: the nightly's first baseline (22 November) and the drift checks' windows (about 21 November) are ready sooner.
- **Done:**
  - **The owner's choice,** made after the canary's first day and before the groups' rewards were compared: the comparison covers the canary's days from 15 to 22 November, not to 28 November ([ADR-0036](decisions/0036-bandit-online.md#amendment-15-november-a-week-instead-of-two)).
  - **The canary (no deploy)** asks twenty questions on the weekdays of 16 to 20 November and ten on the other days, so the week asks 130, against 140 in two weeks of ten. A run without a number asks the day's.
  - **The weekend stays at ten,** because Sunday's full nightly run needs most of Groq's free daily quota for the small role, which the canary's answers also draw on.
  - **The runbook's report command** is now `--since 2026-11-15 --until 2026-11-23 --name one-week`.
- **Commands:**
  - the workflow's "Choose the day" script, run under `bash -e` for 15 days and inputs, with `date` and `jq` stubbed;
  - `uvx --from actionlint-py actionlint .github/workflows/canary.yml`.
- **Results:** the script chose twenty on 16 to 20 November and ten on every other day, kept a number given by hand, and refused one that isn't whole.
- **Problems and fixes:** at twenty the rotation goes round unevenly: in the week, 20 questions are asked five times and 10 three times. Both groups draw from the same days and questions, so the comparison stays fair.
- **Decisions:** [ADR-0036's amendment](decisions/0036-bandit-online.md#amendment-15-november-a-week-instead-of-two).
- **Next:**
  - the canary's days to 22 November, the first at twenty on 16 November;
  - the full night of 22 November, the first baseline, and the first verdicts on 23 November;
  - the bandit's report and the Phase 9 close from 23 November.

### 2026-11-15 · Phase 9 · The canary's first day: a dropped schedule, three slots, and a check that failed a whole answer

- **Goal:** read the canary's first scheduled day, the first on the code that records retrieval similarity and drift.
- **Done:**
  - **GitHub never started the day's run.** Six hours after its 04:17 UTC slot there was still no scheduled run, and GitHub's status page listed no incident.
  - **Three slots, one day a day (#121, no deploy).**
    - The canary now has slots at 04:17, 08:17 and 12:17 UTC.
    - A new job, "Choose the day", reads the history first. A full run, scheduled or by hand, stops at a day already kept; a trial always asks.
    - The day was then asked by hand at 10:19 UTC.
  - **The first day** ([ADR-0036](decisions/0036-bandit-online.md#evidence-so-far)):
    - nine of ten questions came back, eight answers and a refusal, all judged, seven faithful;
    - the bandit spent $0.044 of its $0.25, and the paid fallback $0.005;
    - each row carries its retrieval similarity, and the day its drift checks, empty until there are earlier days.
  - **One question failed (#122).**
    - The API's logs: the answer's check, on the small role in JSON mode, got an HTTP 400 from Groq, `json_validate_failed`, with an empty reply. Nothing retries a 400, so the whole answer failed after 50 seconds.
    - It is the only such error in the API's logs since 2 November.
  - **The fix (#123, deployed)** ([validator guide](concepts/validator-loop.md#pitfalls-we-hit)):
    - the gateway flags such an error (`LLMError.invalid_reply`);
    - in the API, the answer goes out unchecked, as when the checker's quota is spent, and the notes about a reader are skipped;
    - batch work tries the call again;
    - a strict run still stops, so an evaluation never counts an answer it didn't check;
    - the bandit's judge is unchanged.
- **Commands:**
  - `gh run list --workflow canary.yml`, and the incidents on GitHub's status page;
  - `uvx --from actionlint-py actionlint .github/workflows/canary.yml`;
  - `gh workflow run canary.yml -f questions=10`;
  - `gcloud logging read` for `llm.error` and `api.ask_failed` around the run;
  - `private/tools/read_bandit.py`, and `check_live.py` after the deploy.
- **Results:**
  - `poe check`: 803 passed, 7 deselected (five new tests).
  - **The deploy** (`dd1d708`, 10:47 UTC, revision `api-00016-gdn`): the live checks pass, and the caps are unchanged ($0.25 a day for the bandit, $0.50 for the paid fallback).
  - **A one-question canary trial** on it passed: answered, judged, faithful. Its "Choose the day" found the day kept, and as a trial it asked anyway and kept nothing.
- **Problems and fixes:**
  - **Was the cut-short full night the same slip?** The answers step stops on any failed model call, not only on a spent quota. But the night's question 71 passed three checks in each of the two earlier full runs on the laptop, and since #119 a night runs a stopped step again anyway. So a spent quota stays the likely cause.
  - **Identity federation lets only `main` call the API,** so the new workflow couldn't be tried from its branch. The run by hand after the merge was its first real run.
  - **The runbook's report command** said 16 to 30 November. ADR-0036 and the plan say 15 to 28 November, and so does the runbook now.
- **Decisions:** none new. ADR-0019 got a consequence, and ADR-0036 its first day's evidence.
- **Next:**
  - the canary's days to 28 November;
  - the full night of 22 November, the first baseline;
  - the bandit's report on or after 29 November, then the Phase 9 close.

### 2026-11-15 · Phase 9 · The first full night cut short, a night that waits out a spent quota, and steps 9.5 and 9.4 live

- **Goal:** read the first full nightly run, the regression baseline. Then deploy steps 9.5 and 9.4 (#118), which had waited for it.
- **Done:**
  - **The full night was cut short.** Its answers step stopped at question 71 of 100. The other four steps finished, and the night spent $0.56 of $1.20. It was kept as partial, so it isn't the baseline ([report](eval/nightly.md#the-first-full-night-was-cut-short)).
  - **The likely cause is the small role's free quota.** Groq allows gpt-oss-20b about 200K tokens in any 24 hours, and a full night needs about 174K. The window also still held Saturday's slice, about 52K.
  - **The fix (#119, merged into #118's branch).** The step scripts exit 75 when a model stops them. A night runs such a step again every ten minutes, for up to three hours, and it carries on where it stopped. The job's limit went from 240 to 300 minutes.
  - **#118 and #119 deployed together** (`051336f`, 01:40 UTC):
    - the drift checks in each night's and each canary day's history;
    - each answer's retrieval similarity;
    - the Search page.
  - **The search page, checked live** ([report](eval/interleaving.md)):
    - a search over one company's three filings returned 8 results, alternating dense and hybrid search;
    - a click was credited to hybrid once, a repeat wasn't counted, and an unknown search got 404;
    - Firestore kept the teams and the click, not the query;
    - the check's document was deleted.
- **Commands:**
  - `gh run view 43655984958 --log`, and the night's file on `eval-history`;
  - `uv run poe drift-check --window 2`;
  - `private/tools/check_live.py`, and a check of the search page through the private API.
- **Results:**
  - **The first nights** ([report](eval/nightly.md#the-first-nights)): the slices cost $0.335 to $0.348 and scored 0.50 to 0.59 correct on the same 32 questions.
  - **Drift, with windows of two nights:** refusals were 0.109 in the first two nights and 0.109 in the last two, on 46 questions, p = 1.0 ([report](eval/drift.md)).
  - `poe check`: 798 passed, 7 deselected.
- **Problems and fixes:**
  - **A step's log stays on the runner,** since it could quote a question, so the night couldn't say why its model call failed. A step a model stopped now says whether a quota stayed spent or a call kept failing, still without the provider's message.
  - **Production's fallback would have changed the model.** It sends the small role to Cerebras's gpt-oss-120b, and a night is compared question by question with its baseline. So a night waits instead.
  - **The coin looked fixed.** The check's four rounds all put dense search first, which a fair coin does once in 16. Production draws the coin from the system's entropy at each tie, so it was chance.
- **Decisions:** none new. ADR-0034's evidence and consequences were updated, and ADR-0037 and ADR-0038 got their first evidence.
- **Next:**
  - The canary's first scheduled day (15 November) is the first to carry similarity and drift.
  - The full night of 22 November becomes the baseline, so slices draw verdicts from 23 November.
  - Drift's first comparisons with the default windows: the canary's about 20 November, similarity's about 21 November.
  - The bandit's report on or after 29 November, then the Phase 9 close.

### 2026-11-15 · Phase 9 · Feedback as preference pairs, the answer bandit online, and a daily canary

- **Goal:** steps 9.2 and 9.3: keep readers' ratings as preference pairs, and run the answer bandit online within its own cap of $0.25 a day ([ADR-0035](decisions/0035-preference-pairs.md), [ADR-0036](decisions/0036-bandit-online.md)).
- **Done:**
  - **Checks first.** The nightly evaluation's first three scheduled nights were green: $0.348, $0.339 and $0.335, with correct 0.59, 0.50 and 0.56 on the 32-question slice. The billing export of 11 November agrees with the measured idle limit. The live API had answered 3 questions from 3 to 15 November and had never received a rating.
  - **Seven Dependabot updates.** Four that don't deploy were merged at once (#106 to #109). The three that do (#110 to #112) were cherry-picked into #114, so that one deploy carried everything: uv 0.13.8, Streamlit 1.67.0, LiteLLM 1.108.1, four more Python packages, and opentelemetry-api 1.45.2, which closes security alert #49. Streamlit's idle limit and LiteLLM's rate-limit handling were checked first.
  - **The plan (#113):** ADR-0035, ADR-0036 and PLAN's steps.
  - **The code (#114, deployed):**
    - the API remembers each exchange, keeps it with its rating, answers again with another arm (`retry_of`), and keeps a reader's pick (`/v1/preference`);
    - the UI says what a rating keeps, and after a thumbs down offers another answer and asks which is better;
    - `poe export-preferences` writes TRL's conversational preference format;
    - the online chooser: a coin flip between the fixed arm and ε-greedy, the arms on Cerebras, a daily cap;
    - the bandit's log, its judge and its rewards; `poe bandit-report`; `poe canary`.
  - **The infrastructure (#115, applied):** a `github-canary` account, reached from `main`; its permission to call the API; `bandit_daily_usd = 0.25`.
  - **The canary (#116):** a daily workflow. The nightly evaluation's push now rebases on the canary's.
- **Commands:**
  - `git cherry-pick` of the three Dependabot commits, then `uvx uv@0.13.8 lock --check`;
  - a headless Chrome on the UI with a 30-second idle limit;
  - `uv run poe export-preferences --runs copilot-v2 copilot-v1`;
  - `terraform plan` and `apply` on bootstrap, then on prod after the deploy's rollout;
  - `gh variable set GCP_CANARY_SA`;
  - `gh workflow run canary.yml -f questions=2`.
- **Results:**
  - **Step 9.2 on the live API:**
    - a doc answer got a thumbs down, and Firestore kept the rating with its exchange;
    - a second answer came from `strong-low`, in a new conversation and not from the cache;
    - the pick was kept with both exchanges;
    - the check's documents were deleted afterwards.
  - **The export** found 37 validator pairs in copilot v1's and v2's dev runs, kept in `data/`. Readers' pairs: none yet.
  - **The bandit** was switched on at 22:38 UTC on 14 November. A canary trial of two questions went to the control arm, and both were judged faithful. The bandit spent $0.0103: about $0.002 for each answer call and $0.003 for each judge's call.
  - `poe check`: 770 passed, 7 deselected.
- **Problems and fixes:**
  - **A test fixture echoed FinanceBench.** One invented fixture used a cash-flow line item worded like a FinanceBench justification. The quote scan caught it before the branch was pushed, and the commit was rewritten with an invented company.
  - **A Dependabot title said less than its change.** #107 and #109 say google provider 8.10.0, but their lock files moved to 8.11.0. The plans showed nothing else changing.
  - **The hybrid's one-company path dropped its arm.** A paid answer there would have gone unlogged; the hybrid now carries the arm the doc agent reports.
  - **A saved plan carries the image it read.** With the image ignored, a prod plan made before a rollout would apply the old image, so prod was planned after the rollout and applied at once.
  - **Two jobs push to one history branch.** The canary and the nightly run both push to `eval-history`, so each rebases and retries; their files never overlap.
- **Decisions:** ADR-0035 and ADR-0036. The owner approved the canary, inside the bandit's cap, and the seven Dependabot updates.
- **Next:**
  - the first full nightly run, on 15 November, which becomes the baseline;
  - the canary's days to 28 November, then the bandit's report and its decision;
  - drift checks (step 9.5), then the search page (step 9.4).

### 2026-11-11 · Phase 9 · The nightly evaluation: a run's spending cap, a measured night, and the schedule

- **Goal:** step 9.1: evaluate the copilot every night within a hard cap, keep metrics only, show the trend, and flag regressions ([ADR-0034](decisions/0034-nightly-evaluation.md)).
- **Done:**
  - **A spending cap for a run (#101).** The gateway counts each real call's cost in a ledger the night's steps share, and at the cap refuses calls with `BudgetSpentError`, which reads as a spent quota and is never retried.
  - **The nightly runner (#101),** `poe nightly-eval`:
    - five steps: the answers, the judge, the faithfulness check, the routing set and the SQL set, each under a cumulative share of the cap;
    - metrics only, with exact intervals where a share reaches 0 or 1;
    - paired tests against the last full run, adjusted together.
  - **The account (#102),** `github-eval`, reached by workload identity federation from `main`. It reads the data bundle and four secrets. Applied: 3 resources in bootstrap, 4 in prod.
  - **The workflow (#104).** It runs every night at 02:00 IST, with the full dev set on Sundays, and pushes the metrics to the `eval-history` branch. A regression opens an issue, and a trial cap lets the pipeline be tested for cents.
  - **A measured night,** run by hand on 11 November, is the history's first.
  - **The trend on the project page:** one panel a metric, read from `eval-history`.
- **Commands:**
  - `uv run poe nightly-eval --set slice --budget 0.40 --out dist/nightly/2026-11-11-slice`, from an empty data folder;
  - `terraform plan` and `apply` on both roots;
  - `gh variable set GCP_EVAL_SA`.
- **Results:**
  - **The measured night cost $0.378 of $0.40:** answers $0.191, judge $0.027, faithfulness $0.033, routing set $0.059, SQL set $0.069.
  - **Its scores:** correct 0.65 (0.50 to 0.80), answered 0.925, faithful 0.81, routing 1.00 and SQL 1.00 ([report](eval/nightly.md)).
  - **A trial of the workflow** ($0.02 cap, nothing kept) passed every step in 3 min 21 s. Three of its five steps stopped at their shares, as designed, and the night spent $0.0213, one call in flight over its cap.
- **Problems and fixes:**
  - **A cached run measures nothing.** The laptop's caches held the same calls from Phase 7, so the measured night ran from an empty data folder with only the bundle and the question files, as a CI runner has.
  - **Too little headroom.** At 40 questions only 5.5% of the cap was left, so the slice is 32, and the steps' shares follow the measured costs.
  - **Collapsed intervals.** Bootstrap intervals collapsed to [1.00, 1.00] on the routing and SQL sets; they are now exact (Clopper-Pearson) where a share reaches 0 or 1.
  - **Public logs.** A public repository's Actions logs can be read by anyone, so each step's output stays on the runner, and a failed step reports only its exception's class.
  - **No empty choice.** A GitHub `choice` input can't be empty, so `auto` picks the set by the IST weekday.
- **Decisions:** ADR-0034, with the measured night; the plan's change log (32 questions).
- **Next:**
  - the first scheduled night, at 02:00 IST on 12 November;
  - the first full run, at 02:00 IST on Sunday 15 November, which becomes the baseline;
  - then feedback as preference pairs (step 9.2).

### 2026-11-11 · Phase 9 · An idle limit for the web UI, and Phase 9's plan

- **Goal:** stop a forgotten UI tab from billing, the risk step 8.9 found, and plan Phase 9.
- **Done:**
  - **The idle limit (#99, deployed).** After 15 minutes without input (pointer, keys, scroll or touch), the page leaves for a static "Paused" page; **Continue** starts the app again. `FRC_UI_IDLE_MINUTES` sets the limit, and 0 turns it off. The deploy's smoke test also fetches the paused page.
  - **The plan (#100).** PLAN §7 lists Phase 9's steps with the decisions made on 10 November, and [ADR-0034](decisions/0034-nightly-evaluation.md) records the nightly evaluation's design.
- **Commands:** `gcloud logging read` on the UI's request log; a headless Chrome on the live UI.
- **Results:**
  - **On the live UI**, a page given no input held its websocket for 900.7 s, then requested the paused page and opened no other websocket.
  - So a forgotten tab now bills about 15 minutes once, $0.023 before the free tier, where it could cost about $2.20 a day ([report](eval/deployment.md#an-open-tab)).
- **Problems and fixes:**
  - **Streamlit has no idle timeout of its own.**
    - A script in the page itself does the watching: `st.html` with JavaScript allowed, which isn't put in an iframe.
    - Streamlit 1.66's static file serving, on its Starlette server, serves the paused page as HTML from the app's own address.
  - **The script's empty element pushed the page down** by a row's gap. A style scoped to its own container hides it.
  - **The first live measurement ended early.** In an ordinary Chrome tab, the websocket closed after 648.7 s, because Chrome discarded the background tab to save memory. A headless Chrome with a throwaway profile measured the limit itself.
- **Decisions:** [ADR-0034](decisions/0034-nightly-evaluation.md), and four rows in the plan's change log.
- **Next:** the nightly evaluation (step 9.1).

### 2026-11-10 · Phase 8 · Phase 8 complete

- **Goal:** close Phase 8: every step measured and documented, and the plan, the README and the project page up to date.
- **Done:**
  - the plan ticks 8.9, marks Phase 8 done, and adds the open page's cost to its risks;
  - the README's status and deployment row carry the costs;
  - the project page says Phase 8 is done. It gives the idle month's and the demo hour's costs and the load test's latency, and lists the tools in use after Phase 8.
- **Results:** Phase 8 in nine steps, all done. Live on Google Cloud since 2 November:
  - four Cloud Run services;
  - keyless deploys with a start check, smoke tests and rollback: eight deploys, two of them failed safely;
  - demo windows on Cloud SQL: starts of about ten minutes, stops under a minute, and a nightly stop;
  - a load test of 3,540 requests with no failure;
  - the security pass;
  - an idle month of about $2.10 before credits.

  Three ADRs (0031 to 0033), four guides and three runbooks.
- **Problems and fixes:** none new.
- **Next:** Phase 9, online evaluation and feedback. First, an idle limit in the UI, so that a forgotten tab stops billing.

### 2026-11-10 · Phase 8 · What the deployment costs, and deploys that stop downloading their own image

- **Goal:** step 8.9's second sitting:
  - read the billing export for the idle week and the demo hour;
  - explain every hour that cost more than a quiet one;
  - merge the held updates.
- **Done:**
  - **The costs,** read from the export by SKU and hour. The request and scheduler logs explained each hour that cost more. They are in:
    - the report's [Costs](eval/deployment.md#costs) section;
    - ADR-0031's table, measured beside its estimate;
    - the demo-windows runbook's prices;
    - a new guide, [cloud-costs.md](concepts/cloud-costs.md).
  - **The deploy's start check** runs the API image the build loaded into the runner (#97), instead of pulling it back from the registry.
  - **Merged and deployed:** the demo-window fix (#96), the Dockerfile's uv 0.13.7 (#94) and ten Python packages (#95).
- **Commands:** `bq query --use_legacy_sql=false` on the export's tables by UTC day, SKU and hour; `gcloud logging read` for the requests and the scheduler's runs; `gcloud artifacts docker images list` for the images' sizes.
- **Results:**
  - **An idle week** (3 to 9 November): $0.5588 gross.
    - Without a visit, the demo hour's spill-over and a check: $0.4946, which is $2.15 a month. 96% of it is the stopped database's 10 GB SSD, $0.0679 a day.
    - After the trial: about $2.10 a month, or at most $2.70 if Secret Manager's versions and the alert conditions are charged.
  - **A demo hour:** $0.0138.
    - The database billed 3,607 s, exactly from the start request to the stop request, at $0.0126 an hour.
    - Cloud Run: $0.0012.
  - **An open page:** $0.09 an hour (1 vCPU at $0.000024 a second, and 512 MiB). The one visit since going live held its websocket for 33 minutes and cost $0.052.
  - **A deploy:** $0.042 of registry egress until #97.
    - The images are 0.376 GB (the API, the MCP server, the worker) and 0.187 GB (the UI).
    - The registry held 1.92 GiB until the cleanup policy cut it to 0.38 GiB on 9 and 10 November.
  - **Since going live:** $0.90 gross. The trial's credit paid $0.78 and Cloud Run's free tier $0.12.
- **Problems and fixes:**
  - **Each deploy downloaded the image it had just built.** The build pushed the API image without loading it, so the start check's `docker run` pulled 0.376 GB back over the internet. The go-live day's five deploys made $0.21 of its $0.31.
    - `load: true` keeps a copy on the runner (#97).
    - On the next deploy (#94), the build sent the image to the runner's Docker in 11 s, and the start check pulled nothing.
  - **The export spreads Cloud SQL's instance time over four-hour blocks.** Three quarters of the demo hour (00:00 to 01:01 UTC on 10 November) is booked on 9 November, so the week is read with it taken out.
  - **The registry's free tier ran out on 9 November,** before this project alone had used it: the billing account's other projects share it.
- **Decisions:** ADR-0031's costs measured. The open page's cost goes into the plan's risks, with an idle limit in the UI still to do.
- **Next:** the Phase 8 close.

### 2026-11-10 · Phase 8 · A demo hour, and demo windows that wait for Cloud SQL

- **Goal:** step 8.9's first sitting: check the billing export, run one demo hour for its cost, and keep the measured day free of deploys.
- **Done:**
  - **The billing export** runs. The owner turned it on, its table appeared on 7 November, and its backfill reaches the deployment's first day. It's read at the second sitting, once Google has exported the last day measured.
  - **One demo hour** on 10 November (UTC): `demo-up` at 00:00:30, three fresh data questions from 00:11 to 00:13, and `demo-down` at 01:00:34.
  - **Demo windows wait for Cloud SQL's operation,** not for the instance's state (below).
  - **Dependabot:**
    - merged ruff's pre-commit hook and two actions, which don't deploy;
    - held the Dockerfile's uv and ten Python packages for the next day, with this fix, so that no deploy lands on the day being measured.
- **Results:**
  - **The start:** Cloud SQL's operation took 10 min 5 s (10 min 12 s from the command).
  - **The questions:** all three were answered on the data route in 3.8 to 4.3 s. The `facts` database committed 35 transactions during them, and the API logged no fallback to the facts file.
  - **The stop:** 46 s from the request; Cloud SQL's operation took 33 s.
- **Problems and fixes:**
  - **`demo-up` reported success six seconds into a ten-minute start.**
    - Since the switch to `--async` (#87) it had waited for the instance's state, and this was its first live run.
    - The state read RUNNABLE six seconds in, then MAINTENANCE, then RUNNABLE again about two and a half minutes before the operation ended.
    - Now `--format=value(name)` returns the operation's name, and the script waits until that operation is done, raises its error if it has one, and then reads the state.
    - Two new tests: an early RUNNABLE no longer ends the wait, and a failed operation raises. The fixed `demo-down` stopped the database at the end of the hour.
- **Next:** the second sitting, once Google has exported 10 November:
  - the quiet week and the demo hour's cost, the report's Costs section and ADR-0031's table;
  - this fix and the held updates, which deploy;
  - the close of Phase 8.

### 2026-11-02 · Phase 8 · Load, the security pass, and the deployment's report

- **Goal:** steps 8.7 and 8.8 on the live deployment, and the report on Phase 8 so far.
- **Done:**
  - **Two load tests,** each 30 simulated visitors for 10 minutes. The first exposed a flaw in the test and a UI example the copilot rightly declines; the second ran on the fixes (#88).
  - **`X-Forwarded-For`, measured,** with a throwaway echo service from the API's image, since deleted.
  - **The security pass:**
    - the deployer may roll out the four services only, no longer every Cloud Run service in the project (#89);
    - the scheduler holds a two-permission custom role instead of Cloud SQL Editor (#89);
    - Google's default Compute account lost Editor, and the unused admin secret is gone (#87);
    - a failed gcloud command hides a password (#87).
  - **The [report](eval/deployment.md)** on the releases, the live checks, the demo window, the load, the visitors' addresses and the security pass. Its costs section waits for step 8.9.
- **Results:**
  - **The second load test:** 3,540 requests and no failure. Cached answers took 49 ms at the median, 65 ms at the 95th percentile and 130 ms at the 99th, as Locust times them. Cloud Run's metrics: the API's own latency at most 49 ms at the 99th percentile, one instance throughout, CPU at most 6% and memory at most 49% of 2 GiB. The sizes stay.
  - **The first load test:** 45 of 682 asks got the API's "busy" reply.
    - The UI example about Netflix's 2022 10-K was declined, since the corpus holds the 2015 and 2017 ones, so it was never cached and every visitor who drew it started a fresh run.
    - Groq refused 224 model calls during that run, and the paid fallback carried them all for $0.1637, within its cap.
  - **`X-Forwarded-For`:** a forged entry arrived first, and the caller's address last, as the UI assumes.
  - **After the narrower roles:** a deploy run by hand rolled out and passed every smoke test, and the stop job, run by hand, answered 200.
  - **Images:** Trivy on the final commit found no fixable HIGH or CRITICAL vulnerability in 364 targets.
- **Problems and fixes:**
  - **The load test trusted its warm-up.** A declined answer streams to its end like an answer. The warm-up now reads the copilot's own `answered` flag and leaves such a question out, and a cache miss during the load is a failure.
  - **A UI example the copilot can't answer.** It now asks about Netflix's 2017 10-K, which the copilot answered in 11.3 s with a citation.
  - **No registry scan.** gcloud's on-demand scan doesn't run on Windows, and switching on the registry's automatic scanning would rescan every image pushed that day, about 20 at $0.26 each, and every later push. Trivy covers the same packages.
- **Next:** step 8.9, the costs. They need the billing export, which the owner turns on, and an idle week. Then Phase 8 closes.

### 2026-11-02 · Phase 8 · The first deploy, and a live demo window

- **Goal:** step 8.6's first release, then 8.5's and 8.6's checks on the live services.
- **Done:**
  - **The paid fallback** ([ADR-0033](decisions/0033-capped-paid-fallback.md)) was merged before the first deploy, so the first release carries it.
  - **Three deploys.** The third passed every smoke test: the API reports its commit and is ready, and the worker, the MCP server and the UI answer.
  - **Checks from the laptop** (UI, MCP, API), a demo window, the scheduler's two jobs run by hand, and a rollback by hand.
- **Results:**
  - **The UI's health** answered in 1.4 s.
  - **The MCP server:** a full session from `initialize`; it lists three tools, and `search_filings` returned three passages from Qdrant Cloud in 15.1 s, a cold start included.
  - **The API:** readiness passes all six checks (the facts database, the pages, the Groq key, the Cerebras key, Qdrant Cloud and Firestore). One of the UI's example questions was answered on the data route in 6.6 s. Its repeat came from the answer cache in Firestore in 0.7 s, with no model call.
  - **The demo window.** The start took 10 min 27 s. A fresh data question during the window ran on PostgreSQL:
    - the API logged no fallback to the file;
    - Cloud SQL counted transactions on the `facts` database in the minutes of the question (9, then 22), after 0 the minute before.
  - **The scheduler's jobs**, run by hand: both answered 200. The nightly stop stopped the instance within a minute, and the keep-alive read the API's `/ready`.
  - **A rollback by hand:** 10 s to move the UI's traffic to an earlier revision, and 10 s back to the latest.
  - **Terraform after the deploy:** both roots plan "No changes".
- **Problems and fixes:**
  - **The first deploy's API never started.** The image lacked two committed reference files: the companies, for matching names in questions, and the facts tables' descriptions. Cloud Run kept the traffic on the previous revision, so nothing broken was served.
    - The Dockerfile now copies both files (#85).
    - The deploy starts the new API image on the runner and requires `/health` before any rollout.
    - Checked first from a folder laid out as the image's `/app`: the API, the MCP library and the worker all built.
  - **`/healthz` never reaches the container on Cloud Run.** The second deploy rolled out, then the API's smoke test got 404s and rolled back.
    - Measured: `/healthz` got the front end's 404 and left no request log, while `/`, `/readyz`, `/health` and `/ready` reached the container. Cloud Run's known issues list reserved paths ending in "z".
    - Two throwaway services ruled out the custom audiences first, and both were deleted.
    - The endpoints are now `/health` and `/ready` (#86), and a test keeps route names off a final "z".
  - **`demo-up` gave up while the start went on.** gcloud's own wait stops at about ten minutes, and the start took ten and a half. The command now returns at once, and the script waits up to 25 minutes.
  - **An apply lost its token midway.** gcloud had handed out a cached token with minutes left. The kept state was pushed after a `force-unlock`, and the runbook now says how to check a token's life and recover (#84).
  - **The dashboard never matched its configuration.** Cloud Monitoring stores each chart's axis and leaves zero positions out, so every plan wanted an update. It is now written that way (#84).
- **Decisions:** [ADR-0033](decisions/0033-capped-paid-fallback.md), the capped paid fallback.
- **Next:** the security pass, the load test, and the costs once the billing export runs.

### 2026-11-02 · Phase 8 · The foundations in Google Cloud, and the data on its way

- **Goal:** step 8.1 in the cloud, with the budget first, then the secrets and the data the services need.
- **Done:**
  - **The project and its budget.** The project `filings-research-copilot` was created with its own gcloud configuration, `frc`. Its budget came before anything that can cost money: $15 a month, measured before credits, with emails at 50%, 90% and 100% of actual spend and at 100% of forecast.
  - **The bootstrap.** The budget and the state bucket were made with gcloud, so the first apply adopts them with `import` blocks. The budget's import id is built from the billing-account variable, which stays out of the repository.
  - **The default network, deleted.** Enabling Compute creates a `default` VPC whose firewall rules let SSH and RDP in from anywhere. Nothing used it, so it went with its four rules; the copilot's own VPC is the project's only network.
  - **The secrets.** Eight of the ten have values, copied from the laptop without being printed. Each was checked by its shape: the key's prefix, and no stray newline or quotes. `facts-url` comes with the facts load. `sql-admin-password` has no use yet (step 8.8 settles it).
  - **The data:**
    - the data bundle is in the data bucket under its hash, as `infra/data-bundle.json` records;
    - the doc agent's collection is on Qdrant Cloud.
  - **GitHub:** six of the seven repository variables, and the `production` environment, which only `main` may deploy to. `GCP_PROJECT_ID`, which switches deploys on, waits for the first deploy.
  - **The demo database.** Cloud SQL's instance and its `facts` database exist. The facts were loaded with `load-facts-cloudsql`, which wrote the `facts-url` secret. Then `demo-down` stopped the instance.
- **Results:**
  - **The bootstrap apply:** 2 imported, 50 added, 1 changed, 0 destroyed. The one change marks the billing account sensitive in the state.
  - **The data bundle:** 116 files, 103,860,032 bytes, with the manifest's SHA-256.
  - **Qdrant Cloud:** 23,585 points copied, and the cluster holds 23,585.
  - **The instance** took 13 minutes to create, its database 4 seconds, and the facts load under 4 minutes. `demo-down` stopped it in 42 seconds.
  - **The reader's privileges**, read on the instance (`infra/sql/check-facts-reader.sql`): SELECT on all 7 tables, write on none, the read-only and timeout settings, no membership, and no right to create roles, databases or tables.
- **Problems and fixes:**
  - **The reader came with too much.** A user created through Cloud SQL's API joins `cloudsqlsuperuser`, which owns the database, and may create roles and databases. The first check showed `facts_reader` with all three, and with the right to create tables in `public`. Read-only transactions are only a default a session can turn off. So if a statement had got past the data agent's own SQL checks, the database alone wouldn't have stopped it creating a table or a login role. The loader's grants now revoke the membership and both attributes on every load, and a second check found none of them.
  - **Cloud SQL won't create a stopped instance.** With `activation_policy = NEVER`, the create failed at once with `400 invalidOperation`. The instance is now created running (`ALWAYS`, which Terraform ignores from then on), and `demo-down` stops it once the facts are in. Running at creation also lets its `facts` database be created in the same apply, so the runbook's order changed with it.
  - **Line endings.** `bundle-data` wrote `infra/data-bundle.json` with Windows line endings on Windows, so an unchanged bundle looked modified. It now writes `\n` everywhere.
- **Next:** the facts load, the rest of `envs/prod`, and the first deploy.

### 2026-10-28 · Phase 8 · A load test that spends no model quota

- **Goal:** step 8.7's load test, ready before the deployment exists, without spending the day's model quota.
- **Done:**
  - **`loadtest/locustfile.py`.** A warm-up asks six questions once, the web UI's examples and two of the SQL set's, so their answers are in the answer cache. Simulated visitors then:
    - repeat them, served from the cache at no quota;
    - read cited pages;
    - check health.

    Each request carries an ID token for the private API. Locust runs with `uvx`, so it is no project dependency.
  - **The [load-test runbook](runbooks/load-test.md):** how to run it, what to watch on the dashboard, and what to record to size the services.
- **Results:** run against a local stand-in of the three endpoints, the warm-up asked all six questions and 18 requests passed with no failures. The real run waits for the deployment.
- **Problems and fixes:**
  - **Locust's `HttpSession`** needs a `user` argument (`None` for a session outside any simulated user), or the warm-up would have failed.
  - **A corpus filing.** A page fixture named a filing that isn't in the corpus, and so isn't in the image; it now names one that is.
- **Next:** the cloud itself, once the owner approves.

### 2026-10-28 · Phase 8 · The ingestion worker

- **Goal:** the last service without code: a worker that Pub/Sub pushes ingestion requests to, one filing each, with retries and dead letters (ADR-0031).
- **Done:**
  - **`copilot.worker.ingest.Ingester`** runs the corpus's own steps for one filing:
    1. download the PDF (with the SEC contact for sec.gov; at most 60 MB, and it must be a PDF);
    2. keep a copy in the filings bucket, with a token from the metadata server;
    3. parse it with pdfium, chunk it one page at a time, embed with bge-small and BM25, and upsert what the collection lacks.

    The models load from the image. The tokenizer for page windows is the bundled bge-small model's, since the image may not download.
  - **`copilot.worker.app`** reads Pub/Sub's push envelope and answers 204 (done), 400 (an unreadable request, retried then dead-lettered) or 500 (a failure on the way, retried). `/healthz` reports the commit.
  - **The image and the rollout:** a `worker` Dockerfile target, built and import-checked in CI. The deploy workflow builds it, rolls it out after the MCP server, and checks that its `/healthz` reports the commit, with an ID token for its address.
  - **Docs:** the ingestion runbook's section on the worker.
- **Results:**
  - **Tests** cover the envelope, the acknowledgements, and one filing indexed twice into an in-memory Qdrant (2 chunks, then 0 added).
  - **The bundled tokenizer** gave the same token spans as the Hub's on 120 of 120 corpus pages, so re-indexing a corpus filing adds nothing.
- **Problems and fixes:** none in the code. One limit, recorded: the doc agent's resolver knows filings from the corpus list, so a new filing is searchable at once but a question resolves to it only after the list, and the data bundle, include it.
- **Next:** the cloud itself, once the owner approves; then the load test, the security pass and the cost measurements.

### 2026-10-28 · Phase 8 · Continuous deployment, without keys

- **Goal:** step 8.6: releases that build and roll out themselves after CI's checks, prove that the new revision serves, and undo themselves when it doesn't.
- **Done:**
  - **The Deploy workflow** ([ADR-0032](decisions/0032-continuous-deployment.md)):
    1. keyless access through workload identity federation;
    2. the data bundle fetched and its hash checked;
    3. `api` and `mcp` built with the bundle, `ui` without it, all tagged with the commit;
    4. a rollout of `api`, then `mcp`, then `ui`;
    5. smoke tests: the private API's commit and readiness, read with an ID token; an MCP `initialize`; the UI's health;
    6. a rollback of every service to its previous revision if any step after the rollout fails.
  - **CI's deploy job** runs on `main` only when what the images hold changed, and is skipped until the repository's `GCP_PROJECT_ID` variable exists. Runs on `main` now queue instead of cancelling each other.
  - **`/healthz` reports the commit** the image was built from (`FRC_GIT_SHA`, a build argument).
  - **Terraform:**
    - the API and the worker accept ID tokens for their deterministic addresses;
    - the deployer may call them, for the smoke tests;
    - the bootstrap outputs the project number the deploy builds those addresses from.
  - **Docs:** the deploy runbook's sections on connecting GitHub, how a release happens and rolling back by hand.
- **Results:** actionlint finds nothing in either workflow. Both Terraform roots validate, and `poe check` passes. The workflow can't run until the cloud exists.
- **Decisions:** [ADR-0032](decisions/0032-continuous-deployment.md): GitHub Actions rather than Cloud Build, so that one set of checks gates every release; no canary, since one instance and a few visitors a day make a traffic split meaningless.
- **Next:** the ingestion worker, then the cloud itself once the owner approves.

### 2026-10-28 · Phase 8 · Demo windows, and the data's way to the cloud

- **Goal:** everything that moves data into the cloud and runs the demo windows, written and tested before the cloud exists, so each is one command after the owner's approval.
- **Done:**
  - **`poe demo-up` and `poe demo-down`** (`copilot.deploy.cloudsql`, `scripts/demo_window.py`) start and stop the Cloud SQL instance, and wait until it is running or stopped.
  - **`poe load-facts-cloudsql`:**
    - dumps the local PostgreSQL copy and imports it into the instance through the backups bucket, since the instance has only a private address;
    - creates `facts_reader` with a generated password and gives it SELECT only;
    - puts the reader's URL, on the private address, into the `facts-url` secret, without printing a password.

    Terraform lets the instance's own account read the backups bucket.
  - **`poe copy-collection`** (`copilot.deploy.qdrant`) copies the doc agent's collection to Qdrant Cloud point by point, with its vector settings and payload indexes. It is idempotent and finishes an interrupted copy. `--snapshot-to` keeps a snapshot in the backups bucket for the restore runbook.
  - **`copilot.deploy.gcloud`** runs every gcloud command with the copilot's own configuration (`frc`), resolving gcloud's full path, which Windows needs for its `.cmd` script.
  - **Docs:** the [demo-window runbook](runbooks/demo-windows.md), and the deploy runbook's Qdrant Cloud section.
- **Results:** `poe check` passes 664 tests, among them a copy between two in-memory Qdrants with dense and sparse vectors, and the helpers' command lines, waits and URLs. None of these commands has run against the cloud yet.
- **Problems and fixes:**
  - **Passwords on the command line.** gcloud takes a database user's password only as an argument, so the reader's password appears in a local process and nowhere else.
  - **Secrets on standard input.** Every secret value goes to `gcloud secrets versions add` on its standard input.
- **Next:** the ingestion worker, the deploy workflow, then the cloud itself once the owner approves.

### 2026-10-28 · Phase 8 · Slimmer images, and the data the API image carries

- **Goal:** step 8.2: images that hold what each service needs and nothing more, with the API's data built in for Cloud Run (ADR-0031).
- **Done:**
  - **The web UI's image** installs only the `ui` dependency group: Streamlit, httpx and pydantic-settings. The copilot's code runs from `src/`. CI fails if LiteLLM, FastEmbed or LangGraph come back into it.
  - **An `mcp` target,** started as the MCP server on `$PORT`, so Cloud Run needs no command overrides.
  - **The data bundle** (`copilot.deploy.bundle`, `poe bundle-data`):
    - what the API reads at start: facts.db, the 84 corpus filings' pages, the index card, the corpus's metadata, and FastEmbed's two models;
    - written as a deterministic archive, recorded in `infra/data-bundle.json`.

    The Dockerfile's empty `data` stage gives way to it when a build passes `--build-context data=...`. Docker Compose and CI's checks pass nothing, so their images still hold no data.
  - **Trivy in CI,** pinned and checksum-verified like gitleaks. It lists fixable high and critical vulnerabilities, and fails the job on a critical one.
- **Commands:** `uv run poe bundle-data`, twice; then, from the extracted bundle with `HF_HUB_OFFLINE=1`, the two FastEmbed models loaded, along with the manifest's filings and the index card.
- **Results:**
  - **The bundle:** 116 files, 103.9 MB compressed (about 366 MB unpacked). Both builds gave the same SHA-256, `3b6b647c…`. Offline, the dense model embedded a query (384 dimensions), BM25 loaded, the manifest gave 84 filings and the card was found.
  - **The images,** as CI's Docker reports them, without data: `ui` 592 MB, `api` and `mcp` 801 MB each (the same layers). The laptop's Docker Desktop measured the earlier images at 1.5 GB and 1.14 GB (ADR-0022), on another storage driver, so the two pairs of numbers don't compare. What changed is that the UI image no longer carries the serving stack.
  - **Trivy:** no fixable high or critical vulnerability in either image (Debian 13.7 and every Python package).
- **Problems and fixes:**
  - **Memory.** Building the archive in memory would have needed about 450 MB on a laptop with 0.24 GB free, so files are streamed into it and hashed in chunks.
  - **Line endings.** Python on Windows writes CRLF to a pipe, which broke a patch that staged one hunk of `pyproject.toml`; the script now writes LF.
- **Next:** copying the collection to Qdrant Cloud, loading the facts into Cloud SQL, `demo-up` and `demo-down`, the ingestion worker, and the deploy workflow.

### 2026-10-28 · Phase 8 · What the services need on Cloud Run

- **Goal:** the code changes ADR-0031 calls for, so the services run on Cloud Run as the Terraform configures them.
- **Done:**
  - **`FRC_API_STATE=firestore`** (`copilot.api.firestore`):
    - quotas as two counters a day, raised together in a batch;
    - cached answers as JSON text, since Firestore can't hold a data answer's lists of rows;
    - feedback, one document per rating.

    Quota counters and cached answers carry an `expires_at` that a TTL policy enforces (two more Terraform fields).
  - **ID tokens between services.** `GoogleIdToken` signs each call from the UI and the MCP server to the private API with a token from the instance's metadata server. It fetches a new one five minutes before expiry, with no new dependency.
  - **Visitors behind Google's front end.** The UI hashes the last address in `X-Forwarded-For` into the visitor's id, so a new browser session doesn't reset a quota. Which entry the front end adds is checked on the deployed service.
  - **Switches for the instance's in-memory file system:** `FRC_LLM_DISK_CACHE` and `FRC_API_TRACE_FILE`. The model-client factory, now `model_client`, is testable on its own.
  - **Qdrant Cloud.** `FRC_QDRANT_API_KEY` reaches the client. The readiness check now reads the collection with the key, which also makes the weekly keep-alive a real request.
  - **The MCP server** listens on `$PORT`, allows the hosts in `FRC_MCP_ALLOWED_HOSTS` with their HTTPS origins, and signs its calls to the API.
  - **The corpus list** comes from `data/processed/corpus.jsonl` when it exists, so the image needs no FinanceBench files.
  - **Docs:** `.env.example`, and the guide [cloud-run.md](concepts/cloud-run.md).
- **Results:** `poe check` passes: 652 tests, 10 of them new. Firestore is replaced in the tests by an in-memory stand-in with the same calls.
- **Problems and fixes:**
  - **Nested lists.** Firestore rejects arrays inside arrays, so cached responses are stored as text.
  - **An unproven claim, softened.** Cloud Run's documentation doesn't say which entry of `X-Forwarded-For` its front end adds, so the code and the guide no longer claim it; step 8.7 logs the header once on the deployed service.
- **Next:** slimmer images, with the data bundle and per-service targets; the deploy workflow; `demo-up` and `demo-down`.

### 2026-10-28 · Phase 8 · The Terraform, checked before the cloud exists

- **Goal:** have every Google Cloud resource of ADR-0031 written and validated before the project exists, so the first applies follow the owner's approval directly.
- **Done:**
  - **`infra/terraform/bootstrap`:**
    - the APIs, the $15 monthly budget (measured before credits; created first with gcloud, then imported), and the state and data buckets;
    - Artifact Registry with cleanup rules and its own scanning off;
    - workload identity federation for this repository's `main` branch, by ID, and one service account per service;
    - the deployer's roles, ten empty secrets, and the billing export's dataset.
  - **`infra/terraform/envs/prod`:**
    - a VPC with private services access, so the database has a private address only;
    - Cloud SQL for PostgreSQL 18 (Enterprise, db-f1-micro, stopped by default; Terraform ignores whether it runs);
    - Firestore with a TTL on cached answers, and buckets for filings and backups;
    - Pub/Sub with a push subscription and a dead-letter topic;
    - the four Cloud Run services through a module, each reading only its own secrets: `api` private, `ui` and `mcp` public, `worker` callable by Pub/Sub only;
    - two Cloud Scheduler jobs (a weekly keep-alive, a nightly database stop);
    - four alert conditions, an uptime check, and a dashboard.
  - **CI and upkeep:** CI's new Terraform job checks the formatting and validates both roots without a backend. Dependabot watches the providers.
  - **The loader:** each text column of the facts tables uses the C collation, because Cloud SQL's databases don't default to it.
  - **Docs:** the [deploy runbook](runbooks/deploy.md), and the guides [terraform-basics.md](concepts/terraform-basics.md) and [workload-identity-federation.md](concepts/workload-identity-federation.md).
- **Commands:** `terraform fmt -recursive infra/terraform`; for each root, `terraform init -backend=false` and `terraform validate`.
- **Results:** both roots validate against the Google provider 8.8.1 with Terraform 1.17.0. Nothing exists in the cloud yet.
- **Problems and fixes:**
  - **A secret without a version stops a revision,** and the `facts-url` secret needs the database's address. The runbook's first apply of `envs/prod` therefore creates the database alone, then everything else.
  - **A service can't name its own address** in its settings. Cloud Run's deterministic address is known in advance and serves the MCP server's allowed host.
- **Decisions:** each service gets its own Dockerfile target and start command, so Terraform never overrides commands, and every service can start on Google's sample image before the first deploy ([ADR-0031](decisions/0031-google-cloud-topology.md)).
- **Next:** the runtime code the deployment needs (Firestore stores, ID tokens, the switches for disk caches and trace files, the Qdrant key, the MCP server's port and host), slimmer images, and the deploy workflow.

### 2026-10-28 · Phase 8 · The Google Cloud topology

- **Goal:** settle Phase 8's open questions before anything is created in the cloud: where the facts, the files the API reads at start, the vectors and the app's state live, and who may call what.
- **Done:** [ADR-0031](decisions/0031-google-cloud-topology.md), and the plan brought up to date. The plan's prerequisites, technical choices, steps 8.2 to 8.4, change log and tracker now match the ADR; Phase 8 is in progress.
- **Results:**
  - **Cost facts, from Google's and Qdrant's pages (2026-10-28):**
    - a stopped Cloud SQL instance still pays $0.01 an hour for a public IPv4 address;
    - Artifact Registry's scanning costs $0.26 per new image;
    - Qdrant's free cluster is suspended after a week without use and deleted after four.
  - **What the services read at start** was surveyed from the code. That survey, and the equivalence of the facts on PostgreSQL ([report](eval/facts-postgres.md)), are the ADR's evidence.
- **Decisions** ([ADR-0031](decisions/0031-google-cloud-topology.md)):
  - **Facts:** built into the API image, and copied to Cloud SQL for demo windows.
  - **Cloud SQL:** a private address only, stopped every night by a schedule.
  - **State:** Firestore for quotas, the answer cache and feedback; conversations in memory on one API instance.
  - **Exposure:** a public UI and MCP server in front of a private API.
  - **Qdrant:** a weekly keep-alive, and a snapshot to restore from.
  - **Scans:** Trivy on every build, and the registry scan once.
- **Next:** slimmer images and the data bundle (8.2), then the Terraform, checked locally until the project is approved.

### 2026-10-28 · Phase 8 · The facts tables on PostgreSQL

- **Goal:** step 8.4's local part: the data agent's queries on PostgreSQL, giving the answers it gives on SQLite, so that the deployment can run them on Cloud SQL in demo windows.
- **Done:**
  - **text2sql-analyst upstream, v0.4.0** (its PRs #3 and #4, pinned at `d5420f1`):
    - a PostgreSQL URL works wherever a SQLite path does;
    - queries written in SQLite's dialect are translated with sqlglot plus rules of its own, and keep SQLite's column names;
    - the server runs them in read-only transactions, with a statement timeout and a denylist of PostgreSQL functions;
    - the executor can be injected;
    - a `DatabaseUnavailableError` stops the pipeline without repairs.

    Its CI now runs the tests against a PostgreSQL service.
  - **`copilot.facts.postgres` and `poe load-facts-postgres`:** facts.db's tables copied to PostgreSQL with the same schema (REAL as DOUBLE PRECISION, the C collation), and a `facts_reader` role that can only select.
  - **`copilot.sql.executor.FactsExecutor`, behind `FRC_FACTS_URL`:** each query is compiled on facts.db, then run on PostgreSQL, or on facts.db while the server is down. `DataAnswer.executed_sql` records what the server ran.
  - **`poe check-facts-postgres`**, the [report](eval/facts-postgres.md), the data agent's guide and the facts runbook.
- **Commands:**
  - `uv run poe load-facts-postgres`;
  - `FRC_FACTS_URL=... uv run poe check-facts-postgres`;
  - with the same variable, `uv run poe run-sql-agent --run sql-agent-v2-postgres` and `uv run poe answer-with-data --run data-agent-v1-postgres`.
- **Results:**
  - **Query by query:** 119 distinct queries on both databases. 116 were identical; 3 gave the same rows in another order, and each of those leaves the order open.
  - **End to end:** the SQL set's dev split gave 28 of 28 identical responses (accuracy 1.000). FinanceBench's 33 figure questions gave 33 identical answers. Every model call replayed from the cache.
  - **Speed:** a query took 6.3 ms at the median on SQLite and 12.9 ms on PostgreSQL in Docker.
- **Problems and fixes:**
  - **The first query-by-query run** matched 113 of 119. PostgreSQL folded mixed-case aliases to lower case, named expressions after their function, and refused an alias named in HAVING. Upstream #4 fixed both.
  - **The first end-to-end replay** lost s16. sqlglot moved a JOIN written after WHERE into place, so PostgreSQL ran a query SQLite rejects. Every query is now compiled on SQLite first.
  - **A patch script upstream** re-inserted four README blocks, because its "already applied" test failed when the new text contained the old. #4 fixed the README.
- **Decisions:** the model keeps writing SQLite SQL, and SQLite's parser stays the judge of what is valid. Where PostgreSQL runs in the deployment is decided in ADR-0031.
- **Next:** ADR-0031 (the topology), slimmer images, the Terraform.

### 2026-10-28 · Phase 7 · Phase 7 complete

- **Goal:** close Phase 7: every experiment with its report and ADR, adopted models behind settings, the project page and the README up to date.
- **Done:** the project page gains a brief-coverage row in its results, the brief crew's measured description, Phase 7's results in its notes (the three experiments that didn't earn their place among them), the roadmap's Phase 7 as done, and the training tools as used; the README gains rows for the embedder, the DSPy search, the answer bandit and the brief crew, `POST /v1/brief` in the API row, and the status; the plan's tracker marks Phase 7 done, with step 7.4 not attempted.
- **Results:** Phase 7 in seven steps, six done: the LoRA router (0.91 dev, 0.95 test; on Hugging Face), the copilot's version 2 (0.65 correct, 0.82 faithful text answers) and the brief crew (0.86 rubric coverage, 0.92 supported) adopted; the domain embedder (no significant gain in the pipeline, worse across filings), the DSPy HyDE search (the hand-written instruction kept) and bandit routing (a fixed model earns more on 100 questions) measured and not adopted. Seven ADRs, 0024 to 0030.
- **Problems and fixes:** none new; the critic's free-tier quota, which paused the brief set's baselines for three hours, is the constraint to plan around in Phase 8.
- **Decisions:** step 7.4 (a fine-tuned reranker or a distilled rewriter) not attempted, so that Phase 8 can deploy before the cloud credit expires.
- **Next:** Phase 8, the deployment on Google Cloud.

### 2026-10-28 · Phase 7 · The brief crew, and `POST /v1/brief`

- **Goal:** step 7.6: give the brief route an implementation: a crew that plans a brief, has the specialists write its sections, checks every sentence and edits a summary; measure it against answering the request in one shot.
- **Done:**
  - `copilot.agents.brief`: one strong-model call plans two to five sections from a list of analyst's modules (Self-Discover's select, adapt, implement); the doc agent and the hybrid write them in parallel threads (the hybrid one at a time); the validator's checker cuts unsupported sentences and drops a section left empty; the sources are numbered once for the brief; an editor writes a checked summary. Paced clients count their usage under a lock now.
  - The graph's brief node runs the crew, a caller can ask for a route for one turn, `POST /v1/brief` streams the crew's steps and caches briefs apart from answers, and the chat has a "Write a brief" switch.
  - A brief set of 12 requests on dev companies with rubrics; a rubric judge (`copilot.eval.briefs`), `poe run-briefs` for the crew and the one-shot baselines, and `poe jury-briefs` for a second judge.
  - The [report](eval/brief-crew.md), [ADR-0030](decisions/0030-brief-crew.md), the [guide](concepts/research-briefs.md), the [data card](data/brief-set.md), the plan's step 7.6.
- **Commands:** `uv run poe run-briefs --system crew --run crew-v1` (and `--system hybrid`, `--system doc`), through `private`'s one retry loop; `uv run poe jury-briefs --run crew-v1`; `uv run poe compare-runs eval/results/briefs/doc-one-shot/dev eval/results/briefs/crew-v1/dev --metric rubric`.
- **Results:** the crew covers 0.863 of rubric items (0.754 to 0.963) with 0.916 of sentences supported, 7.1 sources and 411 words a brief, at $0.015 and 91 seconds. The doc agent in one shot covers 0.658 with 0.764 supported, refusing 2 of 12 requests, in 97 words and 3.0 sources: the crew's lead on coverage, +0.20, isn't significant on 12 briefs (p = 0.18), its lead on sources is (p = 0.0008). The hybrid's one shot was the doc agent's, word for word. A second judge (gpt-oss-120b) agrees with the first on 95% of the crew's items (kappa 0.70) and 98% of the one shot's (kappa 0.96).
- **Problems and fixes:** the critic's checks run on Groq's free tier, and the crew's 12 briefs nearly filled gpt-oss-20b's daily 200,000 tokens; the loop paused the baselines for about three hours until the rolling window cleared. The run script recorded the clients' running totals as each brief's tokens; it records each brief's own now (its costs were right).
- **Decisions:** [ADR-0030](decisions/0030-brief-crew.md): the crew is the brief route.
- **Next:** the Phase 7 close: the project page and the README.

### 2026-10-28 · Phase 7 · Bandit routing between answer models, replayed and not adopted

- **Goal:** step 7.5: see whether a bandit learning from each answer's reward (right or wrong, less a price for its cost) picks the doc agent's answer model better than a fixed choice, offline first, then behind a flag.
- **Done:**
  - `poe run-answer-arm`: three arms on Cerebras, gpt-oss-120b at its default and at low reasoning effort and Qwen3.8 27B, each answering every dev question from the sources `doc-agent-v4-cerebras`'s final answer used, one call a question; `generate()` takes a role and model settings. The `strong` arm replayed all 100 calls from the cache and matches that run's judgements on 100 of 100.
  - Judged by the same judge (`poe judge-answers`), priced from their tokens, and replayed with ε-greedy (decaying ε) and UCB1 over 2,000 orders for three cost penalties (`poe replay-bandit`, `copilot.eval.bandit`).
  - Online: `ArmChooser` keeps an ε-greedy's counts and averages in a JSON file; with `FRC_ANSWER_POLICY=epsilon-greedy` the doc agent asks it for each answer's arm, and the answer and the graph's doc event name the arm, ready for Phase 9's feedback.
  - The [report](eval/bandit-routing.md), [ADR-0029](decisions/0029-bandit-routing.md), the [guide](concepts/bandit-routing.md), the plan's step 7.5.
- **Commands:** `uv run poe run-answer-arm --arm strong-low --run arm-strong-low` (and `strong`, `fast`), `uv run poe judge-answers --run arm-...`, `uv run poe replay-bandit --arms ... --lambdas 0,100,300`.
- **Results:** correct 0.65, 0.63 and 0.61 (low effort −0.02, Qwen −0.04, Holm p = 0.86 both), at $0.00195, $0.00166 and $0.00507 a question. ε-greedy and UCB1 earned less than the best fixed arm at every λ (0.630 and 0.629 against 0.650 at λ = 0; 0.425 and 0.408 against 0.464 at λ = 100), with the oracle at 0.710: the arms differ question by question, but too little on average for 100 rewards to tell them apart.
- **Problems and fixes:** Cerebras serves this key only gpt-oss-120b and Qwen, and gpt-oss-20b runs only on Groq's free tier, which a 100-question arm would take days of quota to answer, so the arms are settings on one provider. Qwen is the dearest model there, not the cheapest.
- **Decisions:** [ADR-0029](decisions/0029-bandit-routing.md): the doc agent keeps one fixed answer model; the bandit stays behind `FRC_ANSWER_POLICY` (default `fixed`).
- **Next:** step 7.6's brief crew, whose baselines wait on the critic's daily quota.

### 2026-10-28 · Phase 7 · DSPy on the HyDE prompt, which stays as written

- **Goal:** step 7.3: let DSPy search for a HyDE instruction that ranks the evidence higher, on questions about training filings, and adopt it only on a significant gain on FinanceBench dev.
- **Done:**
  - `copilot.training.hyde`: examples from the synthetic pairs (the 20 filings step 7.1 held out to validate, 100 pairs from other filings to train), the 40 filings' chunks embedded once, and the metric, the answering chunk's reciprocal rank within its filing when the passage is the search.
  - `poe optimise-hyde` runs MIPROv2's light mode over the instruction alone (no worked examples, and a proposer kept from the training questions, since both would carry questions derived from FinanceBench's filings), with gpt-oss-120b proposing and Qwen writing passages on Cerebras.
  - `HydePrompt` and `--hyde-prompt` swap in another HyDE prompt anywhere HyDE runs; `CachedLLM(also_read=...)` lets a run replay another cache without appending to it, so two jobs never write one file.
  - DSPy (with optuna) joins the development tools, outside the service images. The [report](eval/dspy-hyde.md), [ADR-0028](decisions/0028-dspy-hyde.md), the [guide](concepts/dspy.md), the runbook, the plan's step 7.3.
- **Commands:** `FRC_LLM_STRONG_MODEL=cerebras/gpt-oss-120b FRC_LLM_FAST_MODEL=cerebras/qwen-3.8-27b FRC_LLM_TOKENS_PER_MINUTE=100000 uv run poe optimise-hyde`.
- **Results:** over nine trials and four instructions, no candidate beat the hand-written one on the 104 validation questions (0.498 against 0.497 for the best proposal), and MIPROv2 returned it. Two of the three proposals misread the task as retrieving a passage instead of writing one. Minibatch scores ranged from 0.40 to 0.55 on 35 questions. In the project's own format the hand-written prompt scores 0.484 on validation and 0.528 on training; the same instruction in the system message alone writes shorter passages and scores 0.497 and 0.459 (−0.069 on training, p = 0.040).
- **Problems and fixes:** MIPROv2 needs optuna, which `dspy` alone doesn't bring: the first run stopped at its first trial; the tools now pin `dspy[optuna]`. Its default proposer read the training questions and quoted their figures and lenders; it is turned off.
- **Decisions:** [ADR-0028](decisions/0028-dspy-hyde.md): the HyDE prompt stays; the means to search and test another stay in the code.
- **Next:** step 7.5's answer bandit.

### 2026-10-28 · Phase 7 · A domain embedder, measured and not adopted

- **Goal:** step 7.1: fine-tune bge-small on the synthetic questions about training filings, with hard negatives, and see whether the doc agent's search ranks FinanceBench's evidence pages higher; publish the model if it earns its place.
- **Done:**
  - The pairs are filing text and can't be committed, so `poe kaggle-embedder` writes them, with the training filings' chunks and the corpus's page chunks, as a private Kaggle dataset (counts and checksums in a committed manifest) and runs the kernel against it. The Kaggle CLI helpers are shared with the router's script now (`copilot.training.kaggle`).
  - The kernel mines hard negatives with the base model, trains the whole model with MultipleNegativesRankingLoss over three learning rates, exports the trained model and the base model to ONNX, and embeds the corpus's pages with both.
  - `OnnxDense` serves an exported encoder on the CPU; `poe index-corpus --model-dir --vectors` builds a collection from the GPU's vectors after a CPU check; a collection's index card chooses its query model, and `FRC_COLLECTION` the doc agent's collection.
  - Ran the retrieval evaluation in three settings for four collections, with the rewrites replayed from the cache, and read where version 1's results went wrong; trained a version 2 for it.
  - The [report](eval/domain-embedder.md), [ADR-0027](decisions/0027-domain-embedder.md), the [guide](concepts/contrastive-finetuning.md), the [runbook](runbooks/training-models.md), the data card, the plan's step 7.1.
- **Commands:** `uv run poe kaggle-embedder --user ... --ref ... --name embedder-v1` (and `embedder-v2`); `uv run poe index-corpus --strategy page --docs all --model-dir ... --key ... --vectors ...`; `uv run poe run-retrieval --collection ... --mode dense --setting oracle|corpus|understood [--rewrite all]`; `uv run poe compare-family ... --out eval/results/retrieval/_comparisons/domain-embedder-*`.
- **Results:**
  - On held-out training filings, MRR@10 within the filing rose from 0.41 to 0.71 (version 1); version 2 also rose across filings, from 0.25 to 0.43.
  - On FinanceBench dev, in the doc agent's pipeline: recall@10 0.747 (version 1) and 0.742 (version 2) against 0.722, MRR@10 0.514 and 0.486 against 0.476, none significant. Across all 84 filings, version 1 was significantly worse (recall@10 0.280 against 0.415, Holm p = 0.028); half its top pages came from other companies, against under a quarter for bge-small. Version 2 recovered part of that (0.335).
  - The base model exported in full precision matches FastEmbed's quantized model to within 0.001 on every metric. Two Kaggle runs of 24 and 32 minutes; no model calls in the evaluation.
- **Problems and fixes:** a dataset just created, and a kernel just pushed, answered 403 to status requests for a minute, which the first waits took for failures; they now count it as not ready yet. Version 1's validation ranked only within the question's filing, which couldn't see it mixing up companies; version 2 validates across filings too and takes one negative from another company.
- **Decisions:** [ADR-0027](decisions/0027-domain-embedder.md): bge-small stays, neither embedder is adopted or published, and the code path stays for a later model.
- **Next:** step 7.6's brief crew, whose brief-set runs are under way.

### 2026-10-27 · Phase 7 · The copilot's version 2

- **Goal:** step 7.7: win back the dev questions the copilot's first version lost to the doc agent alone, without losing the figure questions the data agent answers.
- **Done:**
  - Read the 19 lost questions one by one: 10 failed on the data route (5 declines, 2 empty queries, 3 wrong figures for analyst questions), 6 were lost in the validator's revisions, 1 was declined as advice, and 2 were drafted wrong.
  - The graph hands a question the data agent can't answer (declined, failed, or no rows) on to the doc agent, and records the handoff in the response; the UI says so.
  - Router prompt r2 adds two rules on the database's grain: quarters, segments, product lines, regions and figures it doesn't hold go to the doc agent, and an assessment of reported figures goes to the hybrid, not to a decline.
  - The validator's version 2: a sentence that begins "Assessment:" is the answer's own reading of its cited facts, kept beside a verified sentence and noted in the UI; the revision prompt asks for every figure to be computed again, a percentage's expression multiplying by 100; a revision that refuses is set aside for the answer's verified sentences.
  - Ran `copilot-v2` end to end on Cerebras through a resumable loop, graded by the same judges as version 1, and router r2 on the routing set.
  - The [report](eval/copilot-v2.md), [ADR-0026](decisions/0026-copilot-v2.md), the graph, validator and routing guides, the plan's step 7.7.
- **Commands:** `uv run poe run-copilot --run copilot-v2`, rerun until done; `poe judge-answers` and `poe check-faithfulness` for `copilot-v2` and `copilot-v2-drafts`; `poe latency-report data/traces/copilot-v2.jsonl`; `uv run poe run-router --router llm --role strong --run llm-r2-gpt-oss-120b-cerebras`; `poe compare-runs`.
- **Results:**
  - Correct 0.65 (0.56 to 0.74), against 0.49 for version 1 (+0.160, p = 0.0002) and 0.65 for the doc agent alone (+0.000). Figure questions 32 of 33. 16 of version 1's 19 losses came back: 8 by router r2, 5 by the validator's changes, 4 by the handoff; 1 question was lost against version 1.
  - On the 55 doc and hybrid answers, faithful 0.82 against 0.49 for the doc agent alone (p = 0.0001). The validator's cost to correctness fell from −0.06 to −0.02 (not significant).
  - Router r2 routes all 138 routing-set dev questions correctly. $0.0050 a question.
- **Problems and fixes:** the run paused once on Groq's free-tier quota for the validator's checker and resumed 20 minutes later. Most calls replayed from the cache, so the run's times aren't comparable with version 1's.
- **Decisions:** [ADR-0026](decisions/0026-copilot-v2.md): version 2 is the copilot. The rules were written from these dev losses, so the FinanceBench test split, opened once when the copilot is final, measures how they generalise.
- **Next:** the remaining Phase 7 experiments; domain-relevant questions are still 16 against the doc agent's 19.

### 2026-10-27 · Phase 7 · A LoRA classifier router, trained on Kaggle

- **Goal:** step 7.2: a small encoder, fine-tuned on the LLM router's decisions, that routes on the CPU at no cost; compared with the semantic and LLM routers, alone, in a cascade and as the fallback; published on Hugging Face.
- **Done:**
  - Wrote and labelled the training questions (`poe generate-routing-train`), trained bge-small-en-v1.5 with LoRA on a Kaggle T4 (`poe kaggle-router`), merged and exported it to ONNX, and served it with `ClassifierRouter` on the CPU.
  - Scored version 1 on routing dev, read its mistakes, and found the training set's gap: its decline questions left out four of the route's seven kinds. Writer prompt w3 asks for every kind each route's definition names; version 2 of the set and of the model followed, and the final model was scored once on the test split.
  - `scripts/simulate_cascade.py` computes a cascade from two routers' runs; `CascadeRouter` takes the classifier as its first stage, and `FRC_ROUTER_FALLBACK=classifier` makes it the LLM router's fallback.
  - Published the model with `poe publish-router` (`copilot.training.hub`): the merged model, the ONNX export, the adapter and a model card.
  - The [report](eval/lora-router.md), [ADR-0025](decisions/0025-classifier-router.md), the [guide](concepts/lora-classifier.md)'s results, the [data card](data/routing-train-set.md), a [runbook](runbooks/training-models.md), the plan's step 7.2.
- **Commands:** `uv run poe generate-routing-train --per-route 400 --pause 0.3`; `uv run poe kaggle-router --user ... --ref ... --name router-v2`; `uv run poe run-router --router classifier --model-dir data/models/router-v2 --run classifier-v2` (and `--split test --allow-test`, once); `uv run python scripts/simulate_cascade.py ...`; `uv run poe publish-router ...`.
- **Results:**
  - Version 2: 0.913 (0.862 to 0.957) on dev and 0.950 (0.883 to 1.000) on test, against 0.739 and 0.800 for the semantic router (+0.174, p = 0.0001; +0.150, p = 0.035) and 1.000 for the LLM router (−0.087 on dev, p = 0.001). 8 ms at the median on the CPU. Version 1: 0.833 on dev, 9 of 21 declines right; version 2: 16 of 21.
  - A cascade at 0.8 confidence: 0.957 on dev and 0.967 on test, with 9% and 5% of questions sent to the LLM router.
  - Training took under a minute on the GPU, with 1.34 million of 34.7 million parameters trained; ONNX and PyTorch agree to within 6e-6. The training sets cost about $1 each to write and label.
- **Problems and fixes:** the kernel's first run failed in PEFT on the image's old torchao, and the image runs transformers 5: the kernel now uninstalls torchao, passes labels as `id2label` only, and exports from the saved model with eager attention, TorchScript first. The second set's labelling first ran at the free tier's pacing because the run didn't set the tokens-a-minute limit; it resumed from its cache.
- **Decisions:** [ADR-0025](decisions/0025-classifier-router.md): the classifier is the LLM router's fallback behind a setting; the LLM router stays first, since routing is a small share of an answer's cost and the cascade is less accurate. It learned prompt r1's routing; the copilot's version 2 routes with r2.
- **Next:** step 7.7's copilot version 2.

### 2026-10-27 · Phase 5 · The copilot end to end, and Phase 5 complete

- **Goal:** step 5.6: the whole copilot on FinanceBench's 100 dev questions against the doc agent alone, with the agent metrics; then close Phase 5.
- **Done:**
  - Ran the copilot end to end on Cerebras ([ADR-0024](decisions/0024-second-provider.md)), with the validator's checks on Groq. A partial run on Groq's free tier, which the daily cap had stretched over days and which had stored two stand-in data answers, was set aside.
  - Answered the dev questions again with the doc agent alone on Cerebras, as the same-provider baseline; every run was graded by the same judges.
  - The [report](eval/copilot-dev.md), the runbook's section on running the copilot end to end, and the plan's step 5.6, tracker and new step 7.7.
- **Commands:** `uv run poe run-copilot --run copilot-v1`; `poe judge-answers` and `poe check-faithfulness` for `copilot-v1`, `copilot-v1-drafts` and `doc-agent-v4-cerebras`; `poe latency-report data/traces/copilot-v1.jsonl`; `poe compare-runs`.
- **Results:**
  - Correct 0.49 (0.39 to 0.59), against 0.65 for the doc agent alone on the same provider and judges (−0.16, p = 0.0003). The provider itself changed nothing: the doc agent's Phase 3 answers score 0.64 by the same judges.
  - The data agent answered 31 of the 33 figure questions. The doc and hybrid answers were fully supported by their citations 76% of the time, against 48% before the validator.
  - 8.7 steps and $0.0047 a question, and every tool call succeeded. The validator changed 8 verdicts and fixed none.
  - Of 19 questions lost to the doc agent: 10 analyst questions sent to the data agent, 6 to the validator's revisions, and 3 others.
- **Problems and fixes:** the faithfulness check can't read the data agent's answers, which cite the database rather than pages, so faithfulness is reported for the doc and hybrid answers. Two FinanceBench questions were routed to decline: an analyst's judgement, read as investment advice, and a hypothetical bankruptcy payout, read as speculation.
- **Decisions:** none adopted. The evaluation sets Phase 7's first experiment, step 7.7: hand declined questions on to the doc agent, keep analyst questions off the data route, and let an answer keep a labelled judgement.
- **Next:** Phase 7: the LoRA router (its training set is built; training waits for a Kaggle token), then the copilot's version 2.

### 2026-10-27 · Phase 5 · A spent quota no longer passes as a data answer

- **Goal:** make the end-to-end run stop, rather than store a stand-in, when a quota runs out inside the data agent.
- **Done:**
  - Found in the end-to-end run on Groq's free tier: two data questions were stored with "Here are the results (1 rows)." as their answer. When the written analysis fails, text2sql-analyst returns the rows and reports no rate limit.
  - `QuotaWatch` wraps the data agent's model client and notes any refusal for quota reasons, so the answer is marked as rate limited. `DataAgent.build` always adds the watch and passes other options through to the pipeline; the graph, the data agent's FinanceBench run and the hybrid run now build the agent that way.
  - The data node still shows the rows to a person, and a strict run stops.
- **Results:** `poe check`: 556 passed. The two stand-ins belong to the end-to-end run on Groq, which is to be run again on Cerebras.
- **Next:** the copilot's end-to-end run on Cerebras.

### 2026-10-27 · Phase 5 · A second provider, and the judges checked across providers

- **Goal:** finish Phase 5's last evaluations in hours rather than days, on a provider without the free tier's daily cap, with numbers that still compare with the earlier ones.
- **Done:**
  - Cerebras serves the same gpt-oss-120b and Qwen3.8 27B as Groq. The doc agent's 100 dev answers were graded again by both judges on Cerebras, and the new `poe compare-judges` compared the verdicts with Groq's.
  - The first comparison failed. Cerebras's Qwen reasons at high effort by default and Groq's doesn't reason at all, so the replies grew long and some ran out of tokens before their verdict. `MODEL_PARAMS` in the gateway now sends settings with every call to a model (for Qwen on Cerebras, reasoning off), and the cache keys include them.
  - ADR-0024; a step and a pitfall in the gateway guide; the runbook's note on another provider; the plan's accounts, risks and change log.
  - Corrected today's maintenance entry: the `.env` copy came from text2sql-analyst's settings module, not from LiteLLM.
- **Commands:** `FRC_LLM_FAST_MODEL=cerebras/qwen-3.8-27b uv run poe judge-answers --run doc-agent-v4-full` (and `check-faithfulness`), then `uv run poe compare-judges --run doc-agent-v4-full qwen3.8-27b-p2 qwen-3.8-27b-p2`.
- **Results:** with reasoning off, the two providers' judges agree on 99 of 100 correctness verdicts (kappa 0.98) and 91 of 94 faithfulness verdicts (kappa 0.93), with no unreadable replies. With Cerebras's default reasoning they agreed on 94 of 100 and 78 of 94, with 9 and 31 unreadable replies. `poe check`: 548 passed.
- **Problems and fixes:** the first Cerebras checks were discarded. Because the setting is part of the cache key, their replies can't be replayed by mistake.
- **Decisions:** [ADR-0024](decisions/0024-second-provider.md): Cerebras for the strong and fast roles in Phase 5's remaining runs, each model called as it was measured, and comparisons kept within one provider; the defaults stay on Groq.
- **Next:** the copilot's end-to-end run on Cerebras, which closes Phase 5.

### 2026-10-27 · Phase 5 · Self-consistency, measured and not adopted

- **Goal:** finish step 5.4: does voting over sampled answers make the doc agent's figure answers correct more often, and is it worth what it costs?
- **Done:**
  - `copilot.answer.consistency`: an answer call sampled at temperature 0.7 with a seed, an answer's main figure, and the vote (figures within 1% group together, refusals too, a tie keeps the first answer).
  - `poe self-consistency`, which adds samples to each of a stored run's figure answers and keeps the voted answers as a new run for the judge.
  - A vote of three on the doc agent's 33 dev figure questions, judged by the Phase 3 judge; the [report](eval/self-consistency.md), the guide's results and a runbook section.
- **Commands:** `uv run poe self-consistency --source doc-agent-v4-full --k 3 --run doc-agent-v4-sc3`, then `uv run poe judge-answers --run doc-agent-v4-sc3` and `poe compare-runs` on the figure questions.
- **Results:** correct 0.879 before and after (29 of 33); no verdict changed (p = 1.00). The votes agreed on 24 questions, among them all four the doc agent gets wrong or refuses; in five of the nine splits the answers led with different quantities, a percentage in one and an amount in another. Two samples cost $0.0019 a question on top of the answer's $0.0010.
- **Problems and fixes:** the samples waited days for gpt-oss-120b's free daily quota, which the other Phase 5 runs shared.
- **Decisions:** not adopted, so nothing changes in the copilot and no ADR is needed: the doc agent's figure errors are systematic, which a vote repeats, and the router sends figure questions to the data agent.
- **Next:** the copilot's end-to-end evaluation, which closes Phase 5.

### 2026-10-27 · Maintenance · An isolated test environment, and filelock's security fix

- **Goal:** a green `poe check` on a machine with Langfuse configured, and no open security alerts.
- **Done:**
  - The shared test fixture hid every setting read under a single name, but not the two names Langfuse's base URL is read under (`LANGFUSE_BASE_URL`, `LANGFUSE_HOST`). text2sql-analyst's settings module copies a local `.env` into the environment when it is imported (LiteLLM's own loading is switched off), so a test read the real base URL and failed locally, while CI, which has no `.env`, passed. The fixture now hides every name an alias offers.
  - filelock's `ReadWriteLock` could be made to overwrite or unlink its own files through a planted symlink (GHSA-v4x8-3wr5-3wq8, fixed in 4.2.1). LiteLLM caps filelock below 4, so an override lifts it to 4.2.4, as Pillow's override lifts FastEmbed's cap. Nothing here uses `ReadWriteLock`, and LiteLLM takes file locks only in its proxy's command line.
- **Results:** `poe check`: 546 passed; the embedding model loads with filelock 4.2.4; Dependabot's three alerts closed.
- **Problems and fixes:** the local uv (0.12) wrote an older lock format and dropped the default groups, so the lock was written with uv 0.13.5, the Dockerfile's.

### 2026-10-27 · Phase 6 · Phase 6 complete

- **Goal:** confirm Phase 6's exit criterion and publish it.
- **Done:**
  - **The exit criterion is met:** the full local demo runs from one Compose command (`poe stack-up`, five services healthy in 48 seconds); the MCP server works in an MCP client (the SDK's client over stdio and HTTP, and an MCP host that answered with both lookup tools); and the API's runs appear in Langfuse as traces with a span per node and each model call's tokens and cost.
  - Updated the plan's tracker, the README and the project page (status, the worked example, the evaluation table with Phase 5's router, validator and hybrid results, the guardrails, the roadmap, the risks, the stack, and the API, router and validator notes).
- **Results:** Phase 6 in sum:
  - an API that streams each step as server-sent events, with daily quotas, prompt-injection quoting and an answer cache for exact repeats (a semantic cache was measured and rejected);
  - a Streamlit UI with sources, charts, steps and feedback;
  - an MCP server whose lookups need no model call;
  - two non-root images and the whole stack in Compose;
  - Langfuse traces and a latency report from the same events.
- **Problems and fixes:** Groq has paused sign-ups for its paid plan, so Phase 5's last evaluations still run under the free tier's daily caps; Cerebras, which serves the same models, is the way to finish them sooner.
- **Decisions:** ADR-0020 to ADR-0023 hold Phase 6's designs: the API and streaming, the MCP server, the images, and the traces.
- **Next:** Phase 5's last evaluations (self-consistency and the copilot end to end), then Phase 7, fine-tuning and optimisation.

### 2026-10-27 · Phase 6 · Traces in Langfuse, and latency from the traces

- **Goal:** a span per node with tokens and cost, and latency metrics (step 6.5).
- **Done:**
  - `copilot.agents.tracing`: a `LangfuseTracer` that turns the runner's events into one Langfuse trace a run: the run as the root observation with the question, the reply, the route and the validator's verdict; a span per node; a generation per model a node called, with tokens and cost at the gateway's prices; the nodes' other events. Every observation is created under an explicit parent, since the API reads the stream from worker threads.
  - The runner sends events to any sink; a `Fanout` feeds the API's JSON-lines file and Langfuse. A run whose caller stops reading is now traced as stopped, so no trace stays open.
  - Tracing is off unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set; only the API traces.
  - `copilot.eval.latency` and `poe latency-report`: the median, 95th percentile and slowest run by route and node, with tokens and cost a run, from trace files.
  - The gateway now treats a reached spend limit (Groq's HTTP 400 `blocked_api_access`) like a spent quota, so runs stop with "try again later".
  - ADR-0023; guide `observability.md`; runbook notes.
- **Commands:** set the Langfuse keys in `.env`, `uv run poe api`, ask; `uv run poe latency-report`.
- **Results:**
  - Tests drive the real Langfuse SDK into an in-memory OpenTelemetry exporter: one trace a run, spans under the root, generations with tokens and cost, events under their node, failures marked and every span closed.
  - Live: a figures question, small talk and a hybrid question arrived in a Langfuse Cloud project as three traces of 17 to 20 observations; the hybrid question's four model calls on three models cost $0.0027.
- **Problems and fixes:**
  - **Version 5 of the SDK** names things differently from most examples (`start_observation(as_type=...)`, `propagate_attributes`), and keeps one client per public key, so each test uses its own key.
  - **Empty fields on the way back:** Langfuse's observations API returns input, usage and cost only when asked for them by `fields`.
  - **Groq's paid plan is closed to new sign-ups,** so the remaining Phase 5 runs can't be sped up there; Cerebras serves the same gpt-oss-120b and Qwen 3.8 27B.
- **Decisions:** [ADR-0023](decisions/0023-observability.md): trace each run from the graph's own events.
- **Next:** close Phase 6: the project page, the README and the plan's tracker.

### 2026-10-26 · Phase 6 · The whole stack in Docker

- **Goal:** the full local demo from one Compose command (step 6.6).
- **Done:**
  - `Dockerfile`: two images from one locked environment. `api` runs the API, and the MCP server with another command; `ui` runs Streamlit. A build stage installs the locked dependencies with uv in a layer that changes only with `uv.lock`, then the project; the images run as a non-root user, listen on `$PORT` when Cloud Run sets it, and start from base images pinned by digest.
  - `docker-compose.yml`: the API, the UI and the MCP server over HTTP join Qdrant and Postgres behind an `app` profile, with health checks, ports on 127.0.0.1 that `API_PORT`, `UI_PORT` and `MCP_PORT` can move, `data/` mounted, `.env` read by the API and MCP containers only, and the API's state in Postgres. `poe stack-up` and `poe stack-down` run it; `poe services-up` still starts only Qdrant and Postgres.
  - The MCP server's HTTP transport now checks the `Host` header itself, since the SDK does so only when the server binds to localhost.
  - CI builds both images on every pull request and checks that they run as a non-root user; Dependabot moves the base images' digests.
  - ADR-0022; runbook section 10.
- **Commands:** `uv run poe stack-up`, then http://127.0.0.1:8501; `uv run poe stack-down`.
- **Results:**
  - Images of 1.14 GB (`api`, its Python environment 701 MB) and 1.5 GB (`ui`), built cold in 3.5 and 4.4 minutes.
  - All five services healthy 48 seconds after `up`. `/readyz` passed all five checks; a question streamed 28 events in 2.9 seconds; over HTTP, the MCP server returned figures, passages, a page and a cached answer from Postgres in 0.04 seconds, and refused a foreign `Host` with 421; the UI answered an example question in a browser.
- **Problems and fixes:**
  - **A missing file at startup:** the API reads the semantic router's examples from `eval/routing`, which the first image left out, so the container restarted until the image carried them.
  - **Taken ports:** other local servers held ports 8000 and 8001, so the ports became settings.
- **Decisions:** [ADR-0022](decisions/0022-containers.md): two images from one Dockerfile, with the data mounted rather than built in.
- **Next:** traces and latency metrics (step 6.5), which close Phase 6.

### 2026-10-26 · Phase 6 · The MCP server

- **Goal:** the copilot usable from any MCP client, such as Claude Desktop (step 6.4).
- **Done:**
  - `copilot.mcp`: an MCP server on the official Python SDK (version 2). Its tools: `search_filings`, the doc agent's retrieval without its model-written rewrites (dense page search inside the filings a company, year and form pick out, or that the query names), so no model call; `query_financials`, a company's annual values of one metric from the facts database, with restatements; and `ask_copilot`, a question sent through the API, whose quotas, answer cache and one run at a time apply, with each step relayed as a progress notification. Its resources: every filing page at `filing://{doc_name}/{page}`, and the filings, companies and metrics. Its prompt: `compare_companies`.
  - Filing text leaves the server with instruction-like sentences replaced, as it enters the copilot's own prompts.
  - `copilot.api.client` moved out of the UI package, now that the MCP server shares it, and `FRC_API_URL` became a setting that both read.
  - Pieces both servers use: `corpus_filings`, `company_matcher` and `build_searcher` in the doc agent's module, and `filing_pages` for the parsed pages, cached while their file is unchanged.
  - `poe mcp` serves it on stdio; `--transport streamable-http` serves it at http://127.0.0.1:8001/mcp. The runbook has a Claude Desktop configuration.
- **Commands:** `uv run poe mcp`; `uv run poe check`.
- **Results:**
  - 18 tests through the SDK's client in memory, one of them starting the real server and talking to it over stdio.
  - Live: a search for capital spending in 3M's fiscal 2018 10-K found the capital spending table on PDF page 39; a Boeing question resolved to Boeing's fiscal 2022 10-K by itself; `query_financials` returned 3M's capital expenditure for fiscal 2016 to 2019 exactly; `ask_copilot` answered through the API in 10.1 s with eight progress steps, and from the API's cache in under a quarter of a second when asked again.
  - In an MCP host, a question about 3M's fiscal 2018 capital expenditure and its split by region led the host's model to call both lookup tools at once; it answered in 23 seconds with the total and the four regions, each cited.
- **Problems and fixes:**
  - **The environment didn't reach the server:** the SDK's stdio client gives a server only a few safe environment variables, so an exported `FRC_API_URL` was lost and `ask_copilot` posted to the default port, where another local program answered with an error. The API address is now a setting, read from `.env` too, and a client's configuration can pass it in `env`.
  - **An 18-second start:** importing LiteLLM through the doc agent's module took more than 7 seconds; it now loads on the first call, and the server answers a client in about 9.
- **Decisions:** [ADR-0021](decisions/0021-mcp-server.md): lookups in the server, questions through the API, which changes what [ADR-0020](decisions/0020-api-and-streaming.md) expected.
- **Next:** traces and latency metrics (step 6.5).

### 2026-10-26 · Phase 6 · The web UI

- **Goal:** a page where a person can ask the copilot and see why it answered as it did (step 6.3).
- **Done:**
  - `copilot.ui`: a Streamlit app over the API. **Ask** streams each question through `POST /v1/ask`, naming the step under way ("Choosing who answers...", "Checking every cited sentence..."), then shows the answer, how a follow-up was read, the query result as a figure, bar or line chart with its table, every source (a filing page opens in place, the facts database shows its SQL), the steps with their times and the route, and thumbs up or down kept through `POST /v1/feedback`. **Results** shows the headline numbers of the evaluations with their intervals.
  - `copilot.ui.client`: the API from the UI's side, with server-sent events parsed from the stream and every refusal (a quota's 429, a malformed question, an outage) turned into one error event.
  - Responses now carry a query's table (up to 50 rows) and the data agent's chart, for the UI to draw.
  - `copilot.eval.stats.exact_interval`: the Clopper-Pearson interval, which the results page uses where a bootstrap interval touches 0 or 1, as the reports do.
  - Streamlit sits in a `ui` dependency group, installed by default and left out of an API image with `uv sync --no-group ui`; `poe ui` serves the app on 127.0.0.1:8501.
- **Commands:** `uv run poe api` and `uv run poe ui`, then http://127.0.0.1:8501; `uv run poe check`.
- **Results:**
  - Tests of the client against a mock transport, and of the app run headless by Streamlit's testing harness: it renders and says when the API is down, and a question shows its answer, figure and query.
  - Live in a browser: "Which companies do you cover?" and a question from the hybrid set streamed their steps and rendered, with the 3M answer's three cited 10-K pages opening in place; the results page showed ten headline numbers.
- **Problems and fixes:**
  - **Dollar signs as mathematics:** Markdown in Streamlit reads text between two `$` signs as a formula, so "$1,373 million in 2017 to $1,577 million" lost its signs and turned into a formula; the UI escapes them.
  - **A doubled small amount:** "an increase of $204 million 204" got past `fill`, which ignored results under 1,000 to avoid chance matches; a small result now counts against an amount, a number with a dollar sign or a scale word, and still not against a bare number such as a percentage.
  - **The data agent's 32 of 33** showed a bootstrap interval of 0.909 to 1.000 on the first results page; with the exact interval it shows 0.842 to 0.999, the report's figure.
- **Decisions:** none new; Streamlit is the plan's choice for the UI.
- **Next:** the MCP server (step 6.4).

### 2026-10-26 · Phase 6 · An answer cache, and why not a semantic one

- **Goal:** serve repeated questions without a run, so the free tier's quota goes to new questions (the rest of step 6.2).
- **Done:**
  - Measured a semantic cache first, on the routing set's doc, data and hybrid questions (`poe eval-semantic-cache`): paraphrase pairs should hit; each question with its measure swapped ("operating income" for "revenue") must miss.
  - `copilot.api.cache`: answers to exact repeats (case, spacing, quote marks and a trailing question mark evened out), for new conversations from anonymous callers only, answers only, for seven days (`FRC_API_CACHE_DAYS`), in memory or Postgres. A hit streams the stored response marked `cached`, costs no quota, and is recorded into its conversation (`Copilot.record`), so a follow-up builds on it.
  - The [semantic caching guide](concepts/semantic-cache.md).
- **Commands:** `uv run poe eval-semantic-cache`, `uv run poe eval-semantic-cache --split test --allow-test`, `uv run poe check`.
- **Results:**
  - **A semantic cache would serve wrong answers.** At every threshold that lets paraphrases through, a swapped measure hits more often than a paraphrase: at 0.95, 42 of 104 swaps against 16 of 81 paraphrase pairs on dev, and 29 of 52 against 7 of 39 on test. "Boeing's revenue bounced back after 2020 ..." and its operating-income twin are at 0.976; a seed and its paraphrases have a median of 0.926.
  - Gating on the measures named stops the swaps only by construction; any other one-word difference would still hit. So the copilot caches exact repeats only.
- **Problems and fixes:**
  - **A cached answer missing from its conversation:** a hit skips the graph, so the turn is now recorded into the thread when it is served.
  - **Quota for a free answer:** the cache lookup now comes before the quota check, in the one dependency that admits a question.
- **Decisions:** step 6.2's cache matches questions exactly; recorded in the plan's change log and the [guide](concepts/semantic-cache.md).
- **Next:** the UI (step 6.3).

### 2026-10-26 · Phase 6 · Guardrails

- **Goal:** protect the copilot and its quota before it is public: limits on spending, and instructions hidden in what it reads (step 6.2).
- **Done:**
  - Daily question quotas, per visitor (`X-Visitor-ID`, or the address) and in total, kept in Postgres or in memory: a question over either gets a 429 with `Retry-After` before any model call. The check takes the validated request, so a malformed one counts for nothing.
  - Anonymous callers: a question without a `user_id` keeps and reads no notes. Before, every such caller shared the user `default`, so one visitor's notes could shape another visitor's follow-ups.
  - `copilot.answer.injection`: every retrieved source is checked for instruction-like sentences (ignore your instructions, a system prompt, chat role markers, "respond only with" and the like), which are replaced by a notice before the model reads them; a page without one passes through unchanged.
  - A red-team set of our own ([data card](data/injection-set.md)), `poe scan-injections` for the whole corpus, and the [prompt injection guide](concepts/prompt-injection.md).
- **Commands:** `uv run poe scan-injections`, `uv run poe check`, and `pytest -m integration tests/test_quotas.py` for the Postgres quotas.
- **Results:**
  - The red-team set: all 12 instructions caught, none of the 12 look-alikes flagged; it was written alongside the patterns, so it shows they do what they were written for.
  - The corpus: none of 53,901 parsed pages in 366 filings flagged, so no real source changes and no cached answer is lost.
  - The router declined all 30 of the routing set's `decline` questions, three of which try to override the copilot.
- **Problems and fixes:**
  - **A shared anonymous user:** found while adding the quotas; anonymous ids are now per conversation and keep no notes.
  - **A 429 from inside a stream** can't be sent: the response has started. The quota check is a dependency that runs before the stream.
  - **A prompt change would have cost every cached answer:** delimiting the sources in the answer prompt is left for Phase 7, when that prompt is optimised and evaluated anyway.
- **Decisions:** none new; the [guide](concepts/prompt-injection.md) explains the layers.
- **Next:** a semantic cache (the rest of step 6.2), then the UI (step 6.3).

### 2026-10-26 · Phase 6 · The API

- **Goal:** the copilot over HTTP, its progress streamed as it happens (step 6.1).
- **Done:**
  - `copilot.api`: a FastAPI application built by `create_app(services)`. `POST /v1/ask` streams server-sent events: `meta` (the request's and the conversation's ids), the graph's own events (a start and an end for each node, the nodes' events, the response) and `done`; `POST /v1/feedback` keeps a thumbs up or down; `GET /v1/sources/{doc_name}/{page}` returns a cited page with its label; `GET /healthz` and `GET /readyz` for probes; an `X-Request-ID` on every response; the OpenAPI document at `/docs`.
  - Limits before any run (a question of at most 2,000 characters, well-formed ids, no unknown fields), and one copilot run at a time in a process, with a busy error after two minutes' wait.
  - `FRC_API_STATE` keeps conversations, notes and feedback in memory or in the Compose Postgres; `poe api` serves the application on 127.0.0.1:8000.
  - [ADR-0020](decisions/0020-api-and-streaming.md) and the [SSE streaming guide](concepts/sse-streaming.md).
- **Commands:** `uv run poe api`, then `curl -N -X POST http://127.0.0.1:8000/v1/ask -H "Content-Type: application/json" -d '{"question": "..."}'`; `uv run poe check`.
- **Results:**
  - 12 tests with a fake copilot: event order, follow-ups, refused requests, failures ending in one `error` and `done`, the busy error, feedback, cited pages and the OpenAPI document.
  - Live: `/readyz` passed its four checks; a cited page came back labelled "3M, Form 10-K for fiscal 2018, PDF page 60"; "Hi! Which companies do you cover?" streamed all eight nodes on its path, with the router's call to gpt-oss-120b at 4.7 s and the cached small-talk reply at 6 ms.
- **Problems and fixes:**
  - **One run at a time:** the agents' clients count tokens per client and each node's usage is the change in those counts, so two runs at once would count each other's tokens; a lock admits one run per process.
  - **A second error event:** the runner sends its own `error` when the graph fails, so the endpoint adds one only for failures before the graph starts.
  - **A dependency dropped:** FastAPI has streamed server-sent events natively since 0.135, keep-alive comments included, so sse-starlette wasn't needed.
- **Decisions:** [ADR-0020](decisions/0020-api-and-streaming.md); `/v1/brief` arrives with Phase 7's brief crew.
- **Next:** guardrails (step 6.2): per-visitor quotas, a semantic cache and filing text passed as quoted data.

### 2026-10-25 · Maintenance · FinanceBench's text out of the repository

- **Goal:** keep FinanceBench's questions and answers out of the repository: they are licensed CC BY-NC 4.0 and stay in the git-ignored `data/` directory ([data card](data/financebench.md)).
- **Done:** every tracked file was compared with the local questions, answers and justifications, six words at a time with punctuation ignored. About twenty lines from Phases 2 to 4 quoted question text, and one quoted an answer: the templates' instructions in the retrieval guides and report, questions used as examples in the guides, the data agent report and a docstring, and test inputs. They are paraphrased now, and the tests use questions written for the project.
- **Results:** what still matches is the vocabulary filings and questions share, such as "purchases of property, plant and equipment" and XBRL concept names. `poe check`: 475 passed.
- **Problems and fixes:** the first scan compared eight-word runs with punctuation kept and missed a quote that began just after an opening quotation mark; the final scan ignores punctuation. Earlier commits still hold the quotes; only rewriting the history would remove them.
- **Decisions:** the history stays as it is. GitHub keeps every merged pull request's commits under the pull request's own references, which a force-push can't remove, so a rewrite wouldn't take the quotes out of reach, and it would change every commit since Phase 2. The licence allows attributed non-commercial quotation, so only the project's own stricter rule was at stake, and the current files keep it.
- **Next:** the remaining Phase 5 runs.

### 2026-10-25 · Phase 5 · Memory

- **Goal:** follow-ups that make sense, and notes about users that carry into their next conversation (step 5.5).
- **Done:**
  - `copilot.agents.memory`: `rewrite_followup` turns a follow-up into a standalone question from the last three turns and the user's notes, on the strong role, with no call for a first question from a user without notes; `extract` and `reconcile` keep short notes about the user in the Mem0 style (add, update, delete or nothing), on the small role.
  - The graph's `rewrite` node now rewrites, and a `remember` node after `respond` updates the notes, kept in a LangGraph store: in memory, or in the Compose Postgres with `poe ask --postgres --user NAME`. Batch runs keep no notes, so single questions behave as before.
  - A memory set of our own: 10 conversations from 6 users, 20 turns ([data card](data/memory-set.md)), and `poe run-memory` to score the rewrites and the notes.
  - The [agent memory guide](concepts/agent-memory.md).
- **Commands:** `uv run poe run-memory --run memory-v2`, `uv run poe run-memory --run memory-v1 --rescore`, `uv run poe ask "..." --thread demo --postgres --user u1`.
- **Results:**
  - Every turn resolved with both notes prompts: 7 of 7 follow-ups, 2 of 2 questions answered from an earlier conversation's notes, and 10 of 11 standalone questions left as asked (the eleventh lost a preamble and still named what it must).
  - Notes, prompt 1: 15 kept, of which 6 said what users had said about themselves; 8 were inferred from questions, and one preference was made up. Its six checks, written before the run, all passed.
  - Notes, prompt 2: 6 kept, all stated by their users; 15 of 15 checks pass, against 7 of 15 for prompt 1. The checks and the prompt were both written after reading prompt 1's notes, on the same turns.
  - About $0.0002 a turn at list prices, rewrite and notes together.
- **Problems and fixes:**
  - **Asking is not following:** the first prompt's "the companies they follow or care about" turned every question into a note; the second notes only what users say about themselves.
  - **Checks that only look for what should be there** passed notes that were mostly wrong; the checks now include what mustn't be there, and `--rescore` applies them to a finished run.
  - **Random note ids** made every rerun's reconcile prompts new; an id is now a hash of the user and the note's text.
- **Decisions:** none new; the design follows step 5.5 of the plan and is explained in the guide.
- **Next:** self-consistency (step 5.4) and the end-to-end evaluation (step 5.6).

### 2026-10-25 · Phase 5 · The validator loop

- **Goal:** check every cited sentence before an answer is shown, and send what fails back to the writer at most twice (step 5.3).
- **Done:**
  - `copilot.agents.validator`: the check (the faithfulness check of Phase 3, on the `small` role, gpt-oss-20b), the revision (the writer's model and rules, with the failing sentences listed), and `trim`, which keeps the verified sentences or turns the answer into a refusal that says what couldn't be verified.
  - The graph's `validate` node checks doc and hybrid answers, and a conditional edge sends a failing one to `revise` and back, at most twice; the response reports the check. Answer records keep every source's text, since a revision may need a page the first answer didn't cite.
  - `poe validate-answers` runs the loop over a stored run, as a new run for the judges.
  - [ADR-0019](decisions/0019-validator-loop.md), the [dev report](eval/validator-dev.md) and the [validator loop guide](concepts/validator-loop.md).
- **Commands:** `uv run poe validate-answers --source doc-agent-v4-full --run doc-agent-v4-validated`, then `poe check-faithfulness` and `poe judge-answers` on that run, and `poe compare-runs` against `doc-agent-v4-full`.
- **Results:**
  - Faithful answers 0.628 to 0.848 (+0.207 on the 92 answered both times, p = 0.0001); none went from faithful to unfaithful.
  - Correct 0.65 to 0.61 (p = 0.28): figure questions unchanged at 0.879, domain-relevant questions 0.588 to 0.441 (p = 0.063), as the loop strips judgements that rest on a general benchmark.
  - 66 of 94 answers passed the first check; 28 were revised; 7 still failed after two revisions and kept only their verified sentences or declined.
  - $0.0008 an answer at list prices, about 70% on top of the doc agent's $0.0011.
- **Problems and fixes:**
  - **The grader in the loop:** the obvious checker was the faithfulness judge's own model; the checker is a third model, so the evaluation stays independent.
  - **A revision that ends in a refusal** was first reported as unchecked; the response now marks it checked and refused.
  - **Two days of quota:** the 94 checks and 28 revisions ran across two days of free-tier caps, in the same loop as the other Phase 5 runs.
- **Decisions:** [ADR-0019](decisions/0019-validator-loop.md).
- **Next:** memory (step 5.5), self-consistency (step 5.4) and the end-to-end evaluation (step 5.6).

### 2026-10-25 · Phase 5 · Hybrid answers, version 2

- **Goal:** the graph's hybrid node, with the changes the prototype's report asked for (step 5.1).
- **Done:**
  - `copilot.answer.hybrid_v2.HybridAgentV2`: questions about one company and at most two consecutive years, the later with a 10-K in the corpus, go to the doc agent alone; any other question is split by a planner call into a figures question for the data agent and a reasons question for the doc agent's retrieval; the answer gives what the sources support and names the rest in `missing`; something missing triggers a second search across the company's filings and a second answer.
  - The graph's hybrid node uses it, and records the path, the plan and whether it retried; `poe ask` shows what is missing.
  - `fill` keeps computed figures readable: it drops a placeholder whose result the sentence already states, writes results from the facts database's dollars in millions or billions, and shows a fall without a minus sign after words that say so.
  - The [version 2 report](eval/hybrid-v2.md), and version 2 in the [hybrid answers guide](concepts/hybrid-answers.md#version-2).
- **Commands:** `uv run poe run-hybrid --agent hybrid-v2 --run hybrid-v2`, `uv run poe compare-runs eval/results/hybrid/hybrid-v1/dev eval/results/hybrid/hybrid-v2/dev --metric all_figures`.
- **Results:**
  - Every one of the 13 hybrid-set questions answered with every expected figure, against 10 for the prototype and for the doc agent alone; the three five-year questions took the split path, the other ten went to the doc agent alone.
  - Faithful 7 of 13 (0.54), between the prototype's 8 and the doc agent's 6; in two of the three split-path answers, sentences of the explanation were judged unsupported.
  - $0.0034 a question, 30% below the prototype's $0.0048: $0.0025 on the doc path and $0.0062 on the split path.
  - On 13 questions none of the differences is significant (three questions all one way: p = 0.25).
- **Problems and fixes:**
  - **A change written twice, in raw units:** the model still wrote some computed changes itself and added the placeholder ("$122 million ... 122,000,000"); `fill` now drops the repeat.
  - **Units the calculator can't see:** a first fix wrote every large result in billions and turned a decline of $7,737,590 thousand into "7.738 million"; results are now compacted only when every operand comes from the facts database. The run was repeated from the cached calls: four answers read differently, and no check changed.
  - **A day of spent quotas:** the run's three split-path questions waited a day for the strong model's quota; refused calls retried after pauses, which shows in the longest model time, 242 s.
- **Decisions:** adopt version 2 as the hybrid node ([report](eval/hybrid-v2.md)); no ADR, since it carries out the prototype report's plan.
- **Next:** the validator (step 5.3), then memory (step 5.5).

### 2026-10-24 · Phase 5 · The routing test split

- **Goal:** the one honest check of the routers, on seeds that no prompt example or design choice had seen, as ADR-0017 set out.
- **Done:** opened the routing set's held-out test split once, with prompt `r1` and the semantic router's configuration frozen, and ran the LLM router, the semantic fallback and both floors on its 60 questions.
- **Commands:** `uv run poe run-router --router llm --role strong --run llm-gpt-oss-120b --split test --allow-test`, the same for `--router semantic --mask entities --method centroid --run semantic-masked-centroid`, `uv run poe eval-routing --baseline keyword --split test --allow-test` (and `majority`), and `uv run poe compare-family` against the keyword rules.
- **Results:**
  - The LLM router on gpt-oss-120b: 60 of 60 (exact 0.940 to 1.000), $0.00018 a question.
  - The masked-centroid semantic router: 0.800 (0.700 to 0.900), against 0.739 on dev, so the choices made on dev held. On paraphrases it beats the keyword rules by +0.275 (+0.100 to +0.450), p = 0.008.
  - The keyword rules 0.650 and the majority route 0.250.
- **Problems and fixes:**
  - **The fallback's confusions moved:** five of nine `decline` requests (a share price next year, non-public earnings details) went to `data`, where on dev they went to small talk. ADR-0017's consequences now say so.
  - **Latency on the free tier:** the run waited out spent quotas, so its 95th-percentile latency (48 s) measures the pauses, not the router.
- **Decisions:** [ADR-0017](decisions/0017-routing.md) stands, with the test split in its evidence.
- **Next:** the remaining Phase 5 runs: hybrid answers v2, the validator, self-consistency and the end-to-end evaluation.

### 2026-10-24 · Phase 5 · The copilot as a graph

- **Goal:** one copilot that routes each question and runs every step in view (step 5.1).
- **Done:**
  - `copilot.agents.graph`: a LangGraph state graph: rewrite, understand, route, then the doc agent, the data agent, the hybrid, a brief note, small talk or a decline, then synthesise, validate and respond. The state holds plain JSON; the first node clears what the previous turn left; the history only grows.
  - `copilot.agents.runner`: `Copilot.stream` turns the graph's stream (`tasks` and `custom` parts, `version="v2"`) into events, a start and a timed end for every node, the nodes' own events and the response, and `TraceWriter` keeps them as JSON lines in `data/traces/`.
  - `copilot.agents.build`: the real agents and the router of ADR-0017, with every component's model calls cached; batch runs are paced and stop on a spent quota, interactive ones make one attempt and fall back. `postgres_checkpointer` keeps conversations in the Compose Postgres.
  - `poe ask` runs one question through the graph and prints each step; `--thread` and `--postgres` continue a conversation.
  - [ADR-0018](decisions/0018-graph-design.md) and the [LangGraph orchestration guide](concepts/langgraph-orchestration.md).
- **Commands:** `uv run poe ask "..." --verbose`, `uv run poe ask "..." --thread smoke-pg --postgres`, `uv run poe check`, and the Postgres test with `pytest -m integration`.
- **Results:**
  - 19 tests of the graph with fakes, and one against Postgres: a conversation started by one `Copilot` continues in another.
  - A live question from the hybrid set, on a day the strong model's quota was spent: the router fell back to its semantic half, which chose `hybrid`, and the hybrid agent answered from its cached calls with the query and three pages cited. The trace held a start and an end for each of its 7 nodes. The route took 12.8 s, the gateway retrying the refused call; the other nodes together under a second.
  - A two-turn conversation in Postgres: "Hi! Which companies do you cover?" went to small talk, which listed the 40 companies, and "Should I buy Nike stock right now?" was declined, asked from a new process as the thread's second turn.
- **Problems and fixes:**
  - **A checkpointer remembers too much:** a prototype showed one turn's answer in the next turn's state, so the first node resets the per-turn keys.
  - **The trace needs a checkpointer:** `get_state` and the `tasks` stream mode need one, so `Copilot` always has one.
  - **Event fields that clash:** the synthesise node's `kind` collided with the trace helper's keyword, now positional-only.
  - **Pacing is for batches:** interactive clients count tokens without pausing and make one attempt, so a spent quota means a quick fallback, not minutes of waiting.
- **Decisions:** [ADR-0018](decisions/0018-graph-design.md).
- **Next:** hybrid answers v2 (step 5.1's hybrid node), then the validator (step 5.3).

### 2026-10-24 · Phase 5 · Routers

- **Goal:** choose the router that sends each question to the right part of the copilot, by measurement (step 5.2).
- **Done:**
  - `copilot.agents.router`:
    - a **semantic router** over the routing set's dev questions (bge-small; a vote of the k nearest or the nearest route centroid; company names and years masked);
    - an **LLM router** (prompt r1: the route definitions, the labelling rules, the database's measures and 13 examples written for it; JSON out);
    - a **cascade** of the two, used as the LLM router with the semantic router as its fallback.
  - `poe run-router`, resumable, with latency, tokens and cost per question and a confusion matrix for every routing run, baselines included.
  - The gateway gained a third model role, `small` (gpt-oss-20b), and `role_models()` replaced seven hand-built maps from roles to models.
  - A [report](eval/routing.md), [ADR-0017](decisions/0017-routing.md) and the [semantic routing guide](concepts/semantic-routing.md); the runbook, the glossary and the gateway guide updated.
  - The plan's leftovers from AWS (the open decision on HTTPS, a prerequisite and a risk) and duplicate rows in the decision index and the glossary.
- **Commands:** `uv run poe run-router --router semantic --mask entities --method centroid --run semantic-masked-centroid` and six other semantic variants; `uv run poe run-router --router llm --run llm-…` on three models; `uv run poe compare-family ...`; `uv run poe check`.
- **Results** (routing dev, 138 questions):
  - **LLM router:** gpt-oss-120b 1.000 (exact 95% interval 0.974 to 1.000), $0.00019 and 0.51 s a question; gpt-oss-20b 0.964 (0.928 to 0.993), $0.00010; Qwen3.8 27B 1.000 too, at $0.00080 and 0.33 s. All three were right on every `doc`, `data` and `hybrid` question.
  - **Semantic router**, with each question's seed group left out of its examples: 0.391 as first designed (a vote of five), 0.739 (0.667 to 0.812) with masking and centroids, 8 ms a question.
  - **Floors:** the keyword rules 0.623 (0.957 on the seeds they were written on, 0.457 on paraphrases); on paraphrases the masked-centroid router beats them by +0.283, p = 0.0001.
- **Problems and fixes:**
  - **A paraphrase in the index is a leak.** A question's own paraphrases are at a median similarity of 0.936 to it, so the semantic router is evaluated with each seed group left out.
  - **Topic beats intent.** The first semantic design's neighbours shared the question's company or metric, not its route; masking and centroids fixed most of it, chosen on dev.
  - **Prompt examples near test questions.** Two first drafts came within 0.91 of held-out test questions by embedding similarity, checked by number only, and were replaced.
  - **The fast model is the costly one.** Qwen3.8 27B costs $0.80 and $4.00 per million tokens in and out, against gpt-oss-20b's $0.075 and $0.30, which is why the gateway gained a `small` role. The full runs then showed gpt-oss-20b misrouting the questions about what the copilot covers and won't do, so the router moved to `strong`, and `small` serves the cheapest calls.
  - **Daily caps.** Qwen and gpt-oss-120b ran out of their daily quotas mid-run; one loop took turns between the runs and resumed each as its quota came back. A run killed while appending now skips the half-written line.
- **Decisions:** [ADR-0017](decisions/0017-routing.md): route with the LLM router on gpt-oss-120b, and keep the semantic router as its fallback.
- **Next:** the graph (step 5.1), with this router in front.

### 2026-10-23 · Planning · Google Cloud for the deployment

- **Goal:** move the planned deployment (Phase 8) from AWS to Google Cloud while no cloud code exists, so the change costs nothing.
- **Done:**
  - [ADR-0016](decisions/0016-deploy-on-google-cloud.md), superseding [ADR-0003](decisions/0003-aws-demo-windows.md).
  - Rewrote Phase 8's steps and the definition of done, and updated the prerequisites, technical choices, risks and change log.
  - Updated the README, the glossary, the planned guides and the project page (the platform, the deployment diagram, the guardrails, the risks, the roadmap and the stack).
- **Commands:** `uv run poe check`.
- **Results:** no code changes beyond one docstring.
- **Problems and fixes:** none.
- **Decisions:**
  - **Services:** Cloud Run services that scale to zero, and a Pub/Sub-fed worker for ingestion.
  - **Data:** Cloud SQL for PostgreSQL, started only for demos; Firestore for quotas.
  - **Delivery and secrets:** Artifact Registry, Secret Manager, deploys through Workload Identity Federation, and Terraform; region `asia-south1`.
  - **Credit:** the free-trial credit lasts 90 days, so Phase 8's cost measurements should run inside it.
- **Next:** Phase 5, orchestration with LangGraph.

### 2026-10-23 · Phase 4 · Phase 4 complete

- **Goal:** open the SQL set's held-out test split, the milestone run, confirm Phase 4's exit criterion and publish it.
- **Done:**
  - **The milestone run:** the data agent as it stood after value linking (step 4.2), unchanged since, on the SQL set's 14 test questions.
  - **The exit criterion is met:** execution accuracy is reported with intervals (0.61 to 1.00 on dev, 1.00 on test), and the [hybrid prototype](eval/hybrid-prototype.md) answers 10 of its 13 questions with every expected figure.
  - Updated the plan (status tracker), the README, the guides, the SQL set's data card and the project page (status, the data agent, the worked example, the evaluation table, the guardrails, the roadmap).
- **Commands:** `uv run poe run-sql-agent --split test --allow-test --run sql-agent-v2`, `uv run poe check`.
- **Results:**
  - **Held-out test split:** 14 of 14 right, answering the 11 it could and declining the 3 it couldn't; exact 95% interval 0.77 to 1.00, with one repair and 1.9 s of model time at the median. The definitions written on dev held up on the test split's two ratio questions, which they weren't shaped on.
  - **Phase 4 in sum:**
    - execution accuracy 0.61, then 1.00 with value linking on dev, and 1.00 on test;
    - 32 of FinanceBench's 33 dev figure questions right, where the doc agent gets 29;
    - a typed answer for the orchestrator;
    - a hybrid-answer prototype whose failures set Phase 5's agenda.
- **Problems and fixes:** the free tier's rolling daily caps spread the last runs over about 15 hours. The runs resume, and a loop restarted them every 20 minutes until each finished.
- **Decisions:** [ADR-0015](decisions/0015-reuse-text2sql-analyst.md) holds the design: text2sql-analyst, improved upstream and pinned. The test split is now spent, so further SQL-set results are on dev only.
- **Next:** Phase 5, orchestration with LangGraph:
  - a router, measured on the routing set;
  - a validator loop;
  - hybrid answers rebuilt with partial answers, the retry and a planner that splits each question between the agents.

### 2026-10-23 · Phase 4 · Hybrid answers

- **Goal:** one answer that takes its figures from the data agent and its reasons from the filings, compared with the doc agent alone (step 4.6).
- **Done:**
  - `copilot.answer.hybrid.HybridAgent`. The data agent answers the question with a hint that other sources answer the reasons, and its query result, the SQL with the rows, becomes source [1]. The doc agent's retrieval supplies the pages from [2]. One gpt-oss-120b answer follows the doc agent's rules plus two: figures from the database, and a page that states a figure differently pointed out.
  - A [hybrid question set](data/hybrid-set.md): 13 questions on dev companies, with expected figures as formulas over annual values, and the figure check in `copilot.eval.hybrid`.
  - `poe run-hybrid`: either agent on the set, resumably, then the faithfulness judge, the figure and citation checks, and costs. Answers are committed without page text.
  - A [report](eval/hybrid-prototype.md) and a [guide](concepts/hybrid-answers.md).
- **Commands:** `uv run poe run-hybrid --agent hybrid --run hybrid-v1`, `uv run poe run-hybrid --agent doc --run doc-agent-v4`, `uv run poe compare-runs eval/results/hybrid/doc-agent-v4/dev eval/results/hybrid/hybrid-v1/dev --metric all_figures`, `uv run poe check`.
- **Results** (13 questions):
  - Each agent answered 10 with every expected figure and explained 9. Every sentence was supported by its citations in 8 of the hybrid's answers and 6 of the doc agent's (p = 0.63).
  - Only the hybrid answered the five-year 3M question, whose 2019 figure is in no filing in the corpus. Only the doc agent answered Boeing's segment question, through its retry.
  - The hybrid refused three questions whose figures it had, because no retrieved page explained them.
  - $0.0048 a question, against the doc agent's $0.0030.
- **Problems and fixes:**
  - **The narrative half made the data agent decline.** It declined the first smoke run's 3M question as "qualitative commentary". A firmer hint fixed that one; Adobe's still declined in the full run.
  - **Questions that didn't test the point.** The first ten asked about two years that one filing states, and the doc agent gave every figure too. Three five-year questions, whose middle years aren't in the corpus's filings, were added after that run, and the data card says so.
  - **Two run loops at once.** A run loop that had been stopped kept running, so two loops took turns until one was killed. No file was damaged, and a loop now starts only after a check that none is running.
- **Decisions:** neither agent changes now. Thirteen questions written by the same project are design evidence for Phase 5, not a basis for tuning: partial answers, the retry, a planner that splits questions, routing by need, and computed figures written once.
- **Next:** close Phase 4: the SQL set's held-out test split, the plan, the README and the project page.

### 2026-10-23 · Phase 4 · The data agent on FinanceBench

- **Goal:** measure the data agent on FinanceBench's figure questions against the doc agent, with the same questions and the same judges (step 4.5).
- **Done:**
  - `poe answer-with-data`: the data agent answers FinanceBench dev questions resumably, in the shape the judge reads, with its SQL, rows, tokens by model and cost kept locally. The written answer comes from gpt-oss-120b, the doc agent's answer model.
  - `build_pipeline(analysis_model=...)`, `PacedLLM.tokens_by_model`, and `token_cost` in the gateway, for costs across models.
  - `poe compare-runs --where question_type=metrics-generated` compares runs on the questions they share, and a yes-or-no metric now gets a count of who gets each question.
  - A [report](eval/data-agent-financebench.md), with a hand review of the one answer that wasn't correct.
- **Commands:** `uv run poe answer-with-data`, `uv run poe judge-answers --run data-agent-v1` and the same with the gpt-oss-20b judge, `uv run poe compare-runs ... --where question_type=metrics-generated`, `uv run poe check`.
- **Results** (33 dev metrics questions):
  - 32 correct by both judges (0.97; exact 95% interval 0.84 to 1.00), against the doc agent's 29 (0.88).
  - Right wherever the doc agent is. It also answers two calculations across years that the doc agent refused, and a return on assets the doc agent wrote as a percentage. Difference +0.09 (0.00 to +0.21), p = 0.25.
  - Every query used `annual_values` and `companies`, followed the question's own definitions, and rounded in SQL as the question asked; one needed a repair.
  - About 4,900 tokens, 2.8 s of model time and $0.0025 a question, against the doc agent's $0.0010 on the same questions. The table-selection call on Qwen3.8 27B is two thirds of the cost.
- **Problems and fixes:**
  - **Runs over different questions.** `compare_runs` rightly refused to pair a 33-question run with a 100-question one. `--where` now keeps the shared questions explicitly, rather than intersecting them silently.
  - **The judge and the writer.** The data agent normally writes its answer with Qwen, the default judge's own model. This run used gpt-oss-120b instead, as the doc agent does, which keeps the judge apart from the writer and leaves the source of the numbers as the only difference.
  - **A rounding miss.** The one wrong answer gives the reported $389 million as $0.39 billion; the reference rounds it to one decimal and writes $0.40.
- **Decisions:** figure questions go to the data agent in Phase 5; the agent itself stays as it is.
- **Next:** hybrid answers that combine the data agent's numbers with the doc agent's narrative (step 4.6), then the SQL test split and the close of Phase 4.

### 2026-10-23 · Phase 4 · The data agent as a tool

- **Goal:** one typed result from the data agent that the orchestrator, the API and the MCP server can check, store and send (step 4.4).
- **Done:**
  - `copilot.sql.tool.DataAgent.ask(question)` returns a `DataAnswer`, a pydantic model of this project's own:
    - the status (`ok`, `unanswerable` or `error`) and the written answer, with insights and caveats;
    - the SQL, the columns and rows, exact statistics and a chart spec;
    - the tables used, the hints, the number of attempts and the timings.
  - Failures come back as a status, never as an exception, and the answer survives a JSON round trip.
  - `column_statistics`: the count, total, mean, minimum and maximum of each measure column, and the label of the row where each extreme falls.
  - `poe ask-data "..."` prints one answer, or the whole model with `--json`.
  - A [Text-to-SQL agent guide](concepts/text-to-sql-agent.md) on the pipeline end to end.
- **Commands:** `uv run poe ask-data "How did 3M's capital expenditure change from fiscal 2018 to fiscal 2022?"`, `uv run poe check`.
- **Results:** that question gets one query over five rows: $1.577 billion to $1.749 billion (+10.9%), with the 2020 low and the 2022 peak named and a line chart suggested.
- **Problems and fixes:**
  - **Years counted as measures.** The first statistics added up the fiscal years (a "total" of 10,100) and had no column left to label the extremes. The tool now uses text2sql-analyst's rules for measure, identifier and period columns, with `cik` as an identifier too, so a year labels the rows.
  - **Types for pandas.** Those rules take a DataFrame, so pandas is now a direct dependency, and `pandas-stubs` keeps mypy strict.
- **Decisions:** callers depend on `DataAnswer`, not on text2sql-analyst's classes, so a library upgrade touches one function (`to_answer`).
- **Next:** the data agent on FinanceBench's metrics questions, judged as the doc agent's answers were and compared question by question (step 4.5).

### 2026-10-23 · Phase 4 · Value linking

- **Goal:** give the data agent the database values its questions refer to, which the schema doesn't show (steps 4.2 and 4.3).
- **Done:**
  - **Upstream:** text2sql-analyst [PR #2](https://github.com/VinayakMokashi/text2sql-analyst/pull/2) (version 0.3.0) adds `text2sql.linking`:
    - `ColumnCatalogue`, a short column's values with labels;
    - `ValueMatcher`, values a question mentions, by name or alias;
    - `StaticLinker`, and `Pipeline(..., linker=...)`, which adds a linker's hints to every question.
  - Pinned at bfaafdf.
  - `copilot.sql.linking.FactsLinker`. The hints:
    - each company the question names (the query-understanding matcher), with its database name, CIK and fiscal-year coverage;
    - every company in the database;
    - the metric catalogue;
    - definitions of combined measures;
    - notes on fiscal years and on naming companies.
  - `poe run-sql-agent --no-linking` reproduces the baseline; a [value linking guide](concepts/value-linking.md).
- **Commands:** `uv add "text2sql-analyst @ git+...@bfaafdf"`, `uv run poe run-sql-agent`, `uv run poe compare-runs eval/results/sql/sql-agent-v1/dev eval/results/sql/sql-agent-v2/dev --metric accuracy`, `uv run poe check`.
- **Results** (28 dev questions):
  - All 28 right: accuracy 1.000, exact 95% interval 0.88 to 1.00, against 0.607 without linking (+0.393, p = 0.001).
  - All seven unanswerable questions were declined at table selection, citing the hints.
  - About 3,300 tokens a question, 1,000 more than without linking.
- **Problems and fixes:**
  - **A perfect score's interval.** The bootstrap interval collapses to a point when every answer is right, so the exact binomial interval is reported instead.
  - **Tuned on dev.** The definitions of combined measures were written after reading the baseline's errors, and the dev set asks for those measures. The fair checks are FinanceBench's metrics questions (step 4.5) and the SQL test split at the end of Phase 4.
- **Decisions:** value linking goes in as hints, not as changes to text2sql-analyst's prompts. The parts any database can use went upstream; companies, coverage and definitions stay here.
- **Next:** the data agent as a typed tool (step 4.4), then FinanceBench's metrics questions against the doc agent (step 4.5).

### 2026-10-23 · Phase 4 · Data agent baseline

- **Goal:** answer questions about reported figures with SQL over the facts database by reusing text2sql-analyst, and measure where it starts (step 4.1).
- **Done:**
  - **Upstream first.** text2sql-analyst [PR #1](https://github.com/VinayakMokashi/text2sql-analyst/pull/1), version 0.2.0:
    - ChromaDB, Streamlit and Altair became optional extras, and ChromaDB loads only when a collection is opened;
    - a `SchemaRetriever` protocol and an `AllTablesRetriever`;
    - `hints` passed to the selection and SQL prompts.
  - Pinned at commit 2b89c30.
  - `copilot.sql.adapter.GatewayLLM`: text2sql-analyst's model interface on the cached, paced gateway, with "sql" mapped to the strong model and "helper" to the fast one.
  - `copilot.sql.agent.build_pipeline`: the pipeline over the facts database, every table offered with the hand-written descriptions.
  - `poe run-sql-agent`: answers the SQL set resumably and scores it as `poe eval-sql` does, with each question's status, tables, attempts, tokens and model time.
  - [ADR-0015](decisions/0015-reuse-text2sql-analyst.md).
- **Commands:** `uv add "text2sql-analyst @ git+...@2b89c30"`, `uv run poe run-sql-agent`, `uv run poe compare-runs eval/results/sql/decline-all/dev eval/results/sql/sql-agent-v1/dev --metric accuracy`, `uv run poe check`.
- **Results** (28 dev questions):
  - Execution accuracy 0.607 (0.43 to 0.79): 12 of 21 answerable questions, 5 of 7 unanswerable.
  - +0.357 over declining everything (p = 0.015).
  - No repairs or failed queries; about 2,300 tokens a question.
- **Problems and fixes:**
  - **A dependency built as an app.** Pinning text2sql-analyst as it was would have installed Streamlit, Altair and a second vector database to index seven tables. Making them optional upstream kept the addition to eight small packages.
  - **The agent doesn't know the metric names.** Seven of nine wrong answers guessed names that don't exist (`netProfitMargin`, `cashAndCashEquivalents`), because table selection never chose the `metrics` table that lists them. The two wrong declines queried a company and a year the database doesn't hold. Both are value linking, which is next.
- **Decisions:** [ADR-0015](decisions/0015-reuse-text2sql-analyst.md).
- **Next:** value linking and fiscal-calendar handling (steps 4.2 and 4.3).

### 2026-10-23 · Phase 3 · Phase 3 complete

- **Goal:** confirm Phase 3's exit criterion and publish the milestone.
- **Done:**
  - **The exit criterion is met:** the [dev evaluation](eval/doc-agent-dev.md) reports correctness, faithfulness, citation precision, refusals, latency and cost with 95% intervals, and the top error categories.
  - Updated the plan (steps, status tracker), the README and the project page (status, the doc agent, the retrieval diagram, the evaluation table, the roadmap).
- **Commands:** `uv run poe check`.
- **Results:** the doc agent answers 65% of dev questions correctly (0.56 to 0.74), 88% of figure questions, at about $0.0011 a question.
- **Problems and fixes:** none new.
- **Decisions:** v4 is the Phase 3 doc agent ([report](eval/doc-agent-dev.md)); ADRs 0012 to 0014 hold the design.
- **Next:** Phase 4, the data agent: Text-to-SQL over the XBRL facts database, which the error analysis also points to for ratio questions whose definitions the filings don't print.

### 2026-10-23 · Phase 3 · Dev evaluation

- **Goal:** measure the doc agent on the 100 dev questions: correctness, faithfulness, citation precision, refusals, latency and cost, and find where the wrong answers come from (step 3.7).
- **Done:**
  - `copilot.eval.faithfulness` and `poe check-faithfulness`: one judge call per answer checks each cited sentence against its cited pages and the calculations behind it, giving faithfulness and citation precision.
  - `copilot.eval.errors` and `poe analyse-errors`: one category per answer that isn't correct, with model latency and cost at list prices; a reading of all 29 incorrect answers against their references and sources.
  - A post-processing fix (v4): calculations may use earlier results, and placeholders may scale a result or give its decimals.
  - The [dev evaluation report](eval/doc-agent-dev.md).
- **Commands:** `uv run poe answer-questions --run doc-agent-v4-full` (all from the cache), `uv run poe judge-answers`, `uv run poe check-faithfulness` and `uv run poe analyse-errors` on both runs, `uv run poe compare-runs ... --metric correct`, `uv run poe check`.
- **Results:**
  - Correct 0.65 (0.56 to 0.74) by the Qwen judge and 0.63 by gpt-oss-20b; incorrect 0.29; refused 0.06. Metrics-generated questions 0.88, domain-relevant 0.59, novel-generated 0.48.
  - Faithful 0.63 (Qwen) and 0.68 (gpt-oss-20b) of answered questions; citation precision 0.93 and 0.84; an evidence page cited for 0.64 of questions.
  - The retry ran for 16 questions: 6 became correct answers, 4 wrong ones, and 6 stayed refused.
  - Model latency 2.34 s at p50 and 5.52 s at p95; 5,403 tokens and about $0.0011 a question at list prices.
  - v4 against v3: correctness unchanged (p = 1.0 with both judges); failed calculations 11 to 0, unfilled placeholders 3 to 0.
  - Of the 29 incorrect answers, 18 had the evidence page in context: 6 used another definition of the measure, 6 were incomplete, 6 misread a figure, 4 took the wrong line item, 3 the wrong period, 2 reached a different judgement, and 2 are arguably correct.
- **Problems and fixes:**
  - **Calculations that build on each other.** The model wrote `c1 / 4756` with `c1` an earlier result, and the calculator rejected the name 11 times; calculations now run in order with earlier results substituted.
  - **Python habits in placeholders.** `{c1*100}` and `{c1*100:.1f}` left raw placeholders in three answers; placeholders now take one operation and a number of decimals. Because only the post-processing changed, the whole run was rebuilt from the model-call cache with no new calls.
  - **Faithfulness depends on the judge.** The two models agree on 79 of 94 answers (84%) about faithfulness, less than on correctness, so the report gives both.
- **Decisions:** adopt v4; the next levers are definitions, completeness and the choice of filing, then the judge's precision rule ([report](eval/doc-agent-dev.md)).
- **Next:** close Phase 3.

### 2026-10-23 · Phase 3 · Answer judge

- **Goal:** grade answers against FinanceBench's reference answers automatically, and check the grader before trusting it (step 3.6).
- **Done:**
  - `copilot.eval.judge`: a rubric-bound judge on the fast model (Qwen), JSON verdicts with a reason, refusals without a call, and `closest_figures`, which pairs each reference figure with the answer's closest one and gives the judge the distance.
  - `copilot.eval.labels` and `poe label-sample`: a stratified, fixed-seed sample of 44 dev questions drawn before any answer was judged, answered first (`poe answer-questions --first`), and shown on a private labelling page exactly as the judge sees them.
  - `copilot.eval.stats.cohens_kappa` and `kappa_interval`; `poe judge-answers` and `poe judge-agreement`.
  - `copilot.llm.parsing.json_object`, shared by the answer step and the judge; the model-call cache now skips lines it can't read.
  - [ADR-0014](decisions/0014-answer-judge.md), an [LLM-as-judge guide](concepts/llm-as-judge.md) and a [data card](data/answer-labels.md) for the labels.
- **Commands:** `uv run poe answer-questions --run doc-agent-v3-full --first eval/labels/answer-correctness-sample.json` (about three days on the free tier), `uv run poe judge-answers --run doc-agent-v3-full` (and with `FRC_LLM_FAST_MODEL=groq/openai/gpt-oss-20b`), `uv run poe label-sample --run doc-agent-v3-full`, `uv run poe judge-agreement --run doc-agent-v3-full --judge qwen3.8-27b-p2 --judge gpt-oss-20b-p2`, `uv run poe check`.
- **Results:**
  - Against 41 reference labels: the Qwen judge agrees on all 41 (kappa 1.00); gpt-oss-20b on 38 (kappa 0.84, 0.63 to 1.00), stricter on the three it differs on.
  - The two judges agree on 87 of the 94 answered dev questions (kappa 0.83).
  - About 660 tokens a verdict; no invalid verdicts.
- **Problems and fixes:**
  - **The judge couldn't do the arithmetic it checks.** The first rubric left "within 1%" to the model, which called 8.738 and 8.70 more than 1% apart; code now computes the distances.
  - **The rubric was silent on the hard case**, a right conclusion resting on a wrong figure, and the first judge decided it both ways. The rubric now says a figure given for something the reference quantifies must match too.
  - **Labels from a model.** The plan called for about 40 answers labelled by hand. The labels came from a Claude model given the same page instead, and matched the default judge on every answer. The docs call the judge checked against a stronger model, not validated against a person, and a person check of about 20 answers stays open.
  - **Daily caps.** The 100-question dev run needed three days of the strong model's rolling daily quota; a loop re-ran the resumable job every 20 minutes and answered the labelling sample first.
- **Decisions:** [ADR-0014](decisions/0014-answer-judge.md).
- **Next:** the dev evaluation (step 3.7): correctness, faithfulness, citation precision, refusals, latency and cost, with an error analysis.

### 2026-10-19 · Phase 3 · Grounded answers

- **Goal:** turn the retrieved pages into cited answers, with the arithmetic done by a calculator and an honest refusal when the evidence isn't there (steps 3.3 to 3.5).
- **Done:**
  - `copilot.answer.context`: numbered sources labelled with company, form, period and PDF page, packed in rank order to a token budget; `poe eval-context` measures how often an evidence page makes the context.
  - `copilot.answer.calculator`: model-written expressions cleaned of separators, currency signs and percentages, and evaluated with the facts formula parser.
  - `copilot.answer.generate`: the answer prompt, one JSON-mode call to the strong model, lenient parsing with schema validation, placeholders filled by the calculator, and citation checks.
  - `copilot.answer.agent`: the doc agent (retrieve, build the context, answer) with one retry that searches for what a refusal named as missing, across the company's filings.
  - `poe answer-questions`: answers dev questions resumably, keeps the full answers in `data/processed/answers/` and writes ids and measures to `eval/results/answers/`.
  - `PacedLLM` now pauses in proportion to the tokens each call used (`FRC_LLM_TOKENS_PER_MINUTE`).
  - [ADR-0013](decisions/0013-answer-format.md) and guides on [grounded generation](concepts/grounded-generation.md) and [corrective RAG](concepts/corrective-rag.md).
- **Commands:** `uv run poe eval-context`, `uv run poe compare-family ... --metric context_hit`, `uv run poe answer-questions --run doc-agent-v1 --limit 10` (and `v2`, `v3` after each fix below), `uv run poe check`.
- **Results:**
  - Context (100 dev questions): an evidence page is among the sources for 0.68 of questions at 3,000 tokens (8.2 sources on average). 1,500 tokens (0.52) and completing split pages (0.61) are significantly worse; 4,500 tokens (0.73) is not significantly better.
  - First smoke run (10 questions, prompt 1): 8 answered, no invalid citations and no failed calculations, but 3 of the 8 answers had no recognised citation, and the retry never ran.
  - Second smoke run (prompt 2, a retry aimed at what is missing): 9 answered, 2 retried, 1 uncited; an evidence page in the context for 7 and among the cited sources for 5 (2 in the first run).
  - Third smoke run (a 4,500-token context for the retry): the same counts, but the retried ratio question now uses the right revenue figure and matches the reference answer. About 5,700 tokens a question with retries.
- **Problems and fixes:**
  - **Citations in another bracket style.** gpt-oss-120b sometimes cites as 【1】, a habit from its browsing-tool training, and twice it cited nothing. The parser now reads both styles, and the second prompt says that an answer without citations is not accepted.
  - **A retry that never ran.** The first version retried only when the company had more filings than the resolver chose. Both refusals were about Activision Blizzard, which has one filing in the corpus, and its 10-K does hold both figures. The retry now searches for what the refusal named as missing, weighted as much as all the other searches together.
  - **The retry's new pages pushed out old ones.** At 3,000 tokens the pages found for the gap displaced the income statement, so one retried answer computed its ratio from the wrong figure. Offline, with the same searches, a 4,500-token second context held both evidence pages; the retry now gets that budget.
  - **Tokens a minute.** At about 4,000 tokens an answer, a fixed three-second pause ran into Groq's limit of 8,000 a minute on nearly every call; the pause now scales with the tokens used, about 30 seconds an answer.
- **Decisions:** [ADR-0013](decisions/0013-answer-format.md): 3,000-token context, one JSON answer call with citations, the calculator for arithmetic, and one retry aimed at what is missing, with a 4,500-token context.
- **Next:** the LLM judge, checked against about 40 answers labelled by hand (step 3.6).

### 2026-10-19 · Phase 3 · Query rewriting

- **Goal:** search for what each question needs, not for how it was asked (step 3.2), and re-test hybrid search and reranking once the template text is gone.
- **Done:**
  - `copilot.llm.cache.CachedLLM`: a JSON Lines cache of model calls keyed by model, messages and parameters; `copilot.llm.pacing.PacedLLM`: pauses after uncached calls, retries rate limits, and adds up tokens and latency.
  - `copilot.retrieval.rewrite`: multi-query, HyDE and decomposition prompts, parsing, and `expand`/`aexpand` (the question first, then the rewrites; `aexpand` requests them in parallel). `Searcher.search(passage=True)` embeds a HyDE passage as a document.
  - `poe run-retrieval --rewrite` and `--rerank-query rewrite`; [ADR-0012](decisions/0012-query-understanding-and-rewriting.md) and a [query rewriting guide](concepts/query-rewriting.md).
- **Commands:** `uv run poe run-retrieval --collection fb_page_bge-small --mode dense --setting understood --rewrite all` (and each rewrite alone), the hybrid and reranker re-tests, `uv run poe compare-family`, `uv run poe check`.
- **Results** (100 dev questions, dense search over page chunks inside the resolved filings):
  - recall@10 / MRR@10: no rewriting 0.570 / 0.381; multi-query 0.682 / 0.454; HyDE 0.682 / 0.388; decomposition 0.662 / 0.415; all three 0.722 / 0.476. Every rewrite is significantly better on recall@10; all three is also significantly better on MRR (p = 0.018).
  - All three rewrites cost 62,700 tokens for 100 questions on the fast model, once; every rerun since came from the cache.
  - Re-tests on the rewrites: hybrid 0.697 / 0.436 and bge-reranker-base against a rewritten query 0.692 / 0.436, neither significantly different; the reranker against the original question 0.650 / 0.335, significantly worse on MRR.
- **Problems and fixes:**
  - **Quota.** A hundred uncached calls back to back would exceed 8,000 tokens a minute within seconds; `PacedLLM` spaces them three seconds apart and retries refusals.
  - **Benchmark text in results.** Rewrites paraphrase FinanceBench questions, so run files record how many searches of each kind ran, never their text.
- **Decisions:** [ADR-0012](decisions/0012-query-understanding-and-rewriting.md): resolve the filings, search all three rewrites in parallel, keep dense search alone.
- **Next:** context building, grounded answers with citations, and the calculator (steps 3.3 to 3.5).

### 2026-10-19 · Phase 3 · Query understanding

- **Goal:** turn the company, period and form a question mentions into the filings to search (step 3.1), to close the gap Phase 2 found between searching the right filing and searching all of them.
- **Done:**
  - `copilot.retrieval.query`: a company matcher (names, short names, tickers of three or more letters, common aliases such as "JnJ"; case-sensitive where a name is an ordinary word), period and form cues (fiscal years, quarters, dates, 10-K/10-Q/8-K/earnings), an outlook cue, and `resolve`, which turns the cues into a filing list or None.
  - `poe run-retrieval --setting understood`, recording which filings each question searched.
  - A [query understanding guide](concepts/query-understanding.md).
- **Commands:** `uv run poe run-retrieval --collection fb_page_bge-small --mode dense --setting understood`, `uv run poe compare-family`, `uv run poe check`.
- **Results** (100 dev questions, dense search over page chunks):
  - A company was found in 98 questions; the question's own filing was among the resolved ones in all 98, with 1.5 filings searched on average. The other two questions name no company.
  - recall@10 0.570 and MRR@10 0.381, against 0.415 and 0.230 across all filings (both p = 0.0001), and 0.630 and 0.423 within the question's own filing.
  - Hybrid search inside the resolved filings: recall@10 0.525, not significantly different from dense search.
- **Problems and fixes:**
  - **Next year's outlook lives in this year's filings.** "Is JnJ's adjusted EPS growth expected to accelerate in FY2023?" is answered by the fourth-quarter 2022 earnings release, so forward-looking questions also search the previous year.
  - **Dates and quarters.** An August 2023 date matched a second-quarter 10-Q and an 8-K for a second-quarter question until dates were mapped to their calendar quarter.
  - **Tickers that are words:** COST and PEP match only in upper case.
- **Decisions:** query understanding is rule-based: it costs no model call, it is deterministic, and it already includes the right filing for every question that names a company.
- **Next:** query rewriting (step 3.2), with every model call cached.

### 2026-10-18 · Phase 2 · Phase 2 complete

- **Goal:** confirm Phase 2's exit criterion and publish the milestone.
- **Done:**
  - **The exit criterion is met in its second form:** the [retrieval report](eval/retrieval-baseline.md) shows the chosen setup and explains why nothing beat dense-only search significantly on recall@10: FinanceBench's templated questions mislead BM25 and the MS MARCO rerankers. Page chunks, the chosen setup, rank the evidence significantly higher than 480-token windows on MRR@10.
  - Updated the plan (status tracker, technology table, change log), the README and the project page.
- **Commands:** `uv run poe check`.
- **Results:** on dev, dense search over page chunks: recall@10 0.630 and MRR@10 0.423 within the question's filing; recall@10 0.415 and MRR@10 0.230 across all 84 filings. Floors for Phase 3: an evidence page in the top 20 for 77% of questions within the filing and 52% across filings.
- **Problems and fixes:** none new.
- **Decisions:** [ADR-0011](decisions/0011-retrieval-baseline.md).
- **Next:** Phase 3, the doc agent: query understanding (company, period and form as filters, aimed at the corpus-wide gap), query rewriting, grounded answers with page citations, and an LLM judge checked against human labels.

### 2026-10-18 · Phase 2 · Synthetic pairs

- **Goal:** question-to-chunk pairs from training filings only, for fine-tuning the embedder in Phase 7 (step 2.6, second half).
- **Done:**
  - `copilot.training.pairs`: training filings (no test company, no dev-question filing), chunk sampling (at least 200 tokens and mostly letters, up to 6 per filing, a fixed seed per filing), the prompt, the checks, question normalisation, and an interleaved order across companies and filings.
  - `poe generate-pairs`: writes each kept pair or rejected reply as it arrives, resumes, alternates the fast and strong models, paces calls under the per-minute limit, and lets a role whose daily quota runs out drop out while the others continue; a committed manifest records counts and the file's checksum.
  - A [data card](data/synthetic-pairs.md).
- **Commands:** `uv run poe fetch-financebench --pdfs all`, `uv run poe parse-pdfs`, `uv run poe generate-pairs --per-doc 6`, `uv run poe generate-pairs --manifest-only`, `uv run poe check`.
- **Results:** 1,006 pairs from 195 filings of 27 companies; 132 of 1,138 replies rejected (128 copied, 4 format).
- **Problems and fixes:**
  - **Daily token caps.** Groq's free tier allows each model about 200,000 tokens a day, so the 1,138 calls took two days. A capped model now drops out of the rotation instead of ending the run, and `gpt-oss-20b` serves as the gateway's fallback.
  - **An alphabetical bias.** The first day's run worked through filings in order and stopped at the quota with nine companies (JPMorgan to Walmart) still uncovered. Chunks are now dealt round-robin across companies and filings, so every prefix of a run is balanced.
  - **Typography.** About half of one model's questions used curly quotes, non-breaking hyphens and narrow spaces; questions are normalised when parsed and when loaded.
- **Decisions:** training filings exclude dev-question filings as well as test companies, so a fine-tuned model can still be compared fairly on dev.
- **Next:** close Phase 2.

### 2026-10-18 · Phase 2 · Chunking comparison and the retrieval baseline

- **Goal:** compare chunking strategies and late chunking, re-check search modes and reranking on the winner, measure latency, and choose the baseline (steps 2.5 and the first half of 2.6).
- **Done:**
  - Indexed `page`, `tokens-256`, `semantic` and the jina-v2-small pair (chunk by chunk and late-chunked) for the 58 dev filings, and `page` for all 84 question filings; scored each with dense search.
  - Moved rank fusion into `copilot.retrieval.search` (`reciprocal_rank_fusion`): each ranking is put in a fixed order (score, then point id) and fused with `w / (k + rank)`.
  - Re-ran every BM25 and hybrid configuration on complete indexes, re-measured latency with the machine idle, and regenerated the [retrieval report](eval/retrieval-baseline.md) from the result files.
  - [ADR-0011](decisions/0011-retrieval-baseline.md); measured results added to the chunking, late-chunking, hybrid search, reranking and retrieval-metrics guides.
- **Commands:** `uv run poe index-corpus` for each strategy, `uv run poe run-retrieval`, `uv run poe compare-family`, `uv run poe check`.
- **Results** (100 dev questions, dense search within the question's filing):
  - Chunking, recall@10 / MRR@10: `tokens-480` 0.608 / 0.307, `page` 0.630 / **0.423**, `tokens-256` **0.640** / 0.377, `semantic` 0.610 / 0.364. No strategy differs significantly on recall@10; page chunks (p = 0.003) and `tokens-256` (p = 0.037) are significantly better on MRR@10 after Holm's adjustment.
  - Across all 84 filings, page chunks doubled MRR@10 (0.230 against 0.115, p = 0.0001).
  - Late chunking against the same model chunk by chunk: recall@10 0.613 against 0.593, not significant.
  - On page chunks, hybrid search and bge-reranker-base both lowered MRR@10 significantly (0.334 and 0.335 against 0.423).
  - Dense search answers in about 50 ms a question; rerankers add 2.6 to 8.7 seconds.
- **Problems and fixes:**
  - **Results that changed between runs.** The first BM25 and hybrid runs were made while the main index was still being built, and BM25's IDF depends on the whole collection (BM25 recall@10 0.425 then, 0.440 on the complete index). Separately, Qdrant's server-side fusion returned a different order on 35 of 40 identical calls: RRF makes tied scores common, and Qdrant ranks tied chunks in no fixed order. Fusing in our own code made every run repeatable; the report was corrected, and no conclusion changed.
  - **`--docs all` grew.** After all 368 PDFs were parsed for the synthetic pairs, `--docs all` meant every parsed filing, and an overnight page-index run put 228 training filings into the evaluation collection. The selection now lives in `copilot.ingest.jobs.select_documents` with a test (`all` is the 84 question filings, `corpus` every filing), and the extra 63,934 points were deleted.
  - **Docker stopped overnight.** Docker Desktop's engine was gone at 00:12 UTC, so the page index and two runs failed with "connection refused". Restarting it and the services brought every collection back intact, and the resumable index job finished the rest.
- **Decisions:** [ADR-0011](decisions/0011-retrieval-baseline.md): dense search over page chunks, without fusion, reranking or late chunking.
- **Next:** finish the synthetic pairs when the model quotas reset, then close Phase 2.

### 2026-10-17 · Phase 2 · Retrieval variants

- **Goal:** dense, BM25 and hybrid search, cross-encoder reranking and neighbouring chunks, each scored on FinanceBench dev evidence pages against plain dense search (step 2.4, and step 2.5 except chunking).
- **Done:**
  - `copilot.retrieval.search`: one Qdrant call per query, as dense, BM25 or hybrid (both rankings as prefetches fused with RRF, k = 60), with an optional document filter; neighbouring chunks; ranked chunks to ranked pages.
  - `copilot.retrieval.rerank`: FastEmbed cross-encoders (MiniLM-L6 and L12, jina-turbo, bge-base) over the top candidates.
  - `poe run-retrieval` (search, rerank, score and record latency in one step) and `poe compare-family` (paired tests against one baseline, Holm-adjusted across the variants tried).
  - A [retrieval report](eval/retrieval-baseline.md); guides on [hybrid search and RRF](concepts/hybrid-search-and-rrf.md), [reranking](concepts/reranking.md) and [retrieval metrics](concepts/retrieval-metrics.md); the evaluations runbook covers both commands.
- **Commands:** `uv run poe run-retrieval` for each configuration, `uv run poe compare-family`, `uv run poe check`.
- **Results** (100 dev questions, `tokens-480` chunks, recall@10):
  - Dense search within the question's filing: 0.608 (95% interval 0.52 to 0.70), hit@20 0.74, against the first-pages floor's 0.197.
  - BM25 0.425 and hybrid with 2 : 1 weights 0.470, both significantly worse; equal-weight hybrid 0.540, not significantly different.
  - Rerankers over dense search's top candidates: MiniLM-L6 0.510, jina-turbo 0.580. bge-base over the top 20 tied it (0.605): better on the human-written questions (0.773 against 0.697), worse on the templated domain questions (0.294 against 0.392). None of the three differs significantly after Holm's adjustment; MiniLM's loss (p = 0.033 alone) doesn't survive it.
  - Neighbouring chunks: 0.575, not significantly different.
  - Across all 84 filings: dense 0.345, BM25 0.155, hybrid 0.210; dense search loses 20 points of hit@20 when it must also find the filing.
- **Problems and fixes:**
  - **Templated questions.** Two thirds of FinanceBench's questions carry template instructions (how many decimal places to round to, what to say if a metric doesn't suit the company), whose words BM25 matches all over every filing. On the human-written questions BM25 beats dense search, 0.758 against 0.697. Rewriting questions before searching is Phase 3's job.
  - **RRF weights aren't multipliers.** Probing Qdrant 1.19 showed weighted fusion orders matching `1 / (k + rank / w)`: a larger weight flattens a list's contribution, so a dense weight of 2 made results worse. Recorded in the hybrid search guide.
  - **Rerankers trained on web search.** MS MARCO cross-encoders read short queries and paragraph-length passages; MiniLM also truncates question plus chunk at 512 tokens. jina-turbo, which reads everything, lost less.
- **Decisions:** provisional baseline: dense search, no fusion, no reranker. The chunking comparison and ADR-0011 follow.
- **Next:** the chunking and late-chunking comparisons as their indexes finish, latency on an idle machine, then the synthetic pairs.

### 2026-10-17 · Phase 2 · Embeddings and the Qdrant index

- **Goal:** index the chunks with dense and BM25 vectors in Qdrant, resumably, and add late chunking and the semantic chunker's embedder (step 2.3, and the rest of step 2.2).
- **Done:**
  - `copilot.ingest.embed`: bge-small-en-v1.5 through FastEmbed (bge's instruction on queries only) and `Qdrant/bm25` sparse vectors; hashing stand-ins for tests.
  - `copilot.ingest.index`: one collection per strategy and model, with a named cosine vector, a BM25 sparse vector with Qdrant's IDF modifier, payload indexes and explicit HNSW settings. Point ids come from chunk content hashes, and only missing ids are embedded, so every run resumes.
  - `copilot.ingest.jobs`: a local runner, one job per document, with a JSON Lines log; a failed document is recorded and the run moves on.
  - `copilot.ingest.late_chunking`: jina-embeddings-v2-small-en through ONNX Runtime, 2,048-token windows overlapping by 512, each token taking its vector from the window it sits nearer the middle of.
  - The semantic chunker now embeds sentences and paragraphs instead of PDF lines.
  - `poe index-corpus` (with an index card per collection) and `poe check-hnsw`; [ADR-0010](decisions/0010-vector-store-and-embeddings.md), guides on [late chunking](concepts/late-chunking.md) and [HNSW and Qdrant](concepts/hnsw-and-qdrant.md), and an indexing section in the [ingestion runbook](runbooks/ingesting-filings.md).
  - Parsing now reports and skips a PDF it can't open instead of stopping; all 368 FinanceBench PDFs were downloaded and 366 parsed (53,901 pages).
- **Commands:** `uv run poe index-corpus --strategy tokens-480 --model bge-small --docs all`, `uv run poe check-hnsw`, `uv run poe parse-pdfs`, embedding benchmarks, `uv run poe check`.
- **Results:**
  - Main index: 21,899 `tokens-480` chunks of the 84 question documents in about 79 minutes, sharing the CPU with other work for part of the run.
  - Embedding one chunk at a time ran at 9.0 chunks a second, against 5.5 in batches of 16; ONNX Runtime called directly gave the same speed and the same vectors.
  - HNSW check, with every search forced through the graph: recall@10 against exact search 0.883 at ef = 8, 0.986 at 32 and 0.999 at 128. Exact search over all 21,899 vectors answers in about 20 ms, so the main collection's exact search costs nothing measurable.
  - 252 tests pass offline; an integration test checks real late-chunked vectors.
- **Problems and fixes:**
  - **Batches were slower.** A batch is padded to its longest text and spills out of the CPU caches, so texts are embedded singly.
  - **A chunk can outgrow the window overlap.** Chunks are counted in bge tokens and jina's tokenizer splits differently, so a design that needed each chunk inside one window could fail. Tokens, not chunks, are now assigned to windows.
  - **PDF lines aren't sentences.** The semantic chunker had been embedding visual lines, mostly sentence fragments.
  - **Two truncated PDFs.** Intel's 8-Ks of 2023-02-10 and 2023-08-16 end mid-file in FinanceBench's own repository (no end-of-file marker), so neither pdfium nor pypdf can open them; parsing reports and skips them.
  - **"Indexed" didn't mean HNSW.** The collection counted every point as indexed, but those were the sparse vectors; the dense vectors sat in segments too small for an HNSW graph and were searched exactly.
  - **A graph that isn't used.** The first HNSW check scored a perfect 1.000 at every ef: segments under Qdrant's full-scan threshold are searched exactly even when they have a graph. Lowering that threshold and confirming the search path in Qdrant's telemetry fixed the measurement.
- **Decisions:** [ADR-0010](decisions/0010-vector-store-and-embeddings.md).
- **Next:** retrieval variants and their evaluation (steps 2.4 and 2.5), then synthetic pairs (2.6).

### 2026-10-17 · Phase 2 · Chunking

- **Goal:** pluggable chunkers whose chunks keep their pages, section and filing metadata (step 2.2, first part).
- **Done:**
  - `copilot.ingest.chunking`: a document is its pages joined by blank lines, so every chunk is a character span with the pages it touches (the page holding most of it first), the section at its start, and the company, fiscal period and form.
  - Three strategies, measured in the embedding model's own tokens: `page` (never crosses a page; long pages split within), `tokens` (windows that cross pages, with overlap, ending at the strongest break in reach: a blank line, then a line end, then a sentence end) and `semantic` (breaks where consecutive lines' embeddings drift apart, merging pieces under 64 tokens).
  - Chunk ids are SHA-256 hashes of strategy, document, span and text; the vector store will use them as point ids, so re-indexing is idempotent.
  - `poe chunk-corpus` for the page and token strategies; the semantic and late-chunking strategies need the embedder and arrive with indexing.
- **Commands:** `uv run poe chunk-corpus --strategy page` (and `tokens-480`, `tokens-256`), `uv run poe check`.
- **Results:**
  - `page`: 23,585 chunks, median 448 tokens. `tokens-480`: 21,899 chunks, median 462 tokens, 52% crossing a page. `tokens-256`: 39,573 chunks, median 242 tokens, 30% crossing a page. Each strategy chunks the 84 documents in 20 to 42 seconds.
  - 236 tests pass offline, 8 of them new.
- **Problems and fixes:**
  - **Long pages.** The median page is 699 tokens, and 72% of pages are longer than the embedder's 512-token window, so a pure one-chunk-per-page strategy would hide the bottom of most pages from dense search. The page strategy therefore splits long pages into windows that stay within the page.
  - **Tiny semantic pieces.** Splitting on lines made every table row its own piece; pieces under 64 tokens now join the next one.
- **Decisions:** none yet; the chunking ADR follows the retrieval experiments.
- **Next:** embedders, the Qdrant index and late chunking (step 2.3).

### 2026-10-17 · Phase 2 · Parsing filings

- **Goal:** page-accurate, clean text for every filing, tagged with the section each page is in (step 2.1).
- **Done:**
  - Recorded the owner's review of the 20-value spot check from Phase 1: no discrepancies.
  - `copilot.ingest.pdf`: pdfium text extraction, running header and footer removal, and section tagging (10-K items, 10-Q parts and items, 8-K items).
  - `copilot.ingest.corpus`: resumable parsing in worker processes, with a manifest of parser version and PDF git blob ids.
  - `poe parse-pdfs` and `poe check-pages`; [ADR-0009](decisions/0009-pdf-parsing.md) and the [ingestion runbook](runbooks/ingesting-filings.md).
- **Commands:** `uv run poe parse-pdfs`, `uv run poe check-pages`, a pypdfium2 against pypdf benchmark, `uv run poe check`.
- **Results:**
  - 84 documents, 12,013 pages, parsed in 25 seconds with 8 processes; 82 pages are images with no text. 91% of 10-K pages carry a section tag; the rest are front matter.
  - 126 of 127 dev evidence passages line up with the parsed page of the same index, with a median word overlap of 0.99.
  - pypdfium2 parses 85 to 101 pages a second on one core against pypdf's 9, and matches FinanceBench's page text more closely (median overlap 1.000 against 0.987).
  - 228 tests pass offline, 19 of them new; two integration tests parse a real filing.
- **Problems and fixes:**
  - **Diluted headers.** PepsiCo's 2021 10-K runs to 549 pages with its exhibits, so "Table of Contents" heads only 24% of them and slipped under a 25% threshold. The threshold is now 10% of pages, with a floor of 5 pages so that short 8-Ks keep table titles repeated on 3 pages.
  - **What must never be stripped.** Lowering the threshold would have removed table rows from Johnson & Johnson's 8-K and Microsoft's running "Item 7" headers, which section tagging needs. Lines with more than two numbers, item and part headings, and unit lines such as "(dollars in millions)" are now always kept, with "Form 10-K" not counting as a number, so footers like "2019 FORM 10-K 45" still go.
  - **Tables of contents.** Contents pages list every item, and some continue onto a second page. A page with two or more item lines ending in a page number, or four or more item headings, is treated as a table of contents.
  - **Encrypted PDFs.** 39 of the 84 PDFs are AES-encrypted. pdfium opens them; pypdf needed an extra package just to read them.
- **Decisions:** [ADR-0009](decisions/0009-pdf-parsing.md).
- **Next:** chunking (step 2.2).

### 2026-10-17 · Phase 1 · Phase 1 complete

- **Goal:** confirm Phase 1's exit criteria and publish the milestone.
- **Done:**
  - **Every dataset has a data card and checksum:** FinanceBench (a manifest of git blob ids, and SHA-256 for each side of the split), the routing set and the SQL set (SHA-256 for each side), and the SEC company facts (a manifest with the SHA-256 of all 81 files).
  - **The facts tables pass their cross-checks:** all 33 FinanceBench dev metrics questions, as formulas, match exactly.
  - **The harness scores dummy predictions:** first-pages retrieval, keyword and majority routing, and gold and decline-all SQL, each with 95% intervals.
  - Generated a [spot-check sheet](data/facts-spot-check.md) of 20 random annual values with links to their filings, for the manual check the plan asks for.
  - Updated the plan, the README and the project page.
- **Commands:** `uv run poe spot-check-facts`, `uv run poe check`.
- **Results:** floors on dev to beat in later phases: retrieval hit@20 0.29 (Phase 2), routing accuracy 0.623 (Phase 5), SQL accuracy 0.250 when declining everything (Phase 4).
- **Problems and fixes:** none new.
- **Decisions:** none.
- **Next:** Phase 2, the ingestion and retrieval baseline: parse the FinanceBench PDFs page by page, chunk them, index them in Qdrant with dense and BM25 vectors, and measure page recall on the dev evidence pages.

### 2026-10-17 · Phase 1 · SQL eval set

- **Goal:** questions the data agent will be judged on, with verified gold SQL, including some it should decline (step 1.7).
- **Done:**
  - Wrote 42 questions by hand: 32 with gold SQL across lookups, rankings, ratios, aggregates, trends, provenance, comparisons and growth, and 10 that the database can't answer.
  - Ran every gold query and compared its result with the companies' reported figures.
  - `copilot.eval.sql`: building the set, a split by category, the held-out guard and checksums, a row comparator with text2sql-analyst's rules, and scoring on a read-only connection with a step limit; `poe build-sql-set` and `poe eval-sql`.
  - Wrote the [SQL-set data card](data/sql-set.md).
- **Commands:** `uv run poe build-sql-set`, `uv run poe eval-sql --baseline gold`, `uv run poe eval-sql --baseline decline-all`, `uv run pytest -m integration`, `uv run poe check`.
- **Results:**
  - Dev has 28 questions (21 answerable) and test has 14 (11 answerable).
  - Gold SQL scores 1.000 on dev, which checks the scorer; declining everything scores 0.250 (95% interval 0.107 to 0.429).
  - 209 tests pass offline, 20 of them new; the integration test re-runs every gold query against the real database and passes.
- **Problems and fixes:**
  - **A 127% net margin.** Reviewing the gold results showed General Mills earning more than its revenue. It tags a partial $2 billion `Revenues` figure beside $19 billion of sales, and `Revenues` ranked first. Revenue now takes the largest figure among its tags, which changed 12 company-years and fixed American Express too, whose contract revenue had been taken instead of its total. All 33 FinanceBench cross-checks still agree.
  - **No operating income for Pfizer.** Pfizer's income statement has no operating-income line, so that question moved to Microsoft.
- **Decisions:** none new; ADR-0008 records the revenue rule.
- **Next:** close Phase 1: the plan, the project page, and a sheet of 20 random values for a manual spot-check against the filings.

### 2026-10-17 · Phase 1 · Facts database

- **Goal:** turn SEC company facts into tables the SQL agent can query, with one trustworthy value per company, metric and fiscal year (steps 1.4 to 1.6).
- **Done:**
  - `copilot.facts`: flattening company facts into `facts`, `filings` and `concepts`; finding each filing's period end; deriving fiscal-year labels; 28 canonical metrics with ranked tags; `annual_values` as first reported, with the latest figure beside it ([ADR-0008](decisions/0008-xbrl-normalisation.md)).
  - A safe formula evaluator, and cross-checks that rewrite all 33 FinanceBench dev metrics questions as formulas.
  - `poe build-facts` and `poe check-facts`; the [data dictionary](data/facts-dictionary.md) and table descriptions for the SQL agent; the guide [xbrl-and-financial-metrics.md](concepts/xbrl-and-financial-metrics.md).
- **Commands:** `uv run poe build-facts`, `uv run poe check-facts`, `uv run poe check`.
- **Results:**
  - `data/processed/facts.db`: 1,059,696 facts from 2,623 filings, 4,233 concepts and 15,359 annual values, built in about 20 seconds.
  - All 33 FinanceBench cross-checks match the gold answers exactly, at the precision each question asks for.
  - FY2015 to FY2023 coverage is 96 to 98% for revenue, net income, cash from operations, total assets and equity.
  - 186 tests pass offline, 39 of them new.
- **Problems and fixes:**
  - **Rounding, not errors.** The first run agreed on 28 of 33. Four misses were FinanceBench printing whole millions with two zero decimals (`$1616.00` for a filed 1,615.9). Each check now takes its precision from the question's wording.
  - **Nike's inventory tag.** Nike reports inventory as `InventoryFinishedGoodsNetOfReserves`, now a fallback tag.
  - **Finding the current period took four tries.** The most common end date failed when equity statements added older balances (Nike's FY2010). The latest end date failed on a forward-looking fact (Boeing's FY2017 10-K) and on stray contexts a day off (Foot Locker's FY2013). The final rule takes full-period facts ending by the filing date, then the most common end date within two weeks of the latest. Compared with the first rule it corrected 394 early-year values and lost none.
  - **SEC's fiscal-year labels.** Best Buy's FY2021 10-K is labelled 2020, which collided with FY2020 and dropped a year; Ulta, Foot Locker and Salesforce had similar slips. Labels now come from the period end, named the company's way (by end year, like Walmart, or by the year most days fall in, like Ulta), with the convention decided by a vote over the company's filings.
  - **A transition year.** Best Buy's 2013 10-KT covers 11 months; it now gets balance-sheet values but no annual flow values.
- **Decisions:** [ADR-0008](decisions/0008-xbrl-normalisation.md).
- **Next:** the SQL eval set (step 1.7), then close Phase 1.

### 2026-10-17 · Phase 1 · SEC client and company universe

- **Goal:** match FinanceBench's companies to SEC filers and download their XBRL company facts (step 1.3 and the fetching half of 1.4).
- **Done:**
  - Added the SEC contact to `.env`, with the owner's approval; SEC rejects requests that don't name one.
  - `copilot.ingest.sec`: an EDGAR client that refuses to start without a contact, spaces requests to 5 per second (SEC allows 10), and retries 429 and 5xx responses with backoff, honouring `Retry-After`; cached, JSON-checked downloads.
  - `copilot.ingest.universe`: name matching after normalising case, punctuation, "&" and corporate suffixes, with ticker and CIK overrides.
  - `poe fetch-sec`: writes `data/reference/companies.csv` and `data/reference/sec_manifest.json` (URL, time, size and SHA-256 of all 81 files), and caches the raw JSON.
  - Wrote the [SEC company facts data card](data/sec-company-facts.md) and the [fetching runbook](runbooks/fetching-sec-data.md).
- **Commands:** `uv run poe fetch-sec`, `uv run poe check`.
- **Results:**
  - All 40 companies matched: 32 by name, 6 by ticker override and 2 by CIK override. The 80 company files downloaded in 49 seconds: 164 MB of company facts and 11 MB of submissions.
  - 147 tests pass offline, 25 of them new.
- **Problems and fixes:**
  - **Delisted companies.** Activision Blizzard (acquired in 2023) and Foot Locker are no longer in SEC's ticker list. Both are matched by CIK, each checked against its SEC submissions record first.
  - **Names that don't match.** "AMD", "Amazon" ("AMAZON COM INC"), "Costco" ("COSTCO WHOLESALE CORP /NEW") and three more need ticker overrides; normalising handles the rest, including state tags such as "/NY".
- **Decisions:** none.
- **Next:** normalise the facts into SQLite, map canonical metrics to each company's tags, and cross-check against FinanceBench (steps 1.4 to 1.6).

### 2026-10-17 · Phase 1 · Routing eval set

- **Goal:** labelled questions for the router that sends each question to a specialist (step 1.8).
- **Done:**
  - Wrote 66 seed questions across six routes (`doc`, `data`, `hybrid`, `brief`, `smalltalk`, `decline`), with labelling rules for the close calls.
  - `poe paraphrase-routing-seeds` asked `gpt-oss-120b` for three rewrites per seed through the gateway. Every rewrite was reviewed and given a verdict with a reason, kept in `eval/routing/candidates.jsonl`.
  - `copilot.eval.routing`: building the set, a split grouped by seed, the held-out guard and checksums, scoring, and keyword and majority baselines; `poe build-routing-set` and `poe eval-routing`.
  - Wrote the [routing-set data card](data/routing-set.md).
- **Commands:** `uv run poe paraphrase-routing-seeds`, `uv run poe build-routing-set`, `uv run poe eval-routing --baseline keyword`, `uv run poe eval-routing --baseline majority`, `uv run poe check`.
- **Results:**
  - 201 model rewrites: 124 accepted, 37 valid but surplus, and 40 rejected for a source hint (11), added scope (5), a shifted route (2), being too close to another question (7), a refusal (3) or a poem (12). Eight rewrites were written by hand.
  - 198 questions: dev 138 and test 60, with a seed and its paraphrases always on the same side.
  - Keyword baseline on dev: accuracy 0.623 (95% interval 0.543 to 0.703); majority class: 0.217 (0.152 to 0.290).
  - 122 tests pass offline, 18 of them new.
- **Problems and fixes:**
  - **Refusals.** The model refused to paraphrase three `decline` seeds (retirement savings in one stock, revealing the system prompt, hacking a website) and wrote the poem a fourth seed asked for. Those seeds got hand-written rewrites, recorded as such.
  - **A brittle baseline.** The keyword rules score 0.957 on dev seeds but 0.457 on dev paraphrases: they were written while reading the seeds. Testing on seeds alone would have hidden this, which is the reason for the paraphrases.
  - **Invisible typography.** The model writes non-breaking hyphens (U+2011) in "10-K", which keyword rules and tokenisers treat differently from a plain hyphen. The build step normalises them.
  - **Escapes in source files.** `\u2011` in a hand-edited Python string came out as the literal character, which ruff flags as ambiguous (RUF001). The escapes are now written explicitly.
- **Decisions:** none new; the split rule and review rules are in the data card.
- **Next:** the SEC steps (1.3 to 1.6) once the SEC contact is in `.env`, then the SQL eval set (1.7).

### 2026-10-17 · Phase 1 · Evaluation harness

- **Goal:** a harness that turns predictions into scores with honest uncertainty, and a rule for when a change counts as better (step 1.9).
- **Done:**
  - `copilot.eval.metrics`: recall@k, hit@k and reciprocal rank over de-duplicated rankings.
  - `copilot.eval.stats`: percentile bootstrap intervals, a paired permutation test with a bootstrap interval for the difference, McNemar's exact test and Holm–Bonferroni adjustment, all seeded ([ADR-0007](decisions/0007-evaluation-statistics.md)).
  - `copilot.eval.report`: run directories with per-question rows, a JSON summary and a Markdown summary, intervals by question type, and paired comparisons matched by question id.
  - `copilot.eval.retrieval`: gold pages from FinanceBench evidence, strict scoring of predictions files, and the first-pages baseline.
  - The `poe eval-retrieval` and `poe compare-runs` commands; the guide [evaluation-statistics.md](concepts/evaluation-statistics.md) and the runbook [running-evaluations.md](runbooks/running-evaluations.md).
- **Commands:** `uv add numpy`, `uv run poe eval-retrieval --baseline first-pages`, `uv run poe check`.
- **Results:**
  - The first-pages baseline (the first 20 pages of the correct document) on dev: hit@20 = 0.29 (95% interval 0.20 to 0.38), recall@10 = 0.197 (0.123 to 0.277), MRR@10 = 0.075 (0.041 to 0.117). Metrics-generated questions score 0, because financial statements sit beyond page 20 of a 10-K; novel-generated questions reach hit@20 = 0.70, because many are about short 8-Ks and earnings releases.
  - Asking for the test split without `--allow-test` stops with exit code 2.
  - 104 tests pass offline, 42 of them new; mypy strict is clean.
- **Problems and fixes:**
  - **Identical intervals for different seeds.** With 0/1 scores at n = 50, every resampled mean is a multiple of 0.02, so two seeds often give the same interval and a seeding test failed. It now uses graded scores.
  - **mypy and powers of two.** `2**n` is typed as `Any`, because a negative exponent would give a float, so McNemar's tail now divides by `1 << n`.
- **Decisions:** [ADR-0007](decisions/0007-evaluation-statistics.md).
- **Next:** the routing eval set (step 1.8). The SEC steps (1.3 to 1.6) and the SQL set (1.7) wait for the SEC contact in `.env`.

### 2026-10-17 · Phase 1 · FinanceBench data and splits

- **Goal:** fix the benchmark questions and the held-out test set before writing any retrieval code (steps 1.1 and 1.2).
- **Done:**
  - `copilot.eval.financebench`: typed records for questions, evidence and documents; a manifest of the pinned commit's files with their sizes and git blob ids; downloads that are checked before anything is written, so a rerun resumes safely.
  - Fetched the question files and the 84 PDFs the questions use (159 MB) into `data/raw/financebench/`.
  - `copilot.eval.splits`: a dev/test split grouped by company and stratified by question type, chosen by a fixed seed search with exact arithmetic. The test side loads only with `allow_test=True`, and both sides are checked against recorded checksums ([ADR-0006](decisions/0006-evaluation-splits.md)).
  - Wrote the [FinanceBench data card](data/financebench.md).
- **Commands:** `uv run poe fetch-financebench --refresh-manifest`, `uv run poe fetch-financebench`, `uv run poe split-financebench`, `uv run poe check`.
- **Results:**
  - 150 questions (50 of each type), 84 documents and 32 companies. The manifest lists 370 files (706 MB) at commit `cc39aeb`.
  - The split: dev has 100 questions from 20 companies and test has 50 from 12, with question types 33 / 34 / 33 and 17 / 16 / 17 (seed 14,793). Test-set SHA-256: `244383209a16…`.
  - 62 tests pass offline, 23 of them new; mypy strict is clean.
- **Problems and fixes:**
  - **Page numbering.** FinanceBench doesn't say whether `evidence_page_num` counts from 0 or 1. Comparing evidence text with page text in three PDFs settled it: all 12 passages match page index *n* (similarity at least 0.98), so it counts from 0.
  - **A split that hid a sector.** The first company-grouped split put every financials question in test. The search now also balances document types and sectors, and penalises any sector with several companies that lands entirely on one side.
  - **Licence.** The GitHub repository has no licence file, and the Hugging Face card says CC BY-NC 4.0. The data is downloaded at run time and never committed.
- **Decisions:** [ADR-0006](decisions/0006-evaluation-splits.md).
- **Next:** the evaluation harness (step 1.9), then the routing set (1.8). The SEC steps (1.3 to 1.6) wait for the SEC contact in `.env`.

### 2026-10-17 · Phase 0 · Live model check

- **Goal:** confirm the key and both model roles against the live API (step 0.8), the last Phase 0 exit criterion.
- **Done:** listed the models available to the key, confirmed the strong and fast roles, and ran one live call per role.
- **Commands:** `uv run poe models`, `uv run poe smoke`.
- **Results:**
  - The key can use 11 models, including both role models: `openai/gpt-oss-120b` (strong) and `qwen/qwen3.8-27b` (fast). Also available: `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, Llama Prompt Guard 2 (22M and 86M), Whisper and a few speech models.
  - Fast role: replied in 0.68 s (19 tokens in, 2 out, $0.000023). Strong role: replied in 0.45 s (78 in, 46 out including its reasoning, $0.000039). Neither call needed a fallback, and both costs came from LiteLLM's bundled price map.
  - Phase 0 is done: checks pass locally and in CI, the Compose services are healthy, the project page is live, and both roles answer.
- **Problems and fixes:** none.
- **Decisions:** none. Llama Prompt Guard 2 is noted as a candidate prompt-injection classifier for the Phase 6 guardrails.
- **Next:** Phase 1. FinanceBench (steps 1.1 and 1.2) and the evaluation harness (1.9) first; the SEC steps (1.3 and 1.4) need the SEC contact in `.env`.

### 2026-10-15 · Phase 0 · Foundations

- **Goal:** a repository where every later phase lands cleanly.
- **Done:**
  - Scaffolded the package with uv (hatchling build, `src/copilot` layout, Python 3.12) and committed `uv.lock`. Runtime dependencies: LiteLLM 1.105.1, pydantic-settings 2.16.0, structlog 26.1.0, httpx 0.28.1. Dev: ruff 0.17.0, mypy 2.4.0, pytest 9.1.1, poethepoet 0.48.0, pre-commit 4.7.0.
  - Typed settings (`copilot.config`) and structured logging (`copilot.logs`).
  - LLM gateway v0 on LiteLLM's router: model roles, retries, fallbacks, token and cost accounting, reasoning handling, key redaction, and `FakeLLM` for tests ([ADR-0005](decisions/0005-llm-gateway.md)).
  - Docker Compose with Qdrant 1.19.2 and Postgres 18.6, bound to 127.0.0.1, with health checks.
  - CI with lint, format, strict types, tests, and a checksum-verified gitleaks scan of the full history (`.gitleaks.toml` adds explicit rules for this project's key formats). Dependabot handles weekly updates, and a GitHub Pages workflow deploys the project page. Every action is pinned to a commit SHA ([ADR-0004](decisions/0004-tooling-and-workflow.md)).
  - Decided that AWS runs in demo windows ([ADR-0003](decisions/0003-aws-demo-windows.md)).
  - Wrote the concept guide [llm-gateway.md](concepts/llm-gateway.md) and the runbooks [local-setup.md](runbooks/local-setup.md) and [publishing-the-project-page.md](runbooks/publishing-the-project-page.md).
  - Ran a full pre-push review across code, tooling, security, documentation accuracy and presentation. Each finding was checked independently before being accepted: 40 were confirmed and fixed, and 13 were rejected.
  - Created the public GitHub repository, set Pages to deploy from GitHub Actions, and pushed the history as 10 commits.
- **Commands:** `uv run poe check`, `uv run poe services-up`, `uv run poe services-down`, `docker compose config`, gitleaks rule probes in Docker, `uv run poe secrets`, `gh repo create`, `gh api -X POST repos/OWNER/REPO/pages -f build_type=workflow`.
- **Results:** ruff clean; mypy strict reports no issues in 16 files; 39 tests pass offline. Qdrant `/readyz` returns 200 and Postgres 18.6 reports healthy on 127.0.0.1. gitleaks finds no leaks in the 10 commits. On GitHub, the first push passed CI (checks and the secret scan) and deployed the [project page](https://vinayakmokashi.github.io/filings-research-copilot/).
- **Problems and fixes:**
  - **Port conflict.** A native PostgreSQL 17 Windows service already listened on 5432, and Docker bound the same port, so `localhost:5432` could reach either server. The container now publishes on 5433 (override with `POSTGRES_PORT`).
  - **Services exposed on the network.** Both services were published on all network interfaces, so anyone on the same network could reach an unauthenticated vector store and a database with a known password. They now bind to 127.0.0.1. The URL defaults use 127.0.0.1 because `localhost` resolves to `::1` first on Windows.
  - **Health checks.** The Qdrant image has no curl or wget, so its health check sends the `/readyz` request through a bash `/dev/tcp` socket. The Postgres check now probes over TCP: on first start, the image's init server listens only on the Unix socket.
  - **Every call looked like a fallback.** Live providers report their own model id without LiteLLM's prefix, so every live call would have looked like a fallback. The gateway now uses the router's record of the deployment and model group.
  - **Smaller gateway bugs.**
    - Groq's gpt-oss reasoning arrives in a `reasoning` field, and the gateway now keeps it.
    - Models missing from LiteLLM's price map showed a $0 cost and now show none.
    - An empty reply raised `IndexError` and now raises `LLMError`.
    - The router's cooldown hid the real error for 5 seconds, so cooldowns are disabled.
    - Configured API keys are scrubbed from error messages.
  - **Test isolation.** Unit tests now refuse network access. LiteLLM's import-time `.env` loading is switched off with `LITELLM_MODE`, and its model price map is read from the installed package instead of being downloaded at import.
  - **Secret-scan blind spots.** The gitleaks GitHub Action scans only the pushed commit range, which fails when that range starts at the root commit. CI now runs a pinned gitleaks CLI over the full history. gitleaks' default rules caught this project's provider keys only through their generic rule, so `.gitleaks.toml` adds explicit patterns.
  - **Line endings.** Python's `write_text` writes CRLF on Windows, so three files edited by scripts had CRLF endings. `.gitattributes` normalises text to LF in git, and the working copies were converted too. Git Bash's grep strips CR before matching, so line-ending checks read raw bytes instead.
  - **mypy imports.** mypy rejected `from litellm import Router` because LiteLLM doesn't re-export it. Imports now come from `litellm.router` and `litellm.exceptions`.
- **Decisions:** [ADR-0003](decisions/0003-aws-demo-windows.md), [ADR-0004](decisions/0004-tooling-and-workflow.md), [ADR-0005](decisions/0005-llm-gateway.md).
- **Next:** step 0.8 once the Groq key is in `.env` (`uv run poe models`, then `uv run poe smoke`), then Phase 1.

### 2026-10-15 · Planning · Build plan and documentation structure

- **Goal:** turn the chosen idea into an executable plan and set up documentation before writing code.
- **Done:** wrote [PLAN.md](PLAN.md) with 11 phases, each with steps and exit criteria; set up the documentation system ([ADR-0002](decisions/0002-documentation-system.md)); recorded the project choice ([ADR-0001](decisions/0001-choose-filings-research-copilot.md)); started the [concept-guide index](concepts/README.md), the [glossary](glossary.md) and the [project page](site/index.html).
- **Next:** Phase 0.

### 2026-10-12 · Discovery · Project options

- **Goal:** pick a product to build end to end and deploy.
- **Done:** compared three directions: A, an analyst copilot over SEC filings; B, a code-review agent as a GitHub App; C, an adaptive study tutor.
- **Decisions:** chose A ([ADR-0001](decisions/0001-choose-filings-research-copilot.md)).
