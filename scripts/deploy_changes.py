"""Whether a push to main changes what the images hold since the last deploy (ADR-0032).

Run by the `changes` job of `.github/workflows/ci.yml`, with the standard library alone
(the job installs nothing):

  python3 scripts/deploy_changes.py >> "$GITHUB_OUTPUT"      # deploy=true or deploy=false

The push is compared with the commit of the newest `production` deployment that succeeded,
from GitHub's deployments API, not with the commit before the push: a push whose own run
never deployed (cancelled while it waited behind another run, failed checks, a deploy that
was rolled back) leaves its change undeployed, and a later push must still deploy it. When
no such deployment is found, its commit isn't in the history, or GitHub can't be asked, the
push deploys: a needless deploy costs a few minutes, a missed one leaves old code live.

Reads what Actions sets (GITHUB_SHA, GITHUB_REPOSITORY, GITHUB_API_URL) and the job's token
in GH_TOKEN, which needs `deployments: read`. Why it decided goes to stderr, for the log.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from typing import Any

# The paths the images are built from: every file the Dockerfile copies, what decides which
# files the build sees (.dockerignore), and the data bundle's pin. README.md and LICENSE
# are copied too, but only as the package's metadata, so a change there isn't deployed.
IMAGE_PATHS = re.compile(
    r"^(src/|Dockerfile$|\.dockerignore$|pyproject\.toml$|uv\.lock$|eval/(routing|results)/"
    r"|data/reference/(companies\.csv|facts_descriptions\.json)$|infra/data-bundle\.json$)"
)
ENVIRONMENT = "production"
LOOKED_AT = 30  # the newest deployments looked at; when none of them succeeded, deploy

Fetch = Callable[[str], Any]
Changed = Callable[[str, str], list[str] | None]


def holds_image_change(paths: Iterable[str]) -> bool:
    """Whether any of the paths is one the images are built from."""
    return any(IMAGE_PATHS.match(path) for path in paths)


def last_deployed(fetch: Fetch, repository: str) -> str | None:
    """The commit of the newest `production` deployment that succeeded, or None."""
    deployments = fetch(
        f"/repos/{repository}/deployments?environment={ENVIRONMENT}&per_page={LOOKED_AT}"
    )
    for deployment in sorted(deployments, key=lambda found: found["created_at"], reverse=True):
        statuses = fetch(f"/repos/{repository}/deployments/{deployment['id']}/statuses")
        if any(status.get("state") == "success" for status in statuses):
            return str(deployment["sha"])
    return None


def github(api_url: str, token: str) -> Fetch:
    """GET requests to GitHub's REST API, read as JSON."""

    def fetch(path: str) -> Any:
        request = urllib.request.Request(
            api_url.rstrip("/") + path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "deploy-changes",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    return fetch


def changed_paths(base: str, head: str) -> list[str] | None:
    """The files that differ between two commits, a renamed file under both its names;
    None when `base` isn't a commit in this history."""
    known = subprocess.run(
        ["git", "cat-file", "-e", f"{base}^{{commit}}"], capture_output=True, check=False
    )
    if known.returncode != 0:
        return None
    diff = subprocess.run(
        ["git", "diff", "--no-renames", "--name-only", base, head],
        capture_output=True,
        text=True,
        check=True,
    )
    return diff.stdout.splitlines()


def decide(base: str | None, head: str, changed: Changed) -> tuple[bool, str]:
    """Whether to deploy `head`, given the last deploy's commit, and why."""
    if base is None:
        return True, f"no {ENVIRONMENT} deployment that succeeded was found"
    paths = changed(base, head)
    if paths is None:
        return True, f"the last deploy's commit, {base[:7]}, isn't in this history"
    if holds_image_change(paths):
        return True, f"what the images hold changed since the last deploy, {base[:7]}"
    return False, f"nothing the images hold changed since the last deploy, {base[:7]}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.parse_args(argv)
    try:
        fetch = github(
            os.environ.get("GITHUB_API_URL", "https://api.github.com"), os.environ["GH_TOKEN"]
        )
        base = last_deployed(fetch, os.environ["GITHUB_REPOSITORY"])
        deploy, why = decide(base, os.environ["GITHUB_SHA"], changed_paths)
    except Exception as exc:  # whatever went wrong, deploying is the safe side
        deploy, why = True, f"the last deploy couldn't be found ({type(exc).__name__})"
    print(f"{'Deploy' if deploy else 'No deploy'}: {why}.", file=sys.stderr)
    print(f"deploy={str(deploy).lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
