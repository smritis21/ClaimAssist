import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import get_extraction_service
from app.main import app
from app.models import AuditLog
from app.models.audit_guard import AuditLogImmutableError
from app.services.extraction import ExtractionService
from tests.conftest import auth_headers
from tests.test_claims_api import COMPLETE, VAGUE, RoutingFakeLLM


@pytest.fixture
def client(db):
    fake = RoutingFakeLLM()
    app.dependency_overrides[get_extraction_service] = lambda: ExtractionService(fake)
    with TestClient(app) as c:
        c.fake = fake
        c.policyholder = auth_headers(c, "policyholder@claimassist.test")
        c.handler = auth_headers(c, "handler@claimassist.test")
        c.admin = auth_headers(c, "admin@claimassist.test")
        yield c
    app.dependency_overrides.clear()


def submitted_claim(client, extraction=COMPLETE) -> int:
    client.fake.extractions.append(extraction)
    claim_id = client.post("/claims", json={"text": "Someone hit my car in Leiden."},
                           headers=client.policyholder).json()["id"]
    assert client.post(f"/claims/{claim_id}/submit", headers=client.policyholder).status_code == 200
    return claim_id


def test_queue_shows_submitted_claims_with_ai_summary_but_not_drafts(client):
    claim_id = submitted_claim(client)
    client.fake.extractions.append(VAGUE)
    client.post("/claims", json={"text": "My stuff got damaged badly."}, headers=client.policyholder)
    queue = client.get("/handler/claims", headers=client.handler).json()
    assert [c["id"] for c in queue] == [claim_id]
    assert queue[0]["ai_summary"] == "Motor claim: dented bumper in Leiden."
    assert queue[0]["policyholder_name"] == "Demo Policyholder"


def test_policyholder_cannot_use_handler_endpoints(client):
    assert client.get("/handler/claims", headers=client.policyholder).status_code == 403


def test_review_then_approve(client):
    claim_id = submitted_claim(client)
    r = client.post(f"/handler/claims/{claim_id}/review", headers=client.handler)
    assert r.json()["status"] == "in_review"
    r = client.post(f"/handler/claims/{claim_id}/decision", json={"action": "approve"}, headers=client.handler)
    assert r.status_code == 200
    assert r.json()["status"] == "approved"
    mine = client.get(f"/claims/{claim_id}", headers=client.policyholder).json()
    assert mine["status"] == "approved"
    assert mine["latest_decision"]["action"] == "approve"


def test_reject_requires_a_reason(client):
    claim_id = submitted_claim(client)
    r = client.post(f"/handler/claims/{claim_id}/decision", json={"action": "reject"}, headers=client.handler)
    assert r.status_code == 422
    r = client.post(f"/handler/claims/{claim_id}/decision",
                    json={"action": "reject", "reason": "Damage happened before the policy started."},
                    headers=client.handler)
    assert r.json()["status"] == "rejected"
    assert r.json()["latest_decision"]["reason"].startswith("Damage happened")


def test_request_info_lets_policyholder_update_and_resubmit(client):
    claim_id = submitted_claim(client)
    client.post(f"/handler/claims/{claim_id}/decision",
                json={"action": "request_info", "reason": "Please add a photo of the bumper."},
                headers=client.handler)
    mine = client.get(f"/claims/{claim_id}", headers=client.policyholder).json()
    assert mine["status"] == "more_info_needed"
    assert mine["latest_decision"]["reason"] == "Please add a photo of the bumper."
    r = client.put(f"/claims/{claim_id}", json={"location": "Leiden centre"}, headers=client.policyholder)
    assert r.status_code == 200
    r = client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    assert r.json()["status"] == "submitted"


def test_handler_can_edit_fields_and_change_is_audited(client):
    claim_id = submitted_claim(client)
    r = client.post(f"/handler/claims/{claim_id}/decision",
                    json={"action": "edit", "changes": {"estimated_severity": "medium"}},
                    headers=client.handler)
    assert r.json()["extracted"]["estimated_severity"] == "medium"
    assert r.json()["status"] == "submitted"
    log = client.get(f"/admin/audit-log?claim_id={claim_id}", headers=client.admin).json()
    edit = [e for e in log if e["event_type"] == "handler_decision"][0]
    assert edit["details"]["before"] == {"estimated_severity": "low"}


def test_no_decision_after_final_decision(client):
    claim_id = submitted_claim(client)
    client.post(f"/handler/claims/{claim_id}/decision", json={"action": "approve"}, headers=client.handler)
    r = client.post(f"/handler/claims/{claim_id}/decision",
                    json={"action": "reject", "reason": "Changed my mind"}, headers=client.handler)
    assert r.status_code == 409


def test_drafts_are_hidden_from_handlers(client):
    client.fake.extractions.append(COMPLETE)
    draft_id = client.post("/claims", json={"text": "Someone hit my car in Leiden."},
                           headers=client.policyholder).json()["id"]
    assert client.get(f"/handler/claims/{draft_id}", headers=client.handler).status_code == 404


def test_audit_log_is_admin_only_and_complete(client):
    claim_id = submitted_claim(client)
    client.post(f"/handler/claims/{claim_id}/decision", json={"action": "approve"}, headers=client.handler)
    assert client.get("/admin/audit-log", headers=client.handler).status_code == 403
    events = [e["event_type"] for e in
              client.get(f"/admin/audit-log?claim_id={claim_id}", headers=client.admin).json()]
    assert events == ["claim_created", "security_check", "ai_extraction", "claim_submitted", "ai_summary", "ai_coverage_check", "handler_decision"]


def test_audit_entries_cannot_be_changed_or_deleted(client, db):
    submitted_claim(client)
    entry = db.scalars(select(AuditLog)).first()
    entry.event_type = "tampered"
    with pytest.raises(AuditLogImmutableError):
        db.commit()
    db.rollback()
    entry = db.scalars(select(AuditLog)).first()
    db.delete(entry)
    with pytest.raises(AuditLogImmutableError):
        db.commit()
    db.rollback()
