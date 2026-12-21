"""The workflows' wiring, and the small scripts they run on the runner's own Python.

Workflows can't run offline, so these tests read them as data: which jobs may mint an
identity token and where the job's own token goes, what the deploy rolls back to and when,
and whether every step output a workflow reads is one a step writes. The scripts the
workflows call are tested as functions, on invented descriptions, deployments and commits.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
NAMES = sorted(path.name for path in WORKFLOWS.glob("*.yml"))


def script(name: str) -> ModuleType:
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workflow(name: str) -> dict[str, Any]:
    loaded = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def steps(job: dict[str, Any]) -> list[dict[str, Any]]:
    return list(job.get("steps", []))


def step(job: dict[str, Any], name: str) -> dict[str, Any]:
    (found,) = [s for s in steps(job) if s.get("name") == name or s.get("id") == name]
    return found


def texts(value: Any) -> Iterator[str]:
    """Every string in a parsed workflow value, keys and values."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from texts(item)
    elif isinstance(value, list):
        for item in value:
            yield from texts(item)


# --- Every workflow ---------------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_every_workflow_reads_as_jobs_of_steps(name: str) -> None:
    jobs = workflow(name)["jobs"]

    assert jobs
    for job in jobs.values():
        assert "steps" in job or "uses" in job


_STEP_REF = re.compile(r"steps\.([A-Za-z_][\w-]*)\.(outputs\.([A-Za-z_][\w-]*)|outcome|conclusion)")
_NEEDS_REF = re.compile(r"needs\.([A-Za-z_][\w-]*)\.outputs\.([A-Za-z_][\w-]*)")
_SCRIPT = re.compile(r"scripts/\w+\.py")


def writes(run_step: dict[str, Any], output: str) -> bool:
    """Whether a run step writes `output`: in its own text, or in a script it runs."""
    run = str(run_step.get("run", ""))
    sources = [run] + [(ROOT / found).read_text(encoding="utf-8") for found in _SCRIPT.findall(run)]
    return any(f"{output}=" in source or f'"{output}"' in source for source in sources)


@pytest.mark.parametrize("name", NAMES)
def test_every_step_output_a_workflow_reads_is_written(name: str) -> None:
    jobs = workflow(name)["jobs"]
    for job_name, job in jobs.items():
        by_id = {s["id"]: s for s in steps(job) if "id" in s}
        for text in texts(job):
            for step_id, _, output in _STEP_REF.findall(text):
                assert step_id in by_id, f"{name}: {job_name} reads a step {step_id!r}"
                if output and "run" in by_id[step_id]:
                    assert writes(by_id[step_id], output), f"{name}: {step_id}.{output}"
            for needed, output in _NEEDS_REF.findall(text):
                needs = job.get("needs", [])
                assert needed in ([needs] if isinstance(needs, str) else needs)
                assert output in jobs[needed].get("outputs", {}), f"{name}: {needed}.{output}"


# --- Who may sign in to Google Cloud ----------------------------------------------------

# Each workflow that signs in, and the one account it signs in as. Workload identity
# federation lets each account be used only by its own workflow file
# (infra/terraform/bootstrap), so a job may never borrow another's.
ACCOUNTS = {
    "deploy.yml": "GCP_DEPLOYER_SA",
    "nightly.yml": "GCP_EVAL_SA",
    "canary.yml": "GCP_CANARY_SA",
}


def signs_in(job: dict[str, Any]) -> bool:
    """Whether a job signs in to Google Cloud: by an auth step, or in the deploy it calls."""
    return job.get("uses") == "./.github/workflows/deploy.yml" or any(
        s.get("uses", "").startswith("google-github-actions/auth@") for s in steps(job)
    )


