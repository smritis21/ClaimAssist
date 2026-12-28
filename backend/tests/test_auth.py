import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models import User, UserRole
from app.security import hash_password
from tests.conftest import auth_headers


def test_login_returns_token_and_role(db):
    with TestClient(app) as client:
        r = client.post("/auth/login", data={"username": "handler@claimassist.test",
                                             "password": settings.demo_password})
        assert r.status_code == 200
        assert r.json()["role"] == "handler"


def test_wrong_password_is_rejected(db):
    with TestClient(app) as client:
        r = client.post("/auth/login", data={"username": "handler@claimassist.test",
                                             "password": "wrong"})
        assert r.status_code == 401


def test_me_shows_signed_in_user(db):
    with TestClient(app) as client:
        r = client.get("/auth/me", headers=auth_headers(client, "admin@claimassist.test"))
        assert r.json()["role"] == "admin"


def test_claims_require_sign_in(db):
    with TestClient(app) as client:
        assert client.get("/claims").status_code == 401
        r = client.get("/claims", headers={"Authorization": "Bearer not-a-real-token"})
        assert r.status_code == 401


def test_handler_cannot_use_policyholder_endpoints(db):
    with TestClient(app) as client:
        headers = auth_headers(client, "handler@claimassist.test")
        r = client.post("/claims", json={"text": "Someone hit my car yesterday."}, headers=headers)
        assert r.status_code == 403


def test_policyholders_only_see_their_own_claims(db):
    from app.models import Claim

    other = User(name="Other", email="other@claimassist.test", role=UserRole.POLICYHOLDER,
                 password_hash=hash_password(settings.demo_password))
    db.add(other)
    db.flush()
    db.add(Claim(user_id=other.id, original_text="Someone else's claim", extracted={}))
    db.commit()
    with TestClient(app) as client:
        headers = auth_headers(client, "policyholder@claimassist.test")
        assert client.get("/claims", headers=headers).json() == []
        assert client.get("/claims/1", headers=headers).status_code == 404


def test_database_url_from_a_hosting_provider_gets_the_driver_name():
    from app.db import _make_engine

    engine = _make_engine("postgres://user:pw@db.example.com:5432/claims")
    assert engine.url.drivername == "postgresql+psycopg"


@pytest.fixture
def client(db):
    with TestClient(app) as c:
        yield c


def test_sign_up_creates_a_policyholder_who_can_file_claims(client):
    r = client.post("/auth/register", json={"name": "Smriti  Test", "email": "New.User@Example.com",
                                            "password": "leiden2027"})
    assert r.status_code == 201 and r.json()["role"] == "policyholder"
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).json()
    assert me["email"] == "new.user@example.com" and me["name"] == "Smriti Test"
    login = client.post("/auth/login", data={"username": "new.user@example.com", "password": "leiden2027"})
    assert login.status_code == 200


def test_sign_up_rejects_duplicates_and_weak_input(client):
    body = {"name": "A Person", "email": "policyholder@claimassist.test", "password": "leiden2027"}
    assert client.post("/auth/register", json=body).status_code == 409
    for bad in ({"email": "not-an-email"}, {"password": "short1"}, {"password": "onlyletters"}, {"name": " "}):
        assert client.post("/auth/register", json={**body, "email": "x@example.com", **bad}).status_code == 422


def test_sign_up_cannot_choose_a_role(client):
    r = client.post("/auth/register", json={"name": "Sneaky", "email": "sneaky@example.com",
                                            "password": "leiden2027", "role": "admin"})
    assert r.status_code == 201 and r.json()["role"] == "policyholder"
