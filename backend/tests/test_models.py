from sqlalchemy import select

from app.models import AuditLog, Claim, ClaimStatus, User, UserRole
from app.services.audit import log_event


def test_demo_users_are_created(db):
    roles = {u.role for u in db.scalars(select(User))}
    assert roles == {UserRole.POLICYHOLDER, UserRole.HANDLER, UserRole.ADMIN}


def test_claim_belongs_to_user_and_starts_as_draft(db):
    user = db.scalar(select(User).where(User.role == UserRole.POLICYHOLDER))
    claim = Claim(user_id=user.id, original_text="My car was hit.", extracted={"claim_type": "motor"})
    db.add(claim)
    db.commit()
    assert claim.status == ClaimStatus.DRAFT
    assert claim.user.email == "policyholder@claimassist.test"
    assert user.claims[0].extracted["claim_type"] == "motor"


def test_audit_log_records_events(db):
    user = db.scalar(select(User).where(User.role == UserRole.POLICYHOLDER))
    claim = Claim(user_id=user.id, original_text="My car was hit.")
    db.add(claim)
    db.flush()
    log_event(db, claim.id, "ai", "ai_extraction", {"fields": 3})
    db.commit()
    entry = db.scalar(select(AuditLog))
    assert entry.event_type == "ai_extraction"
    assert entry.claim.id == claim.id
