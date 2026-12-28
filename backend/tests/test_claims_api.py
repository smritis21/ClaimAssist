import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import get_extraction_service
from app.llm.client import LLMError
from app.main import app
from app.models import AuditLog
from app.services.extraction import ExtractionService
from tests.conftest import auth_headers

COMPLETE = {
    "claim_type": "motor", "incident_date": "2026-12-20", "location": "Leiden",
    "damage_description": "Dented bumper", "third_party_involved": "yes",
    "injuries": "no", "estimated_severity": "low",
    "incident_kind": "collision", "other_party": "Jan de Vries, plate 12-ABC-3",
}
VAGUE = {
    "claim_type": None, "incident_date": None, "location": None,
    "damage_description": "Stuff damaged", "third_party_involved": "unknown",
    "injuries": "unknown", "estimated_severity": None,
}


class RoutingFakeLLM:
    """Fake AI: answers follow-up prompts itself, and extraction prompts from a queue."""

    def __init__(self):
        self.extractions = []
        self.injection_answer = {"injection": False, "confidence": "high", "reason": "Ordinary description"}
        self.coverage = {"indication": "likely_covered", "explanation": "Collision damage is covered.",
                         "clauses": [{"clause_id": "M-2.1", "effect": "covers",
                                      "quote": "damage to the insured vehicle caused by a collision"}]}

    def complete_json(self, system_prompt, user_prompt):
        if "security filter" in system_prompt:
            return self.injection_answer
        if "summary of an insurance claim" in system_prompt:
            return {"summary": "Motor claim: dented bumper in Leiden."}
        if "check an insurance claim against policy clauses" in system_prompt:
            return self.coverage
        if "complete their claim" in system_prompt:
            missing = user_prompt.splitlines()[0].replace("Missing details: ", "").split(", ")
            return {"questions": [f"Question about {m}?" for m in missing]}
        response = self.extractions.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def client(db):
    fake = RoutingFakeLLM()
    app.dependency_overrides[get_extraction_service] = lambda: ExtractionService(fake)
    with TestClient(app) as c:
        c.fake = fake
        c.headers.update(auth_headers(c, "policyholder@claimassist.test"))
        yield c
    app.dependency_overrides.clear()


def create(client, response):
    client.fake.extractions.append(response)
    return client.post("/claims", json={"text": "Something happened to my car yesterday."})


def test_create_complete_claim(client):
    r = create(client, COMPLETE)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "draft"
    assert body["missing_fields"] == []
    assert body["follow_up_questions"] == []


def test_incomplete_claim_gets_max_three_questions(client):
    body = create(client, VAGUE).json()
    assert body["missing_fields"] == ["claim_type", "incident_date", "location", "injuries"]
    assert len(body["follow_up_questions"]) == 3


def test_answers_complete_the_claim(client):
    claim_id = create(client, VAGUE).json()["id"]
    client.fake.extractions.append(COMPLETE)
    r = client.post(f"/claims/{claim_id}/answers", json={"answers": "It was my car, in Leiden, on 20 Dec. No one hurt."})
    assert r.status_code == 200
    assert r.json()["missing_fields"] == []
    assert "Leiden" in r.json()["answers_text"]


def test_cannot_submit_incomplete_claim(client):
    claim_id = create(client, VAGUE).json()["id"]
    r = client.post(f"/claims/{claim_id}/submit")
    assert r.status_code == 400
    assert "claim_type" in r.json()["detail"]["missing_fields"]


def test_submit_then_claim_is_locked(client):
    claim_id = create(client, COMPLETE).json()["id"]
    r = client.post(f"/claims/{claim_id}/submit")
    assert r.status_code == 200
    assert r.json()["status"] == "submitted"
    r = client.put(f"/claims/{claim_id}", json={"location": "Utrecht"})
    assert r.status_code == 409


def test_edit_field_before_submitting(client):
    claim_id = create(client, COMPLETE).json()["id"]
    r = client.put(f"/claims/{claim_id}", json={"location": "Utrecht"})
    assert r.status_code == 200
    assert r.json()["extracted"]["location"] == "Utrecht"


def test_invalid_edit_is_rejected(client):
    claim_id = create(client, COMPLETE).json()["id"]
    r = client.put(f"/claims/{claim_id}", json={"claim_type": "car"})
    assert r.status_code == 422


def test_list_and_get_own_claims(client):
    create(client, COMPLETE)
    second = create(client, VAGUE).json()["id"]
    claims = client.get("/claims").json()
    assert len(claims) == 2
    assert claims[0]["id"] == second  # newest first
    assert client.get(f"/claims/{second}").status_code == 200
    assert client.get("/claims/999").status_code == 404


def test_every_step_is_audited(client, db):
    claim_id = create(client, COMPLETE).json()["id"]
    client.post(f"/claims/{claim_id}/submit")
    events = [e.event_type for e in db.scalars(select(AuditLog).where(AuditLog.claim_id == claim_id))]
    assert events == ["claim_created", "security_check", "ai_extraction", "claim_submitted", "ai_summary", "ai_coverage_check"]


def test_ai_failure_returns_502(client):
    r = create(client, LLMError("Groq is down"))
    assert r.status_code == 502


def test_answer_is_kept_when_the_ai_fails_to_reread_it(client, db):
    claim_id = create(client, VAGUE).json()["id"]
    client.fake.extractions.append(LLMError("rate limit"))
    r = client.post(f"/claims/{claim_id}/answers", json={"answers": "The scratch is 20 cm long."})
    assert r.status_code == 200
    assert "20 cm" in r.json()["answers_text"]
    assert r.json()["extracted"]["damage_description"] == "Stuff damaged"  # previous details kept
    events = [e.event_type for e in db.scalars(select(AuditLog).where(AuditLog.claim_id == claim_id))]
    assert "ai_extraction_failed" in events


def test_description_too_short_is_rejected(client):
    r = client.post("/claims", json={"text": "hi"})
    assert r.status_code == 422


def test_claim_shows_which_policy_requirement_is_missing(client):
    client.fake.extractions.append({**COMPLETE, "other_party": None})
    created = client.post("/claims", json={"text": "Someone hit my car in Leiden and drove off."}).json()
    assert created["missing_fields"] == ["other_party_or_report"]
    [requirement] = created["policy_requirements"]
    assert requirement["clause_ids"] == ["M-2.2", "M-4.2"] and requirement["satisfied"] is False
    assert client.post(f"/claims/{created['id']}/submit").status_code == 400
    fixed = client.put(f"/claims/{created['id']}", json={"report_reference": "2026-LEI-4471"}).json()
    assert fixed["missing_fields"] == [] and fixed["policy_requirements"][0]["satisfied"] is True
