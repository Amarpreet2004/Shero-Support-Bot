import base64
import hashlib
import json
from urllib.parse import unquote

import extra_streamlit_components as stx
import streamlit as st
from cryptography.fernet import Fernet, InvalidToken

from shero_frontend.config import COOKIE_NAME, COOKIE_SECRET_KEY


def _get_fernet() -> Fernet | None:
    if not COOKIE_SECRET_KEY:
        return None
    raw_key = COOKIE_SECRET_KEY.encode("utf-8")
    try:
        return Fernet(raw_key)
    except ValueError:
        derived = base64.urlsafe_b64encode(hashlib.sha256(raw_key).digest())
        return Fernet(derived)


def get_cookie_manager() -> stx.CookieManager:
    if "_cookie_manager" not in st.session_state:
        st.session_state["_cookie_manager"] = stx.CookieManager(key="shero_cookie_manager")
    return st.session_state["_cookie_manager"]


def encrypt_auth_payload(refresh_token: str, portal: str) -> str | None:
    fernet = _get_fernet()
    if fernet is None:
        return None
    payload = json.dumps({"refresh_token": refresh_token, "portal": portal}).encode("utf-8")
    return fernet.encrypt(payload).decode("utf-8")


def decrypt_auth_payload(token: str) -> dict[str, str] | None:
    fernet = _get_fernet()
    if fernet is None or not token:
        return None
    try:
        raw = fernet.decrypt(token.encode("utf-8")).decode("utf-8")
        data = json.loads(raw)
    except (InvalidToken, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    refresh_token = str(data.get("refresh_token", ""))
    portal = str(data.get("portal", ""))
    if not refresh_token or not portal:
        return None
    return {"refresh_token": refresh_token, "portal": portal}


def save_refresh_cookie(refresh_token: str, portal: str) -> None:
    if not refresh_token:
        return
    encrypted = encrypt_auth_payload(refresh_token=refresh_token, portal=portal)
    if encrypted is None:
        return
    cookie_manager = get_cookie_manager()
    cookie_manager.set(COOKIE_NAME, encrypted, key="shero_set_auth_cookie")


def load_refresh_cookie() -> dict[str, str] | None:
    raw_value = st.context.cookies.get(COOKIE_NAME)
    if not raw_value:
        return None
    return decrypt_auth_payload(unquote(str(raw_value)))


def clear_refresh_cookie() -> None:
    cookie_manager = get_cookie_manager()
    try:
        cookie_manager.delete(COOKIE_NAME, key="shero_del_auth_cookie")
    except KeyError:
        cookie_manager.set(COOKIE_NAME, "", max_age=0, key="shero_del_auth_cookie")
