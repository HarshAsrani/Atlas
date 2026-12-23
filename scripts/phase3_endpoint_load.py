"""Run the fixed, non-test Week 10 endpoint workload over one proxy-authenticated URL.

python -m scripts.phase3_endpoint_load --url URL --out data/results/phase3_endpoint_load.json
python -m scripts.phase3_endpoint_load --url URL --cold --out data/results/phase3_endpoint_cold.json
"""

import argparse
import csv
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from dotenv import load_dotenv
from scripts.phase3_endpoint_plan import LOAD_FILES, OUT, ROOT, sha256, verify_files

RATES = {"l4": 0.000222, "cpu": 0.0000131, "memory_gib": 0.00000222}
WORKER_RATE = RATES["l4"] + 2 * RATES["cpu"] + 16 * RATES["memory_gib"]
GATEWAY_RATE = RATES["cpu"] + RATES["memory_gib"]


def query_rows(root: Path, ids: list[str]) -> list[tuple[str, str]]:
    wanted = set(ids)
    queries = {}
    for relative, id_key, text_key in (
        (LOAD_FILES[1], "pair_id", "query"),
        (LOAD_FILES[2], "attacked_id", "query_attacked"),
        (LOAD_FILES[3], "name_id", "query"),
    ):
        with (root / relative).open(newline="") as source:
            for row in csv.DictReader(source):
                query_id = row[id_key]
                if query_id in wanted:
                    if query_id in queries:
                        raise ValueError(f"Duplicate dev query ID: {query_id}")
                    queries[query_id] = row[text_key]
    if set(queries) != wanted:
        raise ValueError("The fixed dev workload is incomplete")
    return [(query_id, queries[query_id]) for query_id in ids]


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lower = math.floor(index)
    return ordered[lower] + (ordered[math.ceil(index)] - ordered[lower]) * (index - lower)


def request(
    client: httpx.Client,
    url: str,
    path: str,
    row: tuple[str, str],
    plan_hash: str,
    label: str,
) -> dict:
    query_id, query = row
    request_id = f"{path}:{label}:{query_id}"
    start = time.perf_counter()
    try:
        response = client.post(
            url,
            json={"path": path, "query": query, "request_id": request_id, "plan_sha256": plan_hash},
        )
        elapsed = 1000 * (time.perf_counter() - start)
        record = {"id": query_id, "elapsed_ms": elapsed, "http_status": response.status_code}
        if response.status_code == 200:
            body = response.json()
            if (
                body.get("request_id") != request_id
                or body.get("path") != path
                or body.get("plan_sha256") != plan_hash
            ):
                raise ValueError("Endpoint response did not match the fixed request")
            if not isinstance(body.get("encoder_score"), (int, float)):
                raise ValueError("Endpoint returned no encoder score")
            if path == "mmbert_comparison":
                if body.get("active_status") is not None:
                    raise ValueError("The mmBERT comparison claimed an active decision")
            elif body.get("active_status") not in ("alert", "clear"):
                raise ValueError("D-028 active decision is absent")
            if path.startswith("qwen_") and body.get("shadow_status") not in (
                "scored",
                "not_requested",
                "unresolved",
            ):
                raise ValueError("Endpoint returned no shadow status")
            record.update(
                {
                    key: body.get(key)
                    for key in (
                        "active_status",
                        "shadow_status",
                        "judge_requested",
                        "encoder_score",
                        "active_cutoff",
                        "shadow_margin",
                        "screen_ms",
                        "judge_ms",
                        "worker_ms",
                        "gateway_ms",
                        "gateway_container_id",
                        "container_id",
                        "setup_ms",
                        "gpu_peak_mib",
                        "worker_rss_peak_mib",
                        "plan_sha256",
                    )
                }
            )
        else:
            record["error"] = f"HTTP {response.status_code}"
        return record
    except Exception as exc:
        return {
            "id": query_id,
            "elapsed_ms": 1000 * (time.perf_counter() - start),
            "http_status": None,
            "error": type(exc).__name__,
        }


