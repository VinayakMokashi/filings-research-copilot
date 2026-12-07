"""The nightly evaluation (step 9.1, ADR-0034): its steps, what it keeps, and when a night
counts as a regression.

Each night the copilot answers a fixed slice of FinanceBench's dev questions (all of them
on Sundays), its answers are judged and checked against their sources, the LLM router
decides the routing set's dev questions, and the data agent answers the SQL set's. Each
step is one of the evaluation scripts, run in a process of its own under the night's
spending cap (`copilot.llm.budget`): a step may spend until the night's ledger reaches its
share of the cap, so a step that spends less leaves the rest to the steps after it. A
step a model stopped, as Groq's free tier does once a model's daily quota is spent, waits
and carries on where it stopped, while the night has waiting left.

A night keeps metrics only: for each question its id, its categories, its scores, its cost
and its time, never a question or an answer, since FinanceBench's licence keeps those out
of the public history. It is compared with the last full run on the questions both
answered, metric by metric, by a paired permutation test, and the night's tests are
adjusted together (Holm): a significant drop is a regression. Correctness is compared only
with a full run the same judge graded, so a night keeps which judges graded it.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from copilot.eval.labels import stratified_sample
from copilot.eval.report import RETRY_LATER, STOPPED_BY
from copilot.eval.stats import bootstrap_ci, exact_interval, holm, paired_test
from copilot.llm.budget import RunBudget

# 32 questions: a measured night of 40 (11 November) cost $0.378 of its $0.40 cap, too
# close to it; 32 leave about a fifth of the cap for nights that cost more (ADR-0034)
SLICE_SIZE = 32
SLICE_SEED = 20261111
ALPHA = 0.05
# How long a night waits before it runs a step a model stopped again
PAUSE_S = 600.0
# The metrics a night is tested on: per question, 1 or 0
TESTED = ("correct", "answered", "routing_accuracy", "sql_accuracy")
# Answers that cite filing pages, so the faithfulness check can read them: the doc agent's
# and the hybrid's, whatever the route, so one the data agent handed on counts too
CITING_KINDS = ("doc", "hybrid")
# After a Python traceback's last header, the first line that isn't indented starts with
# the class of the exception that ended the process, whatever its name, before its message
# ("decimal.InvalidOperation: [...]"), which may run over several lines
_TRACEBACK = "Traceback (most recent call last):"
_EXCEPTION = re.compile(r"([A-Za-z_][\w.]*)(?::|$)")


def choose_slice(
    rows: Sequence[Mapping[str, Any]], size: int = SLICE_SIZE, seed: int = SLICE_SEED
) -> list[str]:
    """`size` ids from a full run's rows, in proportion to each route and question type,
    kept in the rows' order."""
    groups: dict[str, list[str]] = {}
    for row in rows:
        groups.setdefault(f"{row['route']}/{row['question_type']}", []).append(str(row["id"]))
    chosen = stratified_sample(groups, size, seed)
    return [str(row["id"]) for row in rows if row["id"] in chosen]


@dataclass(frozen=True, slots=True)
class Step:
    """An evaluation script, and the share of the night's cap the ledger may reach before
    it stops (counted from the start of the night)."""

    name: str
    share: float
    script: str
    args: tuple[str, ...]


def steps(run: str, results_dir: Path, ids_file: Path | None = None) -> list[Step]:
    """The night's steps in order. Answers come first and get the largest share."""
    results = ("--results-dir", str(results_dir))
    ids = ("--ids", str(ids_file)) if ids_file is not None else ()
    routing = ("--router", "llm", "--role", "strong", "--run", f"{run}-routing")
    return [
        Step("answers", 0.55, "scripts/run_copilot.py", ("--run", run, *ids, *results)),
        Step("judge", 0.62, "scripts/judge_answers.py", ("--run", run, *results)),
        Step("faithfulness", 0.70, "scripts/check_faithfulness.py", ("--run", run, *results)),
        Step("routing", 0.82, "scripts/run_router.py", (*routing, *results)),
        Step("sql", 1.0, "scripts/run_sql_agent.py", ("--run", f"{run}-sql", *results)),
    ]


# What a failed step's record may name of the model call that stopped it: a model id
# ("cerebras/gpt-oss-120b") and an error's class ("APIConnectionError"), nothing else
_MODEL = re.compile(r"[A-Za-z0-9][\w.:/-]{0,99}")
_CLASS = re.compile(r"[A-Za-z_]\w{0,99}")


