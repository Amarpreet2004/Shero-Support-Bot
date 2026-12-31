"""Renew an active portal session before sending authenticated requests."""

import base64
import json
import time

import streamlit as st

from shero_frontend.api_client import refresh_access_token
from shero_frontend.auth_cookie import save_refresh_cookie


def _expires_soon(access_token: str) -> bool:
    """Read the JWT expiry for scheduling only. The API still validates the JWT."""
    try:
        payload = access_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return float(claims["exp"]) <= time.time() + 5
    except (ValueError, TypeError, IndexError, KeyError):
        return True


def current_access_token() -> str:
    """Return the current access token, rotating both tokens when needed."""
    state = st.session_state
    access_token = state.get("access_token", "")
    if not access_token or not _expires_soon(access_token):
        return access_token

    portal = state["portal"]
    refresh_token = state.get("refresh_token")
    result = refresh_access_token(refresh_token=refresh_token, portal=portal) if refresh_token else {}
    if not refresh_token or result.get("status_code") == 401:
        state.update(portal="", access_token="", refresh_token="", user={})
        state["_pending_clear_cookie"] = True
        st.rerun()

    access_token = result.get("access_token")
    refresh_token = result.get("refresh_token")
    if not result.get("ok") or not access_token or not refresh_token:
        st.error("Could not renew your session. Please try again.")
        st.stop()

    state.update(access_token=access_token, refresh_token=refresh_token)
    save_refresh_cookie(refresh_token=refresh_token, portal=portal)
    return access_token
