"""Streamlit demo.

    .venv\\Scripts\\streamlit run app\\streamlit_app.py

Ask a question; the agent answers (with its receipt), asks a clarifying question (reply in the
box that appears), or refuses. The sidebar switches between the four study versions.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sqlagent.agent import VERSIONS, Agent  # noqa: E402
from sqlagent.config import get_settings  # noqa: E402
from sqlagent.llm import LLMUnavailable, make_llm  # noqa: E402

EXAMPLES = {
    "Clear": "What was total revenue in 2025?",
    "Ambiguous": "What was our best product in 2025?",
    "Unanswerable": "How much did we spend on marketing in Q4 2025?",
}
VERSION_HELP = {
    "baseline": "Schema and question only",
    "glossary": "+ business glossary",
    "ambiguity": "+ answer / ask / refuse decision",
    "checks": "+ result checks (empty, dates, join fan-out)",
}

st.set_page_config(page_title="SQL Data Analyst Agent", layout="wide")


@st.cache_resource
def llm():
    s = get_settings()
    return make_llm(s.llm_provider, s.llm_model, s.llm_api_key.get_secret_value(), s.llm_base_url)


def run(question: str, version: str, clarification: dict | None = None):
    try:
        with st.spinner("Thinking..."):
            return Agent(llm(), version=version).run(question, clarification)
    except LLMUnavailable as exc:
        st.error(f"The language model is not available: {exc}")
        return None


def show_receipt(result) -> None:
    rc = result.receipt or {}
    with st.expander("Receipt: how this answer was made", expanded=True):
        left, right = st.columns(2)
        left.markdown("**Tables read**\n\n" + ("\n".join(f"- `{t}`" for t in rc.get("tables", [])) or "-"))
        right.markdown(f"**Result checks:** {rc.get('checks', 'not run')}")
        if rc.get("filters"):
            st.markdown("**Filters applied**\n\n" + "\n".join(f"- `{f}`" for f in rc["filters"]))
        if rc.get("assumptions"):
            st.markdown("**Assumptions**\n\n" + "\n".join(f"- {a}" for a in rc["assumptions"]))
        st.code(rc.get("sql", result.sql or ""), language="sql")
        st.caption(f"{result.llm_calls} model call(s) · {result.retries} retry(ies) · "
                   f"{result.latency_s:.1f} s · ~${result.cost_usd:.4f}")


def show(result) -> None:
    if result.action == "answer":
        for w in result.warnings:
            st.warning(w)
        st.dataframe(pd.DataFrame(result.rows, columns=result.columns), hide_index=True)
        show_receipt(result)
    elif result.action == "ask":
        st.info(f"**The agent needs more detail:** {result.message}")
    elif result.action == "refuse":
        st.info(f"**The agent cannot answer this from the data:** {result.message}")
    else:
        st.error(result.message)


# --- page ------------------------------------------------------------------------------------
with st.sidebar:
    st.header("Agent version")
    version = st.radio("Safeguards", VERSIONS, index=len(VERSIONS) - 1,
                       format_func=lambda v: f"{v}: {VERSION_HELP[v]}")
    st.divider()
    st.subheader("Try an example")
    for label, text in EXAMPLES.items():
        if st.button(label, use_container_width=True):
            st.session_state.question = text
            st.session_state.pop("result", None)
    st.divider()
    st.caption("Data: a synthetic online shop, orders 2024-01-01 to 2025-12-31. "
               "The agent runs read-only queries only.")

st.title("SQL Data Analyst Agent")
st.write("Ask a question about the shop's orders, customers, products and returns. "
         "The agent answers with a receipt, asks when the question is unclear, and says so when "
         "the data cannot answer it.")

with st.form("ask"):
    question = st.text_input("Your question", key="question",
                             placeholder="e.g. How many active customers do we have?")
    submitted = st.form_submit_button("Ask", type="primary")
if submitted and question.strip():
    st.session_state.result = run(question.strip(), version)
    st.session_state.asked_question = question.strip()
    st.session_state.history = []

result = st.session_state.get("result")
if result is not None:
    for asked, reply in st.session_state.get("history", []):
        st.info(f"**The agent asked:** {asked}")
        st.write(f"**You replied:** {reply}")
    show(result)
    if result.action == "ask":
        with st.form("clarify"):
            reply = st.text_input("Your answer to the agent's question")
            if st.form_submit_button("Send") and reply.strip():
                st.session_state.history.append((result.message, reply.strip()))
                st.session_state.result = run(st.session_state.asked_question, version,
                                              {"asked": result.message, "reply": reply.strip()})
                st.rerun()
