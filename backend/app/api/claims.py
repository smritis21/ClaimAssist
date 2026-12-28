from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_coverage_service, get_extraction_service, require_policyholder
from app.db import get_db
from app.models import Claim, ClaimStatus, User
from app.schemas.api import AnswersIn, ClaimOut, ClaimUpdate
from app.schemas.claim import ClaimDescription, ExtractedClaim
from app.services.audit import log_event
from app.services.coverage import CoverageService
from app.services.extraction import ExtractionError, ExtractionService

router = APIRouter(prefix="/claims", tags=["claims"])

EDITABLE = {ClaimStatus.DRAFT, ClaimStatus.MORE_INFO_NEEDED}


def _get_own_claim(db: Session, claim_id: int, user: User) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None or claim.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Claim not found")
    return claim


def run_coverage_check(db: Session, claim: Claim, coverage: CoverageService) -> None:
    """US-07: check the claim against the policy and log which clauses the AI used."""
    extracted = ExtractedClaim.model_validate(claim.extracted)
    claim.coverage_assessment = coverage.assess(db, extracted, claim.original_text, claim.answers_text)
    log_event(db, claim.id, "ai", "ai_coverage_check", {
        "indication": claim.coverage_assessment["indication"],
        "retrieved": [c["clause_id"] for c in claim.coverage_assessment["retrieved"]],
        "cited": [c["clause_id"] for c in claim.coverage_assessment["clauses"]],
        "dropped": claim.coverage_assessment.get("dropped", 0),
        "embedding_model": claim.coverage_assessment["embedding_model"],
    })


def _require_editable(claim: Claim) -> None:
    if claim.status not in EDITABLE:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"Claim can no longer be changed (status: {claim.status.value})")


def _apply_extraction(db: Session, claim: Claim, extracted: ExtractedClaim,
                      service: ExtractionService) -> None:
    claim.extracted = extracted.model_dump(mode="json")
    claim.follow_up_questions = service.follow_up_questions(extracted)
    log_event(db, claim.id, "ai", "ai_extraction", {
        "missing_fields": extracted.missing_fields(),
        "follow_up_questions": claim.follow_up_questions,
    })


@router.post("", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def create_claim(body: ClaimDescription, db: Session = Depends(get_db),
                 user: User = Depends(require_policyholder),
                 service: ExtractionService = Depends(get_extraction_service)):
    """US-01: the policyholder describes what happened in their own words."""
    try:
        extracted = service.extract_claim(body.text)
    except ExtractionError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "The AI could not process your description. Please try again.")
    claim = Claim(user_id=user.id, original_text=body.text)
    db.add(claim)
    db.flush()  # gives the claim its id
    log_event(db, claim.id, f"user:{user.id}", "claim_created")
    _apply_extraction(db, claim, extracted, service)
    db.commit()
    return ClaimOut.from_claim(claim)


@router.post("/{claim_id}/answers", response_model=ClaimOut)
def answer_questions(claim_id: int, body: AnswersIn, db: Session = Depends(get_db),
                     user: User = Depends(require_policyholder),
                     service: ExtractionService = Depends(get_extraction_service)):
    """US-02: the policyholder answers the follow-up questions."""
    claim = _get_own_claim(db, claim_id, user)
    _require_editable(claim)
    answers = f"{claim.answers_text}\n{body.answers}" if claim.answers_text else body.answers
    try:
        extracted = service.update_with_answers(claim.original_text, answers)
    except ExtractionError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "The AI could not process your answers. Please try again.")
    claim.answers_text = answers
    log_event(db, claim.id, f"user:{user.id}", "answers_given", {"answers": body.answers})
    _apply_extraction(db, claim, extracted, service)
    db.commit()
    return ClaimOut.from_claim(claim)


@router.put("/{claim_id}", response_model=ClaimOut)
def edit_claim(claim_id: int, body: ClaimUpdate, db: Session = Depends(get_db),
               user: User = Depends(require_policyholder),
               service: ExtractionService = Depends(get_extraction_service)):
    """US-04: the policyholder corrects fields before submitting."""
    claim = _get_own_claim(db, claim_id, user)
    _require_editable(claim)
    changes = body.model_dump(exclude_unset=True, mode="json")
    try:
        extracted = ExtractedClaim.model_validate({**claim.extracted, **changes})
    except ValidationError as error:
        raise HTTPException(422,
                            [{"field": e["loc"], "message": e["msg"]} for e in error.errors()])
    claim.extracted = extracted.model_dump(mode="json")
    claim.follow_up_questions = service.follow_up_questions(extracted)
    log_event(db, claim.id, f"user:{user.id}", "claim_edited", {"changes": changes})
    db.commit()
    return ClaimOut.from_claim(claim)


@router.post("/{claim_id}/submit", response_model=ClaimOut)
def submit_claim(claim_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_policyholder),
                 service: ExtractionService = Depends(get_extraction_service),
                 coverage: CoverageService = Depends(get_coverage_service)):
    """US-04: submit a complete claim. Incomplete claims cannot be submitted (US-02)."""
    claim = _get_own_claim(db, claim_id, user)
    _require_editable(claim)
    missing = ExtractedClaim.model_validate(claim.extracted).missing_fields()
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            {"message": "Please complete the missing details first.",
                             "missing_fields": missing})
    claim.status = ClaimStatus.SUBMITTED
    log_event(db, claim.id, f"user:{user.id}", "claim_submitted")
    claim.ai_summary = service.summarize(ExtractedClaim.model_validate(claim.extracted))
    log_event(db, claim.id, "ai", "ai_summary", {"summary": claim.ai_summary})
    run_coverage_check(db, claim, coverage)
    db.commit()
    return ClaimOut.from_claim(claim)


@router.get("", response_model=list[ClaimOut])
def list_my_claims(db: Session = Depends(get_db), user: User = Depends(require_policyholder)):
    """US-05: the policyholder sees their own claims, newest first."""
    claims = db.scalars(
        select(Claim).where(Claim.user_id == user.id).order_by(Claim.created_at.desc(), Claim.id.desc())
    )
    return [ClaimOut.from_claim(c) for c in claims]


@router.get("/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, db: Session = Depends(get_db),
              user: User = Depends(require_policyholder)):
    """US-05: details and status of one of the policyholder's claims."""
    return ClaimOut.from_claim(_get_own_claim(db, claim_id, user))
