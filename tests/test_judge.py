"""The correctness judge: what it sees, what it skips, and how it reads replies."""

from __future__ import annotations

import json

import pytest

from copilot.eval.judge import (
    Figure,
    closest_figures,
    comparisons,
    distance,
    figures,
    judge,
    judge_messages,
    parse_verdict,
    strip_citations,
)
from copilot.llm import FakeLLM

QUESTION = "What was 3M's capital expenditure in fiscal 2018, in USD millions?"


def test_the_judge_sees_the_reference_and_the_answer_without_citations() -> None:
    messages = judge_messages(
        QUESTION, "$1577.00", "Capex was $1,577 million [3][4].", "Purchases of PP&E."
    )

    prompt = messages[-1]["content"]
    assert messages[0]["role"] == "system"
    assert "Reference answer: $1577.00" in prompt
    assert "How the reference was reached: Purchases of PP&E." in prompt
    assert "Candidate answer: Capex was $1,577 million." in prompt
    assert prompt.endswith("- reference 1577.00, closest candidate figure 1,577: 0.00% apart")
    assert "How the reference" not in judge_messages(QUESTION, "$1577.00", "x", "  ")[-1]["content"]


def test_strip_citations_handles_lists_and_runs() -> None:
    assert strip_citations("It rose [1, 2] to $5 [3][4].") == "It rose to $5."


def test_figures_skip_names_years_and_quarters() -> None:
    text = "3M's FY2022 sales were $32,765 million in 2022 (Q3: 1.9x, up 12.5%) as of Jun'23."

    assert [f.text for f in figures(text)] == ["32,765", "1.9x", "12.5%"]


def test_figures_keep_their_signs() -> None:
    text = (
        "The margin moved -1.5%, the ratio \N{MINUS SIGN}0.12 and the loss $(12.3) million: "
        "(1,234), -$45 and (0.5)%, against (12.5% of sales), 10-12%, 5%-6% and 2017-2018."
    )

    found = [(f.text, f.value, f.percent) for f in figures(text)]

    assert found == [
        ("-1.5%", -1.5, True),
        ("\N{MINUS SIGN}0.12", -0.12, False),
        ("(12.3)", -12.3, False),
        ("(1,234)", -1234.0, False),
        ("-45", -45.0, False),
        ("(0.5)%", -0.5, True),
        ("12.5%", 12.5, True),  # a parenthesis that doesn't close on the figure
        ("10", 10.0, False),  # hyphens and dashes in ranges are no minus signs
        ("12%", 12.0, True),
        ("5%", 5.0, True),
        ("6%", 6.0, True),
    ]
    assert figures("(2020)") == []  # a year in brackets, not a negative figure


def test_a_figure_is_read_whole_with_its_scale() -> None:
    text = "It was $1.58B, 2.4bn, $2.4M, 1.5K, 12.5mn, 4.2X and $15B, though 3M's 10K is none."

    found = [(f.text, f.value) for f in figures(text)]

    assert found == [
        ("1.58B", 1.58),
        ("2.4bn", 2.4),
        ("2.4M", 2.4),
        ("1.5K", 1.5),
        ("12.5mn", 12.5),
        ("4.2X", 4.2),
        ("15B", 15.0),  # a whole number takes a scale after a currency sign only
    ]
    assert comparisons("$1577.00", "Capex was $1.58B in 2018 [1].").endswith(
        "- reference 1577.00, closest candidate figure 1.58B: 0.19% apart"
    )


def test_forms_notes_and_pages_hold_no_figures() -> None:
    text = (
        "Per the 10-K, an 8-K, Form 10-Q, Form S-1, Form 4, Note 12, page 45, Item 7, Item 7A, "
        "Section 404 and Exhibit 99.1, after COVID-19, the margin was 12%."
    )

    assert [f.text for f in figures(text)] == ["12%"]
    assert comparisons("10%", "Per the 10-K, the margin was 12% [1].").endswith(
        "- reference 10%, closest candidate figure 12%: 20.00% apart"
    )


