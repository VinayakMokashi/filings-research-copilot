"""The copilot's web UI (step 6.3): a chat over the API and a page of evaluation results.

- **Ask:** questions stream through `POST /v1/ask`, and with "Write a brief" on, requests
  for a research brief through `POST /v1/brief`. While the copilot works, the current step
  shows ("Choosing who answers...", "Checking every cited sentence..."); then the answer,
  with how the question was read when it was a follow-up, the chart and table of a query's
  result, every source (a filing page opens in place, the facts database shows its SQL),
  the steps with their times, and thumbs up or down, kept through `POST /v1/feedback`.
  The page says what a rating keeps. After a thumbs down on an answer from the filings,
  "Try another answer" asks for a second answer by another model setting, and the
  reader's pick between the two is kept through `POST /v1/preference` (step 9.2). An
  answer streams into the session, not into one run of the page, so a click or a page
  switch while it comes doesn't lose it, and the page's inputs wait until it has come.
- **Search:** passages from the filings for a reader's words, with no model involved: the
  list interleaves two ways of searching, and the passages a reader opens show which serves
  readers better (step 9.4, `POST /v1/search`).
- **Results:** the headline numbers of the evaluations, read from eval/results.

An open page holds a websocket, which on Cloud Run keeps the UI's CPU billed, so after
`FRC_UI_IDLE_MINUTES` without input the page leaves for a static one (`static/paused.html`,
served with `server.enableStaticServing`), and its "Continue" starts the app again.

Run `poe ui` (Streamlit on 127.0.0.1:8501) while `poe api` serves the API; `FRC_API_URL`
points it elsewhere.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from copilot.api.client import (
    STEPS,
    CopilotClient,
    Event,
    PageUnavailableError,
    visitor_from_forwarded,
)
from copilot.config import Settings
from copilot.eval.stats import exact_interval

SETTINGS = Settings()
API_URL = SETTINGS.api_url
RESULTS = Path(__file__).resolve().parents[3] / "eval" / "results"
DATABASE = "facts-database"
# Where a page left without input goes: static/paused.html, beside this script
PAUSED_PAGE = "/app/static/paused.html"
# What counts as input for that limit
ACTIVITY = ("pointermove", "pointerdown", "keydown", "wheel", "scroll", "touchstart")

# What the copilot covers: the doc agent searches the filings, the data agent the figures
SUBTITLE = (
    "Questions about 84 SEC filings from 32 public companies, and reported figures for 40, "
    "answered with a source for every sentence."
)
# What a rating keeps (ADR-0035)
RATING_NOTE = (
    "A rating keeps your question, this answer and how it was made, to improve the copilot. "
    "Nothing that identifies you is kept."
)
# A cited page the API couldn't serve; nothing is kept, so opening it again asks again
UNAVAILABLE = "The page couldn't be loaded just now; close it and open it again to retry."
RETRYABLE = ("doc", "hybrid")  # routes whose answers another model setting can write again
PICKS = {"The first": "first", "The second": "second", "Neither": "neither"}
# What the search page keeps (ADR-0038)
SEARCH_NOTE = (
    "Passages from the filings closest to your words; no model is involved. The list mixes "
    "two ways of searching, and the passages you open show which works better. Only which "
    "passages are opened is kept, never your words."
)

EXAMPLES = (
    "What was 3M's capital expenditure in 2018?",
    "How did Boeing's revenue change from 2019 to 2022, and what drove the recovery?",
    "What does Netflix's 2017 10-K say about competition?",
    "Which companies do you cover?",
)
# (area, what, run folder under eval/results, metric)
HEADLINES = (
    (
        "Copilot",
        "Correct on FinanceBench's held-out test split",
        "correctness/copilot-v2--qwen-3.8-27b-p2/test",
        "correct",
    ),
    (
        "Copilot",
        "Correct on FinanceBench dev",
        "correctness/copilot-v2--qwen-3.8-27b-p2/dev",
        "correct",
    ),
    (
        "Routing",
        "LLM router, first prompt (r1), held-out test split",
        "routing/llm-gpt-oss-120b/test",
        "accuracy",
    ),
    (
        "Routing",
        "LLM router, deployed prompt (r2), dev; not run on test",
        "routing/llm-r2-gpt-oss-120b-cerebras/dev",
        "accuracy",
    ),
    (
        "Routing",
        "Semantic fallback, held-out test split",
        "routing/semantic-masked-centroid/test",
        "accuracy",
    ),
    (
        "Retrieval",
        "Recall@10 of the doc agent's search",
        "retrieval/page_bge-small-dense-rw-multi-hyde-decompose-understood/dev",
        "recall@10",
    ),
    (
        "Doc agent",
        "Correct on FinanceBench dev",
        "correctness/doc-agent-v4-full--qwen3.8-27b-p2/dev",
        "correct",
    ),
    (
        "Validator",
        "Faithful after the validator loop",
        "faithfulness/doc-agent-v4-validated--qwen3.8-27b-f1/dev",
        "faithful",
    ),
    (
        "Validator",
        "Correct after the validator loop",
        "correctness/doc-agent-v4-validated--qwen3.8-27b-p2/dev",
        "correct",
    ),
    ("Data agent", "SQL set, held-out test split", "sql/sql-agent-v2/test", "accuracy"),
    (
        "Data agent",
        "FinanceBench's metrics questions",
        "correctness/data-agent-v1--qwen3.8-27b-p2/dev",
        "correct",
    ),
    ("Hybrid answers", "Every expected figure, version 2", "hybrid/hybrid-v2/dev", "all_figures"),
    ("Memory", "Follow-ups and notes resolved", "memory/memory-v2/dev", "resolved"),
)


def plain(text: str) -> str:
    """Text for Markdown with its dollar signs kept: two of them would start a formula."""
    return text.replace("$", "\\$")


def client() -> CopilotClient:
    """The API, as this visitor: the client's address on Cloud Run, else this session."""
    if "visitor" not in st.session_state:
        st.session_state.visitor = uuid.uuid4().hex
    visitor = visitor_from_forwarded(dict(st.context.headers), st.session_state.visitor)
    return CopilotClient(API_URL, visitor, id_token=SETTINGS.api_id_token)


