from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.schemas.claim import ClaimDescription, ExtractedClaim


def test_complete_claim_has_no_missing_fields():
    claim = ExtractedClaim(
        claim_type="motor",
        incident_date=date.today(),
        location="Supermarket car park, Leiden",
        damage_description="Dented rear bumper",
        injuries="no",
    )
    assert claim.missing_fields() == []
    assert claim.is_complete


def test_empty_claim_lists_all_required_fields():
    claim = ExtractedClaim()
    assert claim.missing_fields() == [
        "claim_type", "incident_date", "location", "damage_description", "injuries",
    ]


def test_future_date_is_rejected():
    with pytest.raises(ValidationError):
        ExtractedClaim(incident_date=date.today() + timedelta(days=1))


def test_invalid_claim_type_is_rejected():
    with pytest.raises(ValidationError):
        ExtractedClaim(claim_type="car")


def test_description_too_long_is_rejected():
    with pytest.raises(ValidationError):
        ClaimDescription(text="a" * 2001)