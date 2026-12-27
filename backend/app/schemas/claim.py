from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ClaimType(str, Enum):
    MOTOR = "motor"
    HOME = "home"
    TRAVEL = "travel"
    OTHER = "other"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class YesNoUnknown(str, Enum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"


class ClaimDescription(BaseModel):
    """What the policyholder types (US-01)."""

    text: str = Field(..., min_length=10, max_length=2000)


class ExtractedClaim(BaseModel):
    """The structured claim the AI must produce."""

    claim_type: Optional[ClaimType] = None
    incident_date: Optional[date] = None
    location: Optional[str] = Field(None, max_length=200)
    damage_description: Optional[str] = Field(None, max_length=1000)
    third_party_involved: YesNoUnknown = YesNoUnknown.UNKNOWN
    injuries: YesNoUnknown = YesNoUnknown.UNKNOWN
    estimated_severity: Optional[Severity] = None

    @field_validator("incident_date")
    @classmethod
    def date_not_in_future(cls, value):
        if value is not None and value > date.today():
            raise ValueError("incident_date cannot be in the future")
        return value

    def missing_fields(self) -> list[str]:
        """Required fields that are still missing (US-02).

        Checked by code, not by the AI, so it is always reliable.
        """
        missing = []
        for field in ("claim_type", "incident_date", "location", "damage_description"):
            if getattr(self, field) in (None, ""):
                missing.append(field)
        if self.injuries == YesNoUnknown.UNKNOWN:
            missing.append("injuries")
        return missing

    @property
    def is_complete(self) -> bool:
        return not self.missing_fields()