@pytest.mark.parametrize("name", ["ci.yml", *ACCOUNTS])
def test_only_the_jobs_that_sign_in_to_google_cloud_may_mint_an_id_token(name: str) -> None:
    loaded = workflow(name)

    assert "id-token" not in loaded.get("permissions", {})
    for job_name, job in loaded["jobs"].items():
        minted = job.get("permissions", {}).get("id-token") == "write"
        assert minted == signs_in(job), f"{name}: {job_name}"


@pytest.mark.parametrize(("name", "account"), ACCOUNTS.items())
def test_each_workflow_signs_in_as_its_own_account(name: str, account: str) -> None:
    auth = [
        s
        for job in workflow(name)["jobs"].values()
        for s in steps(job)
        if s.get("uses", "").startswith("google-github-actions/auth@")
    ]

    assert auth
    for found in auth:
        assert found["with"]["service_account"] == f"${{{{ vars.{account} }}}}"


# --- Where the job's own token goes -----------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_no_checkout_leaves_the_jobs_token_on_the_runner(name: str) -> None:
    for job in workflow(name)["jobs"].values():
        for found in steps(job):
            if found.get("uses", "").startswith("actions/checkout@"):
                assert found["with"]["persist-credentials"] is False, f"{name}: {found}"


@pytest.mark.parametrize(
    ("name", "given"),
    [
        ("canary.yml", {"Keep the day's metrics", "Open an issue on a failure"}),
        ("nightly.yml", {"Keep the night's metrics", "Open an issue on a regression"}),
    ],
)
def test_the_jobs_token_reaches_only_the_push_and_the_issue(name: str, given: set[str]) -> None:
    for job in workflow(name)["jobs"].values():
        holding = {s["name"] for s in steps(job) if "github.token" in "".join(texts(s))}
        assert holding <= given
        for found in steps(job):
            if found.get("name", "").startswith("Keep the"):
                run = found["run"]
                assert found["env"]["PUSH_TOKEN"] == "${{ github.token }}"
                assert 'git "${auth[@]}" push' in run
                assert 'git "${auth[@]}" pull' in run
                assert "git push" not in run
                assert "git pull" not in run


# --- The deploy's rollback --------------------------------------------------------------


def described(*traffic: dict[str, Any]) -> dict[str, Any]:
    """A service's description as `gcloud run services describe --format=json` gives it."""
    return {
        "kind": "Service",
        "metadata": {"name": "api"},
        "status": {"latestReadyRevisionName": "api-00012-new", "traffic": list(traffic)},
    }


@pytest.mark.parametrize(
    ("traffic", "split"),
    [
        # On the latest revision, as after a deploy that passed
        (
            [{"latestRevision": True, "percent": 100, "revisionName": "api-00012-new"}],
            "api-00012-new=100",
        ),
        # Pinned by a rollback: the latest ready revision (rejected) serves nothing
        ([{"percent": 100, "revisionName": "api-00010-old"}], "api-00010-old=100"),
        # Split between two, with a tag that serves nothing and one listed twice
        (
            [
                {"percent": 90, "revisionName": "api-00010-old"},
                {"percent": 10, "revisionName": "api-00011-mid"},
                {"revisionName": "api-00012-new", "tag": "trial", "url": "https://trial---api"},
                {"percent": 0, "revisionName": "api-00009-older"},
            ],
            "api-00010-old=90,api-00011-mid=10",
        ),
        (
            [
                {"percent": 60, "revisionName": "api-00010-old"},
                {"percent": 40, "revisionName": "api-00010-old", "tag": "stable"},
            ],
            "api-00010-old=100",
        ),
    ],
)
def test_the_rollback_target_is_the_split_that_served(
    traffic: list[dict[str, Any]], split: str
) -> None:
    assert script("traffic_split").serving(described(*traffic)) == split


def test_a_description_without_serving_revisions_stops_the_rollout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    module = script("traffic_split")
    good, empty = tmp_path / "good.json", tmp_path / "empty.json"
    good.write_text(json.dumps(described({"percent": 100, "revisionName": "api-1"})), "utf-8")
    empty.write_text(json.dumps({"status": {}}), encoding="utf-8")

    assert module.main([str(good)]) == 0
    assert capsys.readouterr().out == "api-1=100\n"
    assert module.main([str(empty)]) == 1
    assert capsys.readouterr().out == ""


