from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.models import AuditLog, Claim
from app.schemas.claim import ClaimType, ExtractedClaim, IncidentKind, Severity, YesNoUnknown
from app.schemas.requirements import requirement_status


class AnswersIn(BaseModel):
    """The policyholder's answers to the follow-up questions (US-02)."""

    answers: str = Field(..., min_length=1, max_length=2000)


class ClaimUpdate(BaseModel):
    """Fields that may be corrected (US-04 by the policyholder, US-08 by the handler)."""

    claim_type: Optional[ClaimType] = None
    incident_date: Optional[date] = None
    location: Optional[str] = Field(None, max_length=200)
    damage_description: Optional[str] = Field(None, max_length=1000)
    third_party_involved: Optional[YesNoUnknown] = None
    injuries: Optional[YesNoUnknown] = None
    estimated_severity: Optional[Severity] = None
    incident_kind: Optional[IncidentKind] = None
    other_party: Optional[str] = Field(None, max_length=300)
    report_reference: Optional[str] = Field(None, max_length=100)


class DecisionOut(BaseModel):
    action: str
    reason: Optional[str]
    decided_at: datetime


class PhotoOut(BaseModel):
    id: int
    original_name: Optional[str]
    content_type: Optional[str]
    size_bytes: Optional[int]
    uploaded_at: datetime


class HandlerPhotoOut(PhotoOut):
    authenticity: Optional[dict]


class TimelineEntry(BaseModel):
    """US-05: one step in the claim's history, in words the policyholder understands."""

    at: datetime
    label: str
    detail: Optional[str] = None


DECISION_LABELS = {
    "approve": "Approved",
    "reject": "Rejected",
    "request_info": "More information needed",
    "edit": "A claims handler corrected the claim details",
}


def build_timeline(claim: Claim) -> list[TimelineEntry]:
    """Only human steps; internal AI steps stay in the audit log."""
    entries, submitted = [], 0
    for e in sorted(claim.audit_entries, key=lambda e: e.id):
        if e.event_type == "claim_created":
            entries.append(TimelineEntry(at=e.created_at, label="Claim started"))
        elif e.event_type == "claim_submitted":
            submitted += 1
            entries.append(TimelineEntry(at=e.created_at, label="Submitted" if submitted == 1 else "Submitted again"))
        elif e.event_type == "answers_given" and submitted:
            entries.append(TimelineEntry(at=e.created_at, label="You added information",
                                         detail=e.details.get("answers")))
        elif e.event_type == "photo_uploaded":
            entries.append(TimelineEntry(at=e.created_at, label="Photo added"))
        elif e.event_type == "review_started":
            entries.append(TimelineEntry(at=e.created_at, label="A claims handler started reviewing your claim"))
        elif e.event_type == "handler_decision":
            action = e.details.get("action")
            entries.append(TimelineEntry(at=e.created_at, label=DECISION_LABELS.get(action, "Updated"),
                                         detail=e.details.get("reason")))
    return entries


class ClaimOut(BaseModel):
    id: int
    status: str
    original_text: str
    answers_text: Optional[str]
    extracted: dict
    missing_fields: list[str]
    policy_requirements: list[dict]
    follow_up_questions: list[str]
    latest_decision: Optional[DecisionOut]
    ai_note: Optional[str] = None
    photos: list[PhotoOut]
    timeline: list[TimelineEntry]
    created_at: datetime

    @classmethod
    def from_claim(cls, claim: Claim) -> "ClaimOut":
        extracted = ExtractedClaim.model_validate(claim.extracted)
        missing = extracted.missing_fields()
        decisions = [d for d in claim.decisions if d.action != "edit"]
        latest = max(decisions, key=lambda d: (d.decided_at, d.id), default=None)
        return cls(
            id=claim.id,
            status=claim.status.value,
            original_text=claim.original_text,
            answers_text=claim.answers_text,
            extracted=claim.extracted,
            missing_fields=missing,
            policy_requirements=requirement_status(extracted),
            follow_up_questions=claim.follow_up_questions if missing else [],
            latest_decision=DecisionOut(action=latest.action, reason=latest.reason,
                                        decided_at=latest.decided_at) if latest else None,
            photos=[PhotoOut(id=p.id, original_name=p.original_name, content_type=p.content_type,
                             size_bytes=p.size_bytes, uploaded_at=p.uploaded_at)
                    for p in sorted(claim.photos, key=lambda p: p.id)],
            timeline=build_timeline(claim),
            ai_note=claim.ai_note,
            created_at=claim.created_at,
        )


class HandlerClaimOut(ClaimOut):
    policyholder_name: str
    ai_summary: Optional[str]
    coverage_assessment: Optional[dict]
    risk_flags: list[dict]
    photos: list[HandlerPhotoOut]
    decisions: list[DecisionOut]

    @classmethod
    def from_claim(cls, claim: Claim) -> "HandlerClaimOut":
        base = ClaimOut.from_claim(claim).model_dump(exclude={"photos"})
        return cls(
            **base,
            risk_flags=claim.risk_flags or [],
            photos=[HandlerPhotoOut(id=p.id, original_name=p.original_name, content_type=p.content_type,
                                    size_bytes=p.size_bytes, uploaded_at=p.uploaded_at, authenticity=p.authenticity)
                    for p in sorted(claim.photos, key=lambda p: p.id)],
            policyholder_name=claim.user.name,
            ai_summary=claim.ai_summary,
            coverage_assessment=claim.coverage_assessment,
            decisions=[DecisionOut(action=d.action, reason=d.reason, decided_at=d.decided_at)
                       for d in sorted(claim.decisions, key=lambda d: d.id)],
        )


class DecisionAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    REQUEST_INFO = "request_info"
    EDIT = "edit"


class DecisionIn(BaseModel):
    """A handler's decision (US-08). The AI never makes this decision."""

    action: DecisionAction
    reason: Optional[str] = Field(None, max_length=1000)
    changes: Optional[ClaimUpdate] = None

    @model_validator(mode="after")
    def check_required_parts(self):
        if self.action in (DecisionAction.REJECT, DecisionAction.REQUEST_INFO) and not (self.reason or "").strip():
            raise ValueError("A reason is required to reject a claim or ask for more information")
        if self.action == DecisionAction.EDIT and self.changes is None:
            raise ValueError("Changes are required to edit a claim")
        return self


class AuditEntryOut(BaseModel):
    id: int
    claim_id: Optional[int]
    actor: str
    event_type: str
    details: dict
    created_at: datetime

    @classmethod
    def from_entry(cls, entry: AuditLog) -> "AuditEntryOut":
        return cls(id=entry.id, claim_id=entry.claim_id, actor=entry.actor,
                   event_type=entry.event_type, details=entry.details, created_at=entry.created_at)


class PolicyIn(BaseModel):
    """US-10: a policy document to index. Clauses start with '## <ID> <title>', e.g. '## M-2.1 Collision damage'."""

    name: str = Field(..., min_length=1, max_length=200)
    claim_type: str = Field(..., pattern="^(motor|home|travel|other|general)$")
    content: str = Field(..., min_length=20, max_length=200_000)


class PolicyOut(BaseModel):
    id: int
    name: str
    claim_type: str
    clause_ids: list[str]
    embedding_model: Optional[str]
    created_at: datetime
