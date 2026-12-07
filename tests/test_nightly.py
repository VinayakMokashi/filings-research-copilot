"""The nightly evaluation: its slice and steps, what a night keeps, and its regression test."""

from __future__ import annotations

import itertools
import json
from collections import Counter
from pathlib import Path
from typing import Any

from copilot.eval.nightly import (
    Step,
    choose_slice,
    compare,
    copilot_rows,
    failure,
    history_line,
    instruments,
    run_steps,
    set_rows,
    steps,
    summary,
)
from copilot.eval.report import RETRY_LATER, stopped_by
from copilot.llm import LLMError

ALLOWED = {"id", "question_type", "route", "answered", "correct", "faithful", "revised"}
ALLOWED |= {"handed_on", "cost_usd", "seconds", "similarity", "judge_error", "unchecked"}


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_the_slice_keeps_each_route_and_question_type_in_proportion() -> None:
    rows = [
        {"id": f"q{n:03d}", "route": route, "question_type": kind}
        for n, (route, kind) in enumerate(
            [("data", "metrics")] * 40 + [("doc", "novel")] * 40 + [("hybrid", "domain")] * 20
        )
    ]

    chosen = choose_slice(rows, size=40, seed=1)

    picked = Counter(row["route"] for row in rows if row["id"] in chosen)
    assert picked == {"data": 16, "doc": 16, "hybrid": 8}
    assert chosen == sorted(chosen)  # in the rows' order
    assert choose_slice(rows, size=40, seed=1) == chosen  # the same every time


def test_each_step_may_reach_more_of_the_cap_and_answers_take_the_slice(tmp_path: Path) -> None:
    night = steps("nightly-2026-11-12-slice", tmp_path / "results", tmp_path / "slice.json")
    shares = [step.share for step in night]

    assert [step.name for step in night] == ["answers", "judge", "faithfulness", "routing", "sql"]
    assert shares == sorted(shares)
    assert shares[-1] == 1.0
    # 7 December 2026: answers may reach 55% of the cap; the judge and the faithfulness check
    # keep the room they had above it, and routing and SQL give up some of their slack
    assert [round(1.20 * share, 4) for share in shares] == [0.66, 0.744, 0.84, 0.984, 1.2]
    assert round(0.40 * shares[0], 4) == 0.22  # a slice's answers
    assert "--ids" in night[0].args
    assert "--ids" not in steps("nightly-full", tmp_path)[0].args
    assert night[3].args[:4] == ("--router", "llm", "--role", "strong")  # as deployed


def test_a_night_keeps_ids_categories_and_scores_only(tmp_path: Path) -> None:
    run, results = "nightly-2026-11-12-slice", tmp_path / "results"
    answers = tmp_path / "answers.jsonl"
    write_jsonl(
        answers,
        [
            {"id": "a", "question_type": "novel-generated", "route": "doc", "answerable": True,
             "text": "Revenue rose [1].", "sources": [{"text": "a filing page"}],
             "revisions": 1, "handoff": None, "cost_usd": 0.004, "seconds": 3.5,
             "similarity": 0.812345},
            {"id": "b", "question_type": "metrics-generated", "route": "data", "answerable": True,
             "text": "$1,577 million.", "revisions": 0, "handoff": None, "cost_usd": 0.003,
             "seconds": 2.0},
            {"id": "c", "question_type": "domain-relevant", "route": "doc", "answerable": False,
             "text": "", "revisions": 0, "handoff": None, "cost_usd": 0.002, "seconds": 9.0},
        ],
    )  # fmt: skip
    judged = results / "correctness" / f"{run}--qwen-3.8-27b-p2" / "dev" / "items.jsonl"
    write_jsonl(judged, [{"id": "a", "correct": 1.0}, {"id": "b", "correct": 0.0}])
    checked = results / "faithfulness" / f"{run}--qwen-3.8-27b-f1" / "dev" / "items.jsonl"
    write_jsonl(checked, [{"id": "a", "faithful": 1.0}, {"id": "b", "faithful": 0.0}])

    rows = copilot_rows(answers, results, run, ["a", "b", "c", "d"])

    assert [row["id"] for row in rows] == ["a", "b", "c"]  # d was never answered
    assert all(set(row) <= ALLOWED for row in rows)  # no question, answer or source text
    assert [row["correct"] for row in rows] == [1.0, 0.0, None]
    assert [row["faithful"] for row in rows] == [1.0, None, None]  # data answers cite no page
    assert rows[0]["revised"] == 1.0
    assert rows[2]["answered"] == 0.0
    assert [row["similarity"] for row in rows] == [0.8123, None, None]  # where it was recorded


