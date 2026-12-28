from datetime import date

from pydantic import ValidationError

from app.llm.client import LLMClient, LLMError, RateLimited
from app.schemas.claim import ExtractedClaim
from app.config import settings
from app.guards.injection import check_text, wrap_untrusted
from app.schemas.requirements import find_requirement
from app.services.rules import extract_with_rules
from app.services.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    FOLLOW_UP_SYSTEM_PROMPT,
    SUMMARY_SYSTEM_PROMPT,
)

MAX_QUESTIONS = 3

FALLBACK_QUESTIONS = {
    "claim_type": "What kind of claim is this: car, home, travel or something else?",
    "incident_date": "On what date did it happen?",
    "location": "Where did it happen?",
    "damage_description": "What was damaged, and how?",
    "injuries": "Was anyone hurt?",
}


class ExtractionError(Exception):
    """Raised when the claim could not be extracted."""

    def __init__(self, message: str, busy: bool = False):
        super().__init__(message)
        self.busy = busy  # the AI provider's rate limit, not a problem with the text


class ExtractionService:
    def __init__(self, llm: LLMClient, fast_llm: LLMClient | None = None):
        self.llm = llm                    # reading the claim: needs the strongest model
        self.fast_llm = fast_llm or llm   # follow-up questions, summaries, injection check
        self.used_rules = False           # True after a demo-mode fallback to the rule-based reader

    def extract_claim(self, text: str, today: date | None = None) -> ExtractedClaim:
        """Turn the customer's text into a validated ExtractedClaim."""
        today = today or date.today()
        system_prompt = EXTRACTION_SYSTEM_PROMPT.format(today=today.isoformat())
        user_prompt = wrap_untrusted(text, "customer_text")
        for attempt in range(2):
            try:
                data = self.llm.complete_json(system_prompt, user_prompt)
                return ExtractedClaim.model_validate(data)
            except ValidationError as error:
                if attempt == 1:
                    raise ExtractionError(f"Invalid claim data after retry: {error}")
                user_prompt = (
                    f"{wrap_untrusted(text, 'customer_text')}\n\nYour previous answer was invalid: {error}. "
                    "Return corrected JSON."
                )
            except LLMError as error:
                if settings.demo_fallback:
                    self.used_rules = True
                    return extract_with_rules(text, today)
                raise ExtractionError(str(error), busy=isinstance(error, RateLimited))

    def update_with_answers(self, original_text: str, answers: str) -> ExtractedClaim:
        """Re-extract using the original story plus the customer's answers."""
        combined = f"{original_text}\n\nAdditional information from the customer: {answers}"
        return self.extract_claim(combined)

    def follow_up_questions(self, claim: ExtractedClaim) -> list[str]:
        """Questions for missing fields. The missing fields come from code, not the AI."""
        missing = claim.missing_fields()[:MAX_QUESTIONS]
        if not missing:
            return []
        meanings = []
        for field in missing:
            requirement = find_requirement(claim, field)
            if requirement:
                meanings.append(f"- {field}: {requirement.meaning} (required by policy clause "
                                f"{', '.join(requirement.clause_ids)})")
        prompt = "Missing details: " + ", ".join(missing)
        if meanings:
            prompt += "\nMeaning of the policy details:\n" + "\n".join(meanings)
        try:
            data = self.fast_llm.complete_json(FOLLOW_UP_SYSTEM_PROMPT, prompt)
            questions = data.get("questions", [])
            if len(questions) == len(missing) and all(isinstance(q, str) and q.strip() for q in questions):
                return questions
        except LLMError:
            pass
        return [self._fallback_question(claim, field) for field in missing]

    @staticmethod
    def _fallback_question(claim: ExtractedClaim, field: str) -> str:
        requirement = find_requirement(claim, field)
        return requirement.question if requirement else FALLBACK_QUESTIONS[field]

    def check_injection(self, text: str, source: str) -> dict:
        """Prompt-injection check on customer text (pattern check, then the AI classifier)."""
        return check_text(text, self.fast_llm if settings.check_text_with_ai else None, source)

    def summarize(self, claim: ExtractedClaim) -> str:
        """A short summary for the claims handler (US-06). Falls back to a plain template."""
        facts = claim.model_dump(mode="json")
        try:
            data = self.fast_llm.complete_json(SUMMARY_SYSTEM_PROMPT, "Claim facts:\n" + wrap_untrusted(str(facts), "claim_facts"))
            summary = str(data.get("summary", "")).strip()
            if summary:
                return summary[:500]
        except LLMError:
            pass
        claim_type = facts.get("claim_type") or "Unknown"
        return (f"{claim_type.capitalize()} claim: {facts.get('damage_description')} "
                f"at {facts.get('location')} on {facts.get('incident_date')}. "
                f"Injuries: {facts.get('injuries')}.")
