"""Flags the handler should look at. They never block or decide anything on their own."""
from app.db import utcnow
from app.models import Claim


def add_flag(claim: Claim, kind: str, summary: str, details: dict) -> None:
    flags = list(claim.risk_flags or [])
    flags.append({"kind": kind, "summary": summary, "details": details, "at": utcnow().isoformat()})
    claim.risk_flags = flags  # reassign so SQLAlchemy notices the change to the JSON column


def injection_summary(result: dict) -> str:
    where = {"description": "the claim description", "answers": "the policyholder's answers"}.get(
        result["source"], result["source"])
    reasons = result["patterns"] or []
    if result.get("ai") and result["ai"].get("injection"):
        reasons = reasons + [result["ai"]["reason"]]
    return f"Possible prompt injection in {where}: " + "; ".join(r for r in reasons if r)
