"""Issue and verify HMAC-SHA256 JSON Web Tokens."""

import base64
import hashlib
import hmac
import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from shero_backend.config import settings  # Load the project .env file.

ISSUER = "shero-backend"
AUDIENCE = "shero-api"


class InvalidToken(ValueError):
    """A token failed validation."""


def token_lifetime(token_type: str) -> timedelta:
    """Read the configured lifetime when issuing a token or session."""
    if token_type == "access":
        lifetime = timedelta(minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "360")))
    elif token_type == "refresh":
        lifetime = timedelta(days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")))
    else:
        raise ValueError("Invalid token type")
    if lifetime <= timedelta(0):
        raise ValueError("Token lifetime must be positive")
    return lifetime


def _secret() -> bytes:
    """Read the configured signing key."""
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters")
    return secret.encode()


def _encode(data: dict) -> str:
    """Encode one JWT segment."""
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _decode(value: str) -> dict:
    """Decode one JWT segment."""
    raw = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise InvalidToken("Invalid segment")
    return data


def create_token(user, session_id: str, token_type: str, now: datetime | None = None) -> str:
    """Create a signed token with registered and account claims."""
    if token_type not in {"access", "refresh"}:
        raise ValueError("Invalid token type")
    now = now or datetime.now(UTC)
    lifetime = token_lifetime(token_type)
    payload = {
        "iss": ISSUER, "sub": user.id, "aud": AUDIENCE,
        "exp": int((now + lifetime).timestamp()), "nbf": int(now.timestamp()),
        "iat": int(now.timestamp()), "jti": uuid4().hex,
        "name": user.name, "email": user.email, "token_type": token_type,
        "role": user.role, "sid": session_id,
    }
    body = f'{_encode({"alg": "HS256", "typ": "JWT"})}.{_encode(payload)}'
    signature = hmac.new(_secret(), body.encode(), hashlib.sha256).digest()
    return f"{body}.{base64.urlsafe_b64encode(signature).rstrip(b'=').decode()}"


def verify_token(token: str, token_type: str) -> dict:
    """Check the signature, time limits, type, and required claims."""
    try:
        header, payload, signature = token.split(".")
        if _decode(header) != {"alg": "HS256", "typ": "JWT"}:
            raise InvalidToken("Invalid header")
        actual = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        expected = hmac.new(_secret(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(actual, expected):
            raise InvalidToken("Invalid signature")
        claims = _decode(payload)
        now = int(datetime.now(UTC).timestamp())
        if (claims.get("iss") != ISSUER or claims.get("aud") != AUDIENCE
                or claims.get("token_type") != token_type
                or not all(isinstance(claims.get(key), str) and claims[key]
                           for key in ("sub", "jti", "name", "email", "role", "sid"))
                or not all(type(claims.get(key)) is int for key in ("exp", "nbf", "iat"))
                or claims["exp"] <= now or claims["nbf"] > now or claims["iat"] > now
                or claims["exp"] <= claims["iat"]):
            raise InvalidToken("Invalid claims")
        return claims
    except (ValueError, UnicodeError) as exc:
        raise InvalidToken("Invalid JWT") from exc


def token_hash(token: str) -> str:
    """Hash a refresh token for database storage."""
    return hashlib.sha256(token.encode()).hexdigest()
