"""Faithfulness: splitting answers into cited sentences, and reading the judge's checks."""

from __future__ import annotations

import json

from copilot.eval.faithfulness import check, faithfulness_messages, sentences
from copilot.llm import FakeLLM

NNBSP = "\N{NARROW NO-BREAK SPACE}"
SOURCES = {
    1: ("3M, Form 10-K for fiscal 2022, PDF page 48", "Purchases of PP&E (1,749)"),
    5: ("3M, Form 10-K for fiscal 2022, PDF page 46", "Property, plant and equipment - net 9,178"),
}


def test_sentences_keep_citations_after_the_full_stop_and_skip_decimals() -> None:
    text = (
        f"Capex was $1.749{NNBSP}billion{NNBSP}[1]. It was 19.06% of PP&E of $9.178 billion. [5] "
        "U.S. GAAP applies. Margins fell [1, 5]"
    )

    found = sentences(text)

    assert [s.text for s in found] == [
        f"Capex was $1.749{NNBSP}billion{NNBSP}[1].",
        "It was 19.06% of PP&E of $9.178 billion. [5]",
        "U.S. GAAP applies.",
        "Margins fell [1, 5]",
    ]
    assert [s.cited for s in found] == [[1], [5], [], [1, 5]]
    assert sentences("A [1]. B [7].", valid=[1])[1].cited == []


def test_a_bare_no_stands_alone_like_a_bare_yes() -> None:
    def pieces(text: str) -> list[str]:
        return [s.text for s in sentences(text)]

    assert pieces("Yes. Revenue rose 5% [1].") == ["Yes.", "Revenue rose 5% [1]."]
    assert pieces("No. Revenue rose 5% [1].") == ["No.", "Revenue rose 5% [1]."]
    assert pieces("It is in the 10-K. Net income was $1.2 billion [1].") == [
        "It is in the 10-K.",
        "Net income was $1.2 billion [1].",
    ]
    assert pieces("The shares are Class A. Each has one vote [1].") == [
        "The shares are Class A.",
        "Each has one vote [1].",
    ]
    assert len(pieces("J. P. Morgan and U.S. Steel grew [1].")) == 1  # initials go on
    accepts = json.dumps({"sentences": [{"n": 1, "supported": True}]})
    assert not check(FakeLLM([accepts]), "No. Revenue rose 5% [1].", SOURCES).faithful


def test_an_uncited_sentence_is_never_folded_into_a_cited_one() -> None:
    def pieces(text: str) -> list[str]:
        return [s.text for s in sentences(text)]

    cited = "Net income was $1.2 billion [1]."
    for uncited in ("3M also cut 2,500 jobs.", "$1.6 billion went to buybacks.", "eBay grew."):
        assert pieces(f"{cited} {uncited}") == [cited, uncited]
    assert pieces("- Revenue rose 5% [1]\n- Margins will double\n- Net income fell [1]") == [
        "- Revenue rose 5% [1]",
        "- Margins will double",
        "- Net income fell [1]",
    ]
    assert pieces("1. Revenue rose [1].\n2. Margins fell [5].") == [
        "1. Revenue rose [1].",
        "2. Margins fell [5].",
    ]
    # before a number or a lower-case word, a full stop may end an abbreviation
    assert len(pieces("On Dec. 31, No. 5 of Fig. 3 and rent, etc. and taxes rose [1].")) == 1
    accepts = json.dumps({"sentences": [{"n": 1, "supported": True}]})
    assert not check(FakeLLM([accepts]), f"{cited} 3M also cut 2,500 jobs.", SOURCES).faithful


def test_the_judge_sees_only_the_cited_sources_and_the_calculations() -> None:
    checked = sentences("It was 19.06% of PP&E [1][5].")
    calculations = [
        ("c1", "1749/9178*100", 19.056439311396817),
        ("c2", "c1 / 4", 4.764109827849204),  # builds on c1, so it needs c1's name
        ("c3", "1749 * 19.634", 34339.866),
        ("c4", "1749 / 0", None),
    ]

    prompt = faithfulness_messages(checked, SOURCES, calculations)[1]["content"]

    assert "[5] 3M, Form 10-K for fiscal 2022, PDF page 46\nProperty" in prompt
    assert (
        "computed figures:\n- c1 = 1749/9178*100 = 19.056439\n- c2 = c1 / 4 = 4.76411\n"
        "- c3 = 1749 * 19.634 = 34,339.866\n\n"  # not 3.434e+04
    ) in prompt
    assert "c4" not in prompt
    assert prompt.endswith("1. It was 19.06% of PP&E [1][5]. (cites 1, 5)")


def test_check_reads_verdicts_and_counts_supporting_citations() -> None:
    reply = {
        "sentences": [
            {"n": 1, "supported": True, "supporting": [1]},
            {"n": 2, "supported": False, "supporting": []},
        ]
    }
    fake = FakeLLM([json.dumps(reply)])

    result = check(fake, "Capex was $1,749 million [1]. It rose [1][5]. So 3M is fine.", SOURCES)

    assert [c.supported for c in result.checks] == [True, False, None]
    assert (result.cited_sentences, result.supported_sentences) == (2, 1)
    assert (result.citations, result.supporting_citations) == (3, 1)
    assert not result.faithful
    assert fake.calls[0].role == "fast"


def test_uncited_answers_need_no_call_and_bad_replies_count_against() -> None:
    fake = FakeLLM([])

    uncited = check(fake, "Capex was $1,749 million.", SOURCES)
    broken = check(FakeLLM(["no idea"]), "Capex was $1,749 million [1].", SOURCES)

    assert fake.calls == []
    assert [c.supported for c in uncited.checks] == [None]
    assert [c.supported for c in broken.checks] == [False]
    assert broken.error is not None
    assert check(
        FakeLLM([json.dumps({"sentences": [{"n": 1, "supported": True}]})]), "A [1].", SOURCES
    ).faithful


def test_a_reply_without_one_verdict_for_each_sentence_is_an_error() -> None:
    text = "Capex was $1,749 million [1]. It rose [1][5]."

    def reply(*numbers: int) -> str:
        return json.dumps({"sentences": [{"n": n, "supported": True} for n in numbers]})

    for wrong in (reply(), reply(1), reply(0, 1), reply(1, 1), reply(0, 1, 2)):
        result = check(FakeLLM([wrong]), text, SOURCES)

        assert result.error is not None
        assert [c.supported for c in result.checks] == [False, False]
    for right in (reply(2, 1), reply(1, 2, 3)):  # an entry past the last sentence shifts none
        result = check(FakeLLM([right]), text, SOURCES)

        assert (result.error, result.faithful) == (None, True)
