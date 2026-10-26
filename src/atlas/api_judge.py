"""Baseline 3 (D-018): the OpenAI API judge, gpt-6-luna, scored like the local judge (D-015).

The prompt is `atlas.judge.messages` (frozen, the same as the local judge). The score is the
log-odds of "same entity" at the answer token: log-sum-exp of the Yes variants minus that of the
No variants, from the answer token's top logprobs. No sampling and no verbalised confidence.
"""

import asyncio
import math

import httpx

from atlas.judge import messages

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
YES = ("Yes", "YES", "yes", " Yes", " YES", " yes")
NO = ("No", "NO", "no", " No", " NO", " no")
# Third-party list price, not verified: the agent proxy blocks openai.com's pricing page.
PRICE_PER_MTOK = {"prompt": 0.10, "completion": 0.50}
RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 5


def _logsumexp(xs: list[float]) -> float:
    m = max(xs)
    return m + math.log(sum(math.exp(x - m) for x in xs))


def api_score(top: list[dict]) -> float | None:
    """Log-odds of Yes vs No from one answer token's top_logprobs (a list of {token, logprob}).

    None when either side is missing from the list. Imputing a value would invent a score; the
    runner reports these pairs instead.
    """
    lp = {t["token"]: t["logprob"] for t in top}
    yes = [lp[t] for t in YES if t in lp]
    no = [lp[t] for t in NO if t in lp]
    if not yes or not no:
        return None
    return _logsumexp(yes) - _logsumexp(no)


def cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    return (
        prompt_tokens * PRICE_PER_MTOK["prompt"] + completion_tokens * PRICE_PER_MTOK["completion"]
    ) / 1_000_000


async def api_answer(client: httpx.AsyncClient, model: str, query: str, listed: str) -> dict:
    """One request: the answer token, its logprob, the top logprobs and the token counts.

    Reasoning is off (lowest effort the model accepts). Temperature is not sent: the model only
    accepts its default, and it does not change the logprobs of a one-token answer.
    Retries 429 and 5xx with exponential backoff; anything else raises.
    """
    body = {
        "model": model,
        "messages": messages(query, listed),
        "max_completion_tokens": 8,  # the reply is one token plus hidden tokens (checked)
        "logprobs": True,
        "top_logprobs": 5,  # the API maximum
        "reasoning_effort": "none",
    }
    for attempt in range(ATTEMPTS):
        r = await client.post(OPENAI_URL, json=body)
        if r.status_code in RETRY_STATUS and attempt < ATTEMPTS - 1:
            await asyncio.sleep(2**attempt)
            continue
        r.raise_for_status()
        d = r.json()
        c = d["choices"][0]
        first = c["logprobs"]["content"][0]
        return {
            "answer": first["token"],
            "chosen_logprob": first["logprob"],
            "top_logprobs": first["top_logprobs"],
            "served_model": d["model"],
            "prompt_tokens": d["usage"]["prompt_tokens"],
            "completion_tokens": d["usage"]["completion_tokens"],
        }
    raise RuntimeError("unreachable")
