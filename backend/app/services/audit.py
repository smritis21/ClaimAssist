from sqlalchemy.orm import Session

from app.models import AuditLog


def log_event(db: Session, claim_id: int | None, actor: str, event_type: str,
              details: dict | None = None) -> AuditLog:
    """Add an entry to the audit log. Entries are never updated or deleted."""
    entry = AuditLog(claim_id=claim_id, actor=actor, event_type=event_type, details=details or {})
    db.add(entry)
    return entry
