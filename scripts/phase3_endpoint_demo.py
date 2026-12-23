"""Show one fixed dev query's authenticated endpoint decision trace."""

import argparse
import json
import os

import httpx
from dotenv import load_dotenv
from scripts.phase3_endpoint_core import PATHS
from scripts.phase3_endpoint_load import query_rows, request
from scripts.phase3_endpoint_plan import OUT, ROOT, sha256, verify_files


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--path", choices=PATHS, default="d028")
    parser.add_argument(
        "--id", help="One of the locked 300 dev IDs; defaults to the in-band warmup ID"
    )
    args = parser.parse_args()
    plan = json.loads(OUT.read_text())
    verify_files(ROOT, plan["load_sha256"])
    query_id = args.id or plan["warmup_query_id"]
    queries = dict(query_rows(ROOT, plan["query_ids"]))
    if query_id not in queries:
        parser.error("ID is outside the locked dev sample")
    load_dotenv(ROOT / ".env")
    token_id = os.getenv("MODAL_PROXY_TOKEN_ID")
    token_secret = os.getenv("MODAL_PROXY_TOKEN_SECRET")
    if not token_id or not token_secret:
        parser.error("Configure MODAL_PROXY_TOKEN_ID and MODAL_PROXY_TOKEN_SECRET in .env")
    with httpx.Client(
        headers={"Modal-Key": token_id, "Modal-Secret": token_secret},
        timeout=plan["timeout_seconds"],
    ) as client:
        result = request(
            client, args.url, args.path, (query_id, queries[query_id]), sha256(OUT), "demo"
        )
    if result["http_status"] != 200:
        raise SystemExit(f"Endpoint request failed: {result.get('error')}")
    print(f"Research demo | {args.path} | dev ID {query_id}")
    print(f"D-028 active decision: {result['active_status'] or 'comparison only'}")
    print(f"Encoder score / active cutoff: {result['encoder_score']} / {result['active_cutoff']}")
    print(
        f"Qwen shadow: {result['shadow_status'] or 'not used'}; margin: {result['shadow_margin']}"
    )
    print(
        f"End to end {result['elapsed_ms']:.1f} ms; "
        f"screen {result['screen_ms']:.1f} ms; judge {result['judge_ms']:.1f} ms"
    )
    print("Research demonstration only; not for compliance decisions")


if __name__ == "__main__":
    main()
