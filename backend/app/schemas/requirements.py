"""Policy requirements checked at intake, before a claim can be submitted.

The policy says what a claim needs (for example M-4.2: a police report for a hit-and-run).
These rules live in code, not in the AI, so they are reliable and testable. The AI only
extracts the facts and phrases the questions. Each rule points to the clause it comes from,
so the policyholder can see why they are asked.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from app.schemas.claim import ExtractedClaim


@dataclass(frozen=True)
class PolicyRequirement:
    key: str
    clause_ids: tuple[str, ...]
    reason: str          # shown to the policyholder: why the policy needs this
    question: str        # fallback question if the AI can't phrase one
    meaning: str         # tells the AI what to ask for
    applies: Callable[["ExtractedClaim"], bool]
    satisfied: Callable[["ExtractedClaim"], bool]


def _kind(claim: "ExtractedClaim") -> str | None:
    return claim.incident_kind.value if claim.incident_kind else None


def _type(claim: "ExtractedClaim") -> str | None:
    return claim.claim_type.value if claim.claim_type else None


def _has(value: str | None) -> bool:
    return bool(value and value.strip())


REQUIREMENTS: tuple[PolicyRequirement, ...] = (
    PolicyRequirement(
        key="other_party_or_report",
        clause_ids=("M-2.2", "M-4.2"),
        reason="Your policy needs the other driver's details, or a police report if the other driver is unknown.",
        question="Do you know who caused the damage? If so, please give their name, licence plate or insurer. "
                 "If not, please report it to the police and give the report number.",
        meaning="who caused the damage (name, licence plate or insurer), or a police report number if unknown",
        applies=lambda c: _type(c) == "motor" and c.third_party_involved.value == "yes" and _kind(c) != "theft",
        satisfied=lambda c: _has(c.other_party) or _has(c.report_reference),
    ),
    PolicyRequirement(
        key="police_report",
        clause_ids=("M-2.3", "M-4.2"),
        reason="Your policy needs a police report for a stolen vehicle.",
        question="Have you reported the theft to the police? What is the report number?",
        meaning="the police report number for the theft",
        applies=lambda c: _type(c) == "motor" and _kind(c) == "theft",
        satisfied=lambda c: _has(c.report_reference),
    ),
    PolicyRequirement(
        key="police_report",
        clause_ids=("H-2.4", "H-4.1"),
        reason="Your policy needs a police report for a burglary or theft from your home.",
        question="Have you reported the burglary to the police? What is the report number?",
        meaning="the police report number for the burglary",
        applies=lambda c: _type(c) == "home" and _kind(c) in ("burglary", "theft"),
        satisfied=lambda c: _has(c.report_reference),
    ),
    PolicyRequirement(
        key="police_report",
        clause_ids=("T-2.3",),
        reason="Your policy needs a report from the local police, made within 24 hours of the theft.",
        question="Did you report the theft to the local police? What is the report number?",
        meaning="the local police report number for the theft during the trip",
        applies=lambda c: _type(c) == "travel" and _kind(c) == "theft",
        satisfied=lambda c: _has(c.report_reference),
    ),
    PolicyRequirement(
        key="airline_report",
        clause_ids=("T-2.2",),
        reason="Your policy needs the airline's property irregularity report for lost or delayed luggage.",
        question="Did you report the lost luggage to the airline at the airport? What is the report reference?",
        meaning="the reference of the report made to the airline at the airport (property irregularity report)",
        applies=lambda c: _type(c) == "travel" and _kind(c) == "lost_luggage",
        satisfied=lambda c: _has(c.report_reference),
    ),
)


def applicable_requirements(claim: "ExtractedClaim") -> list[PolicyRequirement]:
    return [r for r in REQUIREMENTS if r.applies(claim)]


def requirement_status(claim: "ExtractedClaim") -> list[dict]:
    """For the API: which policy requirements apply to this claim, and whether they are met."""
    return [{"key": r.key, "clause_ids": list(r.clause_ids), "reason": r.reason, "satisfied": r.satisfied(claim)}
            for r in applicable_requirements(claim)]


def find_requirement(claim: "ExtractedClaim", key: str) -> PolicyRequirement | None:
    return next((r for r in applicable_requirements(claim) if r.key == key), None)
