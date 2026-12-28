import json
import logging
import re
import time

from groq import Groq, RateLimitError

from app.config import settings

logger = logging.getLogger(__name__)

MAX_RATE_LIMIT_WAITS = 5


class LLMError(Exception):
    """Raised when the LLM fails or returns something unusable."""


def _seconds_to_wait(error: Exception, default: float = 7.0) -> float:
    """Read 'Please try again in 6s' from the provider's message, if present."""
    match = re.search(r"try again in ([\d.]+)s", str(error))
    return float(match.group(1)) + 1 if match else default


class LLMClient:
    """One shared wrapper for all LLM calls: prompts, retries and errors."""

    def __init__(self, sleep=time.sleep):
        self._client = Groq(
            api_key=settings.groq_api_key, timeout=settings.llm_timeout_seconds, max_retries=0
        )
        self._model = settings.llm_model
        self._sleep = sleep  # replaced by a fake in tests

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        """Ask the model for a JSON answer and return it as a Python dict."""
        return self._complete(self._model, [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])

    def complete_json_with_image(self, system_prompt: str, user_prompt: str,
                                 image_base64: str, mime_type: str = "image/jpeg") -> dict:
        """Same, with one image, sent to the vision model (VISION_MODEL)."""
        return self._complete(settings.vision_model, [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{image_base64}"}},
            ]},
        ])

    def _complete(self, model: str, messages: list) -> dict:
        last_error = None
        attempt = 0
        rate_limit_waits = 0
        while attempt <= settings.llm_max_retries:
            try:
                response = self._client.chat.completions.create(
                    model=model,
                    messages=messages,
                    response_format={"type": "json_object"},
                    temperature=0,
                )
                return json.loads(response.choices[0].message.content)
            except RateLimitError as error:
                # Not the model's fault: wait and try again, without using up an attempt.
                last_error = error
                rate_limit_waits += 1
                if rate_limit_waits > MAX_RATE_LIMIT_WAITS:
                    break
                wait = _seconds_to_wait(error)
                logger.warning("Rate limit reached, waiting %.0fs", wait)
                self._sleep(wait)
                continue
            except json.JSONDecodeError as error:
                last_error = error
                logger.warning("Attempt %s: model did not return valid JSON", attempt + 1)
            except Exception as error:
                last_error = error
                logger.warning("Attempt %s: LLM call failed: %s", attempt + 1, error)
            attempt += 1
        raise LLMError(f"LLM failed after retries: {last_error}")
