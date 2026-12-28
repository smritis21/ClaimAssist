from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, utcnow
from app.models.types import Embedding


class PolicyDocument(Base):
    """A policy document an admin has indexed (US-10)."""

    __tablename__ = "policy_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    claim_type: Mapped[str] = mapped_column(String(20))  # motor, home, travel or general
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    chunks: Mapped[list["PolicyChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan")


class PolicyChunk(Base):
    """One clause of a policy, with its vector for searching.

    On PostgreSQL the vector is a pgvector column; on SQLite (local development and tests)
    it is stored as JSON.
    """

    __tablename__ = "policy_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("policy_documents.id"))
    clause_id: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(Embedding)
    embedding_model: Mapped[str] = mapped_column(String(100))

    document: Mapped[PolicyDocument] = relationship(back_populates="chunks")
