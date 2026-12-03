"""The data agent as a tool: exact statistics and a typed, serialisable answer."""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
from text2sql.pipeline import PipelineResult

from copilot.config import Settings
from copilot.llm import FakeLLM, LLMError, Message, ModelRole
from copilot.sql.tool import DataAgent, DataAnswer, column_statistics

SCHEMA = """
CREATE TABLE companies (cik INTEGER PRIMARY KEY, ticker TEXT, name TEXT NOT NULL);
CREATE TABLE annual_values (cik INTEGER, metric TEXT, fiscal_year INTEGER, value REAL);
CREATE TABLE metrics (metric TEXT PRIMARY KEY, label TEXT NOT NULL);
INSERT INTO companies VALUES (66740, 'MMM', '3M'), (21344, 'KO', 'Coca-Cola');
INSERT INTO annual_values VALUES
    (66740, 'capital_expenditure', 2018, 1577000000),
    (21344, 'capital_expenditure', 2018, 1548000000);
INSERT INTO metrics VALUES ('capital_expenditure', 'Capital expenditure');
"""
BY_COMPANY = (
    "SELECT c.name, a.value / 1e6 AS capex FROM annual_values AS a JOIN companies AS c "
    "USING (cik) WHERE a.fiscal_year = 2018 ORDER BY capex DESC"
)


@pytest.fixture
def facts_db(tmp_path: Path) -> Path:
    path = tmp_path / "facts.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
    return path


def _agent(facts_db: Path, selection: str) -> DataAgent:
    def reply(messages: Sequence[Message], role: ModelRole) -> str:
        if role == "strong":
            return f"```sql\n{BY_COMPANY}\n```"
        if "which tables are needed" in messages[0]["content"]:
            return selection
        return json.dumps(
            {"answer": "3M spent the most.", "insights": ["Close race."], "caveats": []}
        )

    return DataAgent.build(Settings(), FakeLLM(reply), db_path=facts_db)


def test_statistics_are_exact_and_name_the_extremes() -> None:
    columns = ["company", "capex", "flag", "note"]
    rows: list[list[Any]] = [
        ["3M", 1577.0, True, None],
        ["Coca-Cola", 1548.0, False, None],
        ["X", None, True, None],
    ]

    (capex,) = column_statistics(columns, rows)

    assert (capex.column, capex.count, capex.total, capex.mean) == ("capex", 2, 3125.0, 1562.5)
    assert (capex.min, capex.min_at, capex.max, capex.max_at) == (1548.0, "Coca-Cola", 1577.0, "3M")
    assert column_statistics(["value"], [[7]])[0].max_at is None


def test_years_and_keys_label_rows_rather_than_count_as_measures() -> None:
    columns = ["cik", "fiscal_year", "capex", "change_id"]
    rows = [[66740, 2018, 1577.0, 1], [66740, 2022, 1749.0, 2]]

    (capex,) = column_statistics(columns, rows)

    assert capex.column == "capex"
    assert (capex.min_at, capex.max_at) == ("2018", "2022")


def test_an_answer_carries_rows_sql_statistics_chart_and_text(facts_db: Path) -> None:
    agent = _agent(facts_db, '{"tables": ["annual_values", "companies"], "answerable": true}')

    answer = agent.ask("Who spent more on capex in 2018, 3M or Coke?")

    assert answer.ok
    assert answer.answer == "3M spent the most."
    assert answer.insights == ["Close race."]
    assert answer.columns == ["name", "capex"]
    assert answer.rows == [["3M", 1577.0], ["Coca-Cola", 1548.0]]
    assert answer.statistics[0].max_at == "3M"
    assert answer.chart is not None
    assert answer.chart.kind == "bar"
    assert answer.sql is not None
    assert answer.sql.startswith("SELECT c.name")
    assert any(hint.startswith('"Coca-Cola" is companies.name') for hint in answer.hints)
    assert DataAnswer.model_validate_json(answer.model_dump_json()) == answer


def test_a_decline_is_a_status_with_the_reason(facts_db: Path) -> None:
    agent = _agent(facts_db, '{"tables": [], "answerable": false, "reason": "No prices."}')

    answer = agent.ask("What is 3M's share price?", analyze=False)

    assert answer.status == "unanswerable"
    assert answer.answer == "No prices."
    assert (answer.rows, answer.statistics, answer.chart, answer.sql) == ([], [], None, None)


