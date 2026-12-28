"""The policy's requirements are asked for at intake, before the claim reaches a handler."""
import pytest

from app.llm.client import LLMError
from app.schemas.claim import ExtractedClaim
from app.services.extraction import ExtractionService
from tests.test_extraction import FakeLLM

BASE = {"incident_date": "2026-12-20", "location": "Leiden", "damage_description": "Damage", "injuries": "no"}


def claim(**fields) -> ExtractedClaim:
    return ExtractedClaim.model_validate({**BASE, **fields})


@pytest.mark.parametrize("fields, missing", [
    # Another driver hit the car: need their details or a police report (M-2.2, M-4.2)
    ({"claim_type": "motor", "incident_kind": "collision", "third_party_involved": "yes"}, ["other_party_or_report"]),
    ({"claim_type": "motor", "incident_kind": "collision", "third_party_involved": "yes",
      "other_party": "plate 12-ABC-3"}, []),
    ({"claim_type": "motor", "incident_kind": "collision", "third_party_involved": "yes",
      "report_reference": "2026-LEI-4471"}, []),
    # Own fault: nothing extra
    ({"claim_type": "motor", "incident_kind": "collision", "third_party_involved": "no"}, []),
    # Stolen car, burglary, theft abroad: police report
    ({"claim_type": "motor", "incident_kind": "theft", "third_party_involved": "yes"}, ["police_report"]),
    ({"claim_type": "home", "incident_kind": "burglary", "third_party_involved": "yes"}, ["police_report"]),
    ({"claim_type": "travel", "incident_kind": "theft", "third_party_involved": "yes"}, ["police_report"]),
    # Lost luggage: airline report (T-2.2)
    ({"claim_type": "travel", "incident_kind": "lost_luggage", "third_party_involved": "yes"}, ["airline_report"]),
    ({"claim_type": "travel", "incident_kind": "lost_luggage", "third_party_involved": "yes",
      "report_reference": "AMSKL12345"}, []),
    # Burst pipe: nothing extra
    ({"claim_type": "home", "incident_kind": "water", "third_party_involved": "no"}, []),
])
def test_policy_requirements(fields, missing):
    assert claim(**fields).missing_fields() == missing


def test_requirement_question_falls_back_to_the_policy_wording():
    service = ExtractionService(FakeLLM([LLMError("down")]))
    c = claim(claim_type="motor", incident_kind="collision", third_party_involved="yes")
    [question] = service.follow_up_questions(c)
    assert "licence plate" in question and "police" in question


def test_the_ai_is_told_what_the_policy_needs():
    seen = {}

    class Recorder:
        def complete_json(self, system, user):
            seen["user"] = user
            return {"questions": ["Do you know who hit your car?"]}

    c = claim(claim_type="motor", incident_kind="collision", third_party_involved="yes")
    assert ExtractionService(Recorder()).follow_up_questions(c) == ["Do you know who hit your car?"]
    assert "M-2.2" in seen["user"] and "police report" in seen["user"]
