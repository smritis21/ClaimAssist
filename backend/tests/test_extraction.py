import pytest

from app.llm.client import LLMError
from app.services.extraction import ExtractionError, ExtractionService


class FakeLLM:
    """Pretends to be the LLM: returns prepared answers in order."""

    def __init__(self, responses):
        self.responses = list(responses)

    def complete_json(self, system_prompt, user_prompt):
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


COMPLETE = {
    "claim_type": "motor", "incident_date": "2026-12-20",
    "location": "Leiden", "damage_description": "Dented bumper",
    "third_party_involved": "yes", "injuries": "no", "estimated_severity": "low",
    "incident_kind": "collision", "other_party": "Jan de Vries, plate 12-ABC-3",
}


def test_extracts_valid_claim():
    service = ExtractionService(FakeLLM([COMPLETE]))
    claim = service.extract_claim("Someone hit my parked car in Leiden on 20 December.")
    assert claim.claim_type.value == "motor"
    assert claim.is_complete


def test_retries_once_after_invalid_output():
    invalid = {**COMPLETE, "claim_type": "car"}
    service = ExtractionService(FakeLLM([invalid, COMPLETE]))
    claim = service.extract_claim("My car was hit.")
    assert claim.claim_type.value == "motor"


def test_raises_after_two_invalid_outputs():
    invalid = {**COMPLETE, "claim_type": "car"}
    service = ExtractionService(FakeLLM([invalid, invalid]))
    with pytest.raises(ExtractionError):
        service.extract_claim("My car was hit.")


def test_no_questions_when_complete():
    service = ExtractionService(FakeLLM([COMPLETE]))
    claim = service.extract_claim("Complete story.")
    assert service.follow_up_questions(claim) == []


def test_fallback_questions_when_llm_fails():
    vague = {"claim_type": None, "incident_date": None, "location": None,
             "damage_description": None, "injuries": "unknown"}
    service = ExtractionService(FakeLLM([vague, LLMError("down")]))
    claim = service.extract_claim("My stuff got damaged.")
    questions = service.follow_up_questions(claim)
    assert len(questions) == 3
    assert questions[0] == "What kind of claim is this: car, home, travel or something else?"