"""Eval run records: per-question rows, a summary with confidence intervals, and comparisons.

A run directory holds three files:

- `items.jsonl`: one row per question, with its id, every metric and the prediction;
- `summary.json`: what ran, on which split, and each metric's mean with its interval;
- `summary.md`: the same summary as tables, for reading on GitHub.

Rows hold question ids and predictions only, never benchmark text.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from copilot.eval.stats import (
    CONFIDENCE,
    RESAMPLES,
    PairedComparison,
    bootstrap_ci,
    holm,
    paired_test,
)

if TYPE_CHECKING:
    from copilot.llm.base import LLMError

RESULTS_DIR = Path("eval/results")
# The exit code of a run a model stopped (a spent quota, an outage): run it again later and
# it carries on where it stopped (sysexits' EX_TEMPFAIL)
RETRY_LATER = 75
# How the line a run prints as a model call stops it begins (`stopped_by`)
STOPPED_BY = "Stopped by a model call:"


def stopped_by(error: LLMError) -> str:
    """The line a run prints as it exits with RETRY_LATER because a model call failed: the
    role's model and the class of the provider's error, as JSON, which a night's record
    keeps (`copilot.eval.nightly.failure`). Never the error's message: it can quote the
    prompt, and so a benchmark question."""
    called = {"model": error.model, "error_type": error.error_type or type(error).__name__}
    return f"{STOPPED_BY} {json.dumps(called)}"


class MetricSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mean: float
    low: float
    high: float


class GroupSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    questions: int
    metrics: dict[str, MetricSummary]


class RunSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    suite: str
    run: str
    split: str
    created: datetime
    questions: int
    test_split_opened: bool
    system: dict[str, Any] = Field(default_factory=dict)
    confidence: float = CONFIDENCE
    resamples: int = RESAMPLES
    metrics: dict[str, MetricSummary]
    by: dict[str, dict[str, GroupSummary]] = Field(default_factory=dict)


def summarise(
    rows: Sequence[Mapping[str, Any]], metrics: Sequence[str], *, seed: int = 0
) -> dict[str, MetricSummary]:
    """Each metric's mean over the rows, with a bootstrap interval."""
    summaries = {}
    for name in metrics:
        interval = bootstrap_ci([float(row[name]) for row in rows], seed=seed)
        summaries[name] = MetricSummary(mean=interval.mean, low=interval.low, high=interval.high)
    return summaries


def summarise_by(
    rows: Sequence[Mapping[str, Any]], metrics: Sequence[str], key: str, *, seed: int = 0
) -> dict[str, GroupSummary]:
    """`summarise` within each value of `key` (for example each question type)."""
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for row in rows:
        groups.setdefault(str(row[key]), []).append(row)
    return {
        group: GroupSummary(questions=len(members), metrics=summarise(members, metrics, seed=seed))
        for group, members in sorted(groups.items())
    }


