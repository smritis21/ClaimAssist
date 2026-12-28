"""Demo mode: when the AI is unavailable, simple rules read the claim and the claim says so."""
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_extraction_service
from app.config import settings
from app.llm.client import LLMError
from app.main import app
from app.services.extraction import ExtractionService
from app.services.rules import extract_with_rules
from tests.conftest import auth_headers

TODAY = date(2026, 12, 27)


def test_rules_read_a_clear_claim():
    claim = extract_with_rules("Yesterday someone reversed into my parked car on Breestraat in Leiden. "
                               "The rear bumper is dented. Nobody was hurt. Police report number 2026-LEI-4471.", TODAY)
    assert claim.claim_type.value == "motor"
    assert claim.incident_date == date(2026, 12, 26)
    assert claim.location == "Breestraat, Leiden"
    assert "bumper" in claim.damage_description
    assert (claim.third_party_involved.value, claim.injuries.value) == ("yes", "no")
    assert claim.report_reference == "2026-LEI-4471"


def test_rules_never_guess():
    claim = extract_with_rules("Something happened.", TODAY)
    assert claim.incident_date is None and claim.location is None
    assert claim.injuries.value == "unknown"


def test_rules_reject_future_dates():
    assert extract_with_rules("My car was hit on 30 December 2026.", TODAY).incident_date is None


class DownLLM:
    def complete_json(self, system, user):
        raise LLMError("rate limit")


@pytest.fixture
def client(db, monkeypatch):
    app.dependency_overrides[get_extraction_service] = lambda: ExtractionService(DownLLM())
    with TestClient(app) as c:
        c.headers.update(auth_headers(c, "policyholder@claimassist.test"))
        yield c
    app.dependency_overrides.clear()


def test_without_demo_mode_the_ai_failure_is_reported(client, monkeypatch):
    monkeypatch.setattr(settings, "demo_fallback", False)
    assert client.post("/claims", json={"text": "Someone hit my parked car in Leiden yesterday."}).status_code == 502


def test_demo_mode_reads_with_rules_and_labels_the_claim(client, monkeypatch):
    monkeypatch.setattr(settings, "demo_fallback", True)
    r = client.post("/claims", json={"text": "Someone hit my parked car in Leiden yesterday. Nobody was hurt."})
    assert r.status_code == 201
    assert r.json()["extracted"]["claim_type"] == "motor"
    assert "simple rules" in r.json()["ai_note"]
    assert r.json()["follow_up_questions"]  # fallback questions still work
