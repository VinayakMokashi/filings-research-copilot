"""The answer and scoring scripts open FinanceBench's test split only when asked (ADR-0006),
the copilot's run answers as the API does only when asked, and a run a model stops ends to
be run again later, carrying on where it stopped. Questions here are about an invented
company, with invented figures."""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from copilot.config import Settings
from copilot.eval.financebench import Question
from copilot.eval.report import RETRY_LATER
from copilot.llm import FakeLLM, LLMError, Message, ModelRole

SCRIPTS = ("run_copilot", "answer_questions", "judge_answers", "check_faithfulness")
RecordFactory = Callable[..., dict[str, Any]]
DOC_RESULT = {
    "kind": "doc",
    "answer": {
        "answerable": True,
        "text": "Capital expenditure was $1,577 million [1].",
        "missing": "",
        "error": None,
        "sources": [],
        "cited": [],
        "calculations": [],
    },
}


def script(name: str) -> ModuleType:
    path = Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", SCRIPTS)
def test_the_test_split_stays_closed_without_allow_test(
    name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    module = script(name)
    settings = Settings(_env_file=None, data_dir=tmp_path)
    monkeypatch.setattr(module, "get_settings", lambda: settings)

    args = ["--run", "trial", "--split", "test", "--results-dir", str(tmp_path / "results")]

    assert module.main(args) == 2
    assert "held out" in capsys.readouterr().out
    assert not any(path.is_file() for path in tmp_path.rglob("*"))


@dataclass
class Parts:
    """Stands in for the graph's components; only `strict` matters here."""

    strict: bool = True


def run_copilot_with(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    question_record: RecordFactory,
    events: list[dict[str, Any]],
    values: dict[str, Any],
    *flags: str,
) -> tuple[int, list[bool], Path]:
    """Run scripts/run_copilot.py on one question with a stand-in graph that streams `events`
    and ends in `values`. Returns the exit code, the `strict` each copilot was built with,
    and the answers file."""
    module = script("run_copilot")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    question = Question.model_validate(question_record(7))
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module, "load_split", lambda *args, **kwargs: [question])
    monkeypatch.setattr(module, "build_components", lambda settings, batch: Parts())
    built: list[bool] = []

    class StandIn:
        def __init__(self, parts: Parts, trace: Any) -> None:
            built.append(parts.strict)
            self.graph = SimpleNamespace(
                get_state=lambda config: SimpleNamespace(values=values),
                get_state_history=lambda config: [],
            )

        def stream(self, question: str, thread_id: str) -> list[dict[str, Any]]:
            return events

    monkeypatch.setattr(module, "Copilot", StandIn)
    code = module.main(["--run", "trial", "--results-dir", str(tmp_path / "results"), *flags])
    return code, built, tmp_path / "processed" / "answers" / "trial" / "dev" / "answers.jsonl"


@pytest.mark.parametrize(("flags", "strict"), [((), True), (("--lenient",), False)])
def test_a_lenient_run_lets_an_unreadable_check_pass_as_the_api_does(
    flags: tuple[str, ...],
    strict: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    question_record: RecordFactory,
) -> None:
    unreadable = {"checked": False, "error": "the checker's reply was unreadable"}
    events = [
        {"type": "start", "node": "validate"},
        {"type": "event", "node": "validate", "event": "unreadable"},
    ]
    values = {"route": "doc", "result": DOC_RESULT, "validation": unreadable}

    code, built, answers = run_copilot_with(
        tmp_path, monkeypatch, question_record, events, values, *flags
    )

    assert (code, built) == (0, [strict])
    assert json.loads(answers.read_text(encoding="utf-8"))["validation"] == unreadable


@pytest.mark.parametrize(
    ("events", "result"),
    [
        ([{"type": "event", "node": "revise", "event": "quota"}], DOC_RESULT),
        ([], {"kind": "data", "data": {"status": "ok", "rate_limited": True}}),
    ],
)
def test_a_lenient_run_stops_where_a_spent_quota_shaped_the_reply(
    events: list[dict[str, Any]],
    result: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    question_record: RecordFactory,
) -> None:
    values = {"route": result["kind"], "result": result}

    code, _, answers = run_copilot_with(
        tmp_path, monkeypatch, question_record, events, values, "--lenient"
    )

    assert code == 75
    assert answers.read_text(encoding="utf-8") == ""


