"""Persist each fixed dev cold-start request and stop after the first failure."""

import argparse
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from scripts.phase3_endpoint_load import query_rows, request
from scripts.phase3_endpoint_plan import OUT, ROOT, sha256, verify_files

PRIOR = ROOT / "data/results/phase3_endpoint_cold_attempt1.json"
FREEZE = ROOT / "data/results/phase3_endpoint_cold_retry_plan.json"
OUTPUT = ROOT / "data/results/phase3_endpoint_cold_retry.json"


def make_freeze() -> dict:
    plan = json.loads(OUT.read_text())
    verify_files(ROOT, plan["load_sha256"])
    previous = json.loads(PRIOR.read_text())
    if previous["endpoint_plan_sha256"] != sha256(OUT) or previous["completed_cold_rounds"]:
        raise ValueError("The first cold-start attempt changed")
    return {
        "scope": "Three fixed dev cold-start rounds, persisting each path before the next request",
        "endpoint_plan_sha256": sha256(OUT),
        "prior_attempt_sha256": sha256(PRIOR),
        "script_sha256": sha256(Path(__file__)),
        "paths": plan["paths"],
        "query_id": plan["warmup_query_id"],
        "rounds": plan["cold_starts"],
        "idle_seconds_before_round": plan["scaledown_window_seconds"] + 30,
        "timeout_seconds": plan["timeout_seconds"],
    }


def run(url: str) -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    frozen = json.loads(FREEZE.read_text())
    if frozen != make_freeze():
        raise ValueError("The cold retry lock changed")
    plan = json.loads(OUT.read_text())
    row = next(
        item for item in query_rows(ROOT, plan["query_ids"]) if item[0] == frozen["query_id"]
    )
    load_dotenv(ROOT / ".env")
    token_id = os.getenv("MODAL_PROXY_TOKEN_ID")
    token_secret = os.getenv("MODAL_PROXY_TOKEN_SECRET")
    if not token_id or not token_secret:
        raise ValueError("Modal proxy token is not configured")
    report = {
        "scope": frozen["scope"],
        "endpoint_url": url,
        "cold_retry_plan_sha256": sha256(FREEZE),
        "endpoint_plan_sha256": sha256(OUT),
        "rounds": [],
        "stopped": None,
    }

    def save() -> None:
        OUTPUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")

    save()
    with httpx.Client(
        headers={"Modal-Key": token_id, "Modal-Secret": token_secret},
        timeout=frozen["timeout_seconds"],
    ) as client:
        for index in range(frozen["rounds"]):
            time.sleep(frozen["idle_seconds_before_round"])
            current = {"round": index + 1, "paths": {}}
            report["rounds"].append(current)
            for path in frozen["paths"]:
                current["paths"][path] = {"status": "pending"}
                save()
                result = request(client, url, path, row, sha256(OUT), f"cold{index + 1}")
                current["paths"][path] = result
                save()
                if result["http_status"] != 200 or result.get("shadow_status") == "unresolved":
                    report["stopped"] = (
                        f"Cold request failed on round {index + 1}, {path}: "
                        f"{result.get('error') or result.get('shadow_status')}"
                    )
                    save()
                    raise SystemExit(report["stopped"])
                container = result.get("container_id")
                if not container or any(
                    earlier["paths"].get(path, {}).get("container_id") == container
                    for earlier in report["rounds"][:-1]
                ):
                    report["stopped"] = f"Cold container was not independent on {path}"
                    save()
                    raise SystemExit(report["stopped"])
            print(f"Cold round {index + 1}/{frozen['rounds']} complete", flush=True)
    save()
    print(f"Saved {OUTPUT}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--url")
    args = parser.parse_args()
    if args.freeze:
        if FREEZE.exists():
            raise FileExistsError(f"Refusing to overwrite {FREEZE}")
        FREEZE.write_text(json.dumps(make_freeze(), indent=2, sort_keys=True) + "\n")
        print(f"Locked cold retry in {FREEZE}")
    else:
        if not args.url:
            parser.error("--url is required unless --freeze is set")
        run(args.url)


if __name__ == "__main__":
    main()