def test_an_answer_handed_on_to_the_doc_agent_counts_toward_faithful(tmp_path: Path) -> None:
    run, results = "nightly-2026-11-29-full", tmp_path / "results"
    answers = tmp_path / "answers.jsonl"
    write_jsonl(
        answers,
        [
            {"id": "a", "question_type": "novel-generated", "route": "data", "kind": "doc",
             "answerable": True, "handoff": {"reason": "no such figure"}, "revisions": 0,
             "cost_usd": 0.004, "seconds": 3.5},
            {"id": "b", "question_type": "metrics-generated", "route": "data", "kind": "data",
             "answerable": True, "handoff": None, "revisions": 0, "cost_usd": 0.003,
             "seconds": 2.0},
        ],
    )  # fmt: skip
    checked = results / "faithfulness" / f"{run}--qwen-3.8-27b-f2" / "dev" / "items.jsonl"
    write_jsonl(checked, [{"id": "a", "faithful": 1.0}, {"id": "b", "faithful": 0.0}])

    rows = copilot_rows(answers, results, run, ["a", "b"])

    assert [row["handed_on"] for row in rows] == [1.0, 0.0]
    assert [row["faithful"] for row in rows] == [1.0, None]  # the doc agent's, cited


def test_a_verdict_the_judge_failed_to_give_is_no_verdict_and_no_regression(
    tmp_path: Path,
) -> None:
    run, results = "nightly-2026-12-06-full", tmp_path / "results"
    ids = [f"q{n:02d}" for n in range(32)]
    answer = {"question_type": "metrics-generated", "route": "doc", "kind": "doc",
              "answerable": True, "revisions": 0, "handoff": None, "cost_usd": 0.004,
              "seconds": 3.0}  # fmt: skip
    write_jsonl(tmp_path / "answers.jsonl", [{"id": i} | answer for i in ids])
    judged = results / "correctness" / f"{run}--qwen-3.8-27b-p2" / "dev" / "items.jsonl"
    # every third reply was cut off, which the judge counts as incorrect, with the error
    write_jsonl(
        judged,
        [
            {"id": i, "correct": float(n % 3 != 2), "judge_error": n % 3 == 2}
            for n, i in enumerate(ids)
        ],
    )

    rows = copilot_rows(tmp_path / "answers.jsonl", results, run, ids)

    assert [row["correct"] for row in rows[:3]] == [1.0, 1.0, None]
    assert [row["judge_error"] for row in rows[:3]] == [0.0, 0.0, 1.0]
    night = summary(rows, [], [])
    assert (night["correct"]["mean"], night["correct"]["n"]) == (1.0, 22)
    assert night["judge_errors"] == 10
    baseline = {"copilot": [{"id": i, "correct": 1.0, "answered": 1.0} for i in ids]}
    assert not any(test["regression"] for test in compare({"copilot": rows}, baseline))
    assert (
        summary([{"seconds": 1.0, "cost_usd": 0.0, "judge_error": None}], [], [])["judge_errors"]
        is None
    )  # a judge that doesn't record its errors


