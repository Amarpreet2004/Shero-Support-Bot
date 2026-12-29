import streamlit as st

from shero_frontend.api_client import check_health, logout_user
from shero_frontend.config import ROLE_LABELS


@st.fragment(run_every="10s")
def render_health_status() -> None:
    health = check_health()
    if health.get("ok") and health.get("status") == "ok":
        st.success("Server: Online")
    elif health.get("ok"):
        st.warning(f"Server: {health.get('status', 'degraded')}")
    else:
        st.error("Server: Offline")


def _clear_auth_session() -> None:
    st.session_state["portal"] = ""
    st.session_state["access_token"] = ""
    st.session_state["refresh_token"] = ""
    st.session_state["user"] = {}
    st.session_state["active_view"] = "login"
    st.session_state["active_conversation_id"] = ""


@st.fragment
def render_user_footer() -> None:
    user = st.session_state.get("user", {})
    portal = str(st.session_state.get("portal", "customer"))
    display_name = str(user.get("user_name", "User"))
    role_key = str(user.get("role", portal))
    role_label = ROLE_LABELS.get(role_key, role_key.capitalize())

    st.divider()
    st.caption(f"Signed in as **{display_name}** ({role_label})")
    if st.button("Logout", icon=":material/logout:", use_container_width=True, key="sidebar_logout"):
        token = str(st.session_state.get("access_token", ""))
        if token:
            logout_user(access_token=token, portal=portal)
        st.session_state["_pending_clear_cookie"] = True
        _clear_auth_session()
        st.rerun()


def render_sidebar() -> None:
    with st.sidebar:
        render_user_footer()
        render_health_status()