@st.cache_data(ttl=3600, show_spinner=False)
def page(doc_name: str, number: int) -> dict[str, Any] | None:
    """A cited page, kept for an hour, or None when the API has no such page. A failure
    raises `PageUnavailableError`, and Streamlit keeps no raised exception, so the next
    look at the page asks the API again."""
    # Signed like every other call: on Cloud Run the API is private.
    client = CopilotClient(API_URL, "ui-pages", id_token=SETTINGS.api_id_token)
    return client.source(doc_name, number)


def page_text(doc_name: str, number: int) -> str:
    """A cited page's text, or what to tell the reader when it can't be shown."""
    try:
        found = page(doc_name, number)
    except PageUnavailableError:
        return UNAVAILABLE
    return found["text"] if found else "The page couldn't be loaded."


def ask_page() -> None:
    state = st.session_state
    state.setdefault("turns", [])
    state.setdefault("thread", None)
    if "answering" not in state:
        take_next()
    busy = "answering" in state  # an answer is on its way: the inputs wait for it
    st.title("Filings Research Copilot")
    st.caption(SUBTITLE)
    with st.sidebar:
        st.button(
            "New conversation",
            icon=":material/add_comment:",
            width="stretch",
            on_click=new_conversation,
            disabled=busy,
        )
        st.toggle(
            "Write a brief",
            key="brief_mode",
            help="Plan a brief in sections, write each from the filings and check it.",
            disabled=busy,
        )
        st.subheader("Try a question")
        for example in EXAMPLES:
            st.button(
                example,
                key=f"example-{example}",
                width="stretch",
                on_click=ask,
                args=(example,),
                disabled=busy,
            )
        readiness = client().ready()
        if readiness.get("ready"):
            st.success("The copilot is ready.", icon=":material/check_circle:")
        else:
            failing = [name for name, ok in readiness.get("checks", {}).items() if not ok]
            st.warning("Not ready: " + (", ".join(failing) or "the API can't be reached"))
    for number, turn in enumerate(state.turns, start=1):
        show(number, turn, busy)
    brief = bool(state.get("brief_mode"))
    st.chat_input(
        "Ask for a brief on a company" if brief else "Ask about a company's filings",
        key="typed",
        on_submit=ask_typed,
        disabled=busy,
    )
    if busy:
        finish()