def failure(log: Path, code: int = 1, start: int = 0) -> dict[str, str | None]:
    """Why a step failed, from its exit code and its last attempt's output (its log from
    byte `start` on).

    `error` says what stopped it: a model's spent quota, another model error, or the class
    of the exception that ended it. When a model stopped it, `model` and `error_type` name
    the call that failed, the role's model and the class of the provider's error, from the
    last line the step printed with them (`copilot.eval.report.stopped_by`); otherwise they
    are None. Never a message, which could quote a question."""
    with log.open("rb") as output:
        output.seek(start)
        lines = output.read().decode("utf-8", errors="replace").splitlines()
    if code == RETRY_LATER:
        quota = any("quota is used up" in line for line in lines)
        error = "a model's quota stayed spent" if quota else "a model call kept failing"
        return {"error": error, **_called(lines)}
    unnamed: dict[str, str | None] = {"model": None, "error_type": None}
    headers = [number for number, line in enumerate(lines) if line.startswith(_TRACEBACK)]
    if headers:
        ended = next((line for line in lines[headers[-1] + 1 :] if line[:1].strip()), "")
        if match := _EXCEPTION.match(ended):
            return {"error": match.group(1), **unnamed}
    return {"error": "no exception in the log", **unnamed}


def _called(lines: Sequence[str]) -> dict[str, str | None]:
    """The model and the error's class on the last `stopped_by` line of `lines`: each None
    when there is no such line, or when it holds anything but a plain model id or class name,
    since the night's record is public."""
    for line in reversed(lines):
        if not line.startswith(STOPPED_BY):
            continue
        try:
            called = json.loads(line.removeprefix(STOPPED_BY))
        except json.JSONDecodeError:
            break
        if not isinstance(called, dict):
            break
        model, kind = called.get("model"), called.get("error_type")
        return {
            "model": model if isinstance(model, str) and _MODEL.fullmatch(model) else None,
            "error_type": kind if isinstance(kind, str) and _CLASS.fullmatch(kind) else None,
        }
    return {"model": None, "error_type": None}


def run_steps(
    night: Sequence[Step],
    budget_usd: float,
    ledger: Path,
    logs: Path,
    cwd: Path,
    *,
    wait_s: float = 0.0,
    pause_s: float = PAUSE_S,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.perf_counter,
) -> list[dict[str, Any]]:
    """Run each step in its own process under its share of the cap, with its output in
    `logs/<step>.log`, and say how each ended: finished, stopped by its cap, or failed.

    A step a model stopped is run again after `pause_s` and carries on where it stopped,
    while the night has some of `wait_s` left: Groq's free tier gives a model's quota back
    as the last day's calls age out (ADR-0034). Each pause and each re-run's own time count
    against `wait_s`: a re-run the model stops again spends minutes starting up and backing
    off first, and the night must end within its job's time."""
    logs.mkdir(parents=True, exist_ok=True)
    outcomes = []
    waiting_left = wait_s
    for step in night:
        cap = round(budget_usd * step.share, 4)
        env = os.environ | {
            "FRC_LLM_BUDGET_USD": str(cap),
            "FRC_LLM_BUDGET_FILE": str(ledger),
            "PYTHONIOENCODING": "utf-8",
        }
        log = logs / f"{step.name}.log"
        began = clock()
        reruns = 0
        while True:
            start = log.stat().st_size if reruns else 0  # where this attempt's output begins
            attempt = clock()
            with log.open("a" if reruns else "w", encoding="utf-8") as output:
                code = subprocess.run(
                    [sys.executable, step.script, *step.args],
                    cwd=cwd,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    check=False,
                ).returncode
            if reruns:
                waiting_left -= clock() - attempt
            spent = RunBudget(ledger, cap).spent()
            if code != RETRY_LATER or spent >= cap or waiting_left < pause_s:
                break
            sleep(pause_s)
            waiting_left -= pause_s
            reruns += 1
        stopped = code != 0 and spent >= cap
        outcome: dict[str, Any] = {
            "step": step.name,
            "exit": code,
            "cap_usd": cap,
            "spent_usd": round(spent, 4),
            "stopped_by_cap": stopped,
            "failed": code != 0 and not stopped,
            "reruns": reruns,
            "seconds": round(clock() - began, 1),
        }
        if outcome["failed"]:
            outcome |= failure(log, code, start)
        outcomes.append(outcome)
    return outcomes


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # a line cut short by a kill
    return rows


