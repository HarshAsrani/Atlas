"""One dev-only L4 run: live D-028, mmBERT, Qwen adapters, and router timing.

Run from the repository root: modal run scripts/modal_phase3_latency.py
No test files are uploaded, read, or written. Existing output is never overwritten.
"""

import hashlib
import json
import math
import platform
import statistics
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/results/phase3_live_latency.json"
INPUTS = (
    "data/raw/treasury/sdn_enhanced.xml",
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/audit/dev_panel_labels.csv",
    "data/results/dev_phase3_router_trace_manifest.json",
    "data/results/qwen_base_reference.json",
    "scripts/phase3_live_inference.py",
    "scripts/phase3_router_policy.py",
)
MODELS = ("enc_f0", "mmbert_base_f0", "judge_sft", "judge_sft_3epoch_seed0")
SAMPLE_PER_KIND = 100
RATE_USD_PER_SECOND = {"l4": 0.000222, "cpu_core": 0.0000131, "memory_gib": 0.00000222}
APP = modal.App("atlas-phase3-live-latency")
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch==2.14.1",
        "transformers==5.20.2",
        "peft==0.21.2",
        "numpy",
        "rapidfuzz",
        "flash-linear-attention",
        "huggingface_hub",
    )
    .env({"PYTHONPATH": "/root/src:/root", "PYTHONUNBUFFERED": "1"})
    .add_local_dir(str(ROOT / "src"), "/root/src")
)
for relative in INPUTS:
    image = image.add_local_file(str(ROOT / relative), f"/root/{relative}")