# The inputs' callbacks run before the page does, so the run that reads an answer knows of
# it from the start and shows every input disabled.


def ask(question: str) -> None:
    """Ask `question`: an example's button."""
    st.session_state.pending = question


def ask_typed() -> None:
    """Ask the question typed in the chat box."""
    ask(st.session_state.typed)


def ask_again(number: int) -> None:
    """Ask for a second answer to turn `number`: "Try another answer"."""
    st.session_state.pending_retry = number


def new_conversation() -> None:
    """Start a new conversation: "New conversation"."""
    state = st.session_state
    if "answering" not in state:  # an answer on its way is kept first
        state.turns, state.thread = [], None


def take_next() -> None:
    """Start what the reader asked for, a second answer before a new question; `finish`
    reads its events."""
    state = st.session_state
    number = state.pop("pending_retry", None)
    if number is not None and 0 < number <= len(state.turns):
        first = state.turns[number - 1]
        retry_of = first.get("meta", {}).get("request_id")
        events = client().ask(first["question"], retry_of=retry_of)
        state.answering = on_its_way(first["question"], events, "Writing another answer...", first)
        return
    question = state.pop("pending", None)
    if question:
        events = client().ask(question, state.thread, brief=bool(state.get("brief_mode")))
        state.answering = on_its_way(question, events, "Working on it...")


def on_its_way(
    question: str, events: Iterator[Event], label: str, first: dict[str, Any] | None = None
) -> dict[str, Any]:
    """An answer on its way: the turn its events fill, the events still to come, the status
    before its first step, and for a second answer (step 9.2), the turn it answers again."""
    turn: dict[str, Any] = {"question": question, "events": [], "response": None, "error": None}
    return {"turn": turn, "events": events, "label": label, "first": first}


def finish() -> None:
    """Read the answer on its way into its turn, keep the turn, and run the page again.

    The events are kept in the session, not in this run: a click or a page switch that cuts
    the run short (Streamlit stops it at its next element) leaves them where they were, and
    the next run of this page reads on from there."""
    state = st.session_state
    answering = state.answering
    turn, first = answering["turn"], answering["first"]
    if first is None:
        with st.chat_message("user"):
            st.markdown(plain(turn["question"]))
    fill(turn, answering["events"], answering["label"])
    if first is not None:
        first["second"] = turn
    else:
        if not answering.get("kept"):
            state.turns.append(turn)
            answering["kept"] = True  # straight after: no rerun can come between the two
        state.thread = turn.get("meta", {}).get("thread_id", state.thread)
    del state.answering
    st.rerun()


def fill(turn: dict[str, Any], events: Iterator[Event], label: str) -> None:
    """Fill a turn from the API's events, each step shown as it starts."""
    with st.chat_message("assistant"), st.status(progress(turn, label)) as status:
        for event in events:
            keep(turn, event)  # before the status: a rerun stops the run at an element
            if event.kind in ("start", "response"):
                status.update(label=progress(turn, label))
        done = turn["response"] is not None
        status.update(label="Done" if done else "Stopped", state="complete" if done else "error")


def keep(turn: dict[str, Any], event: Event) -> None:
    """One event of an answer, kept in its turn."""
    turn["events"].append({"kind": event.kind, **event.data})
    if event.kind == "meta":
        turn["meta"] = event.data
    elif event.kind == "response":
        turn["response"] = event.data
    elif event.kind == "error":
        turn["error"] = event.data.get("error", "The copilot failed.")


