from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_coverage_service, get_extraction_service
from app.config import settings
from app.llm.client import LLMError
from app.main import app
from app.rag.embeddings import HashingEmbedder
from app.rag.policies import index_folder, search, split_into_clauses
from app.schemas.claim import ExtractedClaim
from app.services.coverage import CoverageService
from app.services.extraction import ExtractionService
from tests.conftest import auth_headers
from tests.test_claims_api import COMPLETE, RoutingFakeLLM

EMBEDDER = HashingEmbedder()
MOTOR_CLAIM = ExtractedClaim(claim_type="motor", incident_date=date(2026, 12, 20), location="Leiden",
                             damage_description="Dented rear bumper", third_party_involved="yes", injuries="no")


class FakeLLM:
    def __init__(self, response):
        self.response = response
        self.calls = 0

    def complete_json(self, system_prompt, user_prompt):
        self.calls += 1
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


@pytest.fixture
def indexed(db):
    index_folder(db, EMBEDDER, settings.policies_dir)
    db.commit()
    return db


def test_policies_are_split_into_clauses():
    clauses = split_into_clauses((settings.policies_dir / "motor.md").read_text(encoding="utf-8"))
    assert [c.clause_id for c in clauses][:3] == ["M-2.1", "M-2.2", "M-2.3"]
    assert clauses[0].title == "Collision damage"
    assert "M-2.2" not in clauses[0].text  # each chunk holds exactly one clause


@pytest.mark.parametrize("claim_type, text, expected", [
    ("home", "A pipe burst in the kitchen and water ruined the floor", "H-2.1"),
    ("motor", "Another driver hit my car and drove off", "M-2.2"),
    ("travel", "The airline lost my luggage on the way to Rome", "T-2.2"),
])
def test_search_finds_the_right_clause(indexed, claim_type, text, expected):
    hits = search(indexed, EMBEDDER, text, claim_type, k=3)
    assert expected in [h.clause_id for h in hits]


def test_search_only_looks_in_the_policy_for_the_claim_type(indexed):
    hits = search(indexed, EMBEDDER, "water damage from a burst pipe", "motor", k=10)
    assert hits and all(h.clause_id.startswith("M-") for h in hits)


def test_no_policies_means_unclear_without_calling_the_ai(db):
    llm = FakeLLM({})
    result = CoverageService(llm, EMBEDDER).assess(db, MOTOR_CLAIM, "Someone hit my car.")
    assert result["indication"] == "unclear"
    assert llm.calls == 0


def test_invented_clauses_and_quotes_are_removed(indexed):
    llm = FakeLLM({
        "indication": "likely_covered",
        "explanation": "Another driver caused the damage.",
        "clauses": [
            {"clause_id": "M-2.2", "effect": "covers", "quote": "If another driver caused the damage, we pay for the repair"},
            {"clause_id": "M-9.9", "effect": "covers", "quote": "made up"},
            {"clause_id": "M-5.1", "effect": "condition", "quote": "a deductible of EUR 1,000 always applies"},
        ],
    })
    result = CoverageService(llm, EMBEDDER, top_k=11).assess(indexed, MOTOR_CLAIM, "Another driver hit my car.")
    cited = {c["clause_id"]: c for c in result["clauses"]}
    assert set(cited) == {"M-2.2", "M-5.1"}
    assert cited["M-2.2"]["quote"].startswith("If another driver")
    assert cited["M-5.1"]["quote"] is None  # quote was not in the clause text
    assert result["dropped"] == 1
    assert result["disclaimer"].endswith("The claims handler decides.")


def test_exclusion_without_an_exclusion_clause_becomes_unclear(indexed):
    llm = FakeLLM({"indication": "possible_exclusion", "explanation": "Hmm.",
                   "clauses": [{"clause_id": "M-2.1", "effect": "covers", "quote": ""}]})
    result = CoverageService(llm, EMBEDDER, top_k=11).assess(indexed, MOTOR_CLAIM, "I hit a pole.")
    assert result["indication"] == "unclear"


def test_ai_failure_lists_clauses_for_manual_review(indexed):
    result = CoverageService(FakeLLM(LLMError("down")), EMBEDDER).assess(indexed, MOTOR_CLAIM, "Someone hit my car.")
    assert result["indication"] == "unclear"
    assert result["clauses"] and all(c["effect"] == "unknown" for c in result["clauses"])


@pytest.fixture
def client(indexed):
    fake = RoutingFakeLLM()
    app.dependency_overrides[get_extraction_service] = lambda: ExtractionService(fake)
    app.dependency_overrides[get_coverage_service] = lambda: CoverageService(fake, EMBEDDER)
    with TestClient(app) as c:
        c.fake = fake
        c.policyholder = auth_headers(c, "policyholder@claimassist.test")
        c.handler = auth_headers(c, "handler@claimassist.test")
        c.admin = auth_headers(c, "admin@claimassist.test")
        yield c
    app.dependency_overrides.clear()


def test_handler_sees_coverage_check_but_policyholder_does_not(client):
    client.fake.extractions.append(COMPLETE)
    claim_id = client.post("/claims", json={"text": "Someone hit my car in Leiden."},
                           headers=client.policyholder).json()["id"]
    mine = client.post(f"/claims/{claim_id}/submit", headers=client.policyholder).json()
    assert "coverage_assessment" not in mine
    check = client.get(f"/handler/claims/{claim_id}", headers=client.handler).json()["coverage_assessment"]
    assert check["indication"] == "likely_covered"
    assert check["clauses"][0]["clause_id"] == "M-2.1"
    assert check["retrieved"] and all(r["clause_id"].startswith("M-") for r in check["retrieved"])


def test_handler_can_rerun_the_check(client):
    client.fake.extractions.append(COMPLETE)
    claim_id = client.post("/claims", json={"text": "Someone hit my car in Leiden."},
                           headers=client.policyholder).json()["id"]
    client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    client.fake.coverage = {"indication": "unclear", "explanation": "Need the police report.", "clauses": []}
    r = client.post(f"/handler/claims/{claim_id}/coverage-check", headers=client.handler)
    assert r.json()["coverage_assessment"]["indication"] == "unclear"


def test_admin_can_add_a_policy_and_handler_cannot(client):
    body = {"name": "pets", "claim_type": "other",
            "content": "## P-1.1 Vet costs\nWe pay vet costs after an accident up to EUR 2,000."}
    assert client.post("/admin/policies", json=body, headers=client.handler).status_code == 403
    r = client.post("/admin/policies", json=body, headers=client.admin)
    assert r.status_code == 201
    assert r.json()["clause_ids"] == ["P-1.1"]
    names = [p["name"] for p in client.get("/admin/policies", headers=client.admin).json()]
    assert names == ["home", "motor", "pets", "travel"]