def test_a_deploy_rolls_back_when_it_fails_or_is_cancelled() -> None:
    job = workflow("deploy.yml")["jobs"]["deploy"]
    rollout, rollback = step(job, "rollout"), step(job, "Roll back to the previous revisions")

    assert "scripts/traffic_split.py" in rollout["run"]
    assert "latestReadyRevisionName" not in rollout["run"]
    condition = rollback["if"]
    assert "failure()" in condition
    assert "cancelled()" in condition
    assert "steps.rollout.outcome != 'skipped'" in condition
    # Every service is tried, and the step still fails when one couldn't be moved back
    assert '--to-revisions "$serving"' in rollback["run"]
    assert "failed=1" in rollback["run"]
    assert rollback["run"].rstrip().endswith('exit "$failed"')
    assert steps(job)[-1] is rollback
    assert 0 < job["timeout-minutes"] <= 120
    assert 0 < rollback["timeout-minutes"] <= job["timeout-minutes"]


def test_a_deploy_refuses_a_commit_older_than_the_live_one_before_building() -> None:
    job = workflow("deploy.yml")["jobs"]["deploy"]
    order = steps(job)
    check = step(job, "Check: this commit holds the one the live API runs")
    first_build = next(i for i, s in enumerate(order) if "build-push-action" in s.get("uses", ""))

    assert order[0]["with"]["fetch-depth"] == 0  # the history the check needs
    assert order.index(check) < first_build < order.index(step(job, "rollout"))
    assert check["env"]["ID_TOKEN"] == "${{ steps.live_token.outputs.id_token }}"
    assert '"$API_URL/health"' in check["run"]
    assert 'git merge-base --is-ancestor "$live" "$GITHUB_SHA"' in check["run"]
    assert "exit 1" in check["run"]


def test_every_request_the_deploy_makes_has_a_time_limit() -> None:
    job = workflow("deploy.yml")["jobs"]["deploy"]
    runs = [s["run"] for s in steps(job) if "run" in s]

    curls = [line for run in runs for line in run.splitlines() if re.search(r"\bcurl\b", line)]
    assert curls
    for line in curls:
        assert "--max-time" in line, line


# curl's long options these workflows use, with whether each takes a value
CURL_OPTIONS = {
    "--max-time": True,
    "--retry": True,
    "--retry-delay": True,
    "--retry-all-errors": False,
}


@pytest.mark.parametrize("name", NAMES)
def test_every_curl_option_is_one_curl_knows_with_its_value(name: str) -> None:
    for text in texts(workflow(name)):
        for line in text.splitlines():
            if not re.search(r"\bcurl\b", line):
                continue
            words = line.split()
            for index, word in enumerate(words):
                if not word.startswith("--"):
                    continue
                assert word in CURL_OPTIONS, f"{name}: {line.strip()}"
                if CURL_OPTIONS[word]:
                    assert re.fullmatch(r"\d+", words[index + 1]), f"{name}: {line.strip()}"


# --- What a push to main deploys --------------------------------------------------------

Fetch = Callable[[str], Any]


def deployment(number: int, sha: str, day: int) -> dict[str, Any]:
    """A deployment as GitHub's REST API lists it."""
    created = f"2026-12-{day:02d}T10:00:00Z"
    return {"id": number, "sha": sha, "environment": "production", "created_at": created}


def github(
    deployments: list[dict[str, Any]], states: dict[int, list[str]]
) -> tuple[Fetch, list[str]]:
    """A stand-in for GitHub's API: the deployments, and each one's statuses."""
    asked: list[str] = []

    def fetch(path: str) -> Any:
        asked.append(path)
        if path.endswith("/statuses"):
            number = int(path.split("/deployments/")[1].split("/")[0])
            return [{"state": state} for state in states[number]]
        return deployments

    return fetch, asked


