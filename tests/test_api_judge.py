import asyncio
import json

import httpx
import pytest

from atlas import api_judge
from atlas.api_judge import api_votes, cost_usd, is_parseable, is_yes


@pytest.mark.parametrize(
    ("text", "yes", "parseable"),
    [
        ("Yes", True, True),
        (" yes. ", True, True),
        ("No", False, True),
        ("maybe", False, False),
        ("", False, False),
    ],
)
def test_answer_parsing(text, yes, parseable):
    assert is_yes(text) is yes
    assert is_parseable(text) is parseable


def test_cost_uses_per_million_prices():
    assert cost_usd(1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd(0, 1_000_000) == pytest.approx(0.50)


def _reply(answers):
    return {
        "model": "gpt-6-luna",
        "choices": [{"message": {"content": a}} for a in answers],
        "usage": {"prompt_tokens": 90, "completion_tokens": 4 * len(answers)},
    }


def _call(handler):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await api_votes(c, "gpt-6-luna", "Mostafa Esbati", "Mustafa Esbati", 5)

    return asyncio.run(go())


def test_request_asks_for_k_samples_at_default_temperature():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=_reply(["Yes", "Yes", "No", "Yes", "No"]))

    out = _call(handler)
    body = seen["body"]
    assert body["n"] == 5 and body["reasoning_effort"] == "none"
    assert "temperature" not in body and "logprobs" not in body
    assert body["messages"][1]["content"].startswith("Screened name: Mostafa Esbati")
    assert out["yes"] == 3 and out["unparseable"] == 0
    assert out["prompt_tokens"] == 90 and out["completion_tokens"] == 20


def test_unparseable_samples_are_counted_and_not_yes():
    out = _call(lambda r: httpx.Response(200, json=_reply(["Yes", "", "maybe", "No", "Yes"])))
    assert out["yes"] == 2 and out["unparseable"] == 2


def test_retries_rate_limit_then_succeeds(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, json={"error": "slow down"})
        return httpx.Response(200, json=_reply(["No"] * 5))

    async def no_wait(_):
        return None

    monkeypatch.setattr(api_judge.asyncio, "sleep", no_wait)
    assert _call(handler)["yes"] == 0
    assert len(calls) == 2


def test_client_error_raises():
    with pytest.raises(httpx.HTTPStatusError):
        _call(lambda r: httpx.Response(400, json={"error": "bad"}))


def test_vote_all_keeps_order(monkeypatch):
    import asyncio

    from atlas import api_judge

    async def fake(client, model, query, listed, k):
        return {"query": query}

    monkeypatch.setattr(api_judge, "api_votes", fake)
    out = asyncio.run(api_judge.vote_all([("a", "x"), ("b", "y"), ("c", "z")], "m", 5, "key", 2))
    assert [r["query"] for r in out] == ["a", "b", "c"]
