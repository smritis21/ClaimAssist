import os
import tempfile

# Test settings: must be set before the app is imported.
os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("LLM_MODEL", "test-model")
# In-memory SQLite by default; set TEST_DATABASE_URL to run the same tests on PostgreSQL + pgvector.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["BCRYPT_ROUNDS"] = "4"  # fast password hashing in tests
os.environ["AUTO_INDEX_POLICIES"] = "false"  # tests index the policies they need
os.environ["EMBEDDER"] = "hashing"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="claimassist-test-uploads-")

import pytest  # noqa: E402

from app.db import Base, SessionLocal, engine, init_db  # noqa: E402
from app.seed import ensure_demo_users  # noqa: E402
import app.models  # noqa: E402,F401


@pytest.fixture
def db():
    """A fresh, empty database with demo users for every test."""
    Base.metadata.drop_all(bind=engine)
    init_db()
    session = SessionLocal()
    ensure_demo_users(session)
    yield session
    session.close()


def auth_headers(client, email: str) -> dict:
    """Sign in as a demo user and return the Authorization header."""
    from app.config import settings

    response = client.post("/auth/login", data={"username": email, "password": settings.demo_password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


class FakeImageChecker:
    """No AI in tests: metadata checks only, plus an optional canned vision answer."""

    vision_answer: dict | None = None

    def check(self, data, damage_description, claim_type=None):
        from app.guards.image_check import combine, metadata_signals

        return combine(metadata_signals(data), self.vision_answer)


@pytest.fixture(autouse=True)
def fake_image_checker():
    from app.guards.photos import get_image_checker
    from app.main import app

    checker = FakeImageChecker()
    app.dependency_overrides[get_image_checker] = lambda: checker
    yield checker
    app.dependency_overrides.pop(get_image_checker, None)
