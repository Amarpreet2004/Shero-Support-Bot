from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from shero_backend.models.user import User, UserSession

def get_user(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)

def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))

def create_user(db: Session, name: str, email: str, password_hash: str, role: str = "customer") -> User:
    user = User(name=name, email=email.strip().lower(), password_hash=password_hash, role=role)
    db.add(user)
    db.flush()
    return user

def create_session(db: Session, user_id: str, token_hash: str, expires_at: datetime) -> UserSession:
    session = UserSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
    db.add(session)
    db.flush()
    return session

def get_active_session(db: Session, token_hash: str, now: datetime) -> UserSession | None:
    return db.scalar(select(UserSession).join(User).where(
        UserSession.token_hash == token_hash, UserSession.revoked_at.is_(None),
        UserSession.expires_at > now, User.is_active.is_(True)))

def revoke_session(db: Session, session: UserSession, now: datetime) -> None:
    session.revoked_at = now
    db.flush()


def save_user(db: Session, user_id: str, name: str, email: str, password_hash: str,
            role: str, is_active: bool) -> User:
    user = db.get(User, user_id)
    existing = get_user_by_email(db, email)
    if (user is not None and user.email != email) or (existing is not None and existing.id != user_id):
        raise ValueError("User ID or email belongs to a different account")
    if user is None:
        user = User(id=user_id, name=name, email=email, password_hash=password_hash,
                    role=role, is_active=is_active)
        db.add(user)
    else:
        user.name, user.password_hash, user.role, user.is_active = name, password_hash, role, is_active
    db.flush()
    return user
