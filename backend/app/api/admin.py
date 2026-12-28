from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db import get_db
from app.models import AuditLog, User
from app.schemas.api import AuditEntryOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit-log", response_model=list[AuditEntryOut])
def audit_log(claim_id: int | None = Query(None), limit: int = Query(200, ge=1, le=1000),
              db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-11: every AI step and human decision, oldest first, optionally for one claim."""
    query = select(AuditLog).order_by(AuditLog.id)
    if claim_id is not None:
        query = query.where(AuditLog.claim_id == claim_id)
    return [AuditEntryOut.from_entry(e) for e in db.scalars(query.limit(limit))]
