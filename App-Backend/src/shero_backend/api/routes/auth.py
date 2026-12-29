"""Authentication API routes."""

from dataclasses import dataclass
from datetime import datetime, timezone
from secrets import token_hex
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from shero_backend.auth.tokens import REFRESH_LIFETIME, InvalidToken, create_token, token_hash, verify_token
from shero_backend.models.user import BlacklistedToken, User, UserSession
from shero_backend.repositories.database import SessionLocal
from shero_backend.repositories.users import (
    create_session, create_user, get_active_session, get_user_by_email,
    get_user_by_name, revoke_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher()


class RegisterRequest(BaseModel):
    user_name: str = Field(min_length=1, max_length=100)
    user_email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8)

    @field_validator("user_name", "user_email")
    @classmethod
    def trim_text(cls, value: str) -> str:
        """Remove outer whitespace from account fields."""
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("user_email")
    @classmethod
    def check_email(cls, value: str) -> str:
        """Normalize and check a basic email address."""
        value = value.lower()
        if value.count("@") != 1 or "." not in value.split("@", 1)[1] or " " in value:
            raise ValueError("Invalid email address")
        return value


class LoginRequest(BaseModel):
    user_name: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


@dataclass
class AuthContext:
    user: User
    session: UserSession
    token: str
    claims: dict


def get_db():
    """Provide a database session for one request."""
    with SessionLocal() as db:
        yield db


def unauthorized() -> HTTPException:
    """Build a consistent 401 response."""
    return HTTPException(401, "Invalid or expired credentials", headers={"WWW-Authenticate": "Bearer"})


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthContext:
    """Validate a normal user's access token and session."""
    return _current_account(credentials, db, {"user", "customer"})


def current_reviewer(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthContext:
    """Validate a reviewer's access token and session."""
    return _current_account(credentials, db, {"reviewer"})


def _current_account(credentials, db: Session, roles: set[str]) -> AuthContext:
    """Check the access JWT, account role, blacklist, and session."""
    if credentials is None:
        raise unauthorized()
    try:
        claims = verify_token(credentials.credentials, "access")
    except InvalidToken:
        raise unauthorized() from None
    if db.get(BlacklistedToken, credentials.credentials):
        raise unauthorized()
    session = db.get(UserSession, claims["sid"])
    user = db.get(User, claims["sub"])
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if (session is None or user is None or not user.is_active
            or user.role not in roles or claims["role"] != user.role
            or session.user_id != user.id or session.revoked_at is not None
            or session.expires_at <= now):
        raise unauthorized()
    return AuthContext(user, session, credentials.credentials, claims)


def user_response(user: User) -> dict:
    """Return account fields without the password hash."""
    return {"id": user.id, "user_name": user.name, "user_email": user.email,
            "role": user.role, "is_active": user.is_active, "created_at": user.created_at}


@router.post("/register", status_code=201)
def register(request: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Create a normal user with a salted Argon2 password hash."""
    if get_user_by_name(db, request.user_name) or get_user_by_email(db, request.user_email):
        raise HTTPException(409, "User name or email already registered")
    try:
        user = create_user(db, request.user_name, request.user_email, hasher.hash(request.password), role="user")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "User name or email already registered") from None
    return user_response(user)


@router.post("/login")
def login(request: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Log in a normal user."""
    return _login(request, db, {"user", "customer"})


def _login(request: LoginRequest, db: Session, roles: set[str]) -> dict:
    """Verify credentials and create a session for an allowed role."""
    user = get_user_by_name(db, request.user_name)
    if user is None or not user.is_active or user.role not in roles:
        raise unauthorized()
    try:
        hasher.verify(user.password_hash, request.password)
    except (VerificationError, ValueError):
        raise unauthorized() from None
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(request.password)
    now = datetime.now(timezone.utc)
    session = create_session(db, user.id, token_hex(32), (now + REFRESH_LIFETIME).replace(tzinfo=None))
    refresh_token = create_token(user, session.id, "refresh", now)
    session.token_hash = token_hash(refresh_token)
    access_token = create_token(user, session.id, "access", now)
    db.commit()
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}


@router.post("/refresh")
def refresh(request: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Rotate a normal user's refresh token."""
    return _refresh(request, db, {"user", "customer"})


def _refresh(request: RefreshRequest, db: Session, roles: set[str]) -> dict:
    """Rotate a refresh token only for the expected account role."""
    try:
        claims = verify_token(request.refresh_token, "refresh")
    except InvalidToken:
        raise unauthorized() from None
    now = datetime.now(timezone.utc)
    session = get_active_session(db, token_hash(request.refresh_token), now.replace(tzinfo=None))
    if session is None or session.id != claims["sid"] or session.user_id != claims["sub"]:
        raise unauthorized()
    user = db.get(User, session.user_id)
    if user.role not in roles or claims["role"] != user.role:
        raise unauthorized()
    new_refresh = create_token(user, session.id, "refresh", now)
    session.token_hash = token_hash(new_refresh)
    session.expires_at = (now + REFRESH_LIFETIME).replace(tzinfo=None)
    access_token = create_token(user, session.id, "access", now)
    db.commit()
    return {"access_token": access_token, "refresh_token": new_refresh, "token_type": "bearer"}


@router.post("/logout")
def logout(auth: Annotated[AuthContext, Depends(current_user)], db: Annotated[Session, Depends(get_db)]) -> dict:
    """Log out a normal user."""
    return _logout(auth, db)


def _logout(auth: AuthContext, db: Session) -> dict:
    """Blacklist an access token and revoke its refresh session."""
    db.add(BlacklistedToken(
        token=auth.token,
        expires_at=datetime.fromtimestamp(auth.claims["exp"], timezone.utc).replace(tzinfo=None),
    ))
    revoke_session(db, auth.session, datetime.now(timezone.utc).replace(tzinfo=None))
    db.commit()
    return {"message": "Logged out", "refresh_token": None}


@router.get("/me")
def me(auth: Annotated[AuthContext, Depends(current_user)]) -> dict:
    """Return the authenticated user's public fields."""
    return user_response(auth.user)


@router.post("/reviewer/login")
def reviewer_login(request: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Log in a reviewer, rejecting normal user credentials."""
    return _login(request, db, {"reviewer"})


@router.post("/reviewer/refresh")
def reviewer_refresh(request: RefreshRequest, db: Annotated[Session, Depends(get_db)]) -> dict:
    """Rotate a reviewer's refresh token."""
    return _refresh(request, db, {"reviewer"})


@router.post("/reviewer/logout")
def reviewer_logout(
    auth: Annotated[AuthContext, Depends(current_reviewer)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Log out a reviewer and revoke the session."""
    return _logout(auth, db)


@router.get("/reviewer/me")
def reviewer_me(auth: Annotated[AuthContext, Depends(current_reviewer)]) -> dict:
    """Return the authenticated reviewer's public fields."""
    return user_response(auth.user)
