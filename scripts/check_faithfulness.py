"""Check whether each answer's sentences are supported by the sources they cite (step 3.7).

Reads data/processed/answers/<run>/<split>/answers.jsonl (dev unless --split test) and
checks every answered question not checked yet, appending the sentence verdicts to
data/processed/faithfulness/<run>/<judge>/checks.jsonl as they arrive (they quote the
answers, so they stay local). Then writes measures for every checked answer of the split,
by id, to eval/results/faithfulness/<run>--<judge>/<split>/:

- `faithful`: every sentence cites a source and is supported by what it cites;
- `supported_share`: the share of an answer's sentences that are supported (a sentence
  that cites nothing counts as unsupported);
- citation precision over all citations of the run, in the summary.

A model that stops the run (a spent quota, an outage) ends it with exit 75 (RETRY_LATER):
run it again later and it carries on where it stopped.

Usage: uv run poe check-faithfulness --run doc-agent-v3-full
       uv run poe check-faithfulness --run copilot-v2 --split test --allow-test   (milestones)
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from copilot.config import get_settings
from copilot.eval.faithfulness import PROMPT_VERSION, ROLE, check
from copilot.eval.report import (
    RESULTS_DIR,
    RETRY_LATER,
    RunSummary,
    stopped_by,
    summarise,
    summarise_by,
    write_run,
)
from copilot.eval.splits import HeldOutError, load_split
from copilot.llm import LLMError, LLMGateway, ModelRole
from copilot.llm.cache import CachedLLM
from copilot.llm.gateway import role_models
from copilot.llm.pacing import PacedLLM
from copilot.logs import configure_logging

METRICS = ["faithful", "supported_share"]


def read_jsonl(path: Path) -> dict[str, dict[str, Any]]:
    """The records in a JSON Lines file by id; empty when the file doesn't exist. A line
    cut short (a kill, a full disk) is skipped, so its question is done again."""
    if not path.exists():
        return {}
    records: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue  # blank, or cut short
        records[record["id"]] = record
    return records


def end_cut_line(path: Path) -> None:
    """End a last line cut short, so the next record starts a line of its own instead of
    joining the fragment."""
    if not path.exists() or not path.stat().st_size:
        return
    with path.open("rb+") as file:
        file.seek(-1, os.SEEK_END)
        if file.read(1) != b"\n":
            file.seek(0, os.SEEK_END)
            file.write(b"\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--run", required=True, help="the answers run to check")
    parser.add_argument("--role", choices=["fast", "strong"], default=ROLE, help="judge model")
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--allow-test", action="store_true", help="open the held-out test split")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    role: ModelRole = args.role

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    try:
        questions = load_split(
            args.split, settings.data_dir / "raw" / "financebench", allow_test=args.allow_test
        )
    except HeldOutError:
        print("FinanceBench's test split is held out. Add --allow-test only for a milestone run.")
        return 2
    answers = read_jsonl(
        settings.data_dir / "processed" / "answers" / args.run / args.split / "answers.jsonl"
    )
    models = role_models(settings)
    name = f"{models[role].rsplit('/', 1)[-1]}-f{PROMPT_VERSION}"
    path = settings.data_dir / "processed" / "faithfulness" / args.run / name / "checks.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = read_jsonl(path)

    # A cache file of its own, so this never appends to a file another run is writing.
    cache = CachedLLM(
        LLMGateway(settings), settings.data_dir / "cache" / "faithfulness.jsonl", models
    )
    llm = PacedLLM(cache, tokens_per_minute=settings.llm_tokens_per_minute)
    todo = [q for q in questions if answers.get(q.id, {}).get("answerable") and q.id not in done]
    print(f"{len(answers)} answers, {len(done)} already checked, {len(todo)} to go")
    end_cut_line(path)
    with path.open("a", encoding="utf-8", newline="\n") as out:
        for number, question in enumerate(todo, start=1):
            answer = answers[question.id]
            sources = {s["number"]: (s["label"], s["text"]) for s in answer["sources"]}
            calculations = [(c["id"], c["expression"], c["value"]) for c in answer["calculations"]]
            try:
                result = check(llm, answer["text"], sources, calculations, role=role)
            except LLMError as exc:
                reason = "a model's quota is used up" if exc.rate_limited else str(exc)[:200]
                print(f"Stopped at {question.id}: {reason}. Run again later.")
                print(stopped_by(exc))
                return RETRY_LATER
            item = {
                "id": question.id,
                "checks": [asdict(c) for c in result.checks],
                "faithful": result.faithful,
                "error": result.error,
                "model": result.model,
                "prompt_version": PROMPT_VERSION,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
            }
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
            out.flush()
            done[question.id] = item
            supported = sum(c.supported is True for c in result.checks)
            print(f"  {number}/{len(todo)} {question.id}: {supported}/{len(result.checks)}")

    checked = [q for q in questions if q.id in done]
    rows = []
    citations = supporting = 0
    for q in checked:
        checks = done[q.id]["checks"]
        cited = [c for c in checks if c["supported"] is not None]
        citations += sum(len(c["cited"]) for c in cited)
        supporting += sum(len(set(c["supporting"]) & set(c["cited"])) for c in cited)
        rows.append(
            {
                "id": q.id,
                "question_type": q.question_type,
                "faithful": float(done[q.id]["faithful"]),
                "supported_share": (
                    sum(c["supported"] is True for c in checks) / len(checks) if checks else 0.0
                ),
                "sentences": len(checks),
                "uncited_sentences": len(checks) - len(cited),
            }
        )
    items = [done[q.id] for q in checked]
    summary = RunSummary(
        suite="faithfulness",
        run=f"{args.run}--{name}",
        split=args.split,
        created=datetime.now(UTC),
        questions=len(rows),
        test_split_opened=args.split == "test",
        system={
            "answers_run": args.run,
            "judge_model": models[role],
            "prompt_version": PROMPT_VERSION,
            "citation_precision": round(supporting / citations, 4) if citations else None,
            "citations": citations,
            "judge_errors": sum(item["error"] is not None for item in items),
            "judge_tokens": sum(i["prompt_tokens"] + i["completion_tokens"] for i in items),
        },
        metrics=summarise(rows, METRICS),
        by={"question_type": summarise_by(rows, METRICS, "question_type")},
    )
    directory = args.results_dir / "faithfulness" / f"{args.run}--{name}" / args.split
    write_run(directory, summary, rows)
    print({metric: round(value.mean, 3) for metric, value in summary.metrics.items()})
    print(f"citation precision {summary.system['citation_precision']}; wrote {directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
