from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.llm.client import LLMClient
from app.models import User, UserRole
from app.services.extraction import ExtractionService


def get_extraction_service() -> ExtractionService:
    return ExtractionService(LLMClient())


def get_current_user(db: Session = Depends(get_db)) -> User:
    """TEMPORARY: always the demo policyholder.

    Step 9 replaces this with real sign-in (JWT) and role checks.
    """
    return db.scalar(
        select(User).where(User.role == UserRole.POLICYHOLDER).order_by(User.id)
    )
