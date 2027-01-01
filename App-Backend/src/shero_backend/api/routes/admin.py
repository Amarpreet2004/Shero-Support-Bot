"""Admin login and protected placeholder monitor."""

import hmac
import os
from datetime import date, datetime, timezone
from typing import Annotated

from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import update
from sqlalchemy.orm import Session

from shero_backend.api.routes.auth import (
    AuthContext, LoginRequest, RefreshRequest, _current_account, _login,
    _logout, _refresh, bearer, get_db, hasher, unauthorized,
)
from shero_backend.analytics.service import monitor_analytics
from shero_backend.models.user import UserSession
from shero_backend.repositories.users import create_user, get_user_by_email, get_user_by_name

router = APIRouter(prefix="/admin", tags=["admin"])
ADMIN_EMAIL = "admin@local.invalid"


def admin_credentials() -> tuple[str, str]:
    """Read the administrator name and password from the loaded .env file."""
    name = os.getenv("ADMIN_USERNAME", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not name or not password:
        raise HTTPException(503, "Admin credentials are not configured")
    return name, password


def current_admin(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthContext:
    """Require an active admin access token."""
    auth = _current_account(credentials, db, {"admin"})
    name, password = admin_credentials()
    try:
        if auth.user.name != name or not hasher.verify(auth.user.password_hash, password):
            raise unauthorized()
    except (VerificationError, ValueError):
        raise unauthorized() from None
    return auth


@router.post("/login")
def admin_login(request: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Check .env credentials, then create an Argon2-backed admin session."""
    name, password = admin_credentials()
    if (not hmac.compare_digest(request.user_name.encode(), name.encode())
            or not hmac.compare_digest(request.password.encode(), password.encode())):
        raise unauthorized()
    admin = get_user_by_email(db, ADMIN_EMAIL)
    if admin is None:
        if get_user_by_name(db, name):
            raise HTTPException(503, "Admin username conflicts with an existing account")
        admin = create_user(db, name, ADMIN_EMAIL, hasher.hash(password), role="admin")
    elif admin.role != "admin":
        raise HTTPException(503, "Admin account conflicts with an existing account")
    else:
        if admin.name != name and get_user_by_name(db, name):
            raise HTTPException(503, "Admin username conflicts with an existing account")
        try:
            password_matches = hasher.verify(admin.password_hash, password)
        except (VerificationError, ValueError):
            password_matches = False
        if admin.name != name or not password_matches:
            db.execute(update(UserSession).where(
                UserSession.user_id == admin.id, UserSession.revoked_at.is_(None),
            ).values(revoked_at=datetime.now(timezone.utc).replace(tzinfo=None)))
            admin.name = name
            admin.password_hash = hasher.hash(password)
    db.commit()
    return _login(request, db, {"admin"})


@router.post("/refresh")
def admin_refresh(request: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Rotate an admin refresh token while .env credentials still match."""
    admin = get_user_by_email(db, ADMIN_EMAIL)
    name, password = admin_credentials()
    if admin is None or admin.role != "admin" or admin.name != name:
        raise unauthorized()
    try:
        if not hasher.verify(admin.password_hash, password):
            raise unauthorized()
    except (VerificationError, ValueError):
        raise unauthorized() from None
    return _refresh(request, db, {"admin"})


@router.post("/logout")
def admin_logout(auth: Annotated[AuthContext, Depends(current_admin)], db: Annotated[Session, Depends(get_db)]) -> dict:
    """Blacklist the admin access token and revoke its session."""
    return _logout(auth, db)


@router.get("/monitor")
def admin_monitor(auth: Annotated[AuthContext, Depends(current_admin)],
                  db: Annotated[Session, Depends(get_db)],
                  start_date: date | None = None, end_date: date | None = None) -> dict:
    """Report dashboard analytics and legacy monitor metrics."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(422, "start_date must not be after end_date")
    return monitor_analytics(db, start_date, end_date)