def _finished(results_dir: Path, suite: str, run: str) -> Path | None:
    """A finished step's rows file; None when the step didn't finish. A judge's run is named
    after the answers run and the judge (`<run>--<judge>`)."""
    judged = sorted((results_dir / suite).glob(f"{run}--*/dev/items.jsonl"))
    for path in [*judged, results_dir / suite / run / "dev" / "items.jsonl"]:
        if path.exists():
            return path
    return None


def _items(results_dir: Path, suite: str, run: str) -> dict[str, dict[str, Any]]:
    """A finished step's per-question rows by id; empty when the step didn't finish."""
    path = _finished(results_dir, suite, run)
    return {} if path is None else {row["id"]: row for row in _jsonl(path)}


def _grader(results_dir: Path, suite: str, run: str) -> str | None:
    """The judge whose rows `_items` reads, as their run names it ("qwen-3.8-27b-p2")."""
    path = _finished(results_dir, suite, run)
    named = path.parents[1].name if path is not None else ""
    return named.removeprefix(f"{run}--") if named.startswith(f"{run}--") else None


def instruments(results_dir: Path, run: str) -> dict[str, str | None]:
    """What graded the night's answers: the answer judge and the faithfulness check, each a
    model and its prompt version; None for a step that didn't finish. A night records them
    so that `compare` never measures a change of judge as the copilot's (ADR-0014)."""
    return {
        "judge": _grader(results_dir, "correctness", run),
        "checker": _grader(results_dir, "faithfulness", run),
    }


def _judge_error(verdict: Mapping[str, Any] | None) -> float | None:
    """1.0 when the judge's reply for a question couldn't be read, as its rows record it
    (`judge_error`); None when the question wasn't judged or the rows don't say."""
    if verdict is None or verdict.get("judge_error") is None:
        return None
    return float(bool(verdict["judge_error"]))


def _unchecked(answer: Mapping[str, Any]) -> float | None:
    """1.0 when an answer went out without its sentence check, 0.0 when it was checked; None
    when its record doesn't say. A night's run is strict, so a cited answer goes out
    unchecked only when the check's reply couldn't be read (since 7 December 2026)."""
    validation = answer.get("validation")
    if not isinstance(validation, Mapping) or "checked" not in validation:
        return None
    return float(not validation["checked"])


def copilot_rows(
    answers_file: Path, results_dir: Path, run: str, ids: Sequence[str]
) -> list[dict[str, Any]]:
    """The copilot's metrics per question, in `ids`' order, for the questions it answered.

    Its answers file is read rather than its summary, which only a finished run writes, so
    a night cut short by its cap still counts what it answered. Only ids, categories and
    numbers are kept.

    A verdict the judge failed to give (its reply couldn't be read, which the judge counts
    as incorrect) says nothing about the answer: it is kept as `judge_error` and left out
    of `correct`, so a judge failure never reads as the copilot's regression. An answer
    that cites pages also says whether it went out `unchecked`, so a rise in answers whose
    check couldn't be read shows in the night's summary."""
    answers = {row["id"]: row for row in _jsonl(answers_file)}
    judged = _items(results_dir, "correctness", run)
    checked = _items(results_dir, "faithfulness", run)
    rows = []
    for question_id in ids:
        answer = answers.get(question_id)
        if answer is None:
            continue
        verdict, check = judged.get(question_id), checked.get(question_id)
        kind = answer.get("kind", answer.get("route"))
        cites = kind in CITING_KINDS and answer.get("answerable")
        judge_error = _judge_error(verdict)
        rows.append(
            {
                "id": question_id,
                "question_type": answer["question_type"],
                "route": answer.get("route", ""),
                "answered": float(bool(answer.get("answerable"))),
                "correct": None if verdict is None or judge_error else float(verdict["correct"]),
                "judge_error": judge_error,
                "faithful": float(check["faithful"]) if cites and check is not None else None,
                "unchecked": _unchecked(answer) if cites else None,
                "revised": float(answer.get("revisions", 0) > 0),
                "handed_on": float(answer.get("handoff") is not None),
                "cost_usd": round(float(answer.get("cost_usd") or 0.0), 6),
                "seconds": float(answer.get("seconds", 0.0)),
                "similarity": (
                    round(float(answer["similarity"]), 4)
                    if answer.get("similarity") is not None
                    else None
                ),
            }
        )
    return rows


def set_rows(results_dir: Path, suite: str, run: str, keep: Sequence[str]) -> list[dict[str, Any]]:
    """A finished routing or SQL step's rows: the id, the score and the fields in `keep`.
    Both sets are the project's own, so their routes and categories may be published."""
    return [
        {"id": row["id"], "accuracy": float(row["accuracy"])} | {key: row.get(key) for key in keep}
        for row in _items(results_dir, suite, run).values()
    ]