def progress(turn: dict[str, Any], label: str) -> str:
    """What an answer on its way is doing: its latest step, or `label` before the first."""
    if turn["response"] is not None:
        return "Finishing..."
    starts = [event for event in turn["events"] if event["kind"] == "start"]
    return STEPS.get(starts[-1].get("node", ""), "Working") + "..." if starts else label


def show(number: int, turn: dict[str, Any], busy: bool = False) -> None:
    """One exchange: the question, the answer and everything behind it."""
    with st.chat_message("user"):
        st.markdown(plain(turn["question"]))
    with st.chat_message("assistant"):
        response = turn["response"]
        if response is None:
            st.error(turn["error"] or "No answer came back.")
            return
        standalone = response.get("standalone")
        if standalone and standalone != turn["question"]:
            st.caption(f"Read as: {plain(standalone)}")
        st.markdown(plain(response.get("text") or "") or "_No answer._")
        notes = [
            "Served from the cache: this question was asked before."
            if response.get("cached")
            else "",
            handed_on(response),
            briefed(response.get("brief") or {}),
            checked(response.get("validation") or {}),
            assessed(response),
        ]
        for note in filter(None, notes):
            st.caption(note)
        table = response.get("table")
        if table:
            show_table(table, response.get("chart"))
        show_sources(response, busy)
        show_steps(turn["events"])
        rating = st.feedback("thumbs", key=f"feedback-{number}", disabled=busy)
        verdict = None if rating is None else "up" if rating == 1 else "down"
        if verdict is not None and verdict != turn.get("rating"):  # a first rating, or a change
            meta = turn.get("meta", {})
            turn["rating"] = verdict
            kept = client().feedback(
                str(meta.get("thread_id", "")),
                int(response.get("turn", number)),
                verdict,
                meta.get("request_id"),
            )
            st.toast("Thanks: your feedback is kept." if kept else "The feedback couldn't be kept.")
        st.caption(RATING_NOTE)
        second = turn.get("second")
        if second is not None:
            show_second(number, turn, second, busy)
        elif turn.get("rating") == "down" and response.get("route") in RETRYABLE:
            offer_second(number, busy)


def offer_second(number: int, busy: bool = False) -> None:
    """After a thumbs down, a button that asks for a second answer."""
    st.button(
        "Try another answer",
        key=f"retry-{number}",
        icon=":material/autorenew:",
        help="Another model setting answers the same question; then pick the better.",
        on_click=ask_again,
        args=(number,),
        disabled=busy,
    )


def show_second(
    number: int, turn: dict[str, Any], second: dict[str, Any], busy: bool = False
) -> None:
    """A second answer to the turn's question, and the reader's pick between the two."""
    st.markdown("**Another answer**")
    response = second["response"]
    if response is None:
        st.error(second["error"] or "No second answer came back.")
        return
    st.markdown(plain(response.get("text") or "") or "_No answer._")
    show_sources(response, busy)
    if second.get("picked"):
        st.caption("Your pick is kept.")
        return
    pick = st.radio(
        "Which answer is better?",
        list(PICKS),
        index=None,
        horizontal=True,
        key=f"pick-{number}",
        disabled=busy,
    )
    if pick is not None:
        kept = client().preference(
            str(turn.get("meta", {}).get("request_id", "")),
            str(second.get("meta", {}).get("request_id", "")),
            PICKS[pick],
        )
        second["picked"] = True
        st.toast("Thanks: your pick is kept." if kept else "Your pick couldn't be kept.")


def handed_on(response: dict[str, Any]) -> str:
    if (response.get("handoff") or {}).get("from") != "data":
        return ""
    return "The facts database had nothing to answer this with; the filings' text answered it."


