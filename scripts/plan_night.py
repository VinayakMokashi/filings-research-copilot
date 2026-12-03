"""Choose a night of the scheduled evaluation: its set, its cap and its date (ADR-0034).

Run by `.github/workflows/nightly.yml` before anything is installed, with the standard
library alone. Prints the plan as `name=value` lines for $GITHUB_OUTPUT; a plan it refuses
goes to stderr, with exit 1.

  python3 scripts/plan_night.py --event schedule
  python3 scripts/plan_night.py --event workflow_dispatch --set auto --budget 0.10

- **A scheduled run** is the week's full run, dated to that week's Sunday in IST, the day
  the schedule starts it (02:00 IST). Run again on a later day (`gh run rerun`), it is still
  that week's full run under the same date: not a slice under the day it ran again.
- **A run by hand** asks for a set, or `auto`: the full set on a Sunday in IST, the slice on
  other days. With a budget it is a trial, capped at most at the set's cap, and its metrics
  aren't kept.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")
CAPS = {"slice": "0.40", "full": "1.20"}  # dollars: 32 of the dev questions, or all 100


def plan(event: str, asked: str, budget: str, now: datetime) -> dict[str, str]:
    """The night's set, its cap in dollars, whether it is a trial, and its date (IST)."""
    today = now.astimezone(IST).date()
    night, chosen = today, asked or "auto"
    if event == "schedule":
        chosen = "full"
        night = today - timedelta(days=today.isoweekday() % 7)  # Sunday is day 7
    elif chosen == "auto":
        chosen = "full" if today.isoweekday() == 7 else "slice"
    if chosen not in CAPS:
        raise ValueError(f"The set must be auto, slice or full, not {chosen!r}.")
    cap, trial = CAPS[chosen], False
    if budget:
        try:
            amount = float(budget)
        except ValueError:
            amount = 0.0
        if not 0 < amount <= float(cap):
            raise ValueError(f"A trial's budget must be above 0 and at most {cap}.")
        cap, trial = budget, True
    return {"set": chosen, "budget": cap, "trial": str(trial).lower(), "date": night.isoformat()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--event", required=True, help="what started the run (github.event_name)")
    parser.add_argument("--set", default="", help="slice, full or auto (empty: auto)")
    parser.add_argument("--budget", default="", help="a trial's cap in dollars (empty: none)")
    args = parser.parse_args(argv)
    try:
        night = plan(args.event, args.set, args.budget, datetime.now(UTC))
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    trial = " (a trial)" if night["trial"] == "true" else ""
    print(
        f"The night of {night['date']}: {night['set']}, ${night['budget']}{trial}.", file=sys.stderr
    )
    for name, value in night.items():
        print(f"{name}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
