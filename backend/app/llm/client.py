import json
import logging

from groq import Groq

from app.config import settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Raised when the LLM fails or returns something unusable."""


class LLMClient:
    """One shared wrapper for all LLM calls: prompts, retries and errors."""

    def __init__(self):
        self._client = Groq(
            api_key=settings.groq_api_key, timeout=settings.llm_timeout_seconds, max_retries=0
        )
        self._model = settings.llm_model

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Ask the model for a JSON answer and return it as a Python dict."""
        last_error = None
        for attempt in range(1, settings.llm_max_retries + 2):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0,
                )
                content = response.choices[0].message.content
                return json.loads(content)
            except json.JSONDecodeError as error:
                last_error = error
                logger.warning("Attempt %s: model did not return valid JSON", attempt)
            except Exception as error:
                last_error = error
                logger.warning("Attempt %s: LLM call failed: %s", attempt, error)
        raise LLMError(f"LLM failed after retries: {last_error}")