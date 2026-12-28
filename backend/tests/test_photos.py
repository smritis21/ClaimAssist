from fastapi.testclient import TestClient
import pytest

from app.api.deps import get_extraction_service
from app.main import app
from app.services.extraction import ExtractionService
from tests.conftest import auth_headers
from tests.test_claims_api import COMPLETE, RoutingFakeLLM

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


@pytest.fixture
def client(db):
    fake = RoutingFakeLLM()
    app.dependency_overrides[get_extraction_service] = lambda: ExtractionService(fake)
    with TestClient(app) as c:
        c.fake = fake
        c.policyholder = auth_headers(c, "policyholder@claimassist.test")
        c.handler = auth_headers(c, "handler@claimassist.test")
        yield c
    app.dependency_overrides.clear()


def new_claim(client) -> int:
    client.fake.extractions.append(COMPLETE)
    return client.post("/claims", json={"text": "Someone hit my car in Leiden."}, headers=client.policyholder).json()["id"]


def test_upload_and_view_photos(client):
    claim_id = new_claim(client)
    r = client.post(f"/claims/{claim_id}/photos", headers=client.policyholder,
                    files=[("files", ("bumper.png", PNG, "image/png")), ("files", ("light.jpg", JPEG, "image/jpeg"))])
    assert r.status_code == 201
    photos = r.json()["photos"]
    assert [p["original_name"] for p in photos] == ["bumper.png", "light.jpg"]
    assert photos[1]["content_type"] == "image/jpeg"
    image = client.get(f"/claims/{claim_id}/photos/{photos[0]['id']}", headers=client.policyholder)
    assert image.status_code == 200 and image.content == PNG


def test_type_is_checked_from_content_not_name(client):
    claim_id = new_claim(client)
    r = client.post(f"/claims/{claim_id}/photos", headers=client.policyholder,
                    files=[("files", ("evil.png", b"<script>alert(1)</script>", "image/png"))])
    assert r.status_code == 400
    assert "Only JPEG, PNG or WebP" in r.json()["detail"]


def test_too_many_photos_is_refused(client):
    claim_id = new_claim(client)
    files = [("files", (f"p{i}.png", PNG, "image/png")) for i in range(6)]
    assert client.post(f"/claims/{claim_id}/photos", headers=client.policyholder, files=files).status_code == 400


def test_handler_sees_photos_after_submit_and_policyholder_can_no_longer_change_them(client):
    claim_id = new_claim(client)
    photo_id = client.post(f"/claims/{claim_id}/photos", headers=client.policyholder,
                           files=[("files", ("bumper.png", PNG, "image/png"))]).json()["photos"][0]["id"]
    client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    assert client.get(f"/handler/claims/{claim_id}/photos/{photo_id}", headers=client.handler).content == PNG
    assert client.delete(f"/claims/{claim_id}/photos/{photo_id}", headers=client.policyholder).status_code == 409
    assert client.post(f"/claims/{claim_id}/photos", headers=client.policyholder,
                       files=[("files", ("more.png", PNG, "image/png"))]).status_code == 409


def test_remove_photo_while_draft(client):
    claim_id = new_claim(client)
    photo_id = client.post(f"/claims/{claim_id}/photos", headers=client.policyholder,
                           files=[("files", ("bumper.png", PNG, "image/png"))]).json()["photos"][0]["id"]
    r = client.delete(f"/claims/{claim_id}/photos/{photo_id}", headers=client.policyholder)
    assert r.status_code == 200 and r.json()["photos"] == []


def test_timeline_shows_human_steps_only(client):
    claim_id = new_claim(client)
    client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    client.post(f"/handler/claims/{claim_id}/review", headers=client.handler)
    client.post(f"/handler/claims/{claim_id}/decision", headers=client.handler,
                json={"action": "request_info", "reason": "Please add a photo."})
    timeline = client.get(f"/claims/{claim_id}", headers=client.policyholder).json()["timeline"]
    assert [t["label"] for t in timeline] == [
        "Claim started", "Submitted", "A claims handler started reviewing your claim", "More information needed"]
    assert timeline[-1]["detail"] == "Please add a photo."


def test_policyholder_reply_after_request_shows_in_timeline(client):
    claim_id = new_claim(client)
    client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    client.post(f"/handler/claims/{claim_id}/decision", headers=client.handler,
                json={"action": "request_info", "reason": "Licence plate of the other car?"})
    client.fake.extractions.append(COMPLETE)
    r = client.post(f"/claims/{claim_id}/answers", headers=client.policyholder, json={"answers": "It was AB-123-C."})
    assert r.status_code == 200
    client.post(f"/claims/{claim_id}/submit", headers=client.policyholder)
    labels = [t["label"] for t in client.get(f"/claims/{claim_id}", headers=client.policyholder).json()["timeline"]]
    assert labels[-2:] == ["You added information", "Submitted again"]
