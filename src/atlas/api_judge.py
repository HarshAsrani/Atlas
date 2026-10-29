"""Baseline 3 (D-018, D-022): the OpenAI API judge, gpt-6-luna, scored by vote share.

The prompt is `atlas.judge.messages` (frozen, the same as the local judge). Each pair gets k
samples at the model's default temperature in one request (`n=k`); the pair score is the share of
samples that answer Yes (k + 1 values). Unparseable samples count as No and are reported.
"""

import asyncio

import httpx

from atlas.judge import messages

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
# Third-party list price, confirmed by the owner (openai.com is blocked by the proxy, so unchecked).
PRICE_PER_MTOK = {"prompt": 0.10, "completion": 0.50}
RETRY_STATUS = {429, 500, 502, 503, 504, 520}  # 520: transient upstream error seen on the raw run
ATTEMPTS = 5


def _word(text: str) -> str:
    return text.strip().lower().rstrip(".!")


def is_yes(text: str) -> bool:
    return _word(text) == "yes"


def is_parseable(text: str) -> bool:
    return _word(text) in ("yes", "no")


def cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    return (
        prompt_tokens * PRICE_PER_MTOK["prompt"] + completion_tokens * PRICE_PER_MTOK["completion"]
    ) / 1_000_000


async def api_votes(client: httpx.AsyncClient, model: str, query: str, listed: str, k: int) -> dict:
    """k samples for one pair, in one request. Reasoning is off (the lowest effort the model
    accepts). Retries 429 and 5xx with exponential backoff; other errors raise.
    """
    body = {
        "model": model,
        "messages": messages(query, listed),
        "max_completion_tokens": 32,  # one sample hitting the cap fails the whole request (400)
        "n": k,
        "reasoning_effort": "none",
    }
    for attempt in range(ATTEMPTS):
        try:
            r = await client.post(OPENAI_URL, json=body)
        except httpx.TransportError:  # dropped connection or read timeout: same retry as 5xx
            if attempt == ATTEMPTS - 1:
                raise
            await asyncio.sleep(2**attempt)
            continue
        if r.status_code in RETRY_STATUS and attempt < ATTEMPTS - 1:
            await asyncio.sleep(2**attempt)
            continue
        r.raise_for_status()
        d = r.json()
        answers = [c["message"]["content"] or "" for c in d["choices"]]
        return {
            "answers": answers,
            "yes": sum(is_yes(a) for a in answers),
            "unparseable": sum(not is_parseable(a) for a in answers),
            "served_model": d["model"],
            "prompt_tokens": d["usage"]["prompt_tokens"],
            "completion_tokens": d["usage"]["completion_tokens"],
        }
    raise RuntimeError("unreachable")


async def vote_all(
    pairs: list[tuple[str, str]], model: str, k: int, key: str, concurrency: int = 16
):
    """api_votes for every (query, listed) pair, in order, with bounded concurrency."""
    sem = asyncio.Semaphore(concurrency)
    async with httpx.AsyncClient(timeout=60, headers={"Authorization": f"Bearer {key}"}) as client:

        async def one(q, listed):
            async with sem:
                return await api_votes(client, model, q, listed, k)

        return await asyncio.gather(*(one(q, listed) for q, listed in pairs))