def write_run(directory: Path, summary: RunSummary, rows: Sequence[Mapping[str, Any]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "items.jsonl").open("w", encoding="utf-8", newline="\n") as items:
        for row in rows:
            items.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (directory / "summary.json").write_text(
        summary.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (directory / "summary.md").write_text(render_markdown(summary), encoding="utf-8", newline="\n")


def read_rows(directory: Path) -> list[dict[str, Any]]:
    with (directory / "items.jsonl").open(encoding="utf-8") as items:
        return [json.loads(line) for line in items if line.strip()]


def read_summary(directory: Path) -> RunSummary:
    return RunSummary.model_validate_json((directory / "summary.json").read_text(encoding="utf-8"))


def render_markdown(summary: RunSummary) -> str:
    level = f"{summary.confidence:.0%}"
    header = (
        f"{summary.questions} questions, {level} bootstrap intervals "
        f"({summary.resamples:,} resamples), {summary.created:%Y-%m-%d %H:%M} UTC"
    )
    if summary.test_split_opened:
        header += ". The held-out test split was opened for this run."
    lines = [
        f"# {summary.suite}: {summary.run} ({summary.split})",
        "",
        header,
        "",
        f"| Metric | Mean | {level} interval |",
        "|---|---|---|",
        *(
            f"| {name} | {m.mean:.3f} | {m.low:.3f} to {m.high:.3f} |"
            for name, m in summary.metrics.items()
        ),
    ]
    for key, groups in summary.by.items():
        # A metric that only makes sense over the whole run (such as kappa) has no column.
        names = [n for n in summary.metrics if all(n in g.metrics for g in groups.values())]
        label = key.replace("_", " ")
        lines += [
            "",
            f"## By {label}",
            "",
            f"| {label.capitalize()} | Questions | " + " | ".join(names) + " |",
            "|---" * (len(names) + 2) + "|",
        ]
        for group, result in groups.items():
            cells = (
                f"{result.metrics[n].mean:.3f} ({result.metrics[n].low:.2f} to "
                f"{result.metrics[n].high:.2f})"
                for n in names
            )
            lines.append(f"| {group} | {result.questions} | " + " | ".join(cells) + " |")
    if summary.system:
        system = json.dumps(summary.system, indent=2, sort_keys=True)
        lines += ["", "## System", "", "```json", system, "```"]
    return "\n".join(lines) + "\n"


def _matched(
    baseline: Path, candidate: Path, metric: str, where: Mapping[str, str] | None
) -> tuple[list[float], list[float]]:
    """Both runs' values of `metric`, question by question, for the questions `where` keeps.

    `where` keeps the rows whose fields have the given values, such as
    {"question_type": "metrics-generated"}; the two runs must then cover the same questions.
    """
    splits = {read_summary(baseline).split, read_summary(candidate).split}
    if len(splits) > 1:
        raise ValueError(f"The runs are on different splits: {', '.join(sorted(splits))}.")
    conditions = (where or {}).items()

    def values(directory: Path) -> dict[str, float]:
        return {
            row["id"]: float(row[metric])
            for row in read_rows(directory)
            if all(str(row.get(field)) == value for field, value in conditions)
        }

    a, b = values(baseline), values(candidate)
    if a.keys() != b.keys():
        raise ValueError(
            f"The runs cover different questions: {len(a.keys() - b.keys())} only in the "
            f"baseline, {len(b.keys() - a.keys())} only in the candidate."
        )
    if not a:
        raise ValueError("No questions are left to compare.")
    ids = sorted(a)
    return [a[i] for i in ids], [b[i] for i in ids]


def compare_runs(
    baseline: Path,
    candidate: Path,
    metric: str,
    *,
    seed: int = 0,
    where: Mapping[str, str] | None = None,
) -> PairedComparison:
    """A paired test of `candidate` against `baseline` on one metric, matched by question id.

    `where` limits the test to some questions, such as one question type.
    """
    a, b = _matched(baseline, candidate, metric, where)
    return paired_test(a, b, seed=seed)


def outcome_table(
    baseline: Path, candidate: Path, metric: str, *, where: Mapping[str, str] | None = None
) -> dict[str, int] | None:
    """For a yes-or-no metric, the questions both runs get, each run alone, and neither.

    None when the metric takes values other than 0 and 1.
    """
    a, b = _matched(baseline, candidate, metric, where)
    if not set(a) | set(b) <= {0.0, 1.0}:
        return None
    pairs = Counter(zip(a, b, strict=True))
    return {
        "both": pairs[(1.0, 1.0)],
        "baseline only": pairs[(1.0, 0.0)],
        "candidate only": pairs[(0.0, 1.0)],
        "neither": pairs[(0.0, 0.0)],
    }


@dataclass(frozen=True, slots=True)
class FamilyResult:
    """One candidate's paired comparison with the baseline, and its Holm-adjusted p-value."""

    run: str
    comparison: PairedComparison
    adjusted_p: float


def compare_family(
    baseline: Path, candidates: Sequence[Path], metric: str, *, seed: int = 0
) -> list[FamilyResult]:
    """`compare_runs` for each candidate, with p-values adjusted across the family (Holm)."""
    comparisons = [compare_runs(baseline, candidate, metric, seed=seed) for candidate in candidates]
    adjusted = holm([comparison.p_value for comparison in comparisons])
    return [
        FamilyResult(read_summary(candidate).run, comparison, p)
        for candidate, comparison, p in zip(candidates, comparisons, adjusted, strict=True)
    ]
