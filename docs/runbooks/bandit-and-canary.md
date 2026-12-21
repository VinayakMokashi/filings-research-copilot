# The answer bandit and the canary

How the online answer bandit and the canary that feeds it are switched on and off, watched, and reported on ([ADR-0036](../decisions/0036-bandit-online.md), [guide](../concepts/bandit-routing.md)), and how preference pairs are exported ([ADR-0035](../decisions/0035-preference-pairs.md), [guide](../concepts/preference-data.md)). Since 21 December 2026 the bandit is off, and the canary asks once a week, on Mondays, as the live service's end-to-end check ([ADR-0039](../decisions/0039-maintenance-mode.md)).

## What runs

| Part | Where | What it does |
|---|---|---|
| The bandit | The API, when `FRC_BANDIT_DAILY_USD` is above 0 (Terraform's `bandit_daily_usd`: 0.25 from 14 November to 21 December 2026, 0 since) | Chooses the doc agent's answer arm on Cerebras: a coin flip between the fixed arm and ε-greedy. It logs each answer an arm writes, judges a sample, and learns from the judge and from thumbs |
| Its cap | Firestore `quotas/<day>.bandit_usd` | The arms' and the judge's calls, at most $0.25 a UTC day. At the cap, answers take the fixed path on Groq |
| Its state | Firestore `bandit/answer-arms` | Each arm's count of rewards and their sum |
| Its log | Firestore `bandit-answers/<request id>` | The arm, the group (`policy`, `control`, `retry`), canary or visitor, the cost, and the rewards (`judge`, `thumbs`) |
| The canary | `.github/workflows/canary.yml`, on Mondays at 04:17 UTC (09:47 IST), with backup slots at 08:17 and 12:17 UTC (every day until 21 December 2026), as `github-canary` | Ten of the routing set's 30 dev questions on the doc route a run (twenty on the weekdays of 16 to 20 November, for the one-week comparison), in turn, through the live API; metrics to `eval-history` (`canary/`). The first slot to run asks; a later one finds the day kept and stops |

## Switch the bandit on or off

The cap is a Terraform variable in `infra/terraform/envs/prod/variables.tf`.

1. Set `bandit_daily_usd` (0 is off) in a pull request, merge it, and apply prod from a clean worktree of `origin/main`: plan right before the apply, with no CI or Deploy run in progress and no service pinned ([deploy runbook](deploy.md#4-apply-the-environment)). The API gets a new revision on the same image.
2. The canary no longer follows it. Until 21 December 2026 it ran only while the bandit was on; since then it asks once a week without the bandit, as the live service's check, by the owner's approval ([ADR-0039](../decisions/0039-maintenance-mode.md)). With the bandit on again it feeds it as before; for daily rewards, put back the daily cron lines (`17 4 * * *`, `17 8 * * *`, `17 12 * * *`). To stop the canary, `gh workflow disable canary.yml`: the keepalive, which keeps the scheduled workflows on past GitHub's 60 days, leaves a workflow turned off by hand as it is ([nightly runbook](nightly-eval.md#when-github-turns-the-schedules-off)).

The arms' statistics stay in Firestore, so a bandit switched on again starts from what it learned.

## Run a canary trial

A trial asks fewer than ten questions and keeps nothing:

```bash
gh workflow run canary.yml -f questions=2
gh run watch "$(gh run list --workflow canary.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
```

The job summary has a row per question: route, arm, group, answered, judged, faithful and seconds. A trial spends like any canary question: inside the bandit's cap while the bandit is on, and otherwise only through the paid fallback, when Groq refuses a call. It also counts against the canary's twenty questions a day (UTC), which the day's ten leave room for. (On the days of twenty, 16 to 20 November, a trial would have left the day's last questions an HTTP 429.)

On the laptop, against a local API (`poe api` on port 8010): `uv run poe canary --api-url http://127.0.0.1:8010 --per-day 2 --out dist/canary`.

## Watch it

- **The day's spend:** `quotas/<day>.bandit_usd` in the Firestore console, or the API's logs: `gcloud logging read 'jsonPayload.event="llm.spend"' --format="value(jsonPayload.label,jsonPayload.cost_usd)"` with the `frc` configuration.
- **What it has learned:** `bandit/answer-arms` in the Firestore console: `count_<arm>` and `sum_<arm>` (arms with `-` written as `_`).
- **The canary's days:** `canary/history.jsonl` on the `eval-history` branch, a line for each day it asked: every day until 21 December 2026, and Mondays since. `curl -s https://raw.githubusercontent.com/VinayakMokashi/filings-research-copilot/eval-history/canary/history.jsonl`. A day keeps `api_commit`, the commit the live API ran, read from its `/health` after the questions, beside `commit`, the checkout that asked. The days to 3 December 2026 have `commit` alone, which says nothing about the code that answered.

## A Monday with no canary

GitHub may start a scheduled run hours late or drop it, as it dropped the first day's (15 November), so the canary has three slots. If a Monday still has no line by the evening, ask it by hand before midnight UTC (05:30 IST on Tuesday), when the canary's day ends:

```bash
gh workflow run canary.yml
```

Without a number it asks the day's ten. (On the weekdays of 16 to 20 November it asked twenty, for the one-week comparison.) The job "Choose the day" reads `canary/history.jsonl` first. A full run, scheduled or by hand, stops at a day already kept, so a day is never asked twice; a trial always asks, and keeps nothing. Identity federation lets only `main` call the API, so a run from another branch fails at its sign-in.

A day is a date in UTC, like the API's daily quotas. The canary asks as the visitor `canary`, which the API allows twenty questions a day from midnight UTC (`FRC_API_DAILY_QUESTIONS`): twice the day's ten. The quotas accept that exact id, shorter than any other a client may send, so the canary's quota is its own; until 3 December 2026 they didn't, and the canary was counted by the address it called from. A slot that GitHub starts hours late still asks for its own date.

## When the canary fails

An issue labelled `canary-failure` lists the questions whose requests failed and the error: an HTTP status, an `error` event, or no answer. A busy API (a visitor's question was running) is noted and doesn't fail the day.

1. **Is the service up?** `uv run --no-sync python ../private/tools/check_live.py`, or the deploy runbook's checks.
2. **Read the API's logs** around the run's time for `api.ask_failed`, `api.run_failed`, `api.out_of_time`, `llm.error` or `bandit.arm_failed`. `api.ask_failed` and `api.run_failed` carry the traceback; `api.out_of_time` marks a request stopped 280 s after it arrived; `llm.error` says which role failed, and whether it was a spent quota (`rate_limited`) or a reply the provider refused as invalid JSON (`invalid_reply`). Some failures don't fail a request, and are logged only: an answer that couldn't be kept for a rating (`api.keep_failed`) or stored for the next asker (`api.store_failed`), a question that couldn't be given back to the quotas (`api.refund_failed`), and a stopped run that didn't close cleanly (`api.run_close_failed`).
3. **Run a trial** once the cause is fixed, then close the issue with the cause.

The first failure (#122, 15 November) was a model's slip, not an outage: Groq refused the answer check's reply as invalid JSON, and the whole answer failed. Since #123 the API lets such an answer out unchecked instead.

The second (#126, 16 November) was the canary's own quota. GitHub started 15 November's last slot at 18:48 UTC, after midnight IST, and the canary then took its day from the IST date. So it asked 16 November's twenty questions on 15 November's quota, which eleven questions had already used; the last eleven got HTTP 429 before any model call. Since #127 the day is the date in UTC. An HTTP 429 from the API itself means a daily quota is used up: the canary's twenty, or everyone's 200. A 429 without the API's reason in its body came from in front of the API, such as Cloud Run turning a request away while the service is full, and means busy.

## The comparison's report

The comparison covered the canary's days from 15 to 22 November, a week since [ADR-0036's amendment](../decisions/0036-bandit-online.md#amendment-15-november-a-week-instead-of-two), and was run on 23 November (`--until` is the first day left out):

```bash
CLOUDSDK_ACTIVE_CONFIG_NAME=frc uv run poe bandit-report --since 2026-11-15 --until 2026-11-23 --name one-week
```

It reads the log as the owner, keeps a copy under `data/processed/bandit/`, and writes `eval/results/bandit-online/one-week/summary.json`: each group's answers and arms, the mean reward of each kind with intervals, the policy's difference from the control with a permutation test, and the decision by ADR-0036's rule. The [report](../eval/bandit-online.md) is written from it. The rule kept the bandit on, and the canary went back to ten questions a day.

The control group stays, so a later window can be compared the same way: run the report with other dates and a new `--name`. The decision stands on the one-week window; a later one informs, unless the owner sets a new rule first.

## Export preference pairs

```bash
CLOUDSDK_ACTIVE_CONFIG_NAME=frc uv run poe export-preferences
uv run poe export-preferences --from data/processed/preferences/firestore --runs copilot-v2
```

The first reads the deployment's ratings and picks as the owner and keeps a copy; the second reads that copy and adds local runs' validator pairs. Both write `data/processed/preferences/pairs.jsonl` and `pairs-meta.jsonl` ([data card](../data/preference-pairs.md)). Nothing they write is committed.

## Costs

The bandit's calls and its judge's are billed by Cerebras, at most $0.25 a day; from 15 to 22 November the canary's days cost it $0.053 and $0.065 at ten questions, and $0.108 to $0.129 at twenty. The canary's answers also draw on the paid fallback, when Groq's per-minute limit refuses a call: $0.013 to $0.059 a day in that week. The nightly evaluation and the paid fallback spend from the same key under their own caps, so Cerebras's own console shows all three together.

Since 21 December 2026 the bandit spends nothing and the evaluation runs only by hand; the weekly canary's answers draw on the paid fallback alone, a few cents a week.
