# The nightly evaluation

How the copilot is evaluated, how to run a night by hand, and what to do when one fails or finds a regression ([ADR-0034](../decisions/0034-nightly-evaluation.md), [guide](../concepts/online-evaluation.md)). From 12 to 25 November the evaluation ran every night; from Phase 10's close to 20 December 2026 it ran every Sunday, always as a full run ([ADR-0034's amendment](../decisions/0034-nightly-evaluation.md#amendment-25-november-a-full-run-every-sunday-after-phase-10)). Since 21 December it runs by hand only ([ADR-0039](../decisions/0039-maintenance-mode.md)).

## What runs

| | A full run, by hand (every Sunday until 20 December 2026) | A slice, by hand |
|---|---|---|
| When | When asked (`set: full`); until 20 December, 20:30 UTC on Saturdays, 02:00 IST on Sundays | When asked (`set: slice`) |
| FinanceBench dev | All 100 questions | The 32-question slice in `eval/nightly/slice.json` |
| Routing and SQL sets | Their dev splits: 138 and 28 questions | The same |
| Cap | $1.20 | $0.40 |
| Waiting | Up to 3 hours in all, for a model that stopped a step | The same |

The workflow is `.github/workflows/nightly.yml`. Its name and the history's file names still say "nightly", from the two weeks it ran every night.

- **When it really starts.** GitHub may start a scheduled run late when its runners are busy: the first three nights started 4.5 to 5.5 hours after 20:30 UTC. Since 3 December 2026 a scheduled run is always the week's full run, dated to that week's Sunday in IST (`scripts/plan_night.py`), however late it starts; until then the set and the date were read from the day it started, so a start up to about 22 hours late still ran the right set under the right date.

- **Access:** it acts as the `github-eval` account, through workload identity federation, from `main` only. Only the evaluation's job may ask for the token.
- **Data:** it reads the data bundle named in `infra/data-bundle.json` (cached in Actions by that name) and FinanceBench's question files.
- **Results:** it pushes the night's metrics to the `eval-history` branch, and its job summary shows them with each step's spend. The history's checkout keeps no credentials while the project's code runs; the job's token goes to the push alone.

## Run a trial

A trial runs every step under a small cap and keeps nothing, so it tests the pipeline for a few cents:

```bash
gh workflow run nightly.yml -f set=slice -f budget=0.02
gh run watch "$(gh run list --workflow nightly.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
```

A trial's cap must be above 0 and at most the set's. Its steps stop at their shares of it, so the night ends partial: that is expected.

## Run a night on the laptop

A night must start from an empty cache, or earlier replies replay for free and it measures nothing. So it runs from a fresh data folder holding only what a CI runner has:

```bash
mkdir -p dist/nightly-data/raw/financebench
tar -xzf dist/api-data.tar.gz -C dist/nightly-data      # the bundle in infra/data-bundle.json
cp -r data/raw/financebench/data dist/nightly-data/raw/financebench/

export FRC_DATA_DIR=dist/nightly-data
export FRC_LLM_STRONG_MODEL=cerebras/gpt-oss-120b FRC_LLM_FAST_MODEL=cerebras/qwen-3.8-27b FRC_LLM_SMALL_MODEL=cerebras/gpt-oss-120b
export FRC_LLM_TOKENS_PER_MINUTE=25000 HF_HUB_OFFLINE=1
export FRC_QDRANT_URL=... FRC_QDRANT_API_KEY=...       # Qdrant Cloud, the read-only key
uv run poe nightly-eval --set slice --budget 0.40 --out dist/nightly/<date>-slice
```

- **Output.** It writes `night.json`, `history.json`, the ledger and each step's log under `--out`. A night run by hand records `runner: local`.
- **Resuming.** Run the same command again, and each step skips the questions it has done.
- **One at a time.** Never start a second copy while one runs: both would write the same files.

## Read the history

The `eval-history` branch holds:

| File | Contents |
|---|---|
| `nightly/history.jsonl` | One line a night: the set, the commit, the models, the judge and the faithfulness check that graded it (`instruments`), the cost by model, the summary with intervals, the tests and the verdict |
| `nightly/runs/<date>-<set>.json` | The same, with the per-question scores |
| `nightly/latest-full.json` | The last complete full run, which the next nights are tested against |

The project page draws the trend from `history.jsonl`. A partial night (cut short by its cap, or with a failed step) shows as a hollow point and draws no verdict.

- **Correct, like for like.** Correct is tested only against a baseline the same judge graded. The baseline of 29 November predates the `instruments` record, so the full night of 6 December draws no verdict on correct and, when complete, becomes the first baseline with it.
- **The judge's failures.** A verdict the judge failed to give (a reply it couldn't read, or cut off) is kept as `judge_error` and left out of correct; the summary counts them (`judge_errors`).
- **Faithful.** The share counts every answer the doc agent or the hybrid wrote, those the data agent handed on to the doc agent included. The nights to 29 November counted the doc and hybrid routes only, reading about 0.01 to 0.02 low on 14 of the 16 nights; they aren't re-scored. The faithfulness check is prompt 2 from the night of 6 December.
- **Unchecked answers.** Since 7 December 2026 a cited answer whose check's reply couldn't be read goes on unchecked, as in the API, instead of stopping the run; the summary counts them (`unchecked`; the job summary says "not recorded" for older nights), and each question's row in `runs/<date>-<set>.json` says whether its answer was. The run of 6 December, the baseline, had none. If a night counts more than one or two, replay those questions on the laptop with the night's models and look at the check's replies before changing anything.

