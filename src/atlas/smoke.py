"""Gate 1 smoke-test logic: query a vLLM OpenAI-compatible endpoint and check latency."""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

MAX_RESPONSE_SECONDS = 2.0  # Gate 1 threshold for a *warm* request


def check_url(url: str) -> str | None:
    """Return a hint if `url` looks like the Modal dashboard rather than the endpoint."""
    if "modal.com/apps" in url:
        return (
            "That is the Modal dashboard page, not the endpoint. Use the URL printed by "
            "`make deploy`, which looks like https://<workspace>--atlas-vllm-serve.modal.run"
        )
    return None


@dataclass(frozen=True)
class SmokeResult:
    ok: bool
    status_code: int
    elapsed_s: float
    text: str
    reason: str = ""


def evaluate(status_code: int, elapsed_s: float, text: str, limit_s: float) -> SmokeResult:
    """Pure pass/fail decision, separated from I/O so it is unit-testable."""
    if status_code != 200:
        return SmokeResult(False, status_code, elapsed_s, text, f"HTTP {status_code}")
    if not text.strip():
        return SmokeResult(False, status_code, elapsed_s, text, "empty completion")
    if elapsed_s > limit_s:
        return SmokeResult(False, status_code, elapsed_s, text, f"{elapsed_s:.2f}s > {limit_s}s")
    return SmokeResult(True, status_code, elapsed_s, text)


def query(
    base_url: str,
    model: str,
    prompt: str,
    timeout_s: float = 300.0,
    headers: dict[str, str] | None = None,
) -> tuple[int, float, str]:
    start = time.perf_counter()
    resp = httpx.post(
        f"{base_url.rstrip('/')}/v1/chat/completions",
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 32,
            "temperature": 0,
        },
        timeout=timeout_s,
        follow_redirects=True,  # Modal returns 303 for requests over 150s (cold start)
        headers=headers,
    )
    elapsed = time.perf_counter() - start
    text = ""
    if resp.status_code == 200:
        text = resp.json()["choices"][0]["message"]["content"]
    return resp.status_code, elapsed, text
