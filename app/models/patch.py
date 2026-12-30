
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    DateTime,
    Identity,
    ForeignKey,
    String,
    Text,
    JSON,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Patch(Base):
    __tablename__ = "patches"

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(),
        primary_key=True,
    )

    investigation_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("investigations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    diff: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    diff_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    tests_before: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    tests_after: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    risk: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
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
