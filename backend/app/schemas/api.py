from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models import Claim
from app.schemas.claim import ClaimType, ExtractedClaim, Severity, YesNoUnknown


class AnswersIn(BaseModel):
    """The policyholder's answers to the follow-up questions (US-02)."""

    answers: str = Field(..., min_length=1, max_length=2000)


class ClaimUpdate(BaseModel):
    """Fields the policyholder may correct before submitting (US-04)."""

    claim_type: Optional[ClaimType] = None
    incident_date: Optional[date] = None
    location: Optional[str] = Field(None, max_length=200)
    damage_description: Optional[str] = Field(None, max_length=1000)
    third_party_involved: Optional[YesNoUnknown] = None
    injuries: Optional[YesNoUnknown] = None
    estimated_severity: Optional[Severity] = None


class ClaimOut(BaseModel):
    id: int
    status: str
    original_text: str
    answers_text: Optional[str]
    extracted: dict
    missing_fields: list[str]
    follow_up_questions: list[str]
    created_at: datetime

    @classmethod
    def from_claim(cls, claim: Claim) -> "ClaimOut":
        missing = ExtractedClaim.model_validate(claim.extracted).missing_fields()
        return cls(
            id=claim.id,
            status=claim.status.value,
            original_text=claim.original_text,
            answers_text=claim.answers_text,
            extracted=claim.extracted,
            missing_fields=missing,
            follow_up_questions=claim.follow_up_questions if missing else [],
            created_at=claim.created_at,
        )
