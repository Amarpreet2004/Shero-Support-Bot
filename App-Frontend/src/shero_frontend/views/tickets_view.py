from typing import Any

import streamlit as st

from shero_frontend.api_client import (
    create_ticket,
    get_customer_ticket,
    list_conversations,
    list_customer_tickets,
)
from shero_frontend.helpers import (
    format_label,
    format_timestamp,
    record_correlation_id,
    render_api_error,
    render_header_title,
    status_badge_style,
)


@st.dialog("Create Support Ticket")
def _open_create_ticket_dialog(access_token: str) -> None:
    conv_res = list_conversations(access_token=access_token)
    if not conv_res.get("ok"):
        render_api_error(conv_res, "Failed to load conversations")
        return

    raw_convs = conv_res.get("data", [])
    conv_labels: dict[str, str] = {}
    if isinstance(raw_convs, list):
        for item in raw_convs:
            conv_id = str(item.get("id", ""))
            title = str(item.get("title") or "New conversation")
            if conv_id:
                conv_labels[conv_id] = f"{title} ({conv_id[:8]})"

    if not conv_labels:
        st.info("Start a chat conversation first before creating a support ticket.")
        return

    def _format_conv(conv_id: str) -> str:
        return conv_labels.get(conv_id, conv_id)

    with st.form("create_ticket_form"):
        selected_conv = st.selectbox(
            "Conversation",
            options=list(conv_labels.keys()),
            format_func=_format_conv,
        )
        order_id = st.text_input("Order ID (optional)", placeholder="e.g. ORD-1001")
        submitted = st.form_submit_button("Submit Ticket", type="primary", use_container_width=True)

    if not submitted or not selected_conv:
        return

    response = create_ticket(
        access_token=access_token,
        conversation_id=selected_conv,
        order_id=order_id,
    )
    record_correlation_id(response)
    if not response.get("ok"):
        render_api_error(response, "Failed to create ticket")
        return

    new_id = str(response.get("id", ""))
    st.session_state["selected_ticket_id"] = new_id
    st.toast(f"Ticket {new_id} created.", icon=":material/check_circle:")
    st.rerun()


@st.fragment
def _render_ticket_detail(access_token: str, ticket_id: str) -> None:
    response = get_customer_ticket(access_token=access_token, ticket_id=ticket_id)
    record_correlation_id(response)
    if not response.get("ok"):
        render_api_error(response, "Failed to load ticket details")
        return

    status = str(response.get("status", "unknown"))
    color, icon = status_badge_style(status)
    st.subheader(f"Ticket `{ticket_id}`")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"**Status:** :{color}[{icon} {format_label(status)}]")
    with col2:
        order_val = str(response.get("order_id") or "—")
        st.markdown(f"**Order ID:** `{order_val}`")
    with col3:
        st.markdown(f"**Updated:** {format_timestamp(response.get('updated_at'))}")

    published_at = response.get("reply_published_at")
    if published_at:
        decision = response.get("decision")
        reply = response.get("reply")
        if decision:
            st.markdown(f"**Decision:** {format_label(decision)}")
        st.info(str(reply or "No reply text available."))
        st.caption(f"Published at {format_timestamp(published_at)}")
    else:
        st.info("Your ticket is being reviewed by our support team. A reply will appear here once published.")


@st.fragment
def render_tickets_view() -> None:
    access_token = str(st.session_state.get("access_token", ""))
    render_header_title("Track Tickets")

    header_col, action_col, refresh_col = st.columns([4, 1.5, 1])
    with header_col:
        st.subheader("My Support Tickets")
    with action_col:
        if st.button("New Ticket", icon=":material/add:", type="primary", use_container_width=True):
            _open_create_ticket_dialog(access_token)
    with refresh_col:
        if st.button("Refresh", icon=":material/refresh:", use_container_width=True, key="refresh_tickets_btn"):
            st.rerun(scope="fragment")

    response = list_customer_tickets(access_token=access_token)
    record_correlation_id(response)
    if not response.get("ok"):
        render_api_error(response, "Failed to load tickets")
        return

    raw_tickets = response.get("data", [])
    if not isinstance(raw_tickets, list) or not raw_tickets:
        st.info("You have not submitted any support tickets yet.")
        return

    rows: list[dict[str, Any]] = []
    ticket_ids: list[str] = []
    for item in raw_tickets:
        tid = str(item.get("id", ""))
        if not tid:
            continue
        ticket_ids.append(tid)
        decision_val = "Pending"
        if item.get("decision"):
            decision_val = format_label(item.get("decision"))
        rows.append(
            {
                "Ticket ID": tid,
                "Order ID": str(item.get("order_id") or "—"),
                "Status": format_label(item.get("status")),
                "Decision": decision_val,
                "Updated At": format_timestamp(item.get("updated_at")),
            }
        )

    st.dataframe(rows, use_container_width=True, hide_index=True)

    selected_id = str(st.session_state.get("selected_ticket_id", ""))
    if selected_id not in ticket_ids:
        selected_id = ticket_ids[0]
        st.session_state["selected_ticket_id"] = selected_id

    chosen_id = st.selectbox(
        "View Ticket Details",
        options=ticket_ids,
        index=ticket_ids.index(selected_id),
        key="customer_ticket_selector",
    )
    st.session_state["selected_ticket_id"] = chosen_id
    st.divider()
    _render_ticket_detail(access_token, chosen_id)
