from types import SimpleNamespace

import httpx
import pytest
from groq import RateLimitError

from app.llm.client import LLMClient, LLMError, RateLimited, _seconds_to_wait


def rate_limit_error():
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    return RateLimitError("Rate limit reached. Please try again in 6s.", response=response, body=None)


def ok_response(content):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


class FakeCompletions:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)

    def create(self, **kwargs):
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_client(outcomes):
    waits = []
    client = LLMClient(sleep=waits.append)
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(outcomes)))
    return client, waits


def test_reads_wait_time_from_message():
    assert _seconds_to_wait(Exception("Please try again in 6s.")) == 7


def test_waits_and_retries_after_rate_limit():
    client, waits = make_client([rate_limit_error(), ok_response('{"city": "Leiden"}')])
    assert client.complete_json("sys", "user") == {"city": "Leiden"}
    assert waits == [7]


def test_invalid_json_is_retried_then_fails():
    client, _ = make_client([ok_response("not json")] * 3)
    with pytest.raises(LLMError):
        client.complete_json("sys", "user")


def test_reads_minutes_and_hours():
    assert _seconds_to_wait(Exception("Please try again in 4m19.2s.")) == pytest.approx(260.2)
    assert _seconds_to_wait(Exception("Please try again in 1h2m")) == 3721
    assert _seconds_to_wait(Exception("Please try again in 850ms.")) == 7  # unknown format: default


def test_long_rate_limit_fails_at_once_instead_of_hanging():
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    daily = RateLimitError("Rate limit reached for model on tokens per day (TPD): Limit 200000. "
                           "Please try again in 12m3.5s.", response=response, body=None)
    client, waits = make_client([daily])
    with pytest.raises(RateLimited, match="TPD"):
        client.complete_json("sys", "user")
    assert waits == []


def test_waiting_stops_after_the_total_budget():
    client, waits = make_client([rate_limit_error()] * 20)
    with pytest.raises(RateLimited):
        client.complete_json("sys", "user")
    assert sum(waits) <= 90
