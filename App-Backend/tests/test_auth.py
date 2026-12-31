"""Focused authentication and session lifecycle test."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.admin import (
    admin_login, admin_logout, admin_monitor, admin_refresh, current_admin,
)
from shero_backend.api.routes.auth import (
    LoginRequest, RefreshRequest, RegisterRequest, current_reviewer,
    current_user, login, logout, me, refresh, register, reviewer_login,
    reviewer_logout, reviewer_me, reviewer_refresh, hasher,
)
from shero_backend.auth.tokens import create_token, verify_token
from shero_backend.models.user import BlacklistedToken, User, UserSession
from shero_backend.repositories.database import init_db, make_engine


def test_register_login_refresh_logout(tmp_path, monkeypatch):
    """Check JWT claims, password storage, rotation, and logout records."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.delenv("ACCESS_TOKEN_EXPIRE_MINUTES", raising=False)
    monkeypatch.delenv("REFRESH_TOKEN_EXPIRE_DAYS", raising=False)
    engine = make_engine(tmp_path / "auth.db")
    init_db(engine)
    expected = {"/auth/register", "/auth/login", "/auth/refresh", "/auth/logout", "/auth/me"}
    assert expected.issubset(app.openapi()["paths"])
    try:
        with Session(engine) as db:
            user = register(RegisterRequest(
                user_name="alice", user_email="Alice@Example.com", password="secret123",
            ), db)
            assert user["role"] == "user"
            assert user["user_email"] == "alice@example.com"
            with pytest.raises(HTTPException) as duplicate:
                register(RegisterRequest(
                    user_name="alice", user_email="other@example.com", password="secret123",
                ), db)
            assert duplicate.value.status_code == 409
            with pytest.raises(HTTPException) as bad_password:
                login(LoginRequest(user_name="alice", password="wrong"), db)
            assert bad_password.value.status_code == 401

            pair = login(LoginRequest(user_name="alice", password="secret123"), db)
            access = verify_token(pair["access_token"], "access")
            refresh_claims = verify_token(pair["refresh_token"], "refresh")
            assert access["sub"] == user["id"]
            assert access["name"] == "alice" and access["email"] == "alice@example.com"
            assert access["role"] == "user" and access["token_type"] == "access"
            assert refresh_claims["token_type"] == "refresh"
            assert access["exp"] - access["iat"] == 6 * 60 * 60
            assert refresh_claims["exp"] - refresh_claims["iat"] == 7 * 24 * 60 * 60
            stored_session = db.get(UserSession, access["sid"])
            expected_expiry = datetime.fromtimestamp(refresh_claims["exp"], UTC).replace(tzinfo=None)
            assert abs((stored_session.expires_at - expected_expiry).total_seconds()) < 2
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
            assert me(current_user(credentials, db))["id"] == user["id"]

            expired = create_token(db.get(User, user["id"]), access["sid"], "access",
                                   datetime.now(UTC) - timedelta(hours=6, minutes=1))
            with pytest.raises(HTTPException) as expired_access:
                current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired), db)
            assert expired_access.value.status_code == 401

            rotated = refresh(RefreshRequest(refresh_token=pair["refresh_token"]), db)
            with pytest.raises(HTTPException) as replay:
                refresh(RefreshRequest(refresh_token=pair["refresh_token"]), db)
            assert replay.value.status_code == 401
            new_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=rotated["access_token"])
            assert logout(current_user(new_credentials, db), db)["refresh_token"] is None
            with pytest.raises(HTTPException):
                current_user(new_credentials, db)
            with pytest.raises(HTTPException):
                current_user(credentials, db)
            with pytest.raises(HTTPException):
                refresh(RefreshRequest(refresh_token=rotated["refresh_token"]), db)

            stored_user = db.get(User, user["id"])
            session = db.get(UserSession, access["sid"])
            blacklist = db.get(BlacklistedToken, rotated["access_token"])
            assert stored_user.password_hash.startswith("$argon2")
            assert stored_user.password_hash != "secret123"
            assert session.revoked_at is not None
            assert session.token_hash != rotated["refresh_token"]
            assert blacklist.expires_at > datetime.now(UTC).replace(tzinfo=None)
    finally:
        engine.dispose()


