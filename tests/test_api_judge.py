import asyncio
import json
import math

import httpx
import pytest

from atlas import api_judge
from atlas.api_judge import api_answer, api_score


def _top(*pairs):
    return [{"token": t, "logprob": lp} for t, lp in pairs]


def test_score_is_log_odds_of_yes_vs_no():
    score = api_score(_top(("Yes", -0.1), ("No", -2.4)))
    assert score == pytest.approx(-0.1 - -2.4)


def test_score_sums_yes_variants_with_log_sum_exp():
    score = api_score(_top((" Yes", math.log(0.3)), ("Yes", math.log(0.2)), ("No", math.log(0.1))))
    assert score == pytest.approx(math.log(0.5 / 0.1))


@pytest.mark.parametrize("top", [_top(("Yes", -0.0)), _top(("No", -1.0)), _top(("maybe", -1.0))])
def test_score_is_none_when_one_side_is_missing(top):
    assert api_score(top) is None


def _reply(token, logprob=-0.01):
    return {
        "model": "gpt-6-luna",
        "choices": [
            {
                "logprobs": {
                    "content": [
                        {
                            "token": token,
                            "logprob": logprob,
                            "top_logprobs": [{"token": token, "logprob": logprob}],
                        }
                    ]
                }
            }
        ],
        "usage": {"prompt_tokens": 90, "completion_tokens": 4},
    }


def test_answer_sends_logprob_request_without_temperature(monkeypatch):
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=_reply("Yes"))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await api_answer(c, "gpt-6-luna", "Mostafa Esbati", "Mustafa Esbati")

    out = asyncio.run(go())
    body = seen["body"]
    assert body["logprobs"] is True and body["top_logprobs"] == 5
    assert body["reasoning_effort"] == "none" and "temperature" not in body
    assert body["messages"][1]["content"].startswith("Screened name: Mostafa Esbati")
    assert out["answer"] == "Yes" and out["prompt_tokens"] == 90


def test_answer_retries_rate_limit_then_succeeds(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, json={"error": "slow down"})
        return httpx.Response(200, json=_reply("No"))

    async def no_wait(_):
        return None

    monkeypatch.setattr(api_judge.asyncio, "sleep", no_wait)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await api_answer(c, "gpt-6-luna", "a", "b")

    assert asyncio.run(go())["answer"] == "No"
    assert len(calls) == 2


def test_answer_raises_on_client_error(monkeypatch):
    def handler(request):
        return httpx.Response(400, json={"error": "bad"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await api_answer(c, "gpt-6-luna", "a", "b")

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(go())
