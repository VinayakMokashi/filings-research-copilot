# ADR-0019: Check every cited sentence before an answer is shown, and revise what fails at most twice

- **Status:** Accepted
- **Date:** 2026-10-25
- **Phase:** 5

## Context

The copilot's answers promise that each sentence is supported by the source it cites. The doc agent kept that promise in 63% of its answers to FinanceBench dev questions: 35 of its 94 answers had at least one sentence its citations didn't support, mostly judgements that went beyond their pages and figures worked out without the calculator ([report](../eval/doc-agent-dev.md)). A reader can't tell those sentences from the supported ones.

The plan's step 5.3 asks for a claim-level check inside the graph, a retry with feedback at most twice, then an abstention. Three constraints shape it:

- **Independence.** The evaluation's faithfulness judge is Qwen3.8 27B; a loop that rewrote answers until that model approved would raise the measured faithfulness by construction.
- **Cost.** Every doc and hybrid answer passes through the check, so it is paid on most questions.
- **The free tier.** Each model has its own daily token cap.

## Options considered

| Option | For | Against |
|---|---|---|
| No check (Phase 3) | No cost or latency | A third of the answers carry a sentence their citations don't support |
| Check and flag: show the unverified sentences, change nothing | One cheap call; the answer stays whole | Leaves the unsupported sentences in front of the reader, who must judge them |
| **Check, revise at most twice, then keep only the verified sentences or decline** | Faithful answers rise from 0.64 to 0.85 on dev; no answer became unfaithful | About $0.0008 an answer; it removes judgements the sources don't state, which domain-relevant questions reward |
| The same loop with the evaluation's judge as the checker | Closest to the grader | Tunes the copilot to its grader, so its faithfulness can no longer be measured; about ten times the checker's price per token |

## Decision

1. **The `validate` node checks doc and hybrid answers** that answer the question; data answers (which cite their query as a whole), refusals, small talk and declines pass straight on.
2. **The checker is the `small` role,** gpt-oss-20b, with the faithfulness check of Phase 3: each sentence against the sources it cites. It differs from the writer (gpt-oss-120b) and from the evaluation's judges (Qwen3.8 27B).
3. **A failing answer goes back to its writer,** on the `strong` role with its own rules and sources and the failing sentences listed, at most twice.
4. **After two failed revisions** the answer keeps its verified sentences; with none left, it becomes a refusal that says what couldn't be verified. (Since 3 December 2026 they are the sentences of the draft whose check verified the most facts, and a revision that writes nothing new, a refusal or a failed call, ends the revising: the check already in hand cuts the answer, and only revisions written are counted.)
5. **The response reports the check:** whether it ran, whether the final answer passed, the number of revisions and any sentences cut.

## Evidence

On the doc agent's 100 stored dev answers, run through the loop and graded by the Phase 3 judges ([report](../eval/validator-dev.md)):

- **Faithfulness:** 0.628 to 0.848; on the 92 answered both times, +0.207 (+0.130 to +0.293), p = 0.0001. Nineteen answers went from unfaithful to faithful, none the other way.
- **Correctness:** 0.65 to 0.61, -0.040 (-0.100 to +0.010), p = 0.28. Figure questions kept theirs (0.879); domain-relevant questions fell from 0.588 to 0.441, p = 0.063, every loss among the revised answers.
- **The checker against the judge:** of the 35 answers the judge found unfaithful, the checker revised 25; of the 59 it found faithful, 3.
- **Cost:** $0.0008 an answer at list prices, about 70% on top of the doc agent's $0.0011; the 28 revised answers carry most of it.

## Consequences

- **Every checked answer pays one more call,** on the small model's own quota, and each revision one more call to the strong model and another check.
- **Judgement questions lose their judgement** when it rests on general knowledge, a usual benchmark or an industry norm, rather than on the sources. The copilot's rules already forbid outside knowledge; the loop enforces them. Letting an answer give an assessment labelled as its own, apart from the cited facts, is an open question for a later phase.
- **Checked is not certain:** the checker passed 10 of the 35 answers the judge found unfaithful.
- **The graph's loop is an edge,** `validate` to `revise` and back ([ADR-0018](0018-graph-design.md)); the end-to-end evaluation (step 5.6) measures the copilot with it in place.
- **A check that can't run** lets the answer out unchecked in the API, and the response says so (`checked: false`). That happens when the checker's quota is spent or, since 15 November, when Groq refuses its reply as invalid JSON, which once failed a whole answer on the live API; and since 3 December 2026, when its reply is JSON that misses the check's form, or its call fails in any other way. An evaluation run stops instead and resumes later, except, since 7 December 2026, when the check's reply can't be read: the answer then goes on unchecked there too, and the night counts it ([amendment](#amendment-7-december-2026-an-unreadable-check-no-longer-stops-an-evaluation)).

## References

- Madaan et al., [Self-Refine: Iterative Refinement with Self-Feedback](https://arxiv.org/abs/2303.17651), 2023.
- Gao et al., [RARR: Researching and Revising What Language Models Say, Using Language Models](https://arxiv.org/abs/2210.08726), 2023.
- The [validator loop guide](../concepts/validator-loop.md) and the [dev report](../eval/validator-dev.md).

## Amendment (7 December 2026): an unreadable check no longer stops an evaluation

An evaluation run used to stop on any check that gave no verdict, so it never counted an answer it hadn't checked. A check whose reply can't be read stopped it in the same way, and a run replays every call before the one that failed from its disk cache, so a reply that is unreadable every time, as one test question's was over three runs in November, stops every attempt at the same question. The weekly evaluation's run of 6 December stopped at one question for three hours; its cause wasn't recorded, and this is one way it can happen ([report](../eval/nightly.md#a-second-full-night-cut-short-6-december)).

- **The change.** In an evaluation run, a check whose reply can't be read (JSON that doesn't parse, or that misses the check's form) lets the answer go on unchecked, as the API does, and its record says why (`validation`: the checker's reply was unreadable). A spent quota or a failed call still stops the run, which resumes later.
- **Counted, not hidden.** The weekly evaluation counts the cited answers that went out unchecked (`unchecked`, in each night's summary and its job summary), so a rise shows. An unchecked answer is still judged for correctness and checked for faithfulness by the evaluation's own judges, which are separate from this check.
- **What else stops a run as before.** The notes model never runs in an evaluation, small talk asks for no JSON, and the brief crew's critic already let an unreadable check pass in a strict run. A writer whose reply the provider refuses still stops one (`--lenient` lets it through, as the API does).