def test_token_lifetimes_follow_environment(tmp_path, monkeypatch):
    """Apply configured lifetimes to JWTs and refresh sessions on login and rotation."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "3")
    engine = make_engine(tmp_path / "configured-lifetimes.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            register(RegisterRequest(user_name="alice", user_email="alice@example.com", password="secret123"), db)
            pair = login(LoginRequest(user_name="alice", password="secret123"), db)
            access = verify_token(pair["access_token"], "access")
            refresh_claims = verify_token(pair["refresh_token"], "refresh")
            assert access["exp"] - access["iat"] == 15 * 60
            assert refresh_claims["exp"] - refresh_claims["iat"] == 3 * 24 * 60 * 60
            session = db.get(UserSession, refresh_claims["sid"])
            assert abs((session.expires_at - datetime.fromtimestamp(refresh_claims["exp"], UTC).replace(tzinfo=None)).total_seconds()) < 2

            monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "45")
            monkeypatch.setenv("REFRESH_TOKEN_EXPIRE_DAYS", "5")
            rotated = refresh(RefreshRequest(refresh_token=pair["refresh_token"]), db)
            new_access = verify_token(rotated["access_token"], "access")
            new_refresh = verify_token(rotated["refresh_token"], "refresh")
            assert new_access["exp"] - new_access["iat"] == 45 * 60
            assert new_refresh["exp"] - new_refresh["iat"] == 5 * 24 * 60 * 60
            db.refresh(session)
            assert abs((session.expires_at - datetime.fromtimestamp(new_refresh["exp"], UTC).replace(tzinfo=None)).total_seconds()) < 2
    finally:
        engine.dispose()


def test_reviewer_role_is_separate(tmp_path, monkeypatch):
    """Reject cross-role passwords and tokens on both sets of routes."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    engine = make_engine(tmp_path / "roles.db")
    init_db(engine)
    paths = app.openapi()["paths"]
    assert {"/auth/reviewer/login", "/auth/reviewer/refresh",
            "/auth/reviewer/logout", "/auth/reviewer/me"}.issubset(paths)
    assert "/auth/reviewer/register" not in paths
    try:
        with Session(engine) as db:
            register(RegisterRequest(user_name="normal", user_email="normal@example.com", password="password123"), db)
            reviewer = User(name="reviewer", email="reviewer@example.com", role="reviewer",
                            password_hash=hasher.hash("password123"))
            db.add(reviewer)
            db.commit()
            with pytest.raises(HTTPException) as rejected:
                login(LoginRequest(user_name="reviewer", password="password123"), db)
            assert rejected.value.status_code == 401
            with pytest.raises(HTTPException) as rejected:
                reviewer_login(LoginRequest(user_name="normal", password="password123"), db)
            assert rejected.value.status_code == 401

            normal_pair = login(LoginRequest(user_name="normal", password="password123"), db)
            reviewer_pair = reviewer_login(LoginRequest(user_name="reviewer", password="password123"), db)
            normal_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=normal_pair["access_token"])
            reviewer_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=reviewer_pair["access_token"])
            with pytest.raises(HTTPException):
                current_reviewer(normal_credentials, db)
            with pytest.raises(HTTPException):
                current_user(reviewer_credentials, db)
            with pytest.raises(HTTPException):
                refresh(RefreshRequest(refresh_token=reviewer_pair["refresh_token"]), db)
            with pytest.raises(HTTPException):
                reviewer_refresh(RefreshRequest(refresh_token=normal_pair["refresh_token"]), db)
            assert reviewer_me(current_reviewer(reviewer_credentials, db))["role"] == "reviewer"
            rotated = reviewer_refresh(RefreshRequest(refresh_token=reviewer_pair["refresh_token"]), db)
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=rotated["access_token"])
            assert reviewer_logout(current_reviewer(credentials, db), db)["refresh_token"] is None
            with pytest.raises(HTTPException):
                current_reviewer(credentials, db)
    finally:
        engine.dispose()


def test_admin_env_login_and_session(tmp_path, monkeypatch):
    """Require .env credentials and protect the empty monitor route."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setenv("ADMIN_USERNAME", "operator")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-secret-123")
    engine = make_engine(tmp_path / "admin.db")
    init_db(engine)
    paths = app.openapi()["paths"]
    assert {"/admin/login", "/admin/refresh", "/admin/logout", "/admin/monitor"}.issubset(paths)
    assert "/admin/register" not in paths
    try:
        with Session(engine) as db:
            with pytest.raises(HTTPException) as rejected:
                admin_login(LoginRequest(user_name="operator", password="wrong"), db)
            assert rejected.value.status_code == 401
            pair = admin_login(LoginRequest(user_name="operator", password="admin-secret-123"), db)
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
            auth = current_admin(credentials, db)
            assert auth.user.role == "admin"
            assert auth.user.password_hash.startswith("$argon2")
            assert admin_monitor(auth, db)["conversations"] == 0
            with pytest.raises(HTTPException):
                current_user(credentials, db)
            with pytest.raises(HTTPException):
                reviewer_refresh(RefreshRequest(refresh_token=pair["refresh_token"]), db)
            rotated = admin_refresh(RefreshRequest(refresh_token=pair["refresh_token"]), db)
            new_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=rotated["access_token"])
            assert admin_logout(current_admin(new_credentials, db), db)["refresh_token"] is None
            with pytest.raises(HTTPException):
                current_admin(new_credentials, db)
            with pytest.raises(HTTPException):
                admin_refresh(RefreshRequest(refresh_token=rotated["refresh_token"]), db)

            another = admin_login(LoginRequest(user_name="operator", password="admin-secret-123"), db)
            monkeypatch.setenv("ADMIN_PASSWORD", "new-admin-secret-456")
            old_credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=another["access_token"])
            with pytest.raises(HTTPException):
                current_admin(old_credentials, db)
            with pytest.raises(HTTPException):
                admin_refresh(RefreshRequest(refresh_token=another["refresh_token"]), db)
            updated = admin_login(LoginRequest(user_name="operator", password="new-admin-secret-456"), db)
            assert current_admin(HTTPAuthorizationCredentials(
                scheme="Bearer", credentials=updated["access_token"],
            ), db).user.role == "admin"
            assert db.get(UserSession, verify_token(another["access_token"], "access")["sid"]).revoked_at is not None
    finally:
        engine.dispose()
