import json
import logging
import re
import time

from groq import Groq, RateLimitError

from app.config import settings

logger = logging.getLogger(__name__)

MAX_RATE_LIMIT_WAITS = 5
MAX_SINGLE_WAIT = 45     # seconds; a longer wait (e.g. a daily limit) fails at once
MAX_TOTAL_WAIT = 90      # seconds of waiting per call, at most


class LLMError(Exception):
    """Raised when the LLM fails or returns something unusable."""


def _seconds_to_wait(error: Exception, default: float = 7.0) -> float:
    """Read 'Please try again in 6s' or '4m19.2s' or '1h2m' from the provider's message, if present."""
    match = re.search(r"try again in ((?:[\d.]+h)?(?:[\d.]+m(?!s))?(?:[\d.]+s)?)", str(error))
    if not match or not match.group(1):
        return default
    seconds = 0.0
    for value, unit in re.findall(r"([\d.]+)([hms])", match.group(1)):
        seconds += float(value) * {"h": 3600, "m": 60, "s": 1}[unit]
    return seconds + 1


def _limit_kind(error: Exception) -> str:
    """Which limit was hit: requests per minute, tokens per minute, or a daily limit."""
    match = re.search(r"\((RPM|TPM|RPD|TPD)\)", str(error))
    return match.group(1) if match else "unknown"


class RateLimited(LLMError):
    """The provider's limit is reached for longer than is worth waiting."""


def _human(seconds: float) -> str:
    if seconds >= 3600:
        return f"about {seconds / 3600:.0f} hour(s)"
    if seconds >= 90:
        return f"about {seconds / 60:.0f} minutes"
    return f"{seconds:.0f} seconds"


class LLMClient:
    """One shared wrapper for all LLM calls: prompts, retries and errors."""

    def __init__(self, sleep=time.sleep, model: str | None = None):
        self._client = Groq(
            api_key=settings.groq_api_key, timeout=settings.llm_timeout_seconds, max_retries=0
        ) if settings.groq_api_key else None
        self._model = model or settings.llm_model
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
        if self._client is None or not model:
            raise LLMError("No AI model is configured (set GROQ_API_KEY and LLM_MODEL)")
        last_error = None
        attempt = 0
        rate_limit_waits = 0
        waited = 0.0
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
                wait = _seconds_to_wait(error)
                kind = _limit_kind(error)
                if wait > MAX_SINGLE_WAIT or waited + wait > MAX_TOTAL_WAIT or rate_limit_waits > MAX_RATE_LIMIT_WAITS:
                    logger.warning("Rate limit (%s) on %s: try again in %.0fs. Giving up instead of waiting.",
                                   kind, model, wait)
                    raise RateLimited(f"The AI provider's limit is reached ({kind}). Try again in "
                                      f"{_human(wait)}.") from error
                logger.warning("Rate limit (%s) on %s, waiting %.0fs", kind, model, wait)
                self._sleep(wait)
                waited += wait
                continue
            except json.JSONDecodeError as error:
                last_error = error
                logger.warning("Attempt %s: model did not return valid JSON", attempt + 1)
            except Exception as error:
                last_error = error
                logger.warning("Attempt %s: LLM call failed: %s", attempt + 1, error)
            attempt += 1
        raise LLMError(f"LLM failed after retries: {last_error}")
