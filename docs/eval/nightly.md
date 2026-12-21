# The nightly evaluation: a measured night, the job's size, the first nights and the first baseline

Phase 9, step 9.1 ([ADR-0034](../decisions/0034-nightly-evaluation.md)). One night was run by hand on 11 November 2026, before the schedule started, to measure what a night costs and to size the job from it.

## Question

What does one night of the nightly evaluation cost, step by step, and how many FinanceBench dev questions can a night answer within its cap of $0.40?

## Setup

- **The night's steps,** each an evaluation script in its own process, under one ledger (`poe nightly-eval`):
  1. the copilot answers the slice's questions, end to end;
  2. the correctness judge (prompt 2);
  3. the faithfulness check (prompt 1);
  4. the LLM router decides the routing set's 138 dev questions;
  5. the data agent answers the SQL set's 28 dev questions.
- **The slice:** 40 dev questions, drawn from copilot v2's dev run in proportion to its routes and the question types (16 data, 15 doc and 9 hybrid; 13, 14 and 13 by type), with a fixed seed.
- **Models,** as in Phase 7 ([ADR-0024](../decisions/0024-second-provider.md)): gpt-oss-120b and Qwen3.8 27B on Cerebras for the strong and fast roles, gpt-oss-20b on Groq for the small one, with the judges on Cerebras's Qwen, reasoning off.
- **Fresh calls.** The run started from an empty data folder holding only the data bundle the API image is built from and FinanceBench's question files, so no earlier reply was replayed from a cache. Qdrant Cloud's production collection was read with the read-only key.
- **The cap:** $0.40, each step allowed up to a share of it counted from the start of the night (55%, 63%, 72%, 90% and 100% in this first draft). A call whose price is unknown would have counted $0.01.
- **Machine:** the laptop (`runner: local`), on the commit that became #101.

## Results

The night ran to the end without touching a step's cap: $0.3781 of $0.40.

| Step | Spent | Night so far | Minutes |
|---|---|---|---|
| Answers (40 questions) | $0.1909 | $0.1909 | 27.5 |
| Judge | $0.0268 | $0.2177 | 2.6 |
| Faithfulness | $0.0325 | $0.2502 | 1.8 |
| Routing set (138) | $0.0586 | $0.3088 | 9.1 |
| SQL set (28) | $0.0693 | $0.3781 | 4.7 |

- **By model:** $0.2059 on Cerebras's gpt-oss-120b and $0.1629 on its Qwen, so $0.369 billed by Cerebras. Groq's small role came to $0.0094 at list price, which its free tier doesn't charge.
- **An answer cost** $0.0048 on average: $0.0041 on the data route, $0.0044 on the doc route and $0.0073 on the hybrid route. The time is paced for the free tier's limits, so it measures throughput, not a visitor's wait: 35 s at the median and 88 s at the 95th percentile.

| Metric | Night | 95% interval | Questions |
|---|---|---|---|
| Correct | 0.65 | 0.50 to 0.80 | 40 |
| Answered | 0.925 | 0.80 to 0.98 (exact) | 40 |
| Faithful, doc and hybrid routes | 0.81 | 0.62 to 0.95 | 21 |
| Routing accuracy | 1.00 | 0.97 to 1.00 (exact) | 138 |
| SQL accuracy | 1.00 | 0.88 to 1.00 (exact) | 28 |

- **The same level as the last measurement.** Copilot v2 answered 0.65 of all 100 dev questions correctly on the same provider and judges ([report](copilot-v2.md)); this night answered 0.65 of 40 of them.
- **Kept:** only ids, categories and numbers, in `nightly/runs/2026-11-11-slice.json` on the `eval-history` branch, the history's first night.

## Decision: 32 questions a night

$0.378 fits the cap, but with 5.5% to spare. Fresh calls vary from night to night, and a night that reached a step's cap would be cut short and draw no verdict. So, as ADR-0034 says, the slice shrinks and the cap stays:

