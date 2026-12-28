import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.llm.client import LLMClient
from app.models import User, UserRole
from app.security import decode_access_token
from app.rag.embeddings import get_embedder
from app.services.coverage import CoverageService
from app.services.extraction import ExtractionService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_extraction_service() -> ExtractionService:
    fast = LLMClient(model=settings.llm_fast_model) if settings.llm_fast_model else None
    return ExtractionService(LLMClient(), fast)


def get_coverage_service() -> CoverageService:
    return CoverageService(LLMClient(), get_embedder())


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Who is calling? Read and check the sign-in token on every request."""
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Invalid or expired sign-in",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


def require_role(*roles: UserRole):
    """Only let users with one of these roles through (NFR-03)."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this")
        return user

    return checker


require_policyholder = require_role(UserRole.POLICYHOLDER)
require_handler = require_role(UserRole.HANDLER)
require_admin = require_role(UserRole.ADMIN)