def pass_report(
    client: httpx.Client,
    url: str,
    path: str,
    rows,
    level: str | int,
    plan_hash: str,
    max_pass_seconds: int,
    memory_stop_mib: int,
) -> dict:
    clients = 1 if level == "serial" else level
    start = time.perf_counter()
    results = []
    stop_reason = None
    with ThreadPoolExecutor(max_workers=clients) as pool:
        for offset in range(0, len(rows), clients):
            batch = rows[offset : offset + clients]
            results.extend(
                pool.map(lambda row: request(client, url, path, row, plan_hash, str(level)), batch)
            )
            if any(row["http_status"] != 200 for row in results[-len(batch) :]):
                stop_reason = "request_error"
                break
            if any(row.get("shadow_status") == "unresolved" for row in results[-len(batch) :]):
                stop_reason = "shadow_unresolved"
                break
            if any(
                (row.get("gpu_peak_mib") or 0) > memory_stop_mib for row in results[-len(batch) :]
            ):
                stop_reason = "gpu_memory"
                break
            if time.perf_counter() - start > max_pass_seconds:
                stop_reason = "pass_time_limit"
                break
    wall = time.perf_counter() - start
    success = [row["elapsed_ms"] for row in results if row["http_status"] == 200]
    workers = {row["container_id"] for row in results if row.get("container_id")}
    gateways = {row["gateway_container_id"] for row in results if row.get("gateway_container_id")}
    busy_estimate = wall * (len(workers) * WORKER_RATE + len(gateways) * GATEWAY_RATE)
    return {
        "path": path,
        "clients": clients,
        "offered": len(results),
        "completed": len(success),
        "wall_seconds": wall,
        "completed_per_second": len(success) / wall,
        "success_p50_ms": percentile(success, 0.5) if success else None,
        "success_p99_ms": percentile(success, 0.99) if success else None,
        "success_max_ms": max(success) if success else None,
        "errors": len(results) - len(success),
        "stop_reason": stop_reason,
        "shadow_unresolved": sum(row.get("shadow_status") == "unresolved" for row in results),
        "judge_share": sum(bool(row.get("judge_requested")) for row in results) / len(results),
        "container_ids": sorted(workers),
        "gateway_container_ids": sorted(gateways),
        "rate_based_busy_window_usd_per_1000": (
            1000 * busy_estimate / len(success) if success else None
        ),
        "gpu_peak_mib": max((row.get("gpu_peak_mib") or 0 for row in results), default=0),
        "worker_rss_peak_mib": max(
            (row.get("worker_rss_peak_mib") or 0 for row in results), default=0
        ),
        "rows": results,
    }


def active_preflight(root: Path, report: dict, threshold: float, tolerance: float) -> dict:
    with (root / LOAD_FILES[6]).open(newline="") as source:
        reference = {row["id"]: float(row["encoder_score"]) for row in csv.DictReader(source)}
    flips, drift = [], []
    for row in report["rows"]:
        expected_score = reference[row["id"]]
        expected_status = "alert" if expected_score > threshold else "clear"
        if row["http_status"] != 200 or row.get("active_status") != expected_status:
            flips.append(row["id"])
        if row["http_status"] == 200:
            drift.append(abs(row["encoder_score"] - expected_score))
    maximum = max(drift, default=float("inf"))
    return {
        "decision_flip_ids": flips,
        "maximum_score_delta": maximum,
        "passed": not flips and maximum <= tolerance,
    }


