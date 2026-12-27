import os

# Test settings: must be set before the app is imported.
os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ["DATABASE_URL"] = "sqlite://"  # in-memory database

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
