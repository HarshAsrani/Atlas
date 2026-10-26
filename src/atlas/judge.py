"""Baseline 3: a frontier chat model as a yes/no judge on one (query, listed name) pair."""

import httpx

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
SYSTEM = (
    "You screen names against a sanctions list. Answer yes if the query refers to the same listed "
    "entity as the listed name, allowing for transliteration, spelling, aliases, partial names, "
    "typos and legal-form changes. Otherwise answer no. Answer with yes or no only."
)
# Third-party listing ($0.10 in / $0.50 out per 1M tokens); not verified against OpenAI's page,
# which the agent proxy blocks. Confirm before any cost number is reported (D-005).
PRICE_PER_MTOK = {"prompt": 0.10, "completion": 0.50}


def parse_verdict(text: str | None) -> bool | None:
    """True for yes, False for no, None for anything else (counted as a parse failure)."""
    return {"yes": True, "no": False}.get((text or "").strip().lower().rstrip(".!"))


def cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    return (
        prompt_tokens * PRICE_PER_MTOK["prompt"] + completion_tokens * PRICE_PER_MTOK["completion"]
    ) / 1_000_000


class OpenAIJudge:
    """One request per pair. reasoning_effort 'none': gpt-6-luna spends a small output budget on
    hidden reasoning otherwise and returns an empty answer (checked on the Day 12 probe).
    shortcut: no retry or backoff on 429/5xx; add it when the full run hits rate limits."""

    def __init__(self, model: str, api_key: str, transport: httpx.BaseTransport | None = None):
        self.model = model
        self.client = httpx.Client(
            timeout=60, transport=transport, headers={"Authorization": f"Bearer {api_key}"}
        )

    def judge(self, query: str, name: str) -> dict:
        r = self.client.post(
            OPENAI_URL,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Query: {query}\nListed name: {name}"},
                ],
                "max_completion_tokens": 32,
                "reasoning_effort": "none",
            },
        )
        r.raise_for_status()
        d = r.json()
        raw = d["choices"][0]["message"]["content"]
        return {
            "verdict": parse_verdict(raw),
            "raw": raw,
            "served_model": d["model"],
            "prompt_tokens": d["usage"]["prompt_tokens"],
            "completion_tokens": d["usage"]["completion_tokens"],
        }
