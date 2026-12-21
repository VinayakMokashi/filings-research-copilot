# ADR-0036: Run the answer bandit online within $0.25 a day, against a randomized fixed arm, with a daily canary

- **Status:** Accepted
- **Date:** 2026-11-15
- **Phase:** 9

## Context

Step 7.5 replayed ε-greedy and UCB1 over 100 judged dev answers. Both earned less than the best fixed arm, so the copilot kept one fixed answer model, with the bandit behind a setting until rewards came from real use ([ADR-0029](0029-bandit-routing.md)). Phase 9 brings it online.

The owner set the terms on 10 November:

- the bandit gets its own cap of $0.25 a day, and at the cap answers go back to the fixed path on Groq;
- ε decays from 0.2;
- rewards come from visitors' thumbs and a judge on a sample of its answers, inside the same cap;
- after two weeks, it is compared with the fixed arm, with intervals, and switched off if it earns less.

One fact changed the plan. From 3 to 15 November the live API answered 3 questions and received no rating. At that rate two weeks would bring no rewards, and a comparison would have nothing to compare. So on 15 November the owner also approved a daily **canary**: a scheduled job that asks the live copilot some of the project's own questions, with the judge scoring every answer, inside the bandit's cap.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| Compare the bandit's rewards with its own `strong` arm's | No split | The policy's average contains that arm's rewards, and its choices depend on them: two overlapping, adaptive samples, with no fair interval |
| Compare with answers from the fixed Groq path | Free | Another provider, other times and other questions: not a like-for-like comparison (ADR-0024) |
| **A coin flip for each paid answer: the fixed arm or the policy, both on Cerebras** | Two randomized groups on the same traffic and provider, so an interval means what it says | Half the paid answers don't follow the policy |
| Visitors' traffic only | Real questions | About one question every four days so far |
| **A daily canary of the project's own questions, judged** | Rewards every day; the only daily check of the deployed service end to end | Questions the project wrote, scored by a model, not visitors' verdicts |

## Decision

1. **What the bandit chooses:** the model setting of the doc agent's answer calls, among ADR-0029's three arms on Cerebras:
   - `strong`, gpt-oss-120b at its default reasoning effort, the fixed arm;
   - `strong-low`, the same model at low effort;
   - `fast`, Qwen3.8 27B with reasoning off.

   That covers the doc route, the data agent's handoffs to the doc agent, and the hybrid's one-company path. The rest of a run (the router, the rewrites, the validator) stays on Groq. (Since 3 December 2026 briefs never consult the bandit: a brief is never logged, judged or rewarded, so the crew writes its sections on the fixed arm.)
2. **Two randomized groups.** For each answer the bandit pays for, a coin flip sends it either to the fixed arm (the control) or to the policy, with probability 1/2 each. Both groups' rewards update the arms' averages: a reward says how good an arm is, whoever chose it.
3. **The policy:** ε-greedy, with ε = 0.2 / (1 + t / 50), where t is the number of rewards so far. Each arm is tried once first.
   - **The reward is quality alone (λ = 0),** because the cap already bounds the money.
   - **Each answer's cost is kept,** so the report can show a reward with a cost penalty too, as ADR-0029 did.
4. **The rewards,** each between 0 and 1:
   - **a thumbs up** is 1, and a thumbs down 0, from an answer's first rating (since 3 December 2026 a reader who changes a rating sends it again, and the feedback store keeps it, but an answer still earns one reward from its ratings);
   - **the judge** gives 1 when every sentence is cited and supported, and 0 otherwise, including a refusal. It is the nightly evaluation's faithfulness check (prompt 1; prompt 2 since 3 December 2026), on Cerebras's Qwen with reasoning off. It scores half of the visitors' bandit answers, chosen at random, and every canary answer.
   - **No reward** comes from a retry's answer, which follows a thumbs down and so a harder question than the arm usually gets, or from an answer served from the cache. (Since 3 December 2026 that holds for any second answer, however its arm was drawn.)
