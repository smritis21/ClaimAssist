from datetime import date

from pydantic import ValidationError

from app.llm.client import LLMClient, LLMError
from app.schemas.claim import ExtractedClaim
from app.services.prompts import EXTRACTION_SYSTEM_PROMPT, FOLLOW_UP_SYSTEM_PROMPT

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


class ExtractionService:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def extract_claim(self, text: str) -> ExtractedClaim:
        """Turn the customer's text into a validated ExtractedClaim."""
        system_prompt = EXTRACTION_SYSTEM_PROMPT.format(today=date.today().isoformat())
        user_prompt = text
        for attempt in range(2):
            try:
                data = self.llm.complete_json(system_prompt, user_prompt)
                return ExtractedClaim.model_validate(data)
            except ValidationError as error:
                if attempt == 1:
                    raise ExtractionError(f"Invalid claim data after retry: {error}")
                user_prompt = (
                    f"{text}\n\nYour previous answer was invalid: {error}. "
                    "Return corrected JSON."
                )
            except LLMError as error:
                raise ExtractionError(str(error))

    def update_with_answers(self, original_text: str, answers: str) -> ExtractedClaim:
        """Re-extract using the original story plus the customer's answers."""
        combined = f"{original_text}\n\nAdditional information from the customer: {answers}"
        return self.extract_claim(combined)

    def follow_up_questions(self, claim: ExtractedClaim) -> list[str]:
        """Questions for missing fields. The missing fields come from code, not the AI."""
        missing = claim.missing_fields()[:MAX_QUESTIONS]
        if not missing:
            return []
        try:
            data = self.llm.complete_json(
                FOLLOW_UP_SYSTEM_PROMPT, "Missing details: " + ", ".join(missing)
            )
            questions = data.get("questions", [])
            if len(questions) == len(missing):
                return questions
        except LLMError:
            pass
        return [FALLBACK_QUESTIONS[field] for field in missing]