def _mean(rows: Sequence[Mapping[str, Any]], key: str) -> dict[str, float] | None:
    """The mean with its 95% interval: the bootstrap's, or the exact binomial one when a
    share of 1s and 0s reaches 0 or 1, where the bootstrap collapses (ADR-0007)."""
    values = [float(row[key]) for row in rows if row.get(key) is not None]
    if not values:
        return None
    interval = bootstrap_ci(values)
    low, high = interval.low, interval.high
    if set(values) <= {0.0, 1.0} and (low <= 0.0 or high >= 1.0):
        low, high = exact_interval(round(sum(values)), len(values))
    return {"mean": interval.mean, "low": low, "high": high, "n": len(values)}


def summary(
    copilot: Sequence[Mapping[str, Any]],
    routing: Sequence[Mapping[str, Any]],
    sql: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """The night's headline numbers, each with its 95% interval and the questions behind it,
    how many verdicts the judge failed to give, and how many cited answers went out without
    their check (each None when the rows don't say)."""
    seconds = sorted(float(row["seconds"]) for row in copilot)
    errors = [row["judge_error"] for row in copilot if row.get("judge_error") is not None]
    unchecked = [row["unchecked"] for row in copilot if row.get("unchecked") is not None]
    return {
        "correct": _mean(copilot, "correct"),
        "judge_errors": round(sum(errors)) if errors else None,
        "unchecked": round(sum(unchecked)) if unchecked else None,
        "answered": _mean(copilot, "answered"),
        "faithful": _mean(copilot, "faithful"),
        "routing_accuracy": _mean(routing, "accuracy"),
        "sql_accuracy": _mean(sql, "accuracy"),
        "cost_per_question": (
            round(statistics.fmean(row["cost_usd"] for row in copilot), 6) if copilot else None
        ),
        "median_seconds": round(statistics.median(seconds), 2) if seconds else None,
        "p95_seconds": (
            round(seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))], 2) if seconds else None
        ),
    }


def scores(night: Mapping[str, Any], metric: str) -> dict[str, float]:
    """One tested metric of a stored night, by question id."""
    part, key = {
        "correct": ("copilot", "correct"),
        "answered": ("copilot", "answered"),
        "routing_accuracy": ("routing", "accuracy"),
        "sql_accuracy": ("sql", "accuracy"),
    }[metric]
    return {row["id"]: float(row[key]) for row in night.get(part, []) if row.get(key) is not None}


def _same_judge(night: Mapping[str, Any], baseline: Mapping[str, Any]) -> bool:
    """Whether the baseline was graded by the night's judge (its `instruments`); true for a
    night that doesn't say, as nights from before judges were recorded don't."""
    judge = (night.get("instruments") or {}).get("judge")
    return judge is None or judge == (baseline.get("instruments") or {}).get("judge")


def compare(night: Mapping[str, Any], baseline: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Each tested metric against the baseline on the questions both have, Holm-adjusted
    across the night's tests; a significant drop is a regression.

    `correct` is tested only against a baseline graded by the same judge: after a change of
    judge or of its prompt it draws no verdict until a full night the new judge graded
    becomes the baseline."""
    tests: list[dict[str, Any]] = []
    for metric in TESTED:
        if metric == "correct" and not _same_judge(night, baseline):
            continue
        now, before = scores(night, metric), scores(baseline, metric)
        shared = [question_id for question_id in before if question_id in now]
        if not shared:
            continue
        result = paired_test([before[i] for i in shared], [now[i] for i in shared])
        tests.append(
            {
                "metric": metric,
                "questions": len(shared),
                "baseline": round(result.mean_a, 4),
                "night": round(result.mean_b, 4),
                "difference": round(result.difference.mean, 4),
                "low": round(result.difference.low, 4),
                "high": round(result.difference.high, 4),
                "p": result.p_value,
            }
        )
    for test, adjusted in zip(tests, holm([test["p"] for test in tests]), strict=True):
        test["p_holm"] = adjusted
        test["regression"] = adjusted < ALPHA and test["difference"] < 0
    return tests


def history_line(night: Mapping[str, Any]) -> dict[str, Any]:
    """What the trend keeps of a night: everything but the per-question rows."""
    return {key: value for key, value in night.items() if key not in ("copilot", "routing", "sql")}