- **32 questions,** drawn the same way (13 data, 11 doc and 8 hybrid by route; 10 metrics, 11 domain and 11 novel questions by type), 21 of them among the measured 40. A night should cost about $0.33, about 82% of the cap.
- **The steps' shares** follow the measured costs: 50%, 57%, 65%, 82% and 100% of the cap (55%, 62% and 70% for the first three since 7 December 2026, [below](#more-room-for-the-answers-7-december)). Each step has room above what it spent here, and a step that spends less leaves the rest to the steps after it.
- **A full run** (all 100 questions, on Sundays) should cost about $0.75 of its $1.20.
- **A month** should cost about $12, under the $15 the caps allow.

## The first nights

The schedule started on 12 November. Every night ran on Cerebras, with Groq's gpt-oss-20b for the small role; a night's date is in IST.

| Night | Set | Started (UTC) | Spent | Correct | Answered | Faithful | Routing | SQL |
|---|---|---|---|---|---|---|---|---|
| 11 Nov, by hand | 40 questions | 00:53 | $0.378 | 0.65 (40) | 0.93 (40) | 0.81 (21) | 1.00 | 1.00 |
| 12 Nov | Slice | 01:57 | $0.348 | 0.59 (32) | 0.94 (32) | 0.94 (17) | 0.99 | 0.96 |
| 13 Nov | Slice | 01:16 | $0.339 | 0.50 (32) | 0.88 (32) | 0.93 (15) | 0.99 | 1.00 |
| 14 Nov | Slice | 00:56 | $0.335 | 0.56 (32) | 0.91 (32) | 0.81 (16) | 1.00 | 1.00 |
| 15 Nov | Full, cut short | 00:00 | $0.561 | 0.61 (70) | 0.93 (70) | 0.86 (36) | 1.00 | 1.00 |
| 16 Nov | Slice | 00:04 | $0.353 | 0.62 (32) | 0.94 (32) | 0.94 (17) | 0.99 | 1.00 |
| 17 Nov | Slice | 03:01 | $0.339 | 0.62 (32) | 0.94 (32) | 0.82 (17) | 0.99 | 1.00 |
| 18 Nov | Slice | 02:30 | $0.362 | 0.66 (32) | 0.94 (32) | 0.71 (17) | 0.99 | 1.00 |
| 19 Nov | Slice | 01:56 | $0.355 | 0.56 (32) | 0.91 (32) | 0.81 (16) | 1.00 | 1.00 |
| 20 Nov | Slice | 01:49 | $0.351 | 0.62 (32) | 0.94 (32) | 0.71 (17) | 1.00 | 1.00 |
| 21 Nov | Slice | 01:38 | $0.342 | 0.56 (32) | 0.94 (32) | 0.83 (18) | 0.99 | 0.96 |
| 22 Nov | Full | 00:32 | $0.756 | 0.66 (100) | 0.91 (100) | 0.77 (52) | 0.99 | 1.00 |
| 23 Nov | Slice | 01:00 | $0.357 | 0.62 (32) | 1.00 (32) | 0.79 (19) | 1.00 | 1.00 |