def test_a_sign_never_hides_behind_the_distance() -> None:
    fell, rose = Figure("-1.5%", -1.5, True), Figure("1.5%", 1.5, True)

    assert distance(fell, rose) == 0.0  # sizes: an answer may write "fell by 1.5%"
    assert comparisons("-1.5%", "Operating margin rose 1.5% [2].") == (
        "Computed comparisons:\n"
        "- reference -1.5%, closest candidate figure 1.5%: 0.00% apart; the signs differ"
    )
    assert comparisons("(1,234)", "A loss of 1,234 [1], a change of -1,234 [2].").endswith(
        "- reference (1,234), closest candidate figure -1,234: 0.00% apart"
    )  # on a tie, the figure with the reference's sign


def test_distance_allows_for_scale_and_percent_notation() -> None:
    reference = Figure("8.70", 8.70, percent=False)

    assert distance(reference, Figure("8,738", 8738.0, percent=False)) == pytest.approx(
        0.0044, abs=1e-4
    )
    assert distance(Figure("25%", 25.0, True), Figure("0.25", 0.25, False)) == pytest.approx(0.0)
    assert distance(Figure("25%", 25.0, True), Figure("30%", 30.0, True)) == pytest.approx(0.2)


def test_a_percentage_is_scaled_only_the_way_a_fraction_is_written() -> None:
    plain, percent = Figure("0.25", 0.25, percent=False), Figure("25%", 25.0, percent=True)

    assert distance(plain, percent) == pytest.approx(0.0)
    assert distance(percent, plain) == pytest.approx(0.0)
    # $1577.00 in USD millions is not 15.77%, nor 24.5% $2,450 million
    assert distance(Figure("1577.00", 1577.0, False), Figure("15.77%", 15.77, True)) > 0.9
    assert distance(Figure("24.5%", 24.5, True), Figure("2,450", 2450.0, False)) > 0.9
    # so the answer's own figure is the closest, and the judge sees how far off it is
    assert comparisons("$1577.00", "Capex was $1,373 million, 15.77% of sales [1].").endswith(
        "- reference 1577.00, closest candidate figure 1,373: 12.94% apart"
    )


def test_comparisons_pair_each_reference_figure_with_the_closest() -> None:
    pairs = closest_figures("No: 0.96, below 1x, and 0.96 again.", "It was 0.847, near 1.0.")

    assert [(ref.text, close.text if close else None) for ref, close, _ in pairs] == [
        ("0.96", "1.0"),
        ("1x", "1.0"),
    ]
    assert (
        comparisons("Yes.", "It rose 5%.")
        == "Computed comparisons: the reference gives no figures."
    )
    assert "the candidate gives no figures" in comparisons("$1577.00", "It went up.")


def test_a_refusal_needs_no_judge_call() -> None:
    fake = FakeLLM([])

    refused = judge(fake, QUESTION, "$1577.00", "", answered=False)
    empty = judge(fake, QUESTION, "$1577.00", " [1] ")

    assert (refused.verdict, empty.verdict) == ("refused", "refused")
    assert fake.calls == []


def test_the_judge_asks_the_fast_model_for_json_and_reads_the_verdict() -> None:
    fake = FakeLLM(['```json\n{"verdict": "correct", "reason": "Same figure."}\n```'])

    result = judge(fake, QUESTION, "$1577.00", "Capex was $1,577 million [3].")

    assert (result.verdict, result.reason) == ("correct", "Same figure.")
    assert fake.calls[0].role == "fast"
    assert fake.calls[0].extra["response_format"] == {"type": "json_object"}


def test_an_unreadable_verdict_counts_against_the_answer() -> None:
    result = judge(FakeLLM(["I think it is right."]), QUESTION, "$1577.00", "$1,577 million")
    odd = judge(
        FakeLLM([json.dumps({"verdict": "partly"})]), QUESTION, "$1577.00", "$1,577 million"
    )

    assert result.verdict == "incorrect"
    assert result.error is not None
    assert odd.verdict == "incorrect"
    assert odd.error is not None
    with pytest.raises(ValueError, match="valid verdict"):
        parse_verdict('{"reason": "no verdict"}')