A, B, C = "a" * 40, "b" * 40, "c" * 40


def test_the_last_deploy_is_the_newest_production_deployment_that_succeeded() -> None:
    module = script("deploy_changes")
    deployments = [deployment(3, C, 3), deployment(1, A, 1), deployment(2, B, 2)]
    fetch, asked = github(
        deployments,
        {3: ["failure", "in_progress", "queued"], 2: ["inactive", "success", "queued"], 1: []},
    )
    none_succeeded, _ = github(deployments, {3: ["failure"], 2: ["error"], 1: ["queued"]})

    assert module.last_deployed(fetch, "owner/repo") == B
    assert asked == [
        "/repos/owner/repo/deployments?environment=production&per_page=30",
        "/repos/owner/repo/deployments/3/statuses",
        "/repos/owner/repo/deployments/2/statuses",
    ]
    assert module.last_deployed(none_succeeded, "owner/repo") is None
    assert module.last_deployed(github([], {})[0], "owner/repo") is None


@pytest.mark.parametrize(
    ("base", "paths", "deploy"),
    [
        (None, ["docs/README.md"], True),  # no deploy found
        (B, None, True),  # the last deploy's commit isn't in the history
        (B, ["docs/eval/nightly.md", "README.md", "tests/test_api.py", "scripts/ask.py"], False),
        (B, ["docs/eval/nightly.md", "src/copilot/api/app.py"], True),
        (B, ["uv.lock"], True),
        (B, ["infra/data-bundle.json"], True),
        (B, ["eval/results/copilot/dev/summary.json"], True),
        (B, ["eval/labels/answer-correctness.jsonl"], False),
        # The reference files the API, MCP server and worker read at start
        (B, ["data/reference/facts_descriptions.json"], True),
        (B, ["data/reference/companies.csv"], True),
        (B, ["data/reference/financebench_manifest.json"], False),
        (B, [".dockerignore"], True),
    ],
)
def test_a_push_deploys_when_what_the_images_hold_changed(
    base: str | None, paths: list[str] | None, deploy: bool
) -> None:
    compared: list[tuple[str, str]] = []

    def changed(old: str, new: str) -> list[str] | None:
        compared.append((old, new))
        return paths

    assert script("deploy_changes").decide(base, C, changed)[0] is deploy
    assert compared == ([] if base is None else [(base, C)])


def git(repo: Path, *args: str) -> str:
    command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
    command += ["-c", "commit.gpgsign=false", *args]
    return subprocess.run(command, cwd=repo, capture_output=True, text=True, check=True).stdout


def commit(repo: Path, files: dict[str, str]) -> str:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", "--all")
    git(repo, "commit", "-q", "-m", "change")
    return git(repo, "rev-parse", "HEAD").strip()