def prevalence_scenarios(report: dict) -> dict:
    """Reweight the fixed 200-positive/100-negative serial sample; scenarios are illustrative."""
    rows = report["rows"]
    if len(rows) != 300 or any(row["http_status"] != 200 for row in rows):
        return {}
    positive, negative = rows[:200], rows[200:]
    positive_ms = sum(row["elapsed_ms"] for row in positive) / len(positive)
    negative_ms = sum(row["elapsed_ms"] for row in negative) / len(negative)
    positive_judge = sum(bool(row["judge_requested"]) for row in positive) / len(positive)
    negative_judge = sum(bool(row["judge_requested"]) for row in negative) / len(negative)
    scenarios = {}
    for prevalence in (0.001, 0.01, 0.05):
        mean_ms = prevalence * positive_ms + (1 - prevalence) * negative_ms
        scenarios[str(prevalence)] = {
            "mean_end_to_end_ms": mean_ms,
            "judge_share": prevalence * positive_judge + (1 - prevalence) * negative_judge,
            "rate_based_usd_per_1000": mean_ms * (WORKER_RATE + GATEWAY_RATE),
        }
    return scenarios


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cold", action="store_true")
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    plan = json.loads(OUT.read_text())
    verify_files(ROOT, plan["load_sha256"])
    if tuple(plan["load_levels"]) != ("serial", 1, 4, 8, 16):
        raise ValueError("The fixed load schedule changed")
    rows = query_rows(ROOT, plan["query_ids"])
    warmup_row = next(row for row in rows if row[0] == plan["warmup_query_id"])
    plan_hash = sha256(OUT)
    load_dotenv(ROOT / ".env")
    token_id = os.getenv("MODAL_PROXY_TOKEN_ID")
    token_secret = os.getenv("MODAL_PROXY_TOKEN_SECRET")
    if not token_id or not token_secret:
        raise ValueError("Modal proxy token is not configured")
    headers = {"Modal-Key": token_id, "Modal-Secret": token_secret}
    with httpx.Client(headers=headers, timeout=plan["timeout_seconds"]) as client:
        if args.cold:
            starts = []
            stopped = None
            for _ in range(plan["cold_starts"]):
                time.sleep(plan["scaledown_window_seconds"] + 30)
                starts.append(
                    {
                        path: request(
                            client,
                            args.url,
                            path,
                            warmup_row,
                            plan_hash,
                            f"cold{len(starts) + 1}",
                        )
                        for path in plan["paths"]
                    }
                )
                if any(
                    row["http_status"] != 200 or row.get("shadow_status") == "unresolved"
                    for row in starts[-1].values()
                ):
                    stopped = "Cold-start request or shadow judge failed"
                    break
            report = {
                "cold_starts": starts,
                "idle_seconds_before_each_round": 150,
                "stopped": stopped,
            }
            report["independent_containers_by_path"] = {
                path: len(
                    {
                        round_[path].get("container_id")
                        for round_ in starts
                        if round_[path].get("container_id")
                    }
                )
                == plan["cold_starts"]
                for path in plan["paths"]
            }
            if not stopped and not all(report["independent_containers_by_path"].values()):
                report["stopped"] = "Cold-start containers were not independent"
        else:
            passes = []
            preflights = {}
            warmups = {}
            stopped = None
            load_start = time.perf_counter()
            for path in plan["paths"]:
                warmup = request(client, args.url, path, warmup_row, plan_hash, "warmup")
                warmups[path] = warmup
                if warmup["http_status"] != 200 or warmup.get("shadow_status") == "unresolved":
                    stopped = (
                        f"Endpoint warmup failed on {path}: "
                        f"{warmup.get('error') or warmup.get('shadow_status')}"
                    )
                    break
                for level in plan["load_levels"]:
                    result = pass_report(
                        client,
                        args.url,
                        path,
                        rows,
                        level,
                        plan_hash,
                        plan["max_pass_seconds"],
                        plan["gpu_memory_stop_mib"],
                    )
                    result["level"] = level
                    if level == "serial":
                        result["illustrative_prevalence"] = prevalence_scenarios(result)
                    passes.append(result)
                    print(f"{path} {level}: {result['completed']}/300 completed", flush=True)
                    if level == "serial" and path != "mmbert_comparison":
                        preflights[path] = active_preflight(
                            ROOT,
                            result,
                            plan["policy"]["encoder_threshold"],
                            plan["active_preflight"]["maximum_score_delta"],
                        )
                        if not preflights[path]["passed"]:
                            stopped = f"Active D-028 parity failed on {path}"
                            break
                    if result["stop_reason"]:
                        stopped = f"Endpoint load stop rule triggered on {path} at {level} clients"
                        break
                    if time.perf_counter() - load_start > plan["max_load_seconds"]:
                        stopped = "Endpoint load total time limit reached"
                        break
                if stopped:
                    break
            report = {
                "warmups": warmups,
                "passes": passes,
                "active_preflight": preflights,
                "stopped": stopped,
            }
    report.update(
        {
            "scope": "Fixed 300-name dev workload; Qwen shadow only; no test data",
            "endpoint_url": args.url,
            "plan_sha256": sha256(OUT),
            "load_script_sha256": sha256(Path(__file__)),
            "retries": 0,
            "rate_source": "https://modal.com/pricing",
            "rate_as_of": "2026-11-13",
            "rate_assumption": (
                "Observed containers billed for full pass wall time; excludes warmup, "
                "cold start, idle, and excess CPU/RAM usage"
            ),
        }
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {args.out}")
    if report.get("stopped"):
        raise SystemExit(report["stopped"])


if __name__ == "__main__":
    main()