5. **State,** in Firestore `bandit/answer-arms`: each arm's count and reward sum, raised with atomic increments, so no transaction is needed.
6. **The cap.** `FRC_BANDIT_DAILY_USD` is 0.25 in the deployment and 0 (off) everywhere else.
   - **What counts:** the arms' calls and the judge's, in `quotas/<day>.bandit_usd`.
   - **When it is checked:** before each answer's choice. At the cap, or when the day's spend can't be read, the answer takes the fixed path on Groq.
   - **Calls in flight** can pass the cap by a fraction of a cent, as with ADR-0033's fallback.
   - **If an arm's call fails,** the answer is written once more on the fixed path and earns no reward.
7. **The log:** `bandit-answers/<request id>`: the arm, the group, canary or visitor, the route, the cost, and the rewards as they come. The report reads it.
8. **The canary.**
   - **When:** a GitHub Actions workflow, once a day.
   - **What:** it asks 10 of the routing set's 30 dev questions on the doc route (the project's own; the test split stays closed), a different ten each day in turn, each in a new conversation, so the answer cache is bypassed.
   - **How many, amended on 15 November:** twenty on the weekdays of 16 to 20 November, and ten on every other day ([amendment](#amendment-15-november-a-week-instead-of-two)).
   - **As whom:** its own account, `github-canary`, which may call the API and nothing else, reached keylessly through workload identity federation as the deploys are.
   - **What it keeps:** metrics only, in `canary/history.jsonl` on the `eval-history` branch. A failed request fails the run and opens an issue.
   - **When it runs:** only while the bandit is on.
9. **The comparison, fixed before the data.**
   - **When:** after 14 days with the bandit on; since the amendment, after the canary's days from 15 to 22 November.
   - **How:** the report compares the policy group's mean reward with the control group's, with bootstrap intervals and a permutation test. Canary rewards (the judge's) and visitor rewards (thumbs) are kept apart.
   - **The rule (the owner's):** the bandit stays on only if the policy's mean reward on the canary's judged answers, the larger sample, is at least the control's. Otherwise the cap is set to 0. When the interval spans zero, the report says the two can't be told apart.

## Amendment (15 November): a week instead of two

After the canary's first day, and before the groups' rewards were compared, the owner shortened the comparison by a week:

- **The window:** the canary's days from 15 to 22 November, not 15 to 28 November.
- **The sample:** the canary asks twenty questions on the weekdays of 16 to 20 November and ten on the other days. The week asks 130 questions, against 140 in two weeks of ten, so the comparison keeps about the same power.
- **The weekend stays at ten,** because Sunday's full nightly run needs most of Groq's free daily quota for the small role ([report](../eval/nightly.md#the-first-full-night-was-cut-short)), which the canary's answers also draw on. (Since 6 December 2026 the Sunday run's small role is on Cerebras, so this reason no longer applies; the canary stays at ten a day.)
- **The money:** about $0.09 a day on the days of twenty, from the first day's $0.044 for ten, inside the same $0.25 cap.
- **The questions:** at twenty the rotation goes round unevenly. In the week, 20 questions are asked five times and 10 three times. Both groups draw from the same days and the same questions, so the comparison stays fair.
- **Unchanged:** the arms, the coin flip, the policy, the rewards and the rule.

The end date moved to save time, not because of a result: a date chosen after looking at the difference would bias it.

## Evidence so far

- **Switched on** at 22:38 UTC on 14 November (04:08 IST, 15 November) with `bandit_daily_usd = 0.25`, on the deployment of the code it needs.
- **A canary trial** of two questions, the same night: both went to the control arm, both were judged faithful, and the bandit spent $0.0103. That is about $0.002 for each answer call and $0.003 for each judge's call, which reads every cited source, so ten questions a day should cost about $0.05.
- **The canary's first day (15 November).**
  - GitHub never started its scheduled run, so the day was asked by hand at 10:19 UTC. The workflow then got two backup slots and a check that keeps one canary a day (#121).
  - Nine of the ten questions came back, eight answers and a refusal, all judged; seven were faithful.
  - One failed: Groq refused the answer check's reply as invalid JSON, and the whole answer failed (#122). Since #123 the API lets such an answer out unchecked.
- **16 November lost eleven questions.** GitHub started 15 November's last slot at 18:48 UTC, after midnight IST, so the canary asked 16 November's twenty on 15 November's daily quota (UTC), with nine questions left on it. Nine came back, all judged, eight faithful; eleven got HTTP 429 (#126). Since #127 the canary's day is the date in UTC, the quota's day. The comparison keeps the nine.
- **The comparison (23 November, [report](../eval/bandit-online.md))** covers 119 judged answers: the canary's 118 from 15 to 22 November (the amendment), and the 15 November trial's one.
  - The policy settled on `fast` for 52 of its 57 answers and earned 0.930 (95% interval 0.860 to 0.982); the control earned 0.855 (0.758 to 0.935).
  - The difference, +0.075 (−0.039 to +0.188, p = 0.25), can't be told from none. **By the rule, the bandit stays on,** and the canary goes back to ten questions a day.
  - With ADR-0029's cost penalty of λ = 100, the control would win: −0.210 (−0.386 to −0.036, p = 0.02). The two break even at λ of about 26.
  - No visitor's answer reached the bandit in the week, so thumbs and visitors' judged answers had nothing to compare.
- **Spend:** at most $0.129 in a day (17 November, a day of twenty), against the $0.25 cap; $0.699 from the trial on 14 November to 22 November.

## Amendment (21 December 2026): switched off, and the canary weekly

The owner switched the bandit off ([ADR-0039](0039-maintenance-mode.md)): `bandit_daily_usd = 0`, applied to the API at 10:13 UTC on 21 December as revision `api-00030-zp9`, on the same image. A later window of the same report, 23 November to 20 December, told the policy apart from the control on the canary's judged answers, 0.93 against 0.83 (+0.10, +0.03 to +0.18, p = 0.012), with the limits its report gives ([report](../eval/bandit-online.md#four-weeks-after-23-november-to-20-december)). The canary, approved here only while the bandit was on, now asks once a week, on Mondays, without the bandit, as the live service's end-to-end check, by the owner's approval of 21 December.

## Consequences

- **Money.** The bandit can spend at most $0.25 a day, about $7.50 a month; in the measured week the canary's days cost it $0.053 and $0.065 at ten questions, and $0.108 to $0.129 at twenty. With the nightly evaluation (at most about $15 a month) and the paid fallback (at most $0.50 a day), every Cerebras spend is capped. The trial credit's end on 22 December doesn't change this bill, which Cerebras sends.
- **A judged visitor answer waits for the judge,** a few seconds, before its stream ends.
- **The canary counts against the day's total quota** of 200 questions: ten a day, and twenty on the weekdays of 16 to 20 November. Its own quota, as a visitor, is twenty a day, so a day of ten leaves room for a trial; the days of twenty left none.
- **The comparison's power is low.** With about 60 judged answers in each group after the week (65 planned before 16 November lost eleven questions; 70 in the plan of two weeks), only a difference of roughly 12 to 17 points would show, depending on the share judged faithful. The report found the policy and the fixed arm can't be told apart, and the owner's rule decided.
- **A judge shares a model with an arm.** The judge is Qwen, which is also the `fast` arm, as in ADR-0029, and the policy chose that arm for 52 of its 57 answers. Part of its lead may be the judge's taste for its own model; the report says so.

## References

- Sutton and Barto, *Reinforcement Learning: An Introduction*, 2nd ed., 2018, chapter 2.
- Kohavi, Tang and Xu, *Trustworthy Online Controlled Experiments*, Cambridge University Press, 2020 (randomized comparisons online).
- Li et al., [A Contextual-Bandit Approach to Personalized News Article Recommendation](https://arxiv.org/abs/1003.0146), WWW 2010.
- [ADR-0029](0029-bandit-routing.md) (the arms and the replay), [ADR-0033](0033-capped-paid-fallback.md) (a daily cap in Firestore), [ADR-0034](0034-nightly-evaluation.md) (the judge, `eval-history`), [ADR-0035](0035-preference-pairs.md) (retries).
