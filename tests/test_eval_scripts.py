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
from copilot.eval.briefs import BriefCase
from copilot.eval.financebench import Question
from copilot.eval.nightly import set_rows
from copilot.eval.report import RETRY_LATER
from copilot.eval.sql import SqlQuestion
from copilot.llm import FakeLLM, LLMClient, LLMError, Message, ModelRole, user
from copilot.llm.pacing import PacedLLM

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


def invented_record(number: int, **_: Any) -> dict[str, Any]:
    """A question about an invented company, as FinanceBench's file has it, with invented
    figures."""
    return {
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


def invented(number: int) -> Question:
    return Question.model_validate(invented_record(number))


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


OUTAGE_MODEL, OUTAGE_TYPE = "cerebras/qwen-3.8-27b", "InternalServerError"
# The line a run prints as the outage stops it: the model and the error's class, no message
STOPPED_LINE = 'Stopped by a model call: {"model": "cerebras/qwen-3.8-27b", "error_type": "InternalServerError"}'  # noqa: E501


def stops_after(calls: int, reply: str) -> FakeLLM:
    """A model that answers `calls` times, then fails as an outage does."""
    made: list[int] = []

    def respond(messages: Sequence[Message], role: ModelRole) -> str:
        made.append(1)
        if len(made) > calls:
            raise LLMError(
                "Upstream server error (503)", model=OUTAGE_MODEL, error_type=OUTAGE_TYPE
            )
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
    name: str,
    reply: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, kept = judging_run(name, tmp_path, monkeypatch, stops_after(2, reply))

    assert code == RETRY_LATER  # the night waits and runs it again, instead of failing
    printed = capsys.readouterr().out.splitlines()
    assert printed[-1] == STOPPED_LINE  # what a night's record may keep of it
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


def test_each_judged_row_says_whether_the_judge_failed_to_give_a_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[int] = []

    def respond(messages: Sequence[Message], role: ModelRole) -> str:
        made.append(1)
        return "not a verdict" if len(made) == 2 else VERDICT

    code, _ = judging_run("judge_answers", tmp_path, monkeypatch, FakeLLM(respond))

    assert code == 0
    (items,) = (tmp_path / "results").rglob("items.jsonl")
    rows = {row["id"]: row for row in map(json.loads, items.read_text("utf-8").splitlines())}
    assert [rows[q.id]["judge_error"] for q in QUESTIONS] == [False, True, False, False]


# --- A model that fails the data agent --------------------------------------------------

SQL_QUESTIONS = [
    SqlQuestion(
        id=f"s0{number}",
        difficulty="easy",
        category="lookup",
        question=f"What was Acme Corp's widget revenue in fiscal 203{number}?",
        gold_sql="SELECT 1",
        answerable=True,
        expected=[[1.0]],
        split="dev",
    )
    for number in (1, 2, 3)
]


class StandInPipeline:
    """Asks the model once a question, and reports a failed call as text2sql-analyst does:
    an `error` answer with no SQL."""

    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def ask(self, question: str, analyze: bool = True) -> SimpleNamespace:
        try:
            self.client.complete([user(question)], role="strong")
        except LLMError as exc:
            return SimpleNamespace(
                status="error",
                rate_limited=exc.rate_limited,
                sql=None,
                message=f"The language model request failed: {exc}",
                tables_used=[],
                attempts=[],
            )
        return SimpleNamespace(
            status="ok",
            rate_limited=False,
            sql="SELECT 1",
            message="",
            tables_used=["annual_values"],
            attempts=[SimpleNamespace(error=None)],
        )


def test_a_model_failure_stops_the_sql_run_instead_of_scoring_it_wrong(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = script("run_sql_agent")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    model = stops_after(1, "SELECT 1")
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module.sql, "load_questions", lambda split, **kwargs: SQL_QUESTIONS)
    monkeypatch.setattr(module, "batch_client", lambda settings: PacedLLM(model, pause_s=0.0))
    monkeypatch.setattr(
        module, "build_pipeline", lambda settings, client, linking: StandInPipeline(client)
    )

    code = module.main(["--run", "trial", "--results-dir", str(tmp_path / "results")])

    assert code == RETRY_LATER
    assert capsys.readouterr().out.splitlines()[-1] == STOPPED_LINE
    trace = tmp_path / "results" / "sql" / "trial" / "dev" / "trace.jsonl"
    # s02's failed call is no answer: it is asked again when the run resumes
    assert [json.loads(line)["id"] for line in trace.read_text("utf-8").splitlines()] == ["s01"]


def test_a_nights_sql_rows_keep_the_agents_status(tmp_path: Path) -> None:
    fields = script("nightly_eval").SQL_FIELDS
    items = tmp_path / "sql" / "nightly-2031-01-05-full-sql" / "dev" / "items.jsonl"
    items.parent.mkdir(parents=True)
    rows = [
        {"id": "s01", "accuracy": 1.0, "status": "ok", "sql": "SELECT 1", "category": "lookup"},
        {"id": "s02", "accuracy": 0.0, "status": "error", "sql": "", "category": "lookup"},
    ]
    items.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    kept = set_rows(tmp_path, "sql", "nightly-2031-01-05-full-sql", fields)

    assert [(row["id"], row["status"]) for row in kept] == [("s01", "ok"), ("s02", "error")]
    assert all("sql" not in row for row in kept)  # only the set's fields and the score


# --- A line cut short (a kill, a full disk) ---------------------------------------------

CUT = '{"id": "acme_002", "verdict": "corr'  # a record whose writing stopped part way
WRITERS = (
    "run_copilot",
    "answer_questions",
    "judge_answers",
    "check_faithfulness",
    "run_sql_agent",
    "validate_answers",
)


@pytest.mark.parametrize(
    ("name", "reader"),
    [
        ("judge_answers", "read_jsonl"),
        ("check_faithfulness", "read_jsonl"),
        ("run_sql_agent", "read_trace"),
    ],
)
def test_a_resumed_run_reads_past_a_line_cut_short(name: str, reader: str, tmp_path: Path) -> None:
    path = tmp_path / "records.jsonl"
    path.write_text('{"id": "acme_001", "verdict": "correct"}\n\n' + CUT, encoding="utf-8")

    assert list(getattr(script(name), reader)(path)) == ["acme_001"]


def test_the_judge_comparisons_read_past_a_line_cut_short(tmp_path: Path) -> None:
    path = tmp_path / "judgements.jsonl"
    path.write_text('{"id": "acme_001", "verdict": "correct"}\n' + CUT, encoding="utf-8")

    verdicts, errors, _ = script("compare_judges").read_verdicts(path, "verdict")
    assert (verdicts, errors) == ({"acme_001": "correct"}, 0)
    assert [item["id"] for item in script("judge_agreement").read_jsonl(path)] == ["acme_001"]


@pytest.mark.parametrize("name", WRITERS)
def test_a_resumed_run_starts_its_next_record_on_a_line_of_its_own(
    name: str, tmp_path: Path
) -> None:
    module = script(name)
    cut, whole, empty = tmp_path / "cut.jsonl", tmp_path / "whole.jsonl", tmp_path / "empty.jsonl"
    cut.write_bytes(b'{"id": "acme_001"}\n' + CUT.encode())
    whole.write_bytes(b'{"id": "acme_001"}\n')
    empty.write_bytes(b"")

    for path in (cut, whole, empty, tmp_path / "missing.jsonl"):
        module.end_cut_line(path)

    assert cut.read_bytes() == b'{"id": "acme_001"}\n' + CUT.encode() + b"\n"
    assert whole.read_bytes() == b'{"id": "acme_001"}\n'
    assert empty.read_bytes() == b""
    assert not (tmp_path / "missing.jsonl").exists()


def test_a_judging_run_resumes_past_lines_cut_short(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = tmp_path / "processed" / "answers" / "trial" / "dev" / "answers.jsonl"
    answers.parent.mkdir(parents=True)
    lines = [json.dumps(answer(question)) for question in QUESTIONS]
    answers.write_text("\n".join(lines[:3]) + "\n" + lines[3][:40], encoding="utf-8")
    code, kept = judging_run("judge_answers", tmp_path, monkeypatch, stops_after(1, VERDICT))
    assert code == RETRY_LATER
    with kept.open("a", encoding="utf-8") as out:
        out.write(CUT)  # killed while the next verdict was written

    code, kept = judging_run(
        "judge_answers", tmp_path, monkeypatch, FakeLLM(lambda messages, role: VERDICT)
    )

    assert code == 0
    written = kept.read_text(encoding="utf-8").splitlines()
    assert written[1] == CUT  # left on a line of its own, the verdict after it whole
    judged = [json.loads(line)["id"] for line in written[:1] + written[2:]]
    assert judged == ["acme_001", "acme_002", "acme_003"]  # the cut answer waits to be redone


ACME_RESULT = {
    "kind": "doc",
    "answer": {
        "answerable": True,
        "text": "Acme Corp's widget sales were $47 million in fiscal 2031 [1].",
        "missing": "",
        "error": None,
        "sources": [],
        "cited": [],
        "calculations": [],
    },
}


def test_a_copilot_run_writes_a_redone_answer_on_a_line_of_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = tmp_path / "processed" / "answers" / "trial" / "dev" / "answers.jsonl"
    answers.parent.mkdir(parents=True)
    answers.write_text('{"id": "acme_007", "te', encoding="utf-8")
    values = {"route": "doc", "result": ACME_RESULT, "validation": {"checked": False}}

    code, _, path = run_copilot_with(tmp_path, monkeypatch, invented_record, [], values)

    assert code == 0
    fragment, redone = path.read_text(encoding="utf-8").splitlines()
    assert fragment == '{"id": "acme_007", "te'
    assert json.loads(redone)["id"] == "acme_007"


# --- Comparing two judges ---------------------------------------------------------------


def verdict(qid: str, field: str, said: Any, model: str) -> str:
    """A judge's record; a verdict given without a model call names no model."""
    return json.dumps({"id": qid, field: said, "error": None, "model": model}) + "\n"


@pytest.mark.parametrize(
    ("suite", "folder", "file", "field", "said"),
    [
        (
            "correctness",
            "judgements",
            "judgements.jsonl",
            "verdict",
            ("correct", "incorrect", "refused"),
        ),
        ("faithfulness", "faithfulness", "checks.jsonl", "faithful", (True, False, False)),
    ],
)
def test_two_judges_are_compared_only_on_the_answers_both_read(
    suite: str,
    folder: str,
    file: str,
    field: str,
    said: tuple[Any, Any, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    yes, no, unread = said
    module = script("compare_judges")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module, "load_split", lambda *args, **kwargs: QUESTIONS)
    judges = {
        "first": [("acme_001", yes), ("acme_002", yes), ("acme_003", unread), ("acme_004", no)],
        "second": [("acme_001", yes), ("acme_002", no), ("acme_003", unread), ("acme_004", no)],
    }
    for judge, items in judges.items():
        path = tmp_path / "processed" / folder / "trial" / judge / file
        path.parent.mkdir(parents=True)
        # acme_003 declined, or cited nothing: neither judge called a model for it
        lines = [verdict(qid, field, v, "" if qid == "acme_003" else judge) for qid, v in items]
        path.write_text("".join(lines), encoding="utf-8")

    results = tmp_path / "results"
    args = ["first", "second", "--run", "trial", "--suite", suite, "--results-dir", str(results)]
    assert module.main(args) == 0

    run = results / "judge-agreement" / "trial--first--vs--second" / "dev"
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    assert summary["questions"] == 3
    assert summary["system"]["left_out_without_a_model_call"] == 1
    assert summary["system"]["disagreements"] == ["acme_002"]
    assert summary["metrics"]["agree"]["mean"] == pytest.approx(2 / 3)


BRIEF_CASES = [
    BriefCase(
        id=f"b0{number}",
        company="Acme Corp",
        filing="ACMECORP_2031_10K",
        request="Brief me on Acme Corp's widget business in fiscal 2031.",
        rubric=["Gives the widget sales", "Gives the widget margin"],
    )
    for number in (1, 2, 3)
]


def jury_run(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    rows: list[dict[str, Any]],
    reply: str,
    cases: Sequence[BriefCase] = BRIEF_CASES,
) -> tuple[int, dict[str, Any], FakeLLM]:
    """scripts/jury_briefs.py on a brief run's rows, with the second judge replying `reply`."""
    module = script("jury_briefs")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    directory = tmp_path / "results" / "briefs" / "trial" / "dev"
    directory.mkdir(parents=True)
    (directory / "items.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    llm = FakeLLM(lambda messages, role: reply)
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    monkeypatch.setattr(module.briefs, "load_briefs", lambda path: list(cases))
    monkeypatch.setattr(module, "LLMGateway", lambda settings: llm)
    monkeypatch.setattr(module, "CachedLLM", lambda client, path, models: client)
    monkeypatch.setattr(module, "PacedLLM", lambda client, **kwargs: client)
    code = module.main(["--run", "trial", "--results-dir", str(tmp_path / "results")])
    jury = directory / "jury.json"
    return code, json.loads(jury.read_text(encoding="utf-8")) if jury.exists() else {}, llm


BOTH_MET = json.dumps({"items": [{"n": 1, "met": True}, {"n": 2, "met": True}]})


def test_the_brief_jury_compares_only_the_briefs_both_judges_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        {
            "id": "b01",
            "text": "Widget sales rose [1].",
            "met": [True, False],
            "rubric": 0.5,
            "judge": "m",
        },
        {"id": "b02", "text": "", "met": [False, False], "rubric": 0.0, "judge": ""},
        {
            "id": "b03",
            "text": "Sales and margin rose [1].",
            "met": [True, True],
            "rubric": 1.0,
            "judge": "m",
        },
    ]

    code, jury, llm = jury_run(tmp_path, monkeypatch, rows, BOTH_MET)

    assert code == 0
    assert (jury["briefs"], jury["briefs_without_a_model_call"], jury["items"]) == (2, 1, 4)
    assert jury["agreement"] == 0.75  # 3 of the 4 items both judges read
    assert len(llm.calls) == 2


def test_the_brief_jury_scores_both_judges_per_brief(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    longer = BriefCase(
        id="b04",
        company="Acme Corp",
        filing="ACMECORP_2031_10K",
        request="Brief me on Acme Corp's gadget business in fiscal 2031.",
        rubric=["Gives the gadget sales", "Gives the gadget margin", "Names the gadget risks"],
    )
    rows = [
        {
            "id": "b01",
            "text": "Widget sales rose [1].",
            "met": [True, False],
            "rubric": 0.5,
            "judge": "m",
        },
        {
            "id": "b04",
            "text": "Gadgets sold well [1].",
            "met": [True, True, True],
            "rubric": 1.0,
            "judge": "m",
        },
    ]

    # The second judge meets items 1 and 2 of each: 1.0 of b01, 2/3 of b04
    code, jury, _ = jury_run(tmp_path, monkeypatch, rows, BOTH_MET, [*BRIEF_CASES, longer])

    assert code == 0
    assert jury["first_rubric"] == 0.75  # (0.5 + 1.0) / 2, not 4 of 5 items pooled (0.8)
    assert jury["second_rubric"] == round((1.0 + 2 / 3) / 2, 4)
    assert jury["rubric_basis"].startswith("per brief")


# --- Validating stored answers ----------------------------------------------------------

PAGE = {
    "number": 1,
    "doc_name": "ACMECORP_2031_10K",
    "page": 4,
    "label": "Acme Corp 10-K, page 5",
    "text": "Widget sales were $47 million in fiscal 2031, up from $41 million.",
    "tokens": 16,
}
SALES = "Acme Corp's widget sales were $47 million in fiscal 2031 [1]."
SECOND_FAILS = json.dumps(
    {
        "sentences": [
            {"n": 1, "supported": True, "supporting": [1]},
            {"n": 2, "supported": False, "supporting": []},
        ]
    }
)


def stored(text: str) -> dict[str, Any]:
    return {
        "id": "acme_001",
        "answerable": True,
        "text": text,
        "missing": "",
        "error": None,
        "sources": [PAGE],
        "cited": [1],
        "calculations": [],
    }


def validated(text: str, checks: list[str], writes: list[str]) -> tuple[dict[str, Any], FakeLLM]:
    """A stored answer through scripts/validate_answers.py; the result and the writer."""
    writer = FakeLLM(writes)
    result = script("validate_answers").validate(
        stored(text),
        "What were Acme Corp's widget sales in fiscal 2031?",
        PacedLLM(FakeLLM(checks), pause_s=0.0),
        PacedLLM(writer, pause_s=0.0),
    )
    return result, writer


def test_a_labelled_assessment_doesnt_fail_a_stored_answer() -> None:
    text = f"{SALES} Assessment: the widget business is growing [1]."

    result, writer = validated(text, [SECOND_FAILS], [])

    assert writer.calls == []  # passed as the copilot passes it: nothing to revise
    validation = result["validation"]
    assert (validation["faithful_first"], validation["faithful"]) == (True, True)
    assert (validation["revisions"], validation["trimmed"]) == (0, False)
    assert result["text"] == text


def test_a_revision_that_declines_is_set_aside_for_what_was_verified() -> None:
    text = f"{SALES} The company expects to lead the market [1]."
    declined = {"answerable": False, "answer": "", "calculations": [], "missing": "the sales"}

    result, writer = validated(text, [SECOND_FAILS], [json.dumps(declined)])

    assert len(writer.calls) == 1
    assert (result["answerable"], result["text"]) == (True, SALES)
    validation = result["validation"]
    assert (validation["refusal_set_aside"], validation["revisions"]) == (True, 0)
    assert validation["unverified"] == ["The company expects to lead the market [1]."]