def test_a_night_counts_the_cited_answers_that_went_out_unchecked(tmp_path: Path) -> None:
    run, results = "nightly-2026-12-13-full", tmp_path / "results"
    cited = {"question_type": "novel-generated", "route": "doc", "kind": "doc",
             "answerable": True, "revisions": 0, "handoff": None, "cost_usd": 0.004,
             "seconds": 3.0}  # fmt: skip
    unreadable = {"checked": False, "error": "the checker's reply was unreadable"}
    write_jsonl(
        tmp_path / "answers.jsonl",
        [
            {"id": "a"} | cited | {"validation": unreadable},
            {"id": "b"} | cited | {"validation": {"checked": True, "faithful": True}},
            {"id": "c"} | cited | {"kind": "data", "validation": {"checked": False}},
            {"id": "d"} | cited,  # a night from before answers kept their validation
        ],
    )

    rows = copilot_rows(tmp_path / "answers.jsonl", results, run, ["a", "b", "c", "d"])

    assert [row["unchecked"] for row in rows] == [1.0, 0.0, None, None]  # data cites no page
    assert summary(rows, [], [])["unchecked"] == 1
    assert summary(rows[2:], [], [])["unchecked"] is None  # nothing that says


def test_a_finished_set_keeps_its_scores_and_the_fields_asked_for(tmp_path: Path) -> None:
    items = tmp_path / "routing" / "n-routing" / "dev" / "items.jsonl"
    write_jsonl(items, [{"id": "r001", "accuracy": 1.0, "route": "doc", "reason": "..."}])

    rows = set_rows(tmp_path, "routing", "n-routing", ("route",))

    assert rows == [{"id": "r001", "accuracy": 1.0, "route": "doc"}]
    assert set_rows(tmp_path, "sql", "n-sql", ("category",)) == []  # the step didn't finish


def test_the_summary_gives_each_metric_with_its_interval() -> None:
    copilot = [
        {"correct": float(n % 2), "answered": 1.0, "faithful": None, "cost_usd": 0.005,
         "seconds": float(n)}
        for n in range(1, 21)
    ]  # fmt: skip

    night = summary(copilot, [{"accuracy": 1.0}], [])

    assert night["correct"]["mean"] == 0.5
    assert night["correct"]["n"] == 20
    assert night["correct"]["low"] < 0.5 < night["correct"]["high"]
    assert night["faithful"] is None
    assert night["sql_accuracy"] is None
    assert night["cost_per_question"] == 0.005
    assert (night["median_seconds"], night["p95_seconds"]) == (10.5, 20.0)


def test_a_share_at_one_gets_the_exact_interval() -> None:
    night = summary([], [{"accuracy": 1.0}] * 138, [{"accuracy": 1.0}] * 27 + [{"accuracy": 0.0}])

    routing, sql = night["routing_accuracy"], night["sql_accuracy"]
    assert routing["mean"] == 1.0
    assert routing["high"] == 1.0
    assert 0.97 < routing["low"] < 0.98  # Clopper-Pearson for 138 of 138
    assert sql["high"] < 1.0  # 27 of 28: the bootstrap would reach 1.0
    assert night["correct"] is None


def night_of(correct: list[float]) -> dict[str, Any]:
    return {
        "run": "n",
        "copilot": [
            {"id": f"q{n}", "correct": value, "answered": 1.0} for n, value in enumerate(correct)
        ],
        "routing": [{"id": f"r{n}", "accuracy": 1.0} for n in range(10)],
        "sql": [],
    }


def test_a_large_drop_is_a_regression_and_an_unchanged_night_is_not() -> None:
    baseline = night_of([1.0] * 30 + [0.0] * 10)

    unchanged = compare(night_of([1.0] * 30 + [0.0] * 10), baseline)
    dropped = compare(night_of([0.0] * 12 + [1.0] * 18 + [0.0] * 10), baseline)

    assert [test["metric"] for test in unchanged] == ["correct", "answered", "routing_accuracy"]
    assert not any(test["regression"] for test in unchanged)
    correct = dropped[0]
    assert correct["difference"] == -0.3
    assert correct["questions"] == 40
    assert correct["p_holm"] >= correct["p"]
    assert correct["regression"]


def test_a_rise_is_never_a_regression() -> None:
    better = compare(night_of([1.0] * 40), night_of([0.0] * 20 + [1.0] * 20))

    assert better[0]["difference"] == 0.5
    assert not better[0]["regression"]