def briefed(brief: dict[str, Any]) -> str:
    """How a brief was made: its sections, the checks, and what it couldn't cover."""
    sections = brief.get("sections") or []
    if not sections:
        return ""
    answered = [section for section in sections if section.get("answered")]
    cut = sum(int(section.get("cut", 0)) for section in sections) + int(brief.get("summary_cut", 0))
    note = (
        f"A brief in {len(answered)} section{'s' * (len(answered) != 1)}, each written from "
        "its own sources and checked against them"
    )
    note += f"; {cut} unsupported sentence{'s' * (cut != 1)} cut." if cut else "."
    missing = brief.get("missing") or []
    if missing:
        note += " Not covered: " + "; ".join(missing) + "."
    return note


def assessed(response: dict[str, Any]) -> str:
    if "Assessment:" not in (response.get("text") or ""):
        return ""
    return "The assessment is the copilot's reading of the cited facts, not a statement in them."


def checked(validation: dict[str, Any]) -> str:
    if not validation.get("checked"):
        return ""
    revisions = int(validation.get("revisions", 0))
    if validation.get("faithful"):
        after = f", after {revisions} revision{'s' * (revisions != 1)}" if revisions else ""
        return f"Every cited sentence was checked against its source{after}."
    cut = len(validation.get("unverified") or [])
    return f"Checked against the sources: {cut} sentence{'s' * (cut != 1)} could not be verified."


def readable(name: str) -> str:
    """A column's name as an axis or figure title: "fiscal_year" reads "fiscal year"."""
    return name.replace("_", " ")


def chart_frame(frame: pd.DataFrame, x: str) -> pd.DataFrame:
    """The rows a chart plots, with years as labels: as numbers the axis would read 2,018."""
    if "year" in x.lower() and pd.api.types.is_integer_dtype(frame[x]):
        return frame.assign(**{x: frame[x].astype(str)})
    return frame


def show_table(table: dict[str, Any], chart: dict[str, Any] | None) -> None:
    frame = pd.DataFrame(table["rows"], columns=table["columns"])
    kind, x, y = (chart or {}).get("kind"), (chart or {}).get("x"), (chart or {}).get("y")
    if kind == "metric" and y in frame and len(frame) == 1:
        st.metric(readable(str(y)), f"{frame[y].iloc[0]:,}")
    elif kind in ("bar", "line") and x in frame and y in frame:
        (st.bar_chart if kind == "bar" else st.line_chart)(
            chart_frame(frame, str(x)), x=x, y=y, x_label=readable(str(x)), y_label=readable(str(y))
        )
    with st.expander("Query result"):
        st.dataframe(frame, hide_index=True)
        if table.get("truncated"):
            st.caption("The first 50 rows.")


def show_sources(response: dict[str, Any], busy: bool = False) -> None:
    citations = sorted(response.get("citations") or [], key=lambda c: int(c.get("number", 0)))
    if not citations:
        return
    with st.expander(f"Sources ({len(citations)})"):
        for citation in citations:
            label = f"[{citation['number']}] {citation['label']}"
            if citation.get("doc_name") == DATABASE:
                st.markdown(plain(label))
                if response.get("sql"):
                    st.code(response["sql"], language="sql")
            elif st.toggle(label, key=f"source-{id(response)}-{citation['number']}", disabled=busy):
                st.text(page_text(citation["doc_name"], int(citation["page"])))


def show_steps(events: list[dict[str, Any]]) -> None:
    timed = [e for e in events if e["kind"] == "end"]
    if not timed:
        return
    with st.expander("Steps"):
        rows = [{"step": STEPS.get(e["node"], e["node"]), "ms": e.get("ms")} for e in timed]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        route = next((e for e in events if e.get("event") == "route"), None)
        if route:
            st.caption(f"Route: {route.get('route')} ({route.get('router')}, {route.get('model')})")


