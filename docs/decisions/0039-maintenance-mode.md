# ADR-0039: Maintenance mode: the evaluation by hand, the answer bandit off, a weekly canary

- **Status:** Accepted
- **Date:** 2026-12-21
- **Phase:** after 10 (maintenance)

## Context

The build finished on 25 November 2026, and its result is fixed: on FinanceBench's held-out test the copilot scored 0.68 correct against the doc agent's 0.66 ([report](../eval/financebench-test.md)). The test split is spent, so no later run can change that number. Three scheduled jobs kept running after it, each within a hard cap:

- **The full evaluation every Sunday** ([ADR-0034](0034-nightly-evaluation.md)). Six Sundays of full runs, 15 November to 20 December; the last two scored 0.66 correct, with no regression and no drift, for about $0.82 a run on Cerebras.
- **The answer bandit** ([ADR-0036](0036-bandit-online.md)), at most $0.25 a day, which spent about $0.05 to $0.06 a day. Its comparison ended on 23 November, and with no readers its only rewards came from the canary.
- **The daily canary:** ten of the project's own questions through the live API, which fed the bandit and checked the deployed service end to end.

On 3 December the owner kept the bandit and the canary on, to be looked at again when the prepaid Cerebras credit needed a top-up (`TODO.md`). By 21 December the measured paid spend, about $0.90 a run and $0.08 a day, meant a top-up by 7 January. From 22 December Google Cloud also bills the card for the live demo, about $2.65 a month. More weekly runs would repeat the same numbers.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| Keep everything | A full run every week; regression and drift checks go on | About $8 to $9.50 a month (Cerebras $5.60 to $6.90, Google Cloud about $2.65) and a top-up by 7 January, for numbers that no longer change |
| Stop the paid testing, keep the live demo and a cheap check | The demo stays up, for about $2.65 a month plus cents; no top-up | A slow decline in the answers would go unnoticed between runs by hand |
| Take everything down | About $0 a month | No live demo; bringing it back means redeploying and rebuilding the search index |

## Decision

The owner chose the middle option on 21 December 2026:

1. **The evaluation runs by hand only.** `nightly.yml` keeps its manual run, its caps and its test against the last full run, now 20 December's, and loses its schedule. The keepalive no longer lists it.
2. **The answer bandit is off:** `bandit_daily_usd = 0`, applied to the API at 10:13 UTC on 21 December as revision `api-00030-zp9`, on the same image. Its statistics stay in Firestore, so a bandit switched on again starts from what it learned. Answers take the fixed path, and the paid fallback ([ADR-0033](0033-capped-paid-fallback.md)) keeps its cap of $0.50 a day.
3. **The canary asks once a week, on Mondays,** in the same three slots, as the live service's end-to-end check. The runbook had tied it to the bandit; the owner approved it without one. Its answers still draw on the paid fallback when Groq's per-minute limit refuses a call, a few cents a day: daily, that would use up the remaining prepaid credit within months, and weekly it lasts years.
4. **Dependabot opens no routine version updates** (`open-pull-requests-limit: 0` for each ecosystem). Its security updates for the repository's alerts still come, under GitHub's own limit.

## Evidence

- **The last scheduled runs:** 13 December, 0.66 (0.57 to 0.75) for $0.833, and 20 December, 0.66 (0.57 to 0.75) for $0.813, each with no regression and no drift ([report](../eval/nightly.md#the-last-weekly-runs-13-and-20-december)).
- **The bandit's four weeks after its comparison,** 23 November to 20 December: on the canary's judged answers the policy, the fast arm 139 times of 142, scored 0.93 against the control's 0.83, a difference of +0.10 (+0.03 to +0.18), p = 0.012 ([report](../eval/bandit-online.md#four-weeks-after-23-november-to-20-december)).
- **The costs:** the API's spend logs, 6 to 10 December, about $0.08 a day with the bandit $0.05 to $0.06 of it; Google Cloud's billing export, 12 November to 1 December, about $2.65 a month (`TODO.md`).

## Consequences

- **What stops:** new full runs on `eval-history`, so the project page's chart ends at 20 December; the nights' drift checks; the bandit's learning and its judge; Dependabot's weekly pull requests.
- **What stays:** the live demo; a weekly end-to-end check that opens an issue when a request fails; the paid fallback within its cap; the budget and the Cloud Run spend cap (`TODO.md`); security updates; a full run by hand within $1.20, tested against 20 December's.
- **What to watch:** a `canary-failure` issue means the live demo broke, most likely through a provider's model change; a security pull request; Google Cloud's bill against the $10 budget. A slow decline that fails no request would show only in a run by hand.
- **A finding left open:** the bandit's later window favours the fast arm, Qwen, though its answers cost about a third more ($0.0076 against $0.0058 an answer). Its reward is the judge's faithfulness, not correctness, the judge shares the fast arm's model family, and the canary's 30 questions repeat, so the fast arm would need a dev run before it became the fixed setting.
- **Action fixes:** actions pinned to a SHA raise no alerts, so with version updates off their fixes wait until the limit is raised again.
- **To undo:** put back the cron lines that the workflows' comments give, set `bandit_daily_usd` back and apply prod, and raise Dependabot's limit.

## References

- [ADR-0033](0033-capped-paid-fallback.md) (the paid fallback), [ADR-0034](0034-nightly-evaluation.md) (the evaluation), [ADR-0036](0036-bandit-online.md) (the bandit and the canary).
- Runbooks: [the answer bandit and the canary](../runbooks/bandit-and-canary.md), [the evaluation](../runbooks/nightly-eval.md).
- GitHub's documentation on [configuring Dependabot security updates](https://docs.github.com/en/code-security/dependabot/dependabot-security-updates/configuring-dependabot-security-updates), which gives `open-pull-requests-limit: 0` for security updates only.
