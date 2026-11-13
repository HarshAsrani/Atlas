"""Check the serving score readout without starting a GPU server."""

import pytest
from scripts.phase3_vllm_judge import VllmJudge, margin_from_choice, score_top_five


def choice(index: int, yes: float, no: float) -> dict:
    return {
        "index": index,
        "logprobs": {
            "content": [
                {
                    "token": "token_id:999",
                    "logprob": -0.1,
                    "top_logprobs": [
                        {"token": "token_id:10", "logprob": yes},
                        {"token": "token_id:20", "logprob": no},
                    ],
                }
            ]
        },
    }


def test_yes_minus_no_uses_requested_ids_even_when_neither_is_sampled():
    assert margin_from_choice(choice(0, -1.25, -3.5), 10, 20) == 2.25
    with pytest.raises(ValueError, match="both label"):
        margin_from_choice(choice(0, -1.25, -3.5), 10, 21)


def test_top_five_batch_checks_all_choices_and_preserves_prompt_settings():
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [choice(i, -1.0, -i - 1.0) for i in range(5)]}

    class Client:
        def post(self, url, json):
            self.url, self.payload = url, json
            return Response()

    client = Client()
    assert score_top_five(client, "http://localhost", "adapter", "q", ["a"] * 5, (10, 20)) == 4.0
    assert client.url.endswith("/v1/chat/completions/batch")
    assert client.payload["logprob_token_ids"] == [10, 20]
    assert client.payload["chat_template_kwargs"] == {"enable_thinking": False}
    assert client.payload["max_tokens"] == 1
    assert VllmJudge(client, "http://localhost", "adapter", (10, 20)).score("q", ("a",) * 5) == 4.0