def search_page() -> None:
    state = st.session_state
    st.title("Search the filings")
    st.caption(SEARCH_NOTE)
    query = st.text_input("Search", placeholder="3M PFAS liabilities", key="search_query")
    if query and query != state.get("searched"):
        state.found, state.opened = client().search(query), set()
        # Only a search that worked is remembered: after a failure the same words search again
        state.searched = query if state.found is not None else None
    found = state.get("found")
    if not query:
        return
    if found is None:
        st.warning("Search isn't available right now.")
        st.button("Try again", key="search-again", icon=":material/refresh:")  # runs the page
        return
    if not found["results"]:
        st.info("Nothing in the filings matched those words.")
    for result in found["results"]:
        with st.container(border=True):
            section = f" · {result['section']}" if result.get("section") else ""
            st.markdown(plain(f"**{result['label']}**{section}"))
            st.text(result["text"] + ("..." if len(result["text"]) >= 500 else ""))
            position = int(result["position"])
            if st.toggle("Read the page", key=f"read-{found['search_id']}-{position}"):
                if position not in state.opened:
                    client().click(found["search_id"], position)
                    state.opened.add(position)
                st.text(page_text(result["doc_name"], int(result["page"])))


def results_page() -> None:
    st.title("Evaluation results")
    st.caption(
        "Headline numbers with 95% intervals: bootstrap, or exact binomial when a share sits at "
        "0 or 1. Each comes from a run in eval/results; the reports in docs/eval explain them."
    )
    rows = []
    for area, what, folder, metric in HEADLINES:
        path = RESULTS / folder / "summary.json"
        if not path.is_file():
            continue
        summary = json.loads(path.read_text(encoding="utf-8"))
        value = summary["metrics"][metric]
        low, high = interval(value, int(summary["questions"]))
        rows.append(
            {
                "Area": area,
                "What": what,
                "Questions": summary["questions"],
                "Score": round(value["mean"], 3),
                "95% interval": f"{low:.3f} to {high:.3f}",
            }
        )
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info("No results found under eval/results.")


def interval(value: dict[str, Any], n: int) -> tuple[float, float]:
    """The run's bootstrap interval, or the exact binomial one when the bootstrap touches 0
    or 1 on a share of right answers, as the reports give it (ADR-0007)."""
    low, high = float(value["low"]), float(value["high"])
    right = float(value["mean"]) * n
    if n > 0 and (high >= 1.0 or low <= 0.0) and abs(right - round(right)) < 1e-6:
        return exact_interval(round(right), n)
    return low, high


def idle_limit(minutes: float) -> str:
    """A script that sends the page to PAUSED_PAGE after `minutes` without input.

    Leaving the page closes its websocket. The window keeps one timer across reruns and page
    switches; every 10 s it checks how long ago the last input came (a background tab may
    slow the check to once a minute). The style hides the script's empty element, which
    would otherwise push the page down by a row's gap."""
    return f"""<style>
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] > #idle-limit) {{
  display: none;
}}
</style>
<script id="idle-limit">
(() => {{
  if (window.frcIdleLimit) return;
  let last = Date.now();
  const active = () => {{ last = Date.now(); }};
  for (const kind of {json.dumps(ACTIVITY)}) {{
    window.addEventListener(kind, active, {{ capture: true, passive: true }});
  }}
  window.frcIdleLimit = setInterval(() => {{
    if (Date.now() - last < {round(minutes * 60_000)}) return;
    clearInterval(window.frcIdleLimit);
    window.location.replace("{PAUSED_PAGE}?after={minutes:g}");
  }}, 10000);
}})();
</script>"""


def main() -> None:
    st.set_page_config(
        page_title="Filings Research Copilot", page_icon=":material/plagiarism:", layout="wide"
    )
    if SETTINGS.ui_idle_minutes:
        st.html(idle_limit(SETTINGS.ui_idle_minutes), unsafe_allow_javascript=True)
    navigation = st.navigation(
        [
            st.Page(ask_page, title="Ask", icon=":material/chat:", default=True),
            st.Page(search_page, title="Search", icon=":material/search:", url_path="search"),
            st.Page(
                results_page, title="Results", icon=":material/monitoring:", url_path="results"
            ),
        ]
    )
    navigation.run()


if __name__ == "__main__":  # Streamlit runs the script as __main__; tests import it
    main()
