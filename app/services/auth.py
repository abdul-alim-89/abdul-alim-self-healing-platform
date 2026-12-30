from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.auth.refresh_tokens import (
    create_refresh_token,
    generate_jti,
    hash_jti,
    decode_refresh_token
)
from app.models import RefreshToken, User

def create_initial_refresh_token(
    db: Session,
    user_id: int,
) -> tuple[str, RefreshToken]:
    """Create the first refresh token and its family."""

    jti = generate_jti()

    db_token = RefreshToken(
        user_id=user_id,
        token_hash=hash_jti(jti),
        family_id=0,
        expires_at=datetime.now(timezone.utc),
    )

    db.add(db_token)
    db.flush()

    # Use the generated row ID as the token family ID.
    db_token.family_id = db_token.id

    token, _, expires_at = create_refresh_token(
        user_id=user_id,
        family_id=db_token.family_id,
        jti=jti,
    )

    db_token.expires_at = expires_at
    db.flush()

    return token, db_token


def create_replacement_refresh_token(
    db: Session,
    user_id: int,
    family_id: int,
    previous_token: RefreshToken,
) -> tuple[str, RefreshToken]:
    """Create a replacement token in the existing family."""

    token, jti, expires_at = create_refresh_token(
        user_id=user_id,
        family_id=family_id,
    )

    new_db_token = RefreshToken(
        user_id=user_id,
        token_hash=hash_jti(jti),
        family_id=family_id,
        expires_at=expires_at,
    )

    previous_token.revoked_at = datetime.now(timezone.utc)

    db.add(new_db_token)
    db.flush()

    previous_token.replaced_by = new_db_token.id
    db.flush()

    return token, new_db_token


def register_user(
    db: Session,
    username: str,
    password: str,
) -> User:
    """Register a new developer account."""

    try:
        existing_user = db.scalar(
            select(User).where(User.username == username)
        )

        if existing_user:
            raise ValueError("Username already exists.")

        user = User(
            username=username,
            password_hash=hash_password(password),
            role="developer",
            is_active=True,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return user

    except Exception:
        db.rollback()
        raise


def login_user(
    db: Session,
    username: str,
    password: str,
) -> dict:
    """Authenticate user and create access and refresh tokens."""

    try:
        user = db.scalar(
            select(User).where(User.username == username)
        )

        if not user or not verify_password(
            password,
            user.password_hash,
        ):
            raise ValueError("Invalid username or password.")

        if not user.is_active:
            raise ValueError("User account is inactive.")

        access_token = create_access_token(str(user.id))

        refresh_token, _ = create_initial_refresh_token(
            db=db,
            user_id=user.id,
        )

        db.commit()

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": 900,
        }

    except Exception:
        db.rollback()
        raise

def refresh_user_tokens(db: Session, refresh_token: str) -> dict:
    try:
        payload = decode_refresh_token(refresh_token)

        user_id = int(payload["sub"])
        family_id = int(payload["family_id"])
        jti = payload["jti"]

        token_hash = hash_jti(jti)

        db_token = db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        if db_token is None:
            raise ValueError("Invalid refresh token.")

        # Detect reuse of an already revoked token.
        if db_token.revoked_at is not None:
            db.execute(
                select(RefreshToken)
                .where(RefreshToken.family_id == family_id)
                .with_for_update()
            )

            db.query(RefreshToken).filter(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            ).update(
                {"revoked_at": datetime.now(timezone.utc)},
                synchronize_session=False,
            )

            db.commit()
            raise ValueError("Refresh token reuse detected. Login again.")

        if db_token.user_id != user_id or db_token.family_id != family_id:
            raise ValueError("Invalid refresh token.")

        if db_token.expires_at <= datetime.now(timezone.utc):
            raise ValueError("Refresh token expired.")

        user = db.get(User, user_id)

        if user is None or not user.is_active:
            raise ValueError("User account is inactive.")

        new_refresh_token, _ = create_replacement_refresh_token(
            db=db,
            user_id=user_id,
            family_id=family_id,
            previous_token=db_token,
        )

        new_access_token = create_access_token(str(user_id))

        db.commit()

        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
            "expires_in": 900,
        }

    except ValueError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

def logout_user(db: Session, refresh_token: str) -> None:
    try:
        payload = decode_refresh_token(refresh_token)

        jti = payload["jti"]
        user_id = int(payload["sub"])
        family_id = int(payload["family_id"])

        db_token = db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == hash_jti(jti))
            .with_for_update()
        )

        if db_token is None:
            raise ValueError("Invalid refresh token.")

        if (
            db_token.user_id != user_id
            or db_token.family_id != family_id
        ):
            raise ValueError("Invalid refresh token.")

        if db_token.revoked_at is not None:
            raise ValueError("Refresh token already revoked.")

        db_token.revoked_at = datetime.now(timezone.utc)

        db.commit()

    except Exception:
        db.rollback()
        raise