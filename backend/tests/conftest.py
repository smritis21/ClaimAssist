import os
import tempfile

# Test settings: must be set before the app is imported.
os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ["DATABASE_URL"] = "sqlite://"  # in-memory database
os.environ["BCRYPT_ROUNDS"] = "4"  # fast password hashing in tests
os.environ["AUTO_INDEX_POLICIES"] = "false"  # tests index the policies they need
os.environ["EMBEDDER"] = "hashing"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="claimassist-test-uploads-")

import pytest  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.seed import ensure_demo_users  # noqa: E402
import app.models  # noqa: E402,F401


@pytest.fixture
def db():
    """A fresh, empty database with demo users for every test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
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
