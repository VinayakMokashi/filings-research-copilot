# ADR-0034: Evaluate the copilot every night in GitHub Actions, on Cerebras, within a hard cap

- **Status:** Accepted
- **Date:** 2026-11-11
- **Phase:** 9

## Context

Every quality number so far comes from a run made once, when a phase changed the copilot. The deployment has been live since 2 November, and its answers can get worse with nothing in this repository changing: a provider can update a model or its defaults (ADR-0024 found one such default), Qdrant Cloud's collection can change, and a merged change can regress a route that its own PR didn't measure. Phase 9 asks for a nightly evaluation with regression alerts and a trend chart.

The constraints:

- **Cost.** A copilot answer costs about $0.005 on Cerebras (copilot v2's dev run), and its judges add about a fifth to that. Groq's free tier allows about 200,000 tokens a day for each model, which a 100-question run uses up, and its quota is what visitors' answers run on.
- **The licence.** FinanceBench is CC BY-NC 4.0, so its questions, its answers and the copilot's answers to them are never published. The repository and its Actions artifacts are public.
- **No keys.** Deploys already reach Google Cloud through workload identity federation, limited to this repository's `main` (ADR-0032).

## Options considered

| Option | Pros | Cons |
|---|---|---|
| **GitHub Actions on a schedule** | Free minutes for a public repository; keyless through the existing identity pool; the same commit as `main` | The data bundle and the questions must be fetched each night; a run is limited to six hours |
| The laptop, on a schedule | The data and the caches are already there | Not always on; a CPU-only machine that also runs other work |
| A Cloud Run job | Next to the deployment | New compute to pay for, and a second image to build |
| Only during demo windows | Nothing new runs | Too rare to show a trend |
| Groq's free tier as the provider | Free | Shares the visitors' daily quota; a 100-question run took three days in Phase 3 |
| **Cerebras, in Phase 7's evaluation setup** | Hours, not days; the same instrument as copilot v2's dev results (0.65 correct); the visitors' quota stays theirs | Paid, outside Google's budget |

## Decision

1. **Where.** A GitHub Actions workflow runs every night at 20:30 UTC (02:00 IST), from source with uv, so no image is pulled from the registry. It authenticates through workload identity federation as a new `eval` service account, which may read the data bundle and four secrets only: the Groq and Cerebras keys, and Qdrant Cloud's address and read-only key.
2. **What.** Each night:
   - the copilot answers a fixed slice of 32 FinanceBench dev questions, stratified by route and question type (sized from a measured night; see Evidence);
   - the LLM router decides the routing set's 138 dev questions;
   - the data agent answers the SQL set's 28 dev questions.

   The run that starts at 02:00 IST on a Sunday answers all 100 dev questions instead. The test split stays closed.
3. **How it is graded.** As in Phase 7: the strong and fast roles run on Cerebras and the small role on Groq (ADR-0024; the small role too runs on Cerebras since 6 December 2026, amendment below). The correctness judge (prompt 2) and the faithfulness check (prompt 1) run on Cerebras's Qwen with reasoning off. No cache carries over from one night to the next, so every night's calls are fresh.
4. **A hard cap.** At most $0.40 a night and $1.20 on Sundays, about $15 a month, enforced by the run itself.
   - The gateway counts each call's cost in a ledger the night's steps share, and refuses calls once the total reaches the cap. Groq's free calls count at their list price too, so the cap is slightly stricter than the money spent.
   - Each step has its own share of the cap, so a run cut short still grades what it answered.
   - A run stopped by the cap is recorded as partial and draws no verdict.
   - The slice's size comes from one measured run: if a night costs more than the cap allows, the slice shrinks and the cap stays.
5. **Metrics only.** Each night stores ids, scores, categories, costs and times, never question or answer text.
   - It writes to the branch `eval-history`: a line per night in `nightly/history.jsonl`, and the per-question scores in `nightly/runs/`.
   - The project page draws the trend from that branch, with the month's Cerebras spend.
6. **Regressions.** Each metric is compared with the last full run on the same questions, by a paired permutation test, with the night's tests adjusted together (Holm, α = 0.05). The metrics are correct and answered on the slice, and the routing and SQL accuracies.
   - A significant drop fails the run and opens a GitHub issue, or comments on the one already open.

## Amendment (25 November): a full run every Sunday after Phase 10

At Phase 10's close, with the build finished, the owner scaled the schedule down:

- **When:** once a week, at 20:30 UTC on Saturdays (02:00 IST on Sundays). Every scheduled run is a full one: all 100 dev questions, the routing set and the SQL set, within the full run's $1.20. The nightly slices stop after the night of 25 November.
- **Why:** with no change landing on `main` most nights, a slice a night would mostly measure the providers' variation, and the full run is the finer test (see Consequences). The month's model spend falls from about $12 to about $3.30.
- **The verdict:** each run is tested against the last complete full run, and a complete run becomes the next baseline, as the Sunday runs did.
- **Unchanged:** the models, the judges, the caps, the waits for a model that stopped a step, metrics only, and the issue on a significant drop. A run by hand can still ask for a slice.

## Evidence

The first estimate, from copilot v2's dev run on Cerebras ([report](../eval/copilot-v2.md)), put a night of 40 questions at about $0.40, at the cap. So one night was run by hand on 11 November, from an empty cache, before the schedule started ([report](../eval/nightly.md)):

| Step | Spent | Night so far |
|---|---|---|
| 40 answers | $0.1909 | $0.1909 |
| The judge | $0.0268 | $0.2177 |
| The faithfulness check | $0.0325 | $0.2502 |
| The routing set's 138 decisions | $0.0586 | $0.3088 |
| The SQL set's 28 answers | $0.0693 | $0.3781 |

- **The answers came out right.** Correct was 0.65, as in copilot v2's dev run.
- **The cost left too little room.** $0.378 of $0.40 leaves 5.5% for nights that cost more, and a night cut short draws no verdict. So the slice is 32 questions, about $0.33 a night.
- **The steps' shares** follow the measured costs: 50%, 57%, 65%, 82% and 100% of the cap (55%, 62% and 70% for the first three since 7 December 2026, [amendment](#amendment-7-december-2026-more-room-for-the-answers-and-why-a-step-failed)).
- **A full run** should cost about $0.75 of its $1.20.
- **The first full night was cut short** (15 November), at question 71 of 100, most likely by the small role's free quota. Groq allows gpt-oss-20b about 200K tokens in any 24 hours, and a full night needs about 174K, which leaves little room for the day before. A night now waits out a model that stopped a step, for up to three hours, and carries on with the same models ([report](../eval/nightly.md#the-first-full-night-was-cut-short)).
- **The first complete full night (22 November) became the baseline.** It answered all 100 questions after two ten-minute waits: correct 0.66 (0.57 to 0.75), as in copilot v2's dev run, for $0.756 of its $1.20 ([report](../eval/nightly.md#the-first-baseline-the-full-night-of-22-november)).
- **The first verdict (23 November's slice):** no drop on any of the four tests, against the baseline on the 32 questions both nights answered.
- **The slices cost as sized:** ten slices to 23 November cost $0.335 to $0.362, and no step reached its cap. In November to the 23rd the nights cost $5.03 on Cerebras.

## Consequences

- **Quality becomes a time series.** A drop shows within a day of its cause, with the commit that was on `main` that night.
- **The month's model spend** is about $12 by the measured night, and at most about $15 by the caps, at Cerebras's prices. Google Cloud bills nothing for it: the secrets are read a few times a night, within Secret Manager's free operations.
- **A 32-question slice detects only large drops.** With the night's four tests adjusted together, a drop is significant only when at least 8 questions change, all the same way: 25 points on the slice, 8 points on the Sunday run's 100. The slice's nights show the trend and catch a breakage; the full run is the finer test.
- **Fresh calls vary.** Temperature 0 doesn't make every reply identical, so a night can differ from the last with nothing changed. The family-wise test keeps false alarms to about one night in twenty.
- **The small role uses Groq's free tier,** whose rolling 24 hours the live demo and the canary share. A slice needs about 52K of its 200K tokens and a full run about 174K, so a full night may wait for the day before's calls to age out: up to three hours, in a job of five. (Since 3 December 2026 the three hours count each rerun's own time as well as the pauses, so a night whose quota stays spent stops waiting in time to be kept as partial.) The first complete full night waited twenty minutes, so at Phase 9's close the small role stayed on Groq, the model production runs ([report](../eval/nightly.md#decision-the-small-role-stays-on-groq)). If a full night is cut short again, the owner has approved moving it to Cerebras's gpt-oss-120b for every night, with a new baseline run by hand. That happened on 6 December 2026 (amendment below).
- **The bundle and the questions are downloaded each night,** from the project's own bucket and FinanceBench's repository. The bundle is cached by its checksum.
- **Scheduled runs can start late.** GitHub delays scheduled workflows when its runners are busy, and the first three nights started 4.5 to 5.5 hours after 20:30 UTC (later ones up to 6.5 hours). The set and the night's date are read in IST when the run starts, so a late start keeps both.

## References

- [ADR-0007](0007-evaluation-statistics.md): the paired permutation test and the intervals.
- [ADR-0024](0024-second-provider.md): Cerebras for the strong and fast roles, and its defaults.
- [ADR-0032](0032-continuous-deployment.md): workload identity federation from GitHub Actions.
- [ADR-0033](0033-capped-paid-fallback.md): the cap's accounting, which this one follows.
- Holm, A Simple Sequentially Rejective Multiple Test Procedure, *Scandinavian Journal of Statistics* 6(2), 1979.
- GitHub, [Events that trigger workflows: schedule](https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#schedule).

## Amendment (3 December 2026): like for like, and a failure kept apart

A review of the evaluation's code changed how a night is graded and kept, without changing the models, the caps or the schedule:

- **What graded a night.** Each night records the answer judge and the faithfulness check that graded it (`instruments`), and correct is tested only against a baseline the same judge graded. The baseline of 29 November predates the record, so the full night of 6 December draws no verdict on correct and, when complete, becomes the first baseline with it.
- **A judge's failure isn't the copilot's.** A verdict the judge failed to give (`judge_error`) is left out of correct, and the night counts them (`judge_errors`).
- **Faithful counts handed-on answers.** The share now counts every answer the doc agent or the hybrid wrote, those the data agent handed on included. Until the night of 29 November it counted the doc and hybrid routes only, about 0.01 to 0.02 low on 14 of the 16 nights, which aren't re-scored. The faithfulness check is prompt 2 from 3 December (its runs are named `-f2`).
- **Waiting.** Every step exits 75 when a model call fails, the judges' and the SQL set's included, and each rerun's own time counts against the three hours. A failed step names the exception that ended its last attempt.
- **Re-runs.** A scheduled run, or a re-run of one, is the week's full run, dated to its Sunday in IST, and its line replaces the one an earlier attempt kept.

## Amendment (4 December 2026): kept on past GitHub's 60 days

GitHub turns off a public repository's scheduled workflows after 60 days without activity in it, and the weekly run should outlast quiet months. `keepalive.yml` enables this workflow, the canary's and its own again through the API twice a month, which starts the 60 days again. A workflow turned off by hand stays off, so stopping the weekly run is still `gh workflow disable nightly.yml` ([runbook](../runbooks/nightly-eval.md#when-github-turns-the-schedules-off)). The models, the caps and the schedule are unchanged.

## Amendment (6 December 2026): the small role on Cerebras

The week's full run of 6 December was cut short at question 34 of 100, when a call in its answers step failed on every attempt for three hours ([report](../eval/nightly.md#a-second-full-night-cut-short-6-december)). The owner had approved a fallback for a second full night cut short, whatever the cause, and it now applies:

- **Every model on Cerebras.** The small role runs on Cerebras's gpt-oss-120b instead of Groq's gpt-oss-20b, which Cerebras doesn't serve (#164). The nights no longer draw on Groq's free quota, which the live demo and the canary share.
- **One role differs from production.** The deployed copilot keeps Groq's gpt-oss-20b for the small role and calls gpt-oss-120b in that role only in its capped paid fallback (ADR-0033). The small role checks each cited answer against its sources, so a night's check now runs on the writer's own model, as production's does only in that fallback; the validator otherwise keeps the two apart ([guide](../concepts/validator-loop.md)). Whether that makes the check more lenient isn't measured: answered went from 0.89 to 0.92, within the test's noise.
- **The cost.** Cerebras charges every call of a night now. The run by hand that followed cost $0.829 of its $1.20 (about $0.82 estimated), $0.074 more than the night of 29 November, all of it in the answers step. That step spent $0.546 of its $0.60 share, so a run whose answers cost about a tenth more would be cut short by its cap. The weekly run costs about $3.60 a month instead of about $3.30.
- **The new baseline.** That run answered all 100 questions and is the baseline now: correct 0.63 (0.54 to 0.72), the first full run graded by the judge as fixed on 3 December. Against 29 November it drew no drop on answered, routing or SQL, and no verdict on correct.
- **The slice stays at 32 questions** while none is scheduled. A slice by hand would now cost about $0.36 to $0.39 of its $0.40, and its answers step could reach its $0.20 share, so the slice shrinks before it runs again (28 questions keep the margin 32 had).
- **Unchanged:** the strong and fast models, the judges, the caps and their shares, the schedule and the waits.

## Amendment (7 December 2026): more room for the answers, and why a step failed

The run by hand of 6 December, now the baseline, spent $0.546 of the answers step's $0.60, so answers that cost about a tenth more would cut a week's run short at that cap. And the scheduled run it replaced recorded only that "a model call kept failing", not which call or how ([amendment above](#amendment-6-december-2026-the-small-role-on-cerebras)). The owner approved three changes on 7 December, deployed together:

- **The shares.** The answers step's share rises from 50% to 55% of the cap, the judge's from 57% to 62% and the faithfulness check's from 65% to 70%. Routing keeps 82%, SQL 100% and the full run its $1.20. A full run may now have spent up to $0.66, $0.744, $0.84, $0.984 and $1.20 by the end of each step.
- **Why these.** The answers get about a fifth more than they cost on 6 December. The judge and the faithfulness check rise with them, so after answers that reach their cap they keep the room they had: $0.084 and about $0.113, against their highest costs in the three complete full runs, $0.067 and $0.090. Routing and SQL then keep about $0.167 and $0.324, against $0.059 and $0.070, and the run costs about $0.95.
- **The slice.** A slice's answers may now spend $0.22 of its $0.40 instead of $0.20, but a slice would still cost about $0.36 to $0.39, so it still shrinks to 28 questions before it runs again.
- **Why a step failed.** Each step now prints, as a model call stops it, the model the call was made to and the class of the provider's error (`InternalServerError`, say), never the error's message, which can quote the prompt and so a benchmark question. A failed step's record keeps the two (`model`, `error_type`), each only when it reads as a plain model id or class name, and the job summary's table shows them ([runbook](../runbooks/nightly-eval.md)).
- **An unreadable check.** A check whose reply can't be read lets the answer go on unchecked, as the API does, instead of stopping the run; the night counts such answers (`unchecked`). A spent quota or a failed call still stops the run, which resumes later ([ADR-0019's amendment](0019-validator-loop.md#amendment-7-december-2026-an-unreadable-check-no-longer-stops-an-evaluation)).
- **The baseline stays.** The changes alter what a run may spend and what it does with a check it can't read. The run of 6 December completed under the old rule, which stopped on any check without a verdict, so every cited answer in it was checked; the next run is tested against it, and its count of unchecked answers shows any difference.
- **Unchanged:** the models (the small role stays on Cerebras's gpt-oss-120b, so a night's check still runs on the writer's own model), the judges, the cap, the schedule and the waits.

## Amendment (21 December 2026): run by hand only

The owner ended the schedule after the run of 20 December, the sixth Sunday of full runs ([ADR-0039](0039-maintenance-mode.md)). The workflow keeps its manual run, its caps and its tests, and the run of 20 December, the last scheduled one, is the baseline for a run by hand. The keepalive no longer lists the workflow. Its comments keep the cron line, so the schedule can come back.
