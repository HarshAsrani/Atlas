"""Gate 1 smoke test.

Sends one warm-up request (absorbs the cold start, reported separately per
docs/DECISIONS.md D-001), then one timed request that must return in <2s.
"""

import argparse
import sys

from atlas.config import MODAL_PROXY_TOKEN_ID, MODAL_PROXY_TOKEN_SECRET
from atlas.smoke import MAX_RESPONSE_SECONDS, check_url, evaluate, query

DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
PROMPT = (
    "Do 'Mohammed Al-Rashid' and 'Muhammad Al Rashid' refer to the same person? Answer yes or no."
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="Base URL of the Modal endpoint")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--limit", type=float, default=MAX_RESPONSE_SECONDS)
    args = ap.parse_args()

    hint = check_url(args.url)
    if hint:
        print(f"FAIL: {hint}")
        return 2

    if not MODAL_PROXY_TOKEN_ID or not MODAL_PROXY_TOKEN_SECRET:
        print("FAIL: set MODAL_PROXY_TOKEN_ID and MODAL_PROXY_TOKEN_SECRET in .env")
        return 2
    headers = {
        "Modal-Key": MODAL_PROXY_TOKEN_ID,
        "Modal-Secret": MODAL_PROXY_TOKEN_SECRET,
    }

    _, cold_s, _ = query(args.url, args.model, PROMPT, headers=headers)
    print(f"cold/warm-up request: {cold_s:.2f}s (reported separately, not gated)")

    result = evaluate(*query(args.url, args.model, PROMPT, headers=headers), limit_s=args.limit)
    print(f"timed request: {result.elapsed_s:.2f}s -> {result.text!r}")
    print("PASS" if result.ok else f"FAIL: {result.reason}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
