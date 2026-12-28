from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db import get_db
from app.models import AuditLog, PolicyDocument, User
from app.rag.embeddings import get_embedder
from app.guards.injection import pattern_check
from app.rag.policies import index_document
from app.schemas.api import AuditEntryOut, PolicyIn, PolicyOut
from app.services.audit import log_event

router = APIRouter(prefix="/admin", tags=["admin"])


def _policy_out(doc: PolicyDocument) -> PolicyOut:
    return PolicyOut(id=doc.id, name=doc.name, claim_type=doc.claim_type,
                     clause_ids=[c.clause_id for c in doc.chunks],
                     embedding_model=doc.chunks[0].embedding_model if doc.chunks else None,
                     created_at=doc.created_at)


@router.get("/audit-log", response_model=list[AuditEntryOut])
def audit_log(claim_id: int | None = Query(None), limit: int = Query(200, ge=1, le=1000),
              db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-11: every AI step and human decision, oldest first, optionally for one claim."""
    query = select(AuditLog).order_by(AuditLog.id)
    if claim_id is not None:
        query = query.where(AuditLog.claim_id == claim_id)
    return [AuditEntryOut.from_entry(e) for e in db.scalars(query.limit(limit))]


@router.get("/policies", response_model=list[PolicyOut])
def list_policies(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-10: which policy documents are indexed, and their clauses."""
    return [_policy_out(d) for d in db.scalars(select(PolicyDocument).order_by(PolicyDocument.name))]


@router.post("/policies", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
def add_policy(body: PolicyIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """US-10: add or replace a policy document. It is split into clauses and indexed for search."""
    # Policy text goes into the policy check's prompt, so it must not carry instructions to the AI.
    found = pattern_check(body.content)
    if found:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            "The policy text looks like it contains instructions for an AI: "
                            + "; ".join(found) + ". Remove them before indexing.")
    try:
        doc = index_document(db, get_embedder(), body.name, body.claim_type, body.content)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error))
    log_event(db, None, f"user:{admin.id}", "policy_indexed",
              {"name": doc.name, "claim_type": doc.claim_type, "clauses": len(doc.chunks)})
    db.commit()
    return _policy_out(doc)