def test_a_spent_quota_on_the_analysis_is_reported(facts_db: Path) -> None:
    """The pipeline shows the rows when the written analysis fails; the agent says why."""

    def reply(messages: Sequence[Message], role: ModelRole) -> str:
        if role == "strong":
            return f"```sql\n{BY_COMPANY}\n```"
        if "which tables are needed" in messages[0]["content"]:
            return '{"tables": ["annual_values", "companies"], "answerable": true}'
        raise LLMError("The fast model call failed: quota", rate_limited=True)

    agent = DataAgent.build(Settings(), FakeLLM(reply), db_path=facts_db)

    answer = agent.ask("Who spent more on capex in 2018, 3M or Coke?")
    again = agent.ask("Who spent more on capex in 2018, 3M or Coke?", analyze=False)

    assert answer.ok
    assert answer.rows == [["3M", 1577.0], ["Coca-Cola", 1548.0]]
    assert answer.rate_limited
    assert not again.rate_limited  # each question starts with a clean watch


ACME = """
CREATE TABLE companies (cik INTEGER PRIMARY KEY, ticker TEXT, name TEXT NOT NULL);
CREATE TABLE annual_values (cik INTEGER, metric TEXT, fiscal_year INTEGER, value REAL);
CREATE TABLE metrics (metric TEXT PRIMARY KEY, label TEXT NOT NULL);
INSERT INTO companies VALUES (1001, 'ACME', 'Acme Corp');
INSERT INTO annual_values VALUES (1001, 'revenue', 2022, 1100), (1001, 'revenue', 2023, 1200);
INSERT INTO metrics VALUES ('revenue', 'Revenue');
"""
BY_YEAR = "SELECT fiscal_year, value AS revenue FROM annual_values ORDER BY fiscal_year"
GREW = json.dumps({"answer": "Revenue grew.", "insights": [], "caveats": []})


def _by_thread(tmp_path: Path, settings: Settings, analysis: Callable[[str], str]) -> DataAgent:
    """An agent over Acme's figures whose written analysis is `analysis(thread's name)`."""
    path = tmp_path / "acme.db"
    with sqlite3.connect(path) as conn:
        conn.executescript(ACME)

    def reply(messages: Sequence[Message], role: ModelRole) -> str:
        if role == "strong":
            return f"```sql\n{BY_YEAR}\n```"
        if "which tables are needed" in messages[0]["content"]:
            return '{"tables": ["annual_values"], "answerable": true}'
        return analysis(threading.current_thread().name)

    return DataAgent.build(settings, FakeLLM(reply), db_path=path)


def _refused_or_grew(name: str) -> str:
    """The written analysis: refused for quota reasons in the thread called "refused"."""
    if name == "refused":
        raise LLMError("The fast model call failed: quota", rate_limited=True)
    return GREW


def _ask(agent: DataAgent, name: str, answers: dict[str, DataAnswer]) -> threading.Thread:
    """`agent` asked a question in a thread called `name`, its answer kept in `answers`."""

    def work() -> None:
        answers[name] = agent.ask("How did Acme Corp's revenue change in 2023?")

    thread = threading.Thread(target=work, name=name)
    thread.start()
    return thread


def test_a_refusal_doesnt_show_in_a_question_answered_meanwhile(
    tmp_path: Path, settings: Settings
) -> None:
    """One data agent answers the API's requests and a brief's sections at once."""
    waiting, refused = threading.Event(), threading.Event()

    def analysis(name: str) -> str:
        if name == "answered":
            waiting.set()
            refused.wait(timeout=10)  # the other question is refused while this one runs
        return _refused_or_grew(name)

    agent = _by_thread(tmp_path, settings, analysis)
    answers: dict[str, DataAnswer] = {}
    answered = _ask(agent, "answered", answers)
    assert waiting.wait(timeout=10)
    _ask(agent, "refused", answers).join(timeout=10)
    refused.set()
    answered.join(timeout=10)

    assert answers["refused"].rate_limited
    assert answers["answered"].ok
    assert not answers["answered"].rate_limited


def test_a_question_started_meanwhile_doesnt_clear_a_refusal(
    tmp_path: Path, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    refused, started = threading.Event(), threading.Event()
    agent = _by_thread(tmp_path, settings, _refused_or_grew)
    ask = agent.pipeline.ask

    def pausing(question: str, **options: Any) -> PipelineResult:
        if threading.current_thread().name == "answered":
            started.set()
            return ask(question, **options)
        result = ask(question, **options)  # the written analysis is refused in here
        refused.set()
        started.wait(timeout=10)  # another question starts before this one is answered
        return result

    monkeypatch.setattr(agent.pipeline, "ask", pausing)
    answers: dict[str, DataAnswer] = {}
    first = _ask(agent, "refused", answers)
    assert refused.wait(timeout=10)
    second = _ask(agent, "answered", answers)
    first.join(timeout=10)
    second.join(timeout=10)

    assert answers["refused"].rate_limited
    assert not answers["answered"].rate_limited
