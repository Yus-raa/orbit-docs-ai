"""Database tables for the Orbit Docs API."""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Integer, Text


def now_iso() -> str:
    """A small UTC timestamp helper keeps dates consistent."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Base(DeclarativeBase):
    pass


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[Optional[int]] = mapped_column(Integer, primary_key=True)
    caller: Mapped[str] = mapped_column(String(100), index=True)
    text: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    sources: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(40), default="mock")
    created_at: Mapped[str] = mapped_column(String(40), default=now_iso)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[Optional[int]] = mapped_column(Integer, primary_key=True)
    caller: Mapped[str] = mapped_column(String(100))
    original_name: Mapped[str] = mapped_column(String(100))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(40), default=now_iso)


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[Optional[int]] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), default="report")
    topic: Mapped[str] = mapped_column(Text, default="")
    caller: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(20), default="queued")
    result: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(160), index=True, unique=True, nullable=True)
    created_at: Mapped[str] = mapped_column(String(40), default=now_iso)
    updated_at: Mapped[str] = mapped_column(String(40), default=now_iso)
