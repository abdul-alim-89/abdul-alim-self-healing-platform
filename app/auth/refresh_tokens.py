import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from dotenv import load_dotenv


load_dotenv()

JWT_REFRESH_SECRET_KEY = os.getenv("JWT_REFRESH_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_REFRESH_TOKEN_EXPIRE_DAYS = int(
    os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "7")
)

if not JWT_REFRESH_SECRET_KEY or len(JWT_REFRESH_SECRET_KEY) < 32:
    raise RuntimeError("A secure JWT_REFRESH_SECRET_KEY must be configured.")

if JWT_ALGORITHM != "HS256":
    raise RuntimeError("Unsupported JWT algorithm.")


def generate_jti() -> str:
    """Generate a cryptographically secure unique token identifier."""
    return secrets.token_urlsafe(32)


def hash_jti(jti: str) -> str:
    """Hash the token identifier before storing it in the database."""
    return hashlib.sha256(jti.encode("utf-8")).hexdigest()


def create_refresh_token(
    user_id: int,
    family_id: int,
    jti: str | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT refresh token."""

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    jti = jti or generate_jti()

    payload = {
        "sub": str(user_id),
        "jti": jti,
        "family_id": str(family_id),
        "type": "refresh",
        "iat": now,
        "exp": expires_at,
    }

    token = jwt.encode(
        payload,
        JWT_REFRESH_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    return token, jti, expires_at


def decode_refresh_token(token: str) -> dict[str, Any]:
    """Verify refresh JWT signature, expiry and token type."""

    payload = jwt.decode(
        token,
        JWT_REFRESH_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        options={
            "require": ["sub", "jti", "family_id", "iat", "exp"],
        },
    )

    if payload.get("type") != "refresh":
        raise jwt.InvalidTokenError("Invalid token type.")

    return payload