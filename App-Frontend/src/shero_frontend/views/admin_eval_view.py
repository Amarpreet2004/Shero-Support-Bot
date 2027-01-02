import streamlit as st

from shero_frontend.api_client import admin_evaluation_reports, admin_run_evaluation
from shero_frontend.auth_session import current_access_token
from shero_frontend.helpers import render_header_title


@st.fragment
def render_admin_eval_view() -> None:
    render_header_title("RAG Evaluation")
    access_token = current_access_token()
    kind = st.selectbox("Evaluation", ["offline", "live", "expanded"],
                        format_func=lambda value: {"offline": "Offline TF-IDF baseline", "live": "Live RAG evaluation", "expanded": "Expanded FAQ evaluation"}[value])
    st.caption("Live and expanded evaluations call Gemini, may incur costs, and can take several minutes. Expanded evaluation builds a temporary index.")
    if st.button("Run evaluation", type="primary"):
        with st.spinner("Running evaluation; please keep this page open..."):
            result = admin_run_evaluation(access_token, kind)
        if result.get("ok"):
            st.success(f"Evaluation complete: {result['filename']}")
        else:
            st.error(result.get("message", "Evaluation failed"))
    response = admin_evaluation_reports(access_token)
    if not response.get("ok"):
        st.error(response.get("message", "Could not load reports"))
        return
    reports = response.get("data", [])
    if not reports:
        st.info("No evaluation reports are available yet.")
        return
    labels = [entry["filename"] for entry in reports]
    selected = st.selectbox("Saved report", labels)
    report = next(entry["report"] for entry in reports if entry["filename"] == selected)
    st.caption(f"Type: {report.get('evaluation_type', 'unknown')} · Generated: {report.get('generated_at', 'unknown')} · Queries: {report.get('sample_count', 0)}")
    st.subheader("Retrieval")
    st.json(report.get("retrieval", {}))
    st.subheader("Answer quality")
    st.json(report.get("answer_quality", {}))
    with st.expander("Full report and metric notes"):
        st.json(report)