# --- A model that stops a judging run ---------------------------------------------------


def invented(number: int) -> Question:
    """A question about an invented company, in FinanceBench's shape, with invented figures."""
    return Question.model_validate(
        {
            "financebench_id": f"acme_{number:03d}",
            "company": "Acme Corp",
            "doc_name": "ACMECORP_2031_10K",
            "question_type": "metrics-generated",
            "question_reasoning": "Information extraction",
            "domain_question_num": None,
            "question": f"What were Acme Corp's widget sales in fiscal 2031 (part {number})?",
            "answer": f"${40 + number} million",
            "justification": None,
            "dataset_subset_label": "OPEN_SOURCE",
            "evidence": [
                {
                    "evidence_text": f"Widget sales were ${40 + number} million.",
                    "doc_name": "ACMECORP_2031_10K",
                    "evidence_page_num": 4,
                    "evidence_text_full_page": f"Widget sales were ${40 + number} million.",
                }
            ],
        }
    )


QUESTIONS = [invented(number) for number in range(1, 5)]
VERDICT = json.dumps({"verdict": "correct", "reason": "The figures match."})
SUPPORTED = json.dumps({"sentences": [{"n": 1, "supported": True, "supporting": [1]}]})


def answer(question: Question) -> dict[str, Any]:
    """The stored answer to an invented question, one cited sentence."""
    figure = question.answer
    return {
        "id": question.id,
        "question_type": question.question_type,
        "answerable": True,
        "text": f"Acme Corp's widget sales were {figure} in fiscal 2031 [1].",
        "missing": "",
        "sources": [{"number": 1, "label": "Acme Corp 10-K, page 5", "text": f"Sales: {figure}."}],
        "calculations": [],
    }


def stops_after(calls: int, reply: str) -> FakeLLM:
    """A model that answers `calls` times, then fails as an outage does."""
    made: list[int] = []

    def respond(messages: Sequence[Message], role: ModelRole) -> str:
        made.append(1)
        if len(made) > calls:
            raise LLMError("Upstream server error (503)")
        return reply

    return FakeLLM(respond)


def judging_run(
    name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, llm: FakeLLM
) -> tuple[int, Path]:
    """scripts/<name>.py on the invented answers with `llm` as the judge; its exit code and
    the file of verdicts it keeps."""
    module = script(name)
    settings = Settings(_env_file=None, data_dir=tmp_path)
    answers = tmp_path / "processed" / "answers" / "trial" / "dev" / "answers.jsonl"
    if not answers.exists():
        answers.parent.mkdir(parents=True)
        answers.write_text("".join(json.dumps(answer(q)) + "\n" for q in QUESTIONS), "utf-8")
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module, "load_split", lambda *args, **kwargs: QUESTIONS)
    monkeypatch.setattr(module, "LLMGateway", lambda settings: llm)
    monkeypatch.setattr(module, "CachedLLM", lambda client, path, models: client)
    monkeypatch.setattr(module, "PacedLLM", lambda client, **kwargs: client)
    code = module.main(["--run", "trial", "--results-dir", str(tmp_path / "results")])
    folder = "judgements" if name == "judge_answers" else "faithfulness"
    (kept,) = (tmp_path / "processed" / folder / "trial").glob("*/*.jsonl")
    return code, kept


@pytest.mark.parametrize(
    ("name", "reply"), [("judge_answers", VERDICT), ("check_faithfulness", SUPPORTED)]
)
def test_a_model_that_stops_a_judging_run_ends_it_to_run_again_later(
    name: str, reply: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    code, kept = judging_run(name, tmp_path, monkeypatch, stops_after(2, reply))

    assert code == RETRY_LATER  # the night waits and runs it again, instead of failing
    assert [json.loads(line)["id"] for line in kept.read_text("utf-8").splitlines()] == [
        "acme_001",
        "acme_002",
    ]
    assert not (tmp_path / "results").exists()  # no summary of half a run

    again = FakeLLM(lambda messages, role: reply)
    code, kept = judging_run(name, tmp_path, monkeypatch, again)

    assert code == 0
    assert len(again.calls) == 2  # it carried on where it stopped
    assert len(kept.read_text("utf-8").splitlines()) == 4