def test_correct_is_tested_only_against_a_baseline_the_same_judge_graded(
    tmp_path: Path,
) -> None:
    run, results = "nightly-2026-12-06-full", tmp_path / "results"
    for suite, judge in (("correctness", "qwen-3.8-27b-p2"), ("faithfulness", "qwen-3.8-27b-f2")):
        write_jsonl(results / suite / f"{run}--{judge}" / "dev" / "items.jsonl", [{"id": "a"}])
    judged = {"judge": "qwen-3.8-27b-p2"}
    baseline = night_of([1.0] * 30 + [0.0] * 10) | {"instruments": judged}
    dropped = night_of([0.0] * 12 + [1.0] * 18 + [0.0] * 10)

    def tested(night: dict[str, Any], before: dict[str, Any]) -> list[str]:
        return [test["metric"] for test in compare(night, before)]

    assert instruments(results, run) == {"judge": "qwen-3.8-27b-p2", "checker": "qwen-3.8-27b-f2"}
    assert instruments(results, "nightly-2026-12-07-slice") == {"judge": None, "checker": None}
    assert compare(dropped | {"instruments": judged}, baseline)[0]["regression"]
    other = dropped | {"instruments": {"judge": "qwen-3.8-27b-p3"}}
    assert tested(other, baseline) == ["answered", "routing_accuracy"]  # no verdict on correct
    unrecorded = night_of([1.0] * 30 + [0.0] * 10)  # a baseline from before judges were kept
    assert tested(dropped | {"instruments": judged}, unrecorded)[0] == "answered"
    assert tested(dropped, baseline)[0] == "correct"  # a night that doesn't say, as before


def test_the_history_line_leaves_out_every_question() -> None:
    line = history_line(night_of([1.0]) | {"summary": {"correct": None}, "partial": False})

    assert set(line) == {"run", "summary", "partial"}


def script(tmp_path: Path, name: str, body: str) -> str:
    path = tmp_path / f"{name}.py"
    path.write_text(body, encoding="utf-8")
    return str(path)


def test_each_step_runs_under_its_share_and_a_failure_keeps_its_message_out(
    tmp_path: Path,
) -> None:
    spend = (
        "import json, os\n"
        "with open(os.environ['FRC_LLM_BUDGET_FILE'], 'a') as f:\n"
        "    f.write(json.dumps({'usd': float(os.environ['FRC_LLM_BUDGET_USD'])}) + '\\n')\n"
        "print('a question the log must keep to itself')\n"
        "raise SystemExit(1)\n"
    )
    crash = "raise ValueError('What was the capital expenditure of a company in 2018?')\n"
    night = [
        Step("answers", 0.5, script(tmp_path, "answers", spend), ()),
        Step("judge", 0.8, script(tmp_path, "judge", "print('fine')\n"), ()),
        Step("routing", 1.0, script(tmp_path, "routing", crash), ()),
    ]

    outcomes = run_steps(night, 0.40, tmp_path / "ledger.jsonl", tmp_path / "logs", tmp_path)

    answers, judge, routing = outcomes
    assert answers["stopped_by_cap"]
    assert not answers["failed"]
    assert answers["cap_usd"] == 0.2
    assert answers["spent_usd"] == 0.2
    assert (judge["exit"], judge["failed"], judge["stopped_by_cap"]) == (0, False, False)
    assert routing["failed"]
    assert routing["error"] == "ValueError"
    assert "capital expenditure" not in json.dumps(outcomes)
    assert "must keep" in (tmp_path / "logs" / "answers.log").read_text(encoding="utf-8")


QUOTA_STOP = (
    'print("Stopped at q7: a model\'s quota is used up. Run again later.")\n'
    f"raise SystemExit({RETRY_LATER})\n"
)


def test_a_step_a_model_stopped_runs_again_and_carries_on(tmp_path: Path) -> None:
    once = (
        "import pathlib\n"
        "mark = pathlib.Path('stopped-once')\n"
        "if not mark.exists():\n"
        "    mark.touch()\n"
        '    print("Stopped at q7: a model\'s quota is used up. Run again later.")\n'
        f"    raise SystemExit({RETRY_LATER})\n"
        "print('carried on')\n"
    )
    pauses: list[float] = []
    night = [Step("answers", 0.5, script(tmp_path, "answers", once), ())]

    (answers,) = run_steps(
        night,
        0.40,
        tmp_path / "ledger.jsonl",
        tmp_path / "logs",
        tmp_path,
        wait_s=1200,
        pause_s=600,
        sleep=pauses.append,
    )

    assert (answers["exit"], answers["failed"], answers["reruns"]) == (0, False, 1)
    assert pauses == [600]
    log = (tmp_path / "logs" / "answers.log").read_text(encoding="utf-8")
    assert "Stopped at q7" in log
    assert "carried on" in log


