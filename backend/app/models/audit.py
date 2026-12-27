from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, utcnow


class AuditLog(Base):
    """Append-only record of every AI step and human decision (US-11)."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int | None] = mapped_column(ForeignKey("claims.id"), index=True, nullable=True)
    actor: Mapped[str] = mapped_column(String(50))       # "ai" or "user:<id>"
    event_type: Mapped[str] = mapped_column(String(50))  # e.g. "ai_extraction", "claim_submitted"
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    claim: Mapped["Claim"] = relationship(back_populates="audit_entries")
