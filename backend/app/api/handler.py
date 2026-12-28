from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.claims import photo_response, run_coverage_check
from app.api.deps import get_coverage_service, require_handler
from app.db import get_db
from app.models import Claim, ClaimStatus, Decision, User
from app.schemas.api import DecisionAction, DecisionIn, HandlerClaimOut
from app.schemas.claim import ExtractedClaim
from app.services.audit import log_event
from app.services.coverage import CoverageService

router = APIRouter(prefix="/handler/claims", tags=["claims handler"])

# Drafts belong to the policyholder; handlers only see claims once they are submitted.
VISIBLE_TO_HANDLER = [s for s in ClaimStatus if s != ClaimStatus.DRAFT]
DECIDABLE = {ClaimStatus.SUBMITTED, ClaimStatus.IN_REVIEW}

NEW_STATUS = {
    DecisionAction.APPROVE: ClaimStatus.APPROVED,
    DecisionAction.REJECT: ClaimStatus.REJECTED,
    DecisionAction.REQUEST_INFO: ClaimStatus.MORE_INFO_NEEDED,
}


def _get_claim(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None or claim.status == ClaimStatus.DRAFT:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    return claim


@router.get("", response_model=list[HandlerClaimOut])
def claims_queue(status_filter: ClaimStatus | None = Query(None, alias="status"),
                 db: Session = Depends(get_db), handler: User = Depends(require_handler)):
    """US-06: the claims queue, newest first, optionally filtered by status."""
    statuses = [status_filter] if status_filter else VISIBLE_TO_HANDLER
    claims = db.scalars(select(Claim).where(Claim.status.in_(statuses))
                        .order_by(Claim.updated_at.desc(), Claim.id.desc()))
    return [HandlerClaimOut.from_claim(c) for c in claims]


@router.get("/{claim_id}", response_model=HandlerClaimOut)
def claim_details(claim_id: int, db: Session = Depends(get_db),
                  handler: User = Depends(require_handler)):
    """US-06: everything about one claim: summary, extracted fields, original text, decisions."""
    return HandlerClaimOut.from_claim(_get_claim(db, claim_id))


@router.post("/{claim_id}/review", response_model=HandlerClaimOut)
def start_review(claim_id: int, db: Session = Depends(get_db),
                 handler: User = Depends(require_handler)):
    """Mark a submitted claim as 'in review', so the policyholder sees progress (US-05)."""
    claim = _get_claim(db, claim_id)
    if claim.status != ClaimStatus.SUBMITTED:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Claim is {claim.status.value}")
    claim.status = ClaimStatus.IN_REVIEW
    log_event(db, claim.id, f"user:{handler.id}", "review_started")
    db.commit()
    return HandlerClaimOut.from_claim(claim)


@router.post("/{claim_id}/decision", response_model=HandlerClaimOut)
def decide(claim_id: int, body: DecisionIn, db: Session = Depends(get_db),
           handler: User = Depends(require_handler)):
    """US-08: approve, reject (with a reason), ask for more information, or edit fields."""
    claim = _get_claim(db, claim_id)
    if claim.status not in DECIDABLE:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"A decision can't be made on a claim that is {claim.status.value}")

    details = {"action": body.action.value, "reason": body.reason}
    if body.action == DecisionAction.EDIT:
        changes = body.changes.model_dump(exclude_unset=True, mode="json")
        try:
            extracted = ExtractedClaim.model_validate({**claim.extracted, **changes})
        except ValidationError as error:
            raise HTTPException(422, [{"field": e["loc"], "message": e["msg"]} for e in error.errors()])
        details["before"] = {k: claim.extracted.get(k) for k in changes}
        details["changes"] = changes
        claim.extracted = extracted.model_dump(mode="json")
    else:
        claim.status = NEW_STATUS[body.action]

    db.add(Decision(claim_id=claim.id, handler_id=handler.id,
                    action=body.action.value, reason=body.reason))
    log_event(db, claim.id, f"user:{handler.id}", "handler_decision", details)
    db.commit()
    db.refresh(claim)
    return HandlerClaimOut.from_claim(claim)


@router.post("/{claim_id}/coverage-check", response_model=HandlerClaimOut)
def rerun_coverage_check(claim_id: int, db: Session = Depends(get_db),
                         handler: User = Depends(require_handler),
                         coverage: CoverageService = Depends(get_coverage_service)):
    """US-07: run the policy check again, e.g. after editing fields or indexing a new policy."""
    claim = _get_claim(db, claim_id)
    run_coverage_check(db, claim, coverage)
    db.commit()
    return HandlerClaimOut.from_claim(claim)


@router.get("/{claim_id}/photos/{photo_id}")
def get_photo(claim_id: int, photo_id: int, db: Session = Depends(get_db),
              handler: User = Depends(require_handler)):
    """US-06: the handler sees the photos the policyholder added."""
    return photo_response(_get_claim(db, claim_id), photo_id)
