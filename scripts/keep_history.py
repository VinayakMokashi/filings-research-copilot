"""Keep a run's line in an eval-history trend file, in place of a line the same run kept.

Run by `.github/workflows/nightly.yml` when it keeps a night (ADR-0034), with the standard
library alone:

  python3 scripts/keep_history.py night/history.json history/nightly/history.jsonl \
      --key date --key set

A night run again (`gh run rerun`) under the same date and set takes the place of the line
an earlier attempt kept, so the trend counts each night once; a new night's line goes at
the end. Every other line is kept as it was, even one that isn't JSON.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def same_run(line: str, run: Mapping[str, Any]) -> bool:
    """Whether a trend line is the run's: the same value at each of the run's keys."""
    try:
        record = json.loads(line)
    except json.JSONDecodeError:
        return False
    return isinstance(record, dict) and all(
        key in record and record[key] == value for key, value in run.items()
    )


def kept(line: str, trend: Sequence[str], keys: Sequence[str]) -> list[str]:
    """The trend's lines with `line` in place of the first line of the same run, and without
    any later one; `line` goes at the end when the run has none. Blank lines are dropped."""
    if not keys:
        raise ValueError("A run needs at least one key to be told apart.")
    record = json.loads(line)
    lines = [old for old in trend if old.strip()]
    if not isinstance(record, dict) or any(key not in record for key in keys):
        return [*lines, line]  # a line that can't be matched is only added
    run = {key: record[key] for key in keys}
    matches = [index for index, old in enumerate(lines) if same_run(old, run)]
    if not matches:
        return [*lines, line]
    return [
        line if index == matches[0] else old
        for index, old in enumerate(lines)
        if index == matches[0] or index not in matches
    ]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("line", type=Path, help="the file holding the run's line")
    parser.add_argument("trend", type=Path, help="the trend file, one JSON line per run")
    parser.add_argument("--key", action="append", required=True, help="a field naming the run")
    args = parser.parse_args(argv)
    line = args.line.read_text(encoding="utf-8").strip()
    trend = args.trend.read_text(encoding="utf-8").splitlines() if args.trend.exists() else []
    lines = kept(line, trend, args.key)
    args.trend.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    before = [old for old in trend if old.strip()]
    what = "Added a line to" if len(lines) > len(before) else "Replaced the same run's line in"
    print(f"{what} {args.trend}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