for name in MODELS:
    image = image.add_local_dir(str(ROOT / "models" / name), f"/root/models/{name}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def input_hashes(root: Path) -> dict[str, str]:
    paths = [*INPUTS]
    paths.extend(str(path.relative_to(root)) for path in sorted((root / "src/atlas").rglob("*.py")))
    for name in MODELS:
        paths.extend(
            str(path.relative_to(root))
            for path in sorted((root / "models" / name).iterdir())
            if path.is_file()
        )
    return {path: sha256(root / path) for path in paths}


def sample_dev(root: Path) -> list[tuple[str, str, str]]:
    from atlas.evalio import dropped_negatives, read_rows

    pairs = root / "data/pairs"
    dropped = dropped_negatives(root / "data/audit/dev_panel_labels.csv", "high")
    cohorts = {
        "clean": [
            (r["pair_id"], r["query"])
            for r in read_rows(pairs / "dev_recall.csv")
            if r["collision"] == "False"
        ],
        "attacked": [
            (r["attacked_id"], r["query_attacked"])
            for r in read_rows(pairs / "dev_attacked.csv")
            if r["collision"] == "False"
        ],
        "neg": [
            (r["name_id"], r["query"])
            for r in read_rows(pairs / "dev_panel.csv")
            if r["collision"] == "False" and r["name_id"] not in dropped
        ],
    }
    rows = []
    for kind, candidates in cohorts.items():
        selected = sorted(candidates, key=lambda item: hashlib.sha256(item[0].encode()).digest())[
            :SAMPLE_PER_KIND
        ]
        if len(selected) != SAMPLE_PER_KIND:
            raise ValueError(f"Insufficient dev rows for {kind}")
        rows.extend((query_id, kind, query) for query_id, query in selected)
    return rows


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lower = math.floor(index)
    return ordered[lower] + (ordered[math.ceil(index)] - ordered[lower]) * (index - lower)


def measure(name: str, rows, screen, judge=None, policy=None) -> dict:
    import torch
    from scripts.phase3_live_inference import decide_screened

    def run(query):
        torch.cuda.synchronize()
        start = time.perf_counter()
        result = screen.screen(query)
        torch.cuda.synchronize()
        screen_seconds = time.perf_counter() - start
        if policy is not None:
            decision = decide_screened(query, result, judge, policy)
            torch.cuda.synchronize()
            return (
                None,
                None,
                decision.judge_requested,
                decision.status,
                screen_seconds,
                time.perf_counter() - start - screen_seconds,
            )
        if judge:
            score = judge.score(query, result.candidates)
        else:
            score = None
        torch.cuda.synchronize()
        return (
            result.score,
            score,
            judge is not None,
            None,
            screen_seconds,
            time.perf_counter() - start - screen_seconds,
        )

    for _, _, query in rows[:10]:
        run(query)
    durations = []
    screen_durations = []
    judge_durations = []
    judge_calls = 0
    per_kind = {kind: [] for kind in ("clean", "attacked", "neg")}
    score_samples = []
    for query_id, kind, query in rows:
        torch.cuda.synchronize()
        start = time.perf_counter()
        encoder_score, judge_score, requested, status, screen_seconds, judge_seconds = run(query)
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        durations.append(elapsed)
        screen_durations.append(screen_seconds)
        judge_durations.append(judge_seconds)
        per_kind[kind].append(elapsed)
        judge_calls += int(requested)
        score_samples.append(
            {
                "id": query_id,
                "encoder": encoder_score,
                "judge": judge_score,
                "judge_requested": requested,
                "status": status,
                "latency_ms": 1000 * elapsed,
                "screen_ms": 1000 * screen_seconds,
                "judge_or_policy_ms": 1000 * judge_seconds,
            }
        )
    total = sum(durations)
    result = {
        "system": name,
        "n": len(rows),
        "judge_query_share": judge_calls / len(rows),
        "candidate_pair_evaluations": 5 * judge_calls,
        "warm_seconds": total,
        "warm_qps": len(rows) / total,
        "p50_ms": 1000 * percentile(durations, 0.5),
        "p99_ms": 1000 * percentile(durations, 0.99),
        "mean_screen_ms": 1000 * statistics.mean(screen_durations),
        "mean_judge_or_policy_ms": 1000 * statistics.mean(judge_durations),
        "by_kind_mean_ms": {
            kind: 1000 * statistics.mean(values) for kind, values in per_kind.items()
        },
        "samples": score_samples,
    }
    print(
        f"{name}: p50={result['p50_ms']:.1f} ms p99={result['p99_ms']:.1f} ms judged={judge_calls}",
        flush=True,
    )
    return result


@APP.function(
    image=image,
    gpu="L4",
    cpu=2,
    memory=16384,
    volumes={"/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 2,
)
def run_benchmark(expected_hashes: dict[str, str]) -> dict:
    import gc

    import torch
    from scripts.phase3_live_inference import EncoderScreen, QwenJudge
    from scripts.phase3_router_policy import RouterPolicy

    from atlas.baselines import listed_strings
    from atlas.seeds import load_seeds

    root = Path("/root")
    if input_hashes(root) != expected_hashes:
        raise ValueError("Uploaded dev data or checkpoint differs from local manifest")
    rows = sample_dev(root)
    listed = listed_strings(load_seeds(str(root / INPUTS[0])))
    policy_data = json.loads((root / INPUTS[5]).read_text())["policy"]
    policy = RouterPolicy(
        policy_data["encoder_threshold"], policy_data["radius"], policy_data["judge_threshold"]
    )
    reference = json.loads((root / INPUTS[6]).read_text())
    base = reference["model_id"]
    revision = reference["revision"]

    setup = {}
    start = time.perf_counter()
    d028 = EncoderScreen("/root/models/enc_f0", listed)
    setup["d028_seconds"] = time.perf_counter() - start
    systems = [measure("d028_full_list", rows, d028)]
    start = time.perf_counter()
    mmbert = EncoderScreen("/root/models/mmbert_base_f0", listed)
    setup["mmbert_seconds"] = time.perf_counter() - start
    systems.append(measure("mmbert_full_list", rows, mmbert))
    del mmbert
    gc.collect()
    torch.cuda.empty_cache()

    for epoch, adapter in ((1, "judge_sft"), (3, "judge_sft_3epoch_seed0")):
        start = time.perf_counter()
        judge = QwenJudge(base, f"/root/models/{adapter}", revision)
        setup[f"qwen_{epoch}_seconds"] = time.perf_counter() - start
        systems.append(measure(f"d028_qwen_{epoch}epoch", rows, d028, judge))
        if epoch == 3:
            systems.append(measure("d028_router_qwen_3epoch", rows, d028, judge, policy))
        del judge
        gc.collect()
        torch.cuda.empty_cache()
    return {
        "scope": "Selected deterministic dev sample; no test inference or accuracy selection",
        "sample_rule": (
            "SHA256(id) ascending, first 100 noncollision corrected-high rows "
            "per clean/attacked/negative kind"
        ),
        "input_sha256": expected_hashes,
        "query_ids": [query_id for query_id, _, _ in rows],
        "list_names": len(listed),
        "setup_seconds": setup,
        "hardware": {
            "gpu": torch.cuda.get_device_name(),
            "cpu_request": 2,
            "memory_request_mib": 16384,
        },
        "software": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
        },
        "systems": systems,
    }


@APP.local_entrypoint()
def main():
    from atlas.evalio import load_scores

    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    hashes = input_hashes(ROOT)
    start = time.perf_counter()
    report = run_benchmark.remote(hashes)
    report["remote_wall_seconds"] = time.perf_counter() - start
    report["pricing_as_of"] = "2026-11-05"
    report["published_modal_rate_usd_per_second"] = RATE_USD_PER_SECOND
    # Per-query running cost uses a single always-busy L4 plus requested CPU/RAM.
    rate = (
        RATE_USD_PER_SECOND["l4"]
        + 2 * RATE_USD_PER_SECOND["cpu_core"]
        + 16 * RATE_USD_PER_SECOND["memory_gib"]
    )
    for system in report["systems"]:
        system["estimated_usd_per_1000_warm_queries"] = 1000 * rate / system["warm_qps"]
        means = system["by_kind_mean_ms"]
        positive_seconds = (means["clean"] + means["attacked"]) / 2000
        negative_seconds = means["neg"] / 1000
        system["illustrative_usd_per_1000_by_prevalence"] = {
            str(prevalence): 1000
            * rate
            * (prevalence * positive_seconds + (1 - prevalence) * negative_seconds)
            for prevalence in (0.001, 0.01, 0.05)
        }
    saved = {
        "d028_full_list": ROOT / "data/results/dev_scores_f0w25_norm.csv",
        "mmbert_full_list": (
            ROOT / "data/results/mmbert_challenger/dev_scores_mmbert_base_f0w25_norm.csv"
        ),
        "d028_qwen_1epoch": ROOT / "data/results/qwen_d028_1epoch/dev_scores_qwen35_2b_sft.csv",
        "d028_qwen_3epoch": ROOT / "data/results/qwen_d028_3epoch/dev_scores_qwen35_2b_sft.csv",
    }
    for system in report["systems"]:
        path = saved.get(system["system"])
        if path is None:
            continue
        reference_scores = load_scores(path.parent, "dev", path.stem.removeprefix("dev_scores_"))
        deltas = [
            abs(
                sample["judge" if "qwen" in system["system"] else "encoder"]
                - reference_scores[sample["id"]]
            )
            for sample in system["samples"]
        ]
        system["saved_dev_score_drift"] = {
            "reference": str(path.relative_to(ROOT)),
            "reference_sha256": sha256(path),
            "mean_abs": statistics.mean(deltas),
            "max_abs": max(deltas),
        }
    report["script_sha256"] = sha256(Path(__file__))
    report["live_inference_sha256"] = sha256(ROOT / "scripts/phase3_live_inference.py")
    report["policy_sha256"] = sha256(ROOT / "scripts/phase3_router_policy.py")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}")