Routing covers the routing set's 138 dev questions each night, and SQL the SQL set's 28. Faithful counts the answers on the doc and hybrid routes ([Limits](#limits)).

- **The slices cost as sized:** ten slices to 23 November cost $0.335 to $0.362, against the estimate of about $0.33, and their answers steps spent $0.156 to $0.179 of their $0.20 share. No step reached its cap.
- **The same 32 questions scored 0.50 to 0.66 correct.** Fresh calls vary from night to night, and these differences are within the intervals. No night before 23 November drew a verdict: the first baseline is the full night of 22 November (below).
- **GitHub starts the nights late:** 3.5 to 6.5 hours after 20:30 UTC.

## The first full night was cut short

- **What happened.** On 15 November the answers step stopped at question 71 of 100. It exited 1 with no exception in its log, which is how `run_copilot.py` ends when a model call fails after its retries. The other four steps finished, and the night spent $0.56 of its $1.20. It was kept as partial, so it drew no verdict and didn't become the baseline.
- **The likely cause: the small role's free quota.** Groq allows gpt-oss-20b about 200K tokens in any 24 hours.
  - **A full night's need.** The copilot uses about 1.7K of them a question (copilot v2's 100 dev questions used 117,807 prompt and 56,014 completion tokens), so a full night needs about 174K.
  - **What else was in the window.** Saturday's slice (about 52K; GitHub had started it at 00:56 UTC) and the live demo's calls, the canary's trial among them.
  - **When it stopped.** The night had used about 105K, 12 minutes before Saturday's slice began to leave the window.
  - **The provider's message stayed on the runner,** in the step's log.
- **The fix: wait, with the same models (#119).** A step a model stops now exits 75 and runs again every ten minutes, for up to three hours a night, carrying on where it stopped. Production's fallback would have sent the small role to Cerebras's gpt-oss-120b, a different model, and a night is compared question by question with the baseline. (Since 3 December 2026 every step exits 75 when a model call fails, the judges' and the SQL set's included, and each rerun's own time counts against the three hours as well as the pauses.)
- **The baseline is now the full night of 22 November,** so slices draw verdicts from 23 November.

## The first baseline: the full night of 22 November

The full night answered all 100 dev questions and became the baseline (`nightly/latest-full.json`).

- **It waited twice.** A model stopped its answers step twice, and each time the step ran again ten minutes later and carried on (#119). The step took 90 minutes, and the night 1 hour 50 minutes. The step's log stays on the runner, so the cause isn't recorded. Most likely it was Groq's daily quota for the small role again: the night began 23 hours after Saturday's slice, whose calls were still in Groq's 24-hour window.
- **The cost:** $0.756 of $1.20, against the estimate of about $0.75. Cerebras billed $0.731 ($0.409 for gpt-oss-120b and $0.322 for Qwen), and Groq's small role came to $0.025 at list price. An answer cost $0.0049 on average.

| Metric | Full night | 95% interval | Questions |
|---|---|---|---|
| Correct | 0.66 | 0.57 to 0.75 | 100 |
| Answered | 0.91 | 0.85 to 0.96 | 100 |
| Faithful, doc and hybrid routes | 0.77 | 0.65 to 0.88 | 52 |
| Routing accuracy | 0.99 | 0.95 to 1.00 (exact) | 138 |
| SQL accuracy | 1.00 | 0.88 to 1.00 (exact) | 28 |

- **The same level as copilot v2.** Copilot v2 answered 0.65 of the same 100 questions correctly on the laptop, on the same provider and judges ([report](copilot-v2.md)).

## The first verdict: 23 November

23 November's slice was the first night tested against the baseline, on the 32 questions both nights answered. No metric dropped:

| Metric | Baseline | Night | Difference | 95% interval | p (Holm) |
|---|---|---|---|---|---|
| Correct | 0.656 | 0.625 | −0.031 | −0.156 to +0.094 | 1.0 |
| Answered | 0.938 | 1.000 | +0.062 | 0.000 to +0.156 | 1.0 |
| Routing accuracy (138) | 0.986 | 1.000 | +0.014 | 0.000 to +0.036 | 1.0 |
| SQL accuracy (28) | 1.000 | 1.000 | 0.000 | 0.000 to 0.000 | 1.0 |

On 32 questions a drop must reach about 25 points to show (Limits below), so this verdict says the night didn't break, not that nothing moved.

## Decision: the small role stays on Groq

The full night needed most of Groq's free daily quota for gpt-oss-20b, as expected, and waited twice for twenty minutes in all. On 16 November the owner had approved paid Cerebras for evaluation runs, if the full night of 22 November was cut short. It wasn't, so the nights keep Groq's free tier for the small role:

- **It is production's model.** The deployed copilot runs its small role on Groq's gpt-oss-20b. Cerebras doesn't serve that model, so moving the role there would mean gpt-oss-120b, which production calls only as its paid fallback.
- **The waiting works.** A full night has three hours of waiting, and the first needed twenty minutes. (Since 3 December 2026 the three hours count each rerun's own time, not only the ten-minute pauses, so a night that keeps waiting ends within its job's time.)
- **The slices keep their margin.** On Cerebras's gpt-oss-120b, the small role would add about $0.02 to a slice, and a typical slice would then cost about $0.37, 93% of its cap.

If a full night is cut short again, the approved fallback stands: the small role moves to Cerebras's gpt-oss-120b for every night, the slice shrinks if the cap needs it, and a full night run by hand (at most $1.20) becomes the new baseline. A second full night was cut short on 6 December 2026, and the fallback was applied ([below](#a-second-full-night-cut-short-6-december)).

## After Phase 10: a full run every Sunday

The nightly slices ran from 12 to 25 November: after the baseline, each drew a verdict against it and none found a drop. At Phase 10's close the owner scaled the schedule down to a full run every Sunday, about $3.30 a month against about $12 for the nights ([ADR-0034's amendment](../decisions/0034-nightly-evaluation.md#amendment-25-november-a-full-run-every-sunday-after-phase-10)). The full run is the finer test, and with the build finished, few nights would have a change of their own to measure.

## Limits

- **One night.** The cost of a night varies with the length of the models' replies, and the first scheduled nights will show by how much. If a night is cut short, the slice shrinks again.
- **A 32-question slice detects only large drops.** With the night's four tests adjusted together, a drop is significant only when at least 8 of the 32 questions change, all the same way: 25 points. On the Sunday run's 100 questions, 8 points can show. The slice's nights show the trend and catch a breakage; the full run is the finer test.
- **The judges are models.** Their verdicts carry the caveats of [the judge guide](../concepts/llm-as-judge.md); the same judges grade every night, so the trend compares like with like. Since 3 December 2026 each night records the judge and the faithfulness check that graded it (`instruments`), and correct is tested only against a baseline the same judge graded; a verdict the judge failed to give (`judge_error`) is left out of correct. The faithfulness check is prompt 2 from the night of 6 December, so the faithful line's nights before and after it weren't graded alike.
- **The interval on faithfulness is wide,** since only the doc and hybrid answers cite pages (21 of 40).
- **Faithful left out handed-on answers.** Until the night of 29 November a night counted the faithfulness of the doc and hybrid routes only, so the answers the data agent handed on to the doc agent were checked and paid for but left out: the faithful share read about 0.01 to 0.02 low on 14 of the 16 nights. The stored nights aren't re-scored; from the night of 6 December the share counts them.
- **A Sunday needed most of a day's free quota.** A full night (about 174K tokens) and a day's canary (about 20K) came close to Groq's 200K for the small model, and the full night of 22 November waited twice. Since 6 December 2026 the small role runs on Cerebras, outside that quota ([below](#a-second-full-night-cut-short-6-december)); a night cut short for any other reason still draws no verdict.

## A second full night cut short: 6 December

The week's full run waited while document search was down (the Qdrant Cloud keys were replaced that morning), then started by hand at 02:11 UTC on `1ec4d87`. It ended at 05:39 UTC as partial.

- **What happened.** The answers step answered 33 of the 100 questions and stopped at the 34th. It ran again 17 times over three hours and stopped at the same question each time, until its waiting ran out. Its error read "a model call kept failing", not "a model's quota stayed spent". The other four steps finished, and the night spent $0.355 of its $1.20. It was kept as partial (`eval-history` `bb9580e`), so it drew no verdict, and the baseline stayed the full night of 29 November.
- **What is known of the cause.** The step's log stays on the runner, so the failing call's error isn't recorded.
  - It wasn't a spent quota: the error would have said so. Groq's status page showed no incident, and the four steps after it, on Cerebras, finished.
  - The same question passed when replayed on the laptop, with the night's models and settings.
  - A night caches its model calls on disk, so each re-run replays the calls before the one that failed and sends that one again with the same prompt. A call that fails because of what it is sent, such as a reply that isn't valid JSON, therefore fails on every attempt. An outage of more than three hours would read the same in the record, so the cause stays open.
- **The fallback (#164).** On 16 November the owner had approved it for a second full night cut short, whatever the cause: the small role moves to Cerebras's gpt-oss-120b for every night, and a full run by hand within $1.20 becomes the new baseline. Every model a night calls is now Cerebras's ([ADR-0034's amendment](../decisions/0034-nightly-evaluation.md#amendment-6-december-2026-the-small-role-on-cerebras)).

### The new baseline: the full run of 6 December

The run by hand started at 05:57 UTC on `e12ffb3` and answered all 100 questions in 1 hour 19 minutes, without a wait. Its line replaced the partial one in `nightly/history.jsonl`, and it is the baseline now (`nightly/latest-full.json`, `eval-history` `b31b7e3`).

- **The cost:** $0.829 of $1.20, against the estimate of about $0.82. Cerebras billed all of it: $0.500 for gpt-oss-120b, in the strong and small roles, and $0.329 for Qwen. That is $0.074 more than on 29 November, all of it in the answers step, which spent $0.546 of its $0.60 share (against $0.473). An answer cost $0.0056 on average.

| Metric | Full run | 95% interval | Questions |
|---|---|---|---|
| Correct | 0.63 | 0.54 to 0.72 | 100 |
| Answered | 0.92 | 0.86 to 0.97 | 100 |
| Faithful, doc and hybrid answers | 0.80 | 0.70 to 0.91 | 56 |
| Routing accuracy | 0.99 | 0.96 to 1.00 (exact) | 138 |
| SQL accuracy | 1.00 | 0.88 to 1.00 (exact) | 28 |

- **No drop against 29 November** on the three metrics tested: answered (0.89, then 0.92), routing accuracy (1.00, then 0.99) and SQL accuracy (0.96, then 1.00), each at p = 1.0 after Holm's adjustment.
- **Correct drew no verdict.** This is the first full run graded by the judge as fixed on 3 December, and the baseline of 29 November predates the record of what graded a night ([ADR-0034's amendment of 3 December](../decisions/0034-nightly-evaluation.md#amendment-3-december-2026-like-for-like-and-a-failure-kept-apart)). From 13 December correct is tested against this run.
- **Not like for like with the nights before.** Besides the judge, the small model changed, so the answer check now runs on the writer's own model, and faithful uses the check's prompt 2 and counts handed-on answers (Limits above).
- **The slice stays at 32 questions,** since none is scheduled. On Cerebras's gpt-oss-120b the small role adds about $0.02 to a slice, so a slice by hand would cost about $0.36 to $0.39 of its $0.40, and its answers step about $0.18 to $0.20 of its $0.20 share. Before a slice runs again it shrinks: 28 questions would keep the margin 32 had.

## More room for the answers: 7 December

The new baseline's answers step spent $0.546 of its $0.60 share, so answers that cost about a tenth more would cut a week's run short at that cap. On 7 December the owner approved three changes, deployed together ([ADR-0034's amendment](../decisions/0034-nightly-evaluation.md#amendment-7-december-2026-more-room-for-the-answers-and-why-a-step-failed)).

| Step | Share | A full run's cap by the step's end | The step's own cost: 22 Nov, 29 Nov, 6 Dec |
|---|---|---|---|
| Answers | 50%, now 55% | $0.60, now $0.66 | $0.482, $0.473, $0.546 |
| Judge | 57%, now 62% | $0.684, now $0.744 | $0.066, $0.066, $0.067 |
| Faithfulness | 65%, now 70% | $0.78, now $0.84 | $0.081, $0.090, $0.087 |
| Routing | 82% | $0.984 | $0.059, $0.058, $0.059 |
| SQL | 100% | $1.20 | $0.069, $0.069, $0.070 |

- **The answers** get about a fifth more than they cost on 6 December, the first full run to pay for the small role.
- **The judge and the faithfulness check** rise with them, so after answers that reach their cap they keep the room they had: $0.084 and about $0.113, against their highest costs above ($0.067 and $0.090). Routing and SQL then keep about $0.167 and $0.324, and the run costs about $0.95.
- **A slice by hand** may now spend $0.22 on its answers instead of $0.20, but it would still cost about $0.36 to $0.39 of its $0.40, so it still shrinks to 28 questions before it runs again.
- **Why a step failed.** A failed step's record now keeps the model its failing call was made to and the class of the provider's error (`model`, `error_type`), never the message, so a night cut short like the scheduled one of 6 December says which call kept failing and how ([runbook](../runbooks/nightly-eval.md)).
- **An unreadable check** lets the answer go on unchecked, as in the API, instead of stopping the run at the same question on every attempt, and the night counts such answers (`unchecked`) ([ADR-0019's amendment](../decisions/0019-validator-loop.md#amendment-7-december-2026-an-unreadable-check-no-longer-stops-an-evaluation)). A spent quota or a failed call still stops it.
- **The baseline stays** the run of 6 December, in which every cited answer was checked. The week's full run of 13 December is the first with these changes and the first tested on correct.

## The last weekly runs: 13 and 20 December

Both runs were complete, and neither found a regression or drift. The run of 13 December was the first with the shares of 7 December and the first tested on correct, against the run of 6 December. It then became the baseline for 20 December's.

| | 13 December | 20 December |
|---|---|---|
| Started (UTC) | 08:49, about 12 hours late | 23:16 on 19 December, about 3 hours late |
| Correct | 0.66 (0.57 to 0.75): +0.03 on 6 December's 0.63 (−0.01 to +0.07), p = 0.38, 1.00 after Holm | 0.66 (0.57 to 0.75): 0.00 on 13 December's (−0.05 to +0.05) |
| Answered | 0.93: +0.01 | 0.91: −0.02 (−0.05 to 0.00), p = 0.51 |
| Faithful | 0.81, of 57 checked answers | 0.91, of 55 |
| Routing, SQL | 1.00, 1.00 | 1.00, 1.00 |
| Unchecked answers, judge errors | 0, 0 | 0, 0 |
| Spent | $0.833 of $1.20 | $0.813 of $1.20 |
| Each step's own cost: answers, judge, faithfulness, routing, SQL | $0.548, $0.068, $0.090, $0.058, $0.070 | $0.534, $0.067, $0.085, $0.059, $0.069 |
| Answer time, median and 95th percentile | 29.1 s and 69.8 s | 30.2 s and 69.6 s |

- **The new shares held.** The answers step spent $0.548 and $0.534 of its $0.66, and no step came near its cap or needed a rerun.
- **Faithful moved from 0.81 to 0.91** on about 56 checked answers a week. It isn't one of a run's tests, and samples that small swing by that much.
- **Drift:** retrieval similarity rose by about 0.009 in both weeks and refusals fell by about 0.06, neither significant after Holm's correction.

## The schedule ends: 21 December

On 21 December the owner ended the schedule ([ADR-0039](../decisions/0039-maintenance-mode.md)). The build's result is fixed, the last two runs repeated the same numbers, and the prepaid credit they spend from needed a top-up. The run of 20 December is the last scheduled one and the baseline for a run by hand, which keeps the same caps and tests ([runbook](../runbooks/nightly-eval.md)). Six Sundays of full runs, 15 November to 20 December, are on `eval-history`, and the project page's chart ends there.