def test_the_night_stops_waiting_once_its_waiting_is_spent(tmp_path: Path) -> None:
    outage = (
        f"print('Stopped at r3: a timeout. Run again later.')\nraise SystemExit({RETRY_LATER})\n"
    )
    pauses: list[float] = []
    night = [
        Step("answers", 0.5, script(tmp_path, "answers", QUOTA_STOP), ()),
        Step("routing", 1.0, script(tmp_path, "routing", outage), ()),
    ]

    answers, routing = run_steps(
        night,
        0.40,
        tmp_path / "ledger.jsonl",
        tmp_path / "logs",
        tmp_path,
        wait_s=1500,
        pause_s=600,
        sleep=pauses.append,
    )

    assert pauses == [600, 600]
    assert (answers["reruns"], answers["failed"]) == (2, True)
    assert answers["error"] == "a model's quota stayed spent"
    assert (routing["reruns"], routing["failed"]) == (0, True)
    assert routing["error"] == "a model call kept failing"
    assert "q7" not in json.dumps([answers, routing])


def test_a_failed_step_is_explained_by_its_last_attempt(tmp_path: Path) -> None:
    quota_then_outage = (
        "import pathlib\n"
        "mark = pathlib.Path('stopped-once')\n"
        "if mark.exists():\n"
        "    print('Stopped at q9: the strong model call failed: 503. Run again later.')\n"
        "else:\n"
        "    mark.touch()\n"
        '    print("Stopped at q4: a model\'s quota is used up. Run again later.")\n'
        f"raise SystemExit({RETRY_LATER})\n"
    )
    night = [Step("answers", 0.5, script(tmp_path, "answers", quota_then_outage), ())]

    (answers,) = run_steps(
        night,
        0.40,
        tmp_path / "ledger.jsonl",
        tmp_path / "logs",
        tmp_path,
        wait_s=1200,
        pause_s=600,
        sleep=lambda _: None,
        clock=lambda: 0.0,
    )

    assert (answers["reruns"], answers["failed"]) == (2, True)
    assert answers["error"] == "a model call kept failing"  # not the first attempt's quota


def test_a_failure_names_the_last_tracebacks_exception_whatever_its_name(tmp_path: Path) -> None:
    log = tmp_path / "answers.log"
    log.write_text(
        "Traceback (most recent call last):\n"
        '  File "answer.py", line 3, in <module>\n'
        "ConnectionError: a retried call, printed and handled\n"
        "100 questions, 40 already answered, 60 to go\n"
        "Traceback (most recent call last):\n"
        '  File "answer.py", line 9, in <module>\n'
        "    search(question)\n"
        "qdrant_client.http.exceptions.UnexpectedResponse: Unexpected Response: 503\n"
        "Raw response content:\n"
        "b'upstream connect error'\n",
        encoding="utf-8",
    )
    crash = (
        "Traceback (most recent call last):\n"
        '  File "sql.py", line 5, in <module>\n'
        "decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]\n"
    )

    unnamed = {"model": None, "error_type": None}  # a crash names no model call
    assert failure(log) == {"error": "qdrant_client.http.exceptions.UnexpectedResponse", **unnamed}
    log.write_text(crash, encoding="utf-8")
    assert failure(log) == {"error": "decimal.InvalidOperation", **unnamed}
    log.write_text("28 questions, 0 already answered\n", encoding="utf-8")
    assert failure(log) == {"error": "no exception in the log", **unnamed}


