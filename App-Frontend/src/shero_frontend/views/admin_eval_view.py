import streamlit as st

from shero_frontend.helpers import render_header_title


@st.fragment
def render_admin_eval_view() -> None:
    render_header_title("RAG Evaluation")
    st.info(
        "Evaluation backend endpoints are not connected yet. "
        "The buttons below are placeholders until the team provides the evaluation routes."
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        with st.container(border=True):
            st.subheader("Offline Baseline")
            st.caption("TF-IDF lexical baseline across 26 labeled paraphrases.")
            st.write("Metrics: Recall@k, Precision@k, MRR@k, nDCG@k")
            st.button(
                "Run Offline Evaluation",
                width="stretch",
                disabled=True,
                key="eval_run_offline_btn",
            )
            st.button(
                "View Offline Report",
                width="stretch",
                disabled=True,
                key="eval_view_offline_btn",
            )

    with col2:
        with st.container(border=True):
            st.subheader("Live Evaluation")
            st.caption("Keyword, semantic, and hybrid retrievers with Gemini judge.")
            st.write("Metrics: Correctness, Faithfulness, Relevance, Latency")
            st.button(
                "Run Live Smoke Test",
                width="stretch",
                disabled=True,
                key="eval_run_live_btn",
            )
            st.button(
                "View Live Report",
                width="stretch",
                disabled=True,
                key="eval_view_live_btn",
            )

    with col3:
        with st.container(border=True):
            st.subheader("Expanded FAQ Eval")
            st.caption("81-row FAQ corpus tested against 31 synthetic queries.")
            st.write("Metrics: Retrieval & End-to-end LangGraph routing")
            st.button(
                "Run Expanded Evaluation",
                width="stretch",
                disabled=True,
                key="eval_run_expanded_btn",
            )
            st.button(
                "View Expanded Report",
                width="stretch",
                disabled=True,
                key="eval_view_expanded_btn",
            )