## Drift

Each night's line in `history.jsonl` carries its drift checks ([ADR-0037](../decisions/0037-drift-checks.md)): retrieval similarity and refusals, the first three nights that recorded each against the last three. The canary's days carry latency and similarity the same way. A drift is reported, not alarmed.

- **Look by hand**, with any window: `uv run poe drift-check` (reads the branch from git) or `uv run poe drift-check --window 5`.
- **When similarity drifts,** something moved under the search: compare `infra/data-bundle.json` and the index card between the reference nights' commits and the recent ones, and check the collection in Qdrant Cloud.
- **After a deliberate change** (a new collection, a re-index), the old reference reads as drift ever after. Note the date in the build log; the checks show the step at that date.

## When an issue says "regression"

The issue lists each tested metric: the baseline, the night, the difference and its Holm-adjusted p-value.

1. **Find what changed** since the baseline. Compare the night's `commit` with the baseline's, the models (`models` in the night's file), and `infra/data-bundle.json`.
2. **Look at the questions.** Open both nights' files from `eval-history` and list the ids that went from 1 to 0.
3. **Decide.**
   - If a merged change caused it, fix or revert it.
   - If a provider did, compare the replies' lengths and settings, as ADR-0024's check did.
   - If it was chance, say so on the issue.
4. **Close the issue** with the cause. The next regression opens a new one.

## When a night fails

- **Which step.** The job summary lists each step's exit code and spend. A failed step's line names the class of the exception that ended its last attempt, whatever it is called (`decimal.InvalidOperation`, say), never its message: its log stays on the runner, since it could quote a question. Since 7 December 2026, when a model call stopped the step, the "Why it failed" column also names that call's model and the class of the provider's error (`model` and `error_type` in the night's record), each kept only when it reads as a plain model id or class name.
- **A model stopped a step** (exit 75). Every step stops this way when a model call fails (a spent quota, an outage), the judge's, the faithfulness check's and the SQL set's included, and carries on where it stopped when run again. The step ran again every ten minutes until the night had waited three hours; each rerun's own time counts against the three hours too, so a night whose quota stays spent stops waiting in time to be kept as partial. The summary's "Run again" column counts the reruns.
  - The error reads "a model's quota stayed spent" (until 6 December 2026, most likely Groq's free quota for the small model) or "a model call kept failing", from the last attempt's output. The second is an outage, or a call that fails because of what it is sent: the night's disk cache replays every call before it, so such a call fails on every attempt ([6 December](../eval/nightly.md#a-second-full-night-cut-short-6-december)). Since 7 December 2026 the error's class tells them apart: `InternalServerError`, `ServiceUnavailableError`, `APIConnectionError` or `Timeout` is an outage or a network fault, `BadRequestError` a call the provider refused for what it was sent, such as a reply that isn't the JSON the call asked for, and `LLMError` with no model a reply the copilot couldn't use, such as one with no choices.
  - The night is partial and draws no verdict. Nothing needs doing unless it repeats.
  - A rerun the same day meets the same quota.
- **Reproduce it** on the laptop with the same commit (above), where the step's log is at hand.
- **Run it again** with `gh run rerun <id>`: a re-run of a scheduled run is still that week's full run, dated to its Sunday (IST), and its line replaces the one an earlier attempt kept. The night's metrics are pushed only after the run ends.

## When GitHub turns the schedules off

GitHub turns off a public repository's scheduled workflows after 60 days without activity in it ([GitHub's docs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)), and it doesn't say whether the canary's own pushes to `eval-history` count. So `keepalive.yml` ("Keep the schedules on") enables each scheduled workflow again through the API on the 1st and the 15th of each month, which starts the 60 days again: the canary and itself. The evaluation has had no schedule since 21 December 2026, so it isn't on the list.

- **What it enables:** the workflows that are on, and those GitHub turned off for inactivity. A workflow turned off by hand (`gh workflow disable`) stays off.
- **Check:** `gh workflow list --all` shows each workflow's state; `disabled_inactivity` means GitHub turned it off.
- **Turn them on again:** `gh workflow run keepalive.yml`, or `gh workflow enable` with the file's name.
- **A new scheduled workflow** goes in the keepalive's `SCHEDULED` list; `tests/test_workflows.py` fails until it does.

## Change it

- **The slice:** `uv run poe nightly-slice --size N`, then commit `eval/nightly/slice.json`. Comparisons with the last full run still hold, since every slice question is a dev question.
- **The steps' shares:** `copilot.eval.nightly.steps` (55%, 62%, 70%, 82% and 100% of the cap since 7 December 2026). A step's room is what the steps before it leave, so check each later step's room against its highest cost in recent nights first ([report](../eval/nightly.md#more-room-for-the-answers-7-december)).
- **The caps** were set by the owner (ADR-0034). Raising one needs the owner's yes; when a night costs more than its cap, shrink the slice instead.
- **The schedule** ended on 21 December 2026 ([ADR-0039](../decisions/0039-maintenance-mode.md)). To bring it back, put the cron line that the workflow's comment gives under `on:`, add `nightly.yml` to the keepalive's `SCHEDULED` list, and change `tests/test_workflows.py`, which checks that it has none.

## Costs

- **Each night's cost** is in its file (`spent_usd`, and `spent_by_model`). Groq's free calls (the small role's, until 6 December 2026) count at list price there.
- **The page** shows the month's Cerebras spend.
- **Cerebras's own console** has the bill. The nightly run, the bandit and the paid fallback all spend from the same key, so its total covers all three.
