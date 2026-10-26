import json

import httpx
import pytest

from atlas.judge import OpenAIJudge, cost_usd, parse_verdict


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes", True),
        ("Yes.", True),
        (" no ", False),
        ("NO!", False),
        ("maybe", None),
        ("yes, they match", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_verdict(text, expected):
    assert parse_verdict(text) is expected


def test_cost_usd_uses_per_million_prices():
    assert cost_usd(1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd(0, 1_000_000) == pytest.approx(0.50)


def _judge(handler):
    return OpenAIJudge("gpt-6-luna", "test-key", transport=httpx.MockTransport(handler))


def test_judge_sends_pair_and_reads_verdict():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "choices": [{"message": {"content": "Yes"}}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 4},
            },
        )

    out = _judge(handler).judge("Mostafa Esbati", "Mustafa Esbati")
    assert out["verdict"] is True
    assert out["prompt_tokens"] == 40 and out["completion_tokens"] == 4
    assert out["served_model"] == "gpt-6-luna"
    assert seen["auth"] == "Bearer test-key"
    assert seen["body"]["model"] == "gpt-6-luna"
    assert seen["body"]["reasoning_effort"] == "none"
    user = seen["body"]["messages"][1]["content"]
    assert user == "Query: Mostafa Esbati\nListed name: Mustafa Esbati"


def test_judge_reports_unparseable_answer_as_none():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "choices": [{"message": {"content": ""}}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 32},
            },
        )

    assert _judge(handler).judge("a", "b")["verdict"] is None


def test_judge_raises_on_http_error():
    judge = _judge(lambda request: httpx.Response(500, json={"error": "boom"}))
    with pytest.raises(httpx.HTTPStatusError):
        judge.judge("a", "b")
