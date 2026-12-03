"""The revisions a Cloud Run service serves, with their shares of its traffic (ADR-0032).

Run by `.github/workflows/deploy.yml` before it rolls each service out, with the standard
library alone (the deploy job installs no packages), on the service's description:

  gcloud run services describe api --format=json > api.json
  python3 scripts/traffic_split.py api.json          # api-00012-abc=100

The output is what `gcloud run services update-traffic --to-revisions` takes, so a deploy
that fails puts back exactly the split that served before it. The latest ready revision
isn't always that: a rollback pins traffic to the revisions it restores, and the build it
rejected stays the latest ready one.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def serving(service: Mapping[str, Any]) -> str:
    """Each revision with a share of the service's traffic, as `name=percent` pairs joined
    by commas, in the description's order. A revision listed twice (a tag beside its share)
    appears once, with its shares added; a tag alone serves nothing."""
    shares: dict[str, int] = {}
    for target in service.get("status", {}).get("traffic") or []:
        name, percent = target.get("revisionName"), int(target.get("percent") or 0)
        if name and percent > 0:
            shares[name] = shares.get(name, 0) + percent
    return ",".join(f"{name}={percent}" for name, percent in shares.items())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("service", type=Path, help="the service's description, as JSON")
    args = parser.parse_args(argv)
    split = serving(json.loads(args.service.read_text(encoding="utf-8")))
    if not split:
        # A live service always serves something: an empty split means the description
        # isn't the one expected, and the deploy stops before it changes this service.
        print(f"No revision serves traffic in {args.service}.", file=sys.stderr)
        return 1
    print(split)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
