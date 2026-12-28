import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, utcnow


class ClaimStatus(str, enum.Enum):
    DRAFT = "draft"                        # being filled in by the policyholder
    SUBMITTED = "submitted"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    MORE_INFO_NEEDED = "more_info_needed"


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[ClaimStatus] = mapped_column(Enum(ClaimStatus), default=ClaimStatus.DRAFT)
    original_text: Mapped[str] = mapped_column(Text)
    answers_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted: Mapped[dict] = mapped_column(JSON, default=dict)
    follow_up_questions: Mapped[list] = mapped_column(JSON, default=list)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    coverage_assessment: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_note: Mapped[str | None] = mapped_column(String(300), nullable=True)  # e.g. read by rules in demo mode
    risk_flags: Mapped[list | None] = mapped_column(JSON, nullable=True)  # prompt injection, photo checks
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    user: Mapped["User"] = relationship(back_populates="claims")
    photos: Mapped[list["ClaimPhoto"]] = relationship(back_populates="claim")
    decisions: Mapped[list["Decision"]] = relationship(back_populates="claim")
    audit_entries: Mapped[list["AuditLog"]] = relationship(back_populates="claim")


class ClaimPhoto(Base):
    __tablename__ = "claim_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    file_path: Mapped[str] = mapped_column(String(500))
    original_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(nullable=True)
    authenticity: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    claim: Mapped["Claim"] = relationship(back_populates="photos")


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    handler_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(30))  # approve, reject, edit, request_info
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    claim: Mapped["Claim"] = relationship(back_populates="decisions")
