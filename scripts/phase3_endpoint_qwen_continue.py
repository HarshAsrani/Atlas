"""Freeze and run the three unmeasured Qwen shadow paths after an L4 warmup timeout."""

import argparse
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from scripts.phase3_endpoint_load import (
    active_preflight,
    pass_report,
    prevalence_scenarios,
    query_rows,
    request,
)
from scripts.phase3_endpoint_plan import OUT, ROOT, sha256, verify_files

PRIOR = ROOT / "data/results/phase3_endpoint_load.json"
FREEZE = ROOT / "data/results/phase3_endpoint_qwen_continuation_plan.json"
OUTPUT = ROOT / "data/results/phase3_endpoint_qwen_load.json"
PATHS = ("qwen_1epoch_shadow", "qwen_3epoch_shadow", "qwen_3epoch_band_shadow")
COMPLETED = ("d028", "mmbert_comparison")


def make_freeze() -> dict:
    plan = json.loads(OUT.read_text())
    verify_files(ROOT, plan["load_sha256"])
    prior = json.loads(PRIOR.read_text())
    if prior["plan_sha256"] != sha256(OUT) or len(prior["passes"]) != 10:
        raise ValueError("The saved endpoint run is not the expected partial run")
    for path in COMPLETED:
        levels = [row for row in prior["passes"] if row["path"] == path]
        if [row["level"] for row in levels] != plan["load_levels"] or any(
            row["offered"] != 300 or row["completed"] != 300 or row["errors"] or row["stop_reason"]
            for row in levels
        ):
            raise ValueError(f"The saved {path} passes are incomplete")
    if not prior["active_preflight"]["d028"]["passed"]:
        raise ValueError("The saved D-028 parity gate failed")
    if set(prior["warmups"]) != {*COMPLETED, PATHS[0]}:
        raise ValueError("The saved run did not stop at the first Qwen warmup")
    if prior["warmups"][PATHS[0]].get("error") != "ReadTimeout":
        raise ValueError("The saved Qwen warmup did not stop for capacity")
    return {
        "scope": "Complete only the three Qwen shadow paths on the same fixed dev workload",
        "endpoint_plan_sha256": sha256(OUT),
        "prior_report_sha256": sha256(PRIOR),
        "script_sha256": sha256(Path(__file__)),
        "paths": PATHS,
        "load_levels": plan["load_levels"],
        "query_ids": plan["query_ids"],
        "stop_rules": {
            "max_pass_seconds": plan["max_pass_seconds"],
            "max_load_seconds": plan["max_load_seconds"],
            "gpu_memory_stop_mib": plan["gpu_memory_stop_mib"],
            "maximum_decision_flips": 0,
            "maximum_score_delta": plan["active_preflight"]["maximum_score_delta"],
        },
    }


def run(url: str) -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    frozen = json.loads(FREEZE.read_text())
    if frozen != json.loads(json.dumps(make_freeze())):
        raise ValueError("The Qwen continuation lock changed")
    plan = json.loads(OUT.read_text())
    rows = query_rows(ROOT, plan["query_ids"])
    warmup_row = next(row for row in rows if row[0] == plan["warmup_query_id"])
    load_dotenv(ROOT / ".env")
    token_id = os.getenv("MODAL_PROXY_TOKEN_ID")
    token_secret = os.getenv("MODAL_PROXY_TOKEN_SECRET")
    if not token_id or not token_secret:
        raise ValueError("Modal proxy token is not configured")
    warmups, passes, preflights = {}, [], {}
    stopped = None
    start = time.perf_counter()
    with httpx.Client(
        headers={"Modal-Key": token_id, "Modal-Secret": token_secret},
        timeout=plan["timeout_seconds"],
    ) as client:
        for path in PATHS:
            warmup = request(client, url, path, warmup_row, sha256(OUT), "warmup")
            warmups[path] = warmup
            if warmup["http_status"] != 200 or warmup.get("shadow_status") == "unresolved":
                stopped = (
                    f"Warmup failed on {path}: {warmup.get('error') or warmup.get('shadow_status')}"
                )
                break
            for level in plan["load_levels"]:
                result = pass_report(
                    client,
                    url,
                    path,
                    rows,
                    level,
                    sha256(OUT),
                    plan["max_pass_seconds"],
                    plan["gpu_memory_stop_mib"],
                )
                result["level"] = level
                if level == "serial":
                    result["illustrative_prevalence"] = prevalence_scenarios(result)
                passes.append(result)
                print(f"{path} {level}: {result['completed']}/300 completed", flush=True)
                if level == "serial":
                    preflights[path] = active_preflight(
                        ROOT,
                        result,
                        plan["policy"]["encoder_threshold"],
                        plan["active_preflight"]["maximum_score_delta"],
                    )
                    if not preflights[path]["passed"]:
                        stopped = f"D-028 parity failed on {path}"
                        break
                if result["stop_reason"]:
                    stopped = f"Load stop rule triggered on {path} at {level} clients"
                    break
                if time.perf_counter() - start > plan["max_load_seconds"]:
                    stopped = "Qwen load total time limit reached"
                    break
            if stopped:
                break
    OUTPUT.write_text(
        json.dumps(
            {
                "scope": frozen["scope"],
                "endpoint_url": url,
                "continuation_plan_sha256": sha256(FREEZE),
                "endpoint_plan_sha256": sha256(OUT),
                "prior_report_sha256": sha256(PRIOR),
                "warmups": warmups,
                "passes": passes,
                "active_preflight": preflights,
                "stopped": stopped,
                "retries": 0,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"Saved {OUTPUT}")
    if stopped:
        raise SystemExit(stopped)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--url")
    args = parser.parse_args()
    if args.freeze:
        if FREEZE.exists():
            raise FileExistsError(f"Refusing to overwrite {FREEZE}")
        FREEZE.write_text(json.dumps(make_freeze(), indent=2, sort_keys=True) + "\n")
        print(f"Locked Qwen-only continuation in {FREEZE}")
    else:
        if not args.url:
            parser.error("--url is required unless --freeze is set")
        run(args.url)


if __name__ == "__main__":
    main()