def test_a_change_whose_run_never_deployed_is_deployed_with_the_next_push(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = script("deploy_changes")
    git(tmp_path, "init", "-q", "-b", "main")
    deployed = commit(tmp_path, {"src/app.py": "one\n", "docs/notes.md": "one\n"})
    cancelled = commit(tmp_path, {"src/app.py": "two\n"})  # its run waited and was replaced
    pushed = commit(tmp_path, {"docs/notes.md": "two\n"})
    git(tmp_path, "mv", "src/app.py", "docs/app.py")
    git(tmp_path, "commit", "-q", "-m", "move")
    moved = git(tmp_path, "rev-parse", "HEAD").strip()
    monkeypatch.chdir(tmp_path)

    # The commit before the push alone would say nothing the images hold changed
    assert module.decide(cancelled, pushed, module.changed_paths)[0] is False
    assert module.decide(deployed, pushed, module.changed_paths)[0] is True
    assert module.changed_paths(deployed, pushed) == ["docs/notes.md", "src/app.py"]
    # A file moved out of src/ is a change to what the images hold
    assert module.changed_paths(pushed, moved) == ["docs/app.py", "src/app.py"]
    assert module.changed_paths("f" * 40, pushed) is None


def test_the_filter_says_deploy_whenever_the_last_deploy_cant_be_found(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = script("deploy_changes")
    monkeypatch.setenv("GITHUB_SHA", C)
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GH_TOKEN", "token")
    fetch, _ = github([deployment(2, B, 2)], {2: ["success"]})
    monkeypatch.setattr(module, "github", lambda url, token: fetch)
    monkeypatch.setattr(module, "changed_paths", lambda old, new: ["docs/eval/nightly.md"])

    assert module.main([]) == 0
    assert capsys.readouterr().out == "deploy=false\n"

    def refused(path: str) -> Any:
        raise OSError("HTTP Error 403: Resource not accessible by integration")

    monkeypatch.setattr(module, "github", lambda url, token: refused)
    assert module.main([]) == 0
    out = capsys.readouterr()
    assert out.out == "deploy=true\n"
    assert "couldn't be found (OSError)" in out.err


def test_ci_asks_the_filter_with_read_access_to_deployments() -> None:
    job = workflow("ci.yml")["jobs"]["changes"]
    diff = step(job, "diff")

    assert job["permissions"] == {"contents": "read", "deployments": "read"}
    assert steps(job)[0]["with"]["fetch-depth"] == 0
    assert diff["run"].startswith("python3 scripts/deploy_changes.py")
    assert diff["env"] == {"GH_TOKEN": "${{ github.token }}"}
    assert "github.event.before" not in "".join(texts(job))


# Copied into the images only as the package's metadata, so a change there isn't deployed
METADATA = {"README.md", "LICENSE"}


def copied() -> list[str]:
    """Every path the Dockerfile copies from the build's own files (not from a stage)."""
    sources = []
    for line in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines():
        words = line.split()
        if not words or words[0] != "COPY":
            continue
        flags = [word for word in words[1:] if word.startswith("--")]
        if any(flag.startswith("--from=") for flag in flags):
            continue
        sources += [word for word in words[1:-1] if not word.startswith("--")]
    return sources


def sent() -> list[str]:
    """Every path .dockerignore lets the build see."""
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    return [line[1:].rstrip("/") for line in lines if line.startswith("!")]


@pytest.mark.parametrize("paths", [copied, sent], ids=["copied", "sent"])
def test_a_change_to_anything_the_images_hold_is_deployed(paths: Callable[[], list[str]]) -> None:
    module = script("deploy_changes")
    found = paths()

    assert "data/reference/companies.csv" in found
    for path in found:
        if path in METADATA:
            continue
        inside = path + "/any.py" if (ROOT / path).is_dir() else path
        assert module.holds_image_change([inside]), path


# --- The images CI builds ---------------------------------------------------------------


def test_ci_runs_the_ui_script_in_the_ui_image_not_only_its_imports() -> None:
    check = step(workflow("ci.yml")["jobs"]["images"], "Check")["run"]
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    # The script the image serves (its CMD runs it from /app), run headless inside it
    assert "streamlit run src/copilot/ui/app.py" in dockerfile
    assert "filings-copilot-ui:ci python - <<'EOF'" in check
    assert 'AppTest.from_file("/app/src/copilot/ui/app.py"' in check
    assert "raise SystemExit(0 if app.title and not app.exception else 1)" in check
    assert (ROOT / "src" / "copilot" / "ui" / "app.py").is_file()


# --- The weekly evaluation's nights -----------------------------------------------------


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """A moment of December 2026 in IST (Sunday the 6th; 29 November a Sunday too)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone(timedelta(hours=5, minutes=30)))


@pytest.mark.parametrize(
    ("event", "asked", "now", "chosen", "night"),
    [
        # The schedule's own start: Saturday 20:30 UTC is Sunday 02:00 IST
        ("schedule", "", datetime(2026, 12, 5, 20, 30, tzinfo=UTC), "full", "2026-12-06"),
        # Run again on Monday, or on Saturday night: still that Sunday's full run
        ("schedule", "", at(7, 10), "full", "2026-12-06"),
        ("schedule", "", at(12, 23, 59), "full", "2026-12-06"),
        ("schedule", "", at(6, 0, 1), "full", "2026-12-06"),
        ("schedule", "", at(3, 9), "full", "2026-11-29"),
        # By hand: auto by the weekday in IST, or the set asked for, dated that day
        ("workflow_dispatch", "auto", at(6, 9), "full", "2026-12-06"),
        ("workflow_dispatch", "", at(7, 9), "slice", "2026-12-07"),
        ("workflow_dispatch", "full", at(9, 9), "full", "2026-12-09"),
        ("workflow_dispatch", "slice", at(6, 9), "slice", "2026-12-06"),
    ],
)
def test_a_night_is_planned_by_its_event_and_a_rerun_keeps_its_sunday(
    event: str, asked: str, now: datetime, chosen: str, night: str
) -> None:
    planned = script("plan_night").plan(event, asked, "", now)

    cap = {"full": "1.20", "slice": "0.40"}[chosen]
    assert planned == {"set": chosen, "budget": cap, "trial": "false", "date": night}


def test_a_trial_is_capped_by_its_set(capsys: pytest.CaptureFixture[str]) -> None:
    module = script("plan_night")

    trial = module.plan("workflow_dispatch", "slice", "0.10", at(7, 9))
    assert (trial["budget"], trial["trial"]) == ("0.10", "true")
    for budget in ("0.50", "0", "-1", "a dollar"):
        with pytest.raises(ValueError, match=r"at most 0\.40"):
            module.plan("workflow_dispatch", "slice", budget, at(7, 9))
    with pytest.raises(ValueError, match="auto, slice or full"):
        module.plan("workflow_dispatch", "weekly", "", at(7, 9))

    assert module.main(["--event", "workflow_dispatch", "--set", "full", "--budget", "2"]) == 1
    refused = capsys.readouterr()
    assert refused.out == ""  # nothing reaches $GITHUB_OUTPUT
    assert "at most 1.20" in refused.err
    assert module.main(["--event", "schedule", "--set", "", "--budget", ""]) == 0
    names = [line.split("=")[0] for line in capsys.readouterr().out.splitlines()]
    assert names == ["set", "budget", "trial", "date"]


NIGHTS = [
    '{"date": "2026-11-22", "set": "full", "partial": false}',
    '{"date": "2026-11-25", "set": "slice", "partial": false}',
    '{"date": "2026-11-29", "set": "full", "partial": true}',
    '{"date": "2026-11-29", "set": "slice", "partial": false}',
]


@pytest.mark.parametrize(
    ("line", "trend", "expected"),
    [
        # A new night goes at the end
        (
            '{"date": "2026-12-06", "set": "full"}',
            NIGHTS,
            [*NIGHTS, '{"date": "2026-12-06", "set": "full"}'],
        ),
        # A night run again takes its earlier line's place; the other set's line stays
        (
            '{"date": "2026-11-29", "set": "full", "partial": false}',
            NIGHTS,
            [*NIGHTS[:2], '{"date": "2026-11-29", "set": "full", "partial": false}', NIGHTS[3]],
        ),
        # A night kept twice before is kept once; a line that isn't JSON stays as it was
        (
            '{"date": "2026-11-22", "set": "full", "partial": false, "n": 2}',
            [NIGHTS[0], "not json", "", NIGHTS[0]],
            ['{"date": "2026-11-22", "set": "full", "partial": false, "n": 2}', "not json"],
        ),
        ('{"date": "2026-12-06", "set": "full"}', [], ['{"date": "2026-12-06", "set": "full"}']),
    ],
)
def test_a_night_run_again_takes_the_place_of_its_line(
    line: str, trend: list[str], expected: list[str]
) -> None:
    assert script("keep_history").kept(line, trend, ["date", "set"]) == expected


def test_the_trend_file_is_rewritten_with_the_nights_line(tmp_path: Path) -> None:
    module = script("keep_history")
    line, trend = tmp_path / "history.json", tmp_path / "history.jsonl"
    trend.write_text("\n".join(NIGHTS) + "\n", encoding="utf-8")
    line.write_text('{"date": "2026-11-29", "set": "full", "partial": false}\n', "utf-8")

    assert module.main([str(line), str(trend), "--key", "date", "--key", "set"]) == 0
    assert (
        trend.read_bytes().decode()
        == "\n".join(
            [*NIGHTS[:2], '{"date": "2026-11-29", "set": "full", "partial": false}', NIGHTS[3]]
        )
        + "\n"
    )
    with pytest.raises(ValueError, match="at least one key"):
        module.kept(NIGHTS[0], NIGHTS, [])


def test_the_nightly_plans_and_keeps_its_night_with_the_scripts() -> None:
    job = workflow("nightly.yml")["jobs"]["evaluate"]
    planned, keep = step(job, "plan"), step(job, "Keep the night's metrics")

    assert planned["env"]["EVENT"] == "${{ github.event_name }}"
    assert "python3 scripts/plan_night.py --event" in planned["run"]
    assert "TZ=Asia/Kolkata" not in planned["run"]
    assert "scripts/keep_history.py" in keep["run"]
    assert "--key date --key set" in keep["run"]
    assert ">> history/nightly/history.jsonl" not in keep["run"]


# --- The canary's job summary -----------------------------------------------------------


def test_the_canary_summary_shows_a_false_answer_or_verdict_as_false() -> None:
    job = workflow("canary.yml")["jobs"]["ask"]
    table = step(job, "Summarise the day")["run"]

    # jq's `//` takes false for missing, so it would leave these cells blank
    assert 'def cell: if . == null then "" else tostring end;' in table
    for field in ("answered", "judged", "faithful"):
        assert rf"\(.{field} | cell)" in table
        assert f".{field} //" not in table


# --- The keepalive ----------------------------------------------------------------------


def triggers(name: str) -> dict[str, Any]:
    """A workflow's triggers: YAML 1.1 reads the key `on` as true."""
    loaded: dict[Any, Any] = workflow(name)
    found = loaded.get("on", loaded.get(True))
    assert isinstance(found, dict), name
    return found


def keepalive() -> dict[str, Any]:
    (job,) = workflow("keepalive.yml")["jobs"].values()
    (found,) = steps(job)
    return found


def test_the_keepalive_keeps_every_scheduled_workflow_on() -> None:
    scheduled = {name for name in NAMES if "schedule" in triggers(name)}

    assert set(keepalive()["env"]["SCHEDULED"].split()) == scheduled
    assert {"canary.yml", "keepalive.yml"} <= scheduled
    assert "nightly.yml" not in scheduled  # run by hand only since 21 December 2026


def test_the_keepalive_may_only_enable_workflows() -> None:
    loaded = workflow("keepalive.yml")
    (job,) = loaded["jobs"].values()

    assert loaded["permissions"] == {"contents": "read"}
    assert job["permissions"] == {"actions": "write"}


def test_the_keepalive_enables_only_what_is_on_or_was_turned_off_for_inactivity() -> None:
    run = keepalive()["run"]
    arm = re.search(r"^\s*active \| disabled_inactivity\)$", run, re.MULTILINE)

    # A workflow turned off by hand (disabled_manually) falls to the last arm and stays off
    assert arm is not None
    assert run.count("--method PUT") == 1
    assert arm.end() < run.index("--method PUT") < run.index("*)")
