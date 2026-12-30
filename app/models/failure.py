from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Identity,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Failure(Base):
    __tablename__ = "failures"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(),
        primary_key=True,
    )

    fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    repo: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    commit_sha: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    error_type: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    file: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    line: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="new",
    )

    seen_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint(
            "fingerprint",
            "commit_sha",
            name="uq_failures_fingerprint_commit",
        ),
        CheckConstraint(
            "status IN ('new', 'investigating', "
            "'waiting_approval', 'pr_opened', 'merged', "
            "'rejected', 'not_fixable', 'duplicate')",
            name="ck_failures_status",
        ),
        CheckConstraint(
            "seen_count >= 1",
            name="ck_failures_seen_count",
        ),
        Index("ix_failures_repo", "repo"),
        Index("ix_failures_status", "status"),
    )