def test_a_step_a_model_stopped_keeps_its_model_and_error_class_not_its_message(
    tmp_path: Path,
) -> None:
    refused = LLMError(
        "The small model call failed: BadRequestError: What was the capex of Acme in 2031?",
        model="cerebras/gpt-oss-120b",
        error_type="BadRequestError",
    )
    stopped = (
        "print('Stopped at q7: What was the capex of Acme in 2031? Run again later.')\n"
        f"print({stopped_by(refused)!r})\n"
        f"raise SystemExit({RETRY_LATER})\n"
    )
    night = [Step("answers", 0.55, script(tmp_path, "answers", stopped), ())]

    (answers,) = run_steps(night, 1.20, tmp_path / "ledger.jsonl", tmp_path / "logs", tmp_path)

    assert answers["failed"]
    assert answers["error"] == "a model call kept failing"
    assert answers["model"] == "cerebras/gpt-oss-120b"
    assert answers["error_type"] == "BadRequestError"
    assert "capex" not in json.dumps(answers)
    assert "capex" in (tmp_path / "logs" / "answers.log").read_text(encoding="utf-8")


def test_a_failure_names_only_a_plain_model_id_and_class_and_only_the_last_attempts(
    tmp_path: Path,
) -> None:
    log = tmp_path / "answers.log"
    timeout = LLMError("timed out", model="groq/openai/gpt-oss-20b", error_type="Timeout")
    first = stopped_by(timeout) + "\n"  # the first attempt's last line
    odd = (
        'Stopped by a model call: {"model": "What was the capex of Acme?", '
        '"error_type": "BadRequestError: the capex of Acme"}\n'
    )
    quota = "Stopped at q8: a model's quota is used up. Run again later.\n"
    unnamed = {"model": None, "error_type": None}

    log.write_text(first + odd, encoding="utf-8", newline="\n")
    assert failure(log, RETRY_LATER) == {"error": "a model call kept failing", **unnamed}
    log.write_text(first + quota, encoding="utf-8", newline="\n")
    assert failure(log, RETRY_LATER)["model"] == "groq/openai/gpt-oss-20b"
    second = failure(log, RETRY_LATER, start=len(first.encode("utf-8")))
    assert second == {"error": "a model's quota stayed spent", **unnamed}


def test_a_reruns_own_time_counts_as_waiting_too(tmp_path: Path) -> None:
    ticks = itertools.count(0.0, 300.0)  # each reading of the clock, five minutes later
    pauses: list[float] = []
    night = [Step("answers", 0.5, script(tmp_path, "answers", QUOTA_STOP), ())]

    (answers,) = run_steps(
        night,
        0.40,
        tmp_path / "ledger.jsonl",
        tmp_path / "logs",
        tmp_path,
        wait_s=1200,
        pause_s=600,
        sleep=pauses.append,
        clock=lambda: next(ticks),
    )

    # a ten-minute pause and a five-minute re-run leave less than another pause's worth
    assert (pauses, answers["reruns"], answers["failed"]) == ([600], 1, True)
    assert answers["seconds"] == 1200.0  # the first run, the pause and the re-run


def test_a_step_its_cap_stopped_never_runs_again(tmp_path: Path) -> None:
    spend = (
        "import json, os\n"
        "with open(os.environ['FRC_LLM_BUDGET_FILE'], 'a') as f:\n"
        "    print(json.dumps({'usd': float(os.environ['FRC_LLM_BUDGET_USD'])}), file=f)\n"
        f"raise SystemExit({RETRY_LATER})\n"
    )
    pauses: list[float] = []
    night = [Step("answers", 0.5, script(tmp_path, "answers", spend), ())]

    (answers,) = run_steps(
        night,
        0.40,
        tmp_path / "ledger.jsonl",
        tmp_path / "logs",
        tmp_path,
        wait_s=1800,
        sleep=pauses.append,
    )

    assert pauses == []
    assert (answers["stopped_by_cap"], answers["failed"], answers["reruns"]) == (True, False, 0)


def test_without_waiting_a_stopped_step_is_not_run_again(tmp_path: Path) -> None:
    night = [Step("answers", 0.5, script(tmp_path, "answers", QUOTA_STOP), ())]

    (answers,) = run_steps(night, 0.40, tmp_path / "ledger.jsonl", tmp_path / "logs", tmp_path)

    assert (answers["exit"], answers["reruns"], answers["failed"]) == (RETRY_LATER, 0, True)
