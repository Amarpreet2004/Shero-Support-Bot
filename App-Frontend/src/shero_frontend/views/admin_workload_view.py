from typing import Any

import streamlit as st

from shero_frontend.auth_session import current_access_token

from shero_frontend.api_client import admin_list_reviewers, admin_list_tickets
from shero_frontend.helpers import record_correlation_id, render_api_error, render_header_title
from shero_frontend.views.admin_tickets_view import _compute_reviewer_workload


@st.fragment
def render_admin_workload_view() -> None:
    access_token = current_access_token()
    render_header_title("Reviewers")

    reviewers_res = admin_list_reviewers(access_token=access_token)
    record_correlation_id(reviewers_res)
    if not reviewers_res.get("ok"):
        render_api_error(reviewers_res, "Failed to load active reviewers")
        return

    reviewers = reviewers_res.get("data", [])
    if not isinstance(reviewers, list):
        reviewers = []

    tickets_res = admin_list_tickets(access_token=access_token)
    record_correlation_id(tickets_res)
    if not tickets_res.get("ok"):
        render_api_error(tickets_res, "Failed to load tickets")
        return

    tickets = tickets_res.get("data", [])
    if not isinstance(tickets, list):
        tickets = []

    header_col, refresh_col = st.columns([5, 1])
    with header_col:
        st.subheader("Active Reviewers")
    with refresh_col:
        if st.button("Refresh", icon=":material/refresh:", width="stretch", key="admin_refresh_workload"):
            st.rerun(scope="fragment")

    workload_rows: list[dict[str, Any]] = _compute_reviewer_workload(reviewers, tickets)
    if not workload_rows:
        st.info("No active reviewers found.")
        return

    st.dataframe(workload_rows, width="stretch", hide_index=True)
