"""Dev-only Qwen vLLM score and router parity gate; never reads test files.

Run from the repository root: modal run scripts/modal_phase3_vllm_parity.py
This measures the five-pair judge service, not the full deployed pipeline.
"""

import csv
import hashlib
import json
import math
import os
import platform
import signal
import statistics
import subprocess
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/results/phase3_vllm_dev_parity.json"
PORT = 8000
FILES = (
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/results/qwen_d028_1epoch/dev_candidates.csv",
    "data/results/qwen_d028_3epoch/dev_candidates.csv",
    "data/results/qwen_d028_1epoch/dev_scores_qwen35_2b_sft.csv",
    "data/results/qwen_d028_3epoch/dev_scores_qwen35_2b_sft.csv",
    "data/results/dev_scores_f0w25_norm.csv",
    "data/results/dev_phase3_router_trace.csv",
    "data/results/dev_phase3_router_trace_manifest.json",
    "data/results/phase3_live_latency.json",
    "data/results/qwen_base_reference.json",
    "scripts/phase3_vllm_judge.py",
    "scripts/phase3_router_policy.py",
    "src/atlas/judge.py",
)
ADAPTERS = {"1epoch": "judge_sft", "3epoch": "judge_sft_3epoch_seed0"}
APP = modal.App("atlas-phase3-vllm-dev-parity")
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm==0.32.0", "httpx", "safetensors")
    .env({"PYTHONPATH": "/root/src:/root", "PYTHONUNBUFFERED": "1"})
)
for relative in FILES:
    image = image.add_local_file(str(ROOT / relative), f"/root/{relative}")
for name in ADAPTERS.values():
    image = image.add_local_dir(str(ROOT / "models" / name), f"/root/models/{name}")


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def hashes(root: Path) -> dict[str, str]:
    paths = list(FILES)
    for name in ADAPTERS.values():
        paths.extend(
            str(path.relative_to(root))
            for path in sorted((root / "models" / name).iterdir())
            if path.is_file()
        )
    return {relative: digest(root / relative) for relative in paths}


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def candidates(root: Path, relative: str, selected: set[str]) -> dict[str, list[str]]:
    found = {query_id: [] for query_id in selected}
    for item in rows(root / relative):
        if item["id"] in found:
            expected_rank = len(found[item["id"]]) + 1
            if int(item["rank"]) != expected_rank:
                raise ValueError(f"Nonconsecutive rank for {item['id']}")
            found[item["id"]].append(item["candidate"])
    if any(len(names) != 5 for names in found.values()):
        raise ValueError("Some selected queries lack a frozen top-five shortlist")
    return found


def summary(durations: list[float]) -> dict:
    ordered = sorted(durations)
    n = len(ordered)

    def percentile(q: float) -> float:
        index = (n - 1) * q
        low = math.floor(index)
        return ordered[low] + (ordered[math.ceil(index)] - ordered[low]) * (index - low)

    return {
        "n": n,
        "p50_ms": 1000 * percentile(0.5),
        "p99_ms": 1000 * percentile(0.99),
        "mean_ms": 1000 * statistics.mean(ordered),
        "warm_qps": n / sum(ordered),
    }


def tail(path: Path, n: int = 60) -> str:
    return "\n".join(path.read_text(errors="replace").splitlines()[-n:])


@APP.function(
    image=image,
    gpu="L4",
    cpu=2,
    memory=16384,
    volumes={"/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 2,
)
def run(expected_hashes: dict[str, str], fp32_head: bool = False) -> dict:
    import httpx
    import torch
    import transformers
    import vllm
    from scripts.phase3_router_policy import RouterPolicy, decide
    from scripts.phase3_vllm_judge import prepare_adapter, score_top_five
    from transformers import AutoTokenizer

    from atlas.judge import yes_no_ids

    root = Path("/root")
    if hashes(root) != expected_hashes:
        raise ValueError("Uploaded dev inputs or adapters differ from local hashes")
    reference = json.loads((root / "data/results/phase3_live_latency.json").read_text())
    query_ids = reference["query_ids"]
    if len(query_ids) != 300 or len(set(query_ids)) != 300:
        raise ValueError("Expected the fixed 300-query dev timing sample")
    selected = set(query_ids)
    queries = {}
    for relative, id_key, query_key in (
        ("data/pairs/dev_recall.csv", "pair_id", "query"),
        ("data/pairs/dev_attacked.csv", "attacked_id", "query_attacked"),
        ("data/pairs/dev_panel.csv", "name_id", "query"),
    ):
        queries.update(
            (item[id_key], item[query_key])
            for item in rows(root / relative)
            if item[id_key] in selected
        )
    if set(queries) != selected:
        raise ValueError("Selected query IDs do not resolve uniquely in dev pairs")
    shortlists = candidates(root, FILES[3], selected)
    if shortlists != candidates(root, FILES[4], selected):
        raise ValueError("One- and three-epoch frozen shortlists differ")

    base_ref = json.loads((root / "data/results/qwen_base_reference.json").read_text())
    model = base_ref["model_id"]
    revision = base_ref["revision"]
    tok = AutoTokenizer.from_pretrained(model, revision=base_ref["tokenizer_revision"])
    label_ids = yes_no_ids(tok)
    remapped = {}
    for epoch, source in ADAPTERS.items():
        remapped[epoch] = prepare_adapter(root / "models" / source, root / "adapter-vllm" / epoch)
    log_path = Path("/tmp/atlas-phase3-vllm.log")
    command = [
        "vllm",
        "serve",
        model,
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--revision",
        revision,
        "--tokenizer-revision",
        base_ref["tokenizer_revision"],
        "--max-model-len",
        "1024",
        "--max-num-seqs",
        "8",
        "--gpu-memory-utilization",
        "0.85",
        "--dtype",
        "bfloat16",
        "--language-model-only",
        "--no-enable-prefix-caching",
        "--enable-lora",
        "--max-loras",
        "2",
        "--max-lora-rank",
        "8",
        "--lora-modules",
        "atlas-1=/root/adapter-vllm/1epoch",
        "atlas-3=/root/adapter-vllm/3epoch",
    ]
    if fp32_head:
        command.extend(["--hf-overrides", '{"head_dtype":"float32"}'])
    with log_path.open("w") as log:
        kernel_start = time.perf_counter()
        install = subprocess.run(
            ["vllm", "download-kernels"],
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=600,
            check=False,
        )
        if install.returncode:
            raise RuntimeError(f"vLLM kernel download failed:\n{tail(log_path)}")
        kernel_seconds = time.perf_counter() - kernel_start
        startup = time.perf_counter()
        proc = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            base_url = f"http://127.0.0.1:{PORT}"
            with httpx.Client(timeout=120) as client:
                deadline = time.perf_counter() + 600
                while time.perf_counter() < deadline:
                    if proc.poll() is not None:
                        raise RuntimeError(f"vLLM exited early:\n{tail(log_path)}")
                    try:
                        if client.get(f"{base_url}/health", timeout=2).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(2)
                else:
                    raise TimeoutError(f"vLLM readiness timed out:\n{tail(log_path)}")
                ready_seconds = time.perf_counter() - startup
                served = {item["id"] for item in client.get(f"{base_url}/v1/models").json()["data"]}
                if not {"atlas-1", "atlas-3"} <= served:
                    raise RuntimeError(f"Adapters absent from model list: {sorted(served)}")
                measured = {}
                for epoch, adapter in (("1epoch", "atlas-1"), ("3epoch", "atlas-3")):
                    for query_id in query_ids[:10]:
                        score_top_five(
                            client,
                            base_url,
                            adapter,
                            queries[query_id],
                            shortlists[query_id],
                            label_ids,
                        )
                    scores, durations = {}, []
                    for query_id in query_ids:
                        start = time.perf_counter()
                        scores[query_id] = score_top_five(
                            client,
                            base_url,
                            adapter,
                            queries[query_id],
                            shortlists[query_id],
                            label_ids,
                        )
                        durations.append(time.perf_counter() - start)
                    measured[epoch] = {"scores": scores, "durations": durations}
                    print(f"{epoch}: scored {len(scores)} dev shortlists", flush=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    warnings = [
        line
        for line in log_path.read_text(errors="replace").splitlines()
        if "not in the model's supported LoRA target modules" in line
        or ("lora" in line.lower() and "will be ignored" in line.lower())
    ]
    fallback_warnings = [
        line
        for line in log_path.read_text(errors="replace").splitlines()
        if "causal_conv1d" in line.lower()
        and "fallback" in line.lower()
        or "falling back to slower pytorch" in line.lower()
    ]
    head_fallback_warnings = [
        line
        for line in log_path.read_text(errors="replace").splitlines()
        if "head dtype" in line.lower() and "fallback" in line.lower()
    ]
    saved_paths = {
        "1epoch": FILES[5],
        "3epoch": FILES[6],
    }
    live = {system["system"]: system for system in reference["systems"]}
    policy_data = json.loads((root / FILES[9]).read_text())["policy"]
    policy = RouterPolicy(
        policy_data["encoder_threshold"], policy_data["radius"], policy_data["judge_threshold"]
    )
    encoder = {r["id"]: float(r["score"]) for r in rows(root / FILES[7])}
    trace = {r["id"]: r for r in rows(root / FILES[8])}
    results = {}
    for epoch, observed in measured.items():
        scores = observed["scores"]
        saved = {r["id"]: float(r["score"]) for r in rows(root / saved_paths[epoch])}
        live_samples = {item["id"]: item["judge"] for item in live[f"d028_qwen_{epoch}"]["samples"]}
        deltas = [abs(scores[query_id] - live_samples[query_id]) for query_id in query_ids]
        saved_deltas = [abs(scores[query_id] - saved[query_id]) for query_id in query_ids]
        results[epoch] = {
            "timing": summary(observed["durations"]),
            "reference_live_mean_abs": statistics.mean(deltas),
            "reference_live_max_abs": max(deltas),
            "saved_dev_mean_abs": statistics.mean(saved_deltas),
            "saved_dev_max_abs": max(saved_deltas),
            "saved_dev_sha256": digest(root / saved_paths[epoch]),
            "on_sixteenth_grid": sum(
                abs(score * 16 - round(score * 16)) < 1e-4 for score in scores.values()
            ),
            "samples": [
                {"id": query_id, "score": scores[query_id], "judge_ms": 1000 * duration}
                for query_id, duration in zip(query_ids, observed["durations"], strict=True)
            ],
        }
    route_differences = []
    for query_id in query_ids:
        decision = decide(
            round(encoder[query_id], 6), round(measured["3epoch"]["scores"][query_id], 4), policy
        )
        expected = trace[query_id]
        if (
            decision.status != expected["status"]
            or str(decision.judge_requested) != expected["judge_requested"]
        ):
            route_differences.append(query_id)
    gate = {
        "max_live_score_abs": 0.5,
        "mean_live_score_abs": 0.1,
        "required_router_differences": 0,
        "observed_router_differences": len(route_differences),
    }
    passed = (
        not warnings
        and not fallback_warnings
        and not head_fallback_warnings
        and not route_differences
        and (
            not fp32_head
            or all(item["on_sixteenth_grid"] < len(query_ids) for item in results.values())
        )
        and all(
            item["reference_live_max_abs"] <= gate["max_live_score_abs"]
            and item["reference_live_mean_abs"] <= gate["mean_live_score_abs"]
            for item in results.values()
        )
    )
    return {
        "status": "passed" if passed else "failed",
        "scope": "Fixed 300 dev IDs and saved D-028 top-five shortlists; no test scoring",
        "query_ids": query_ids,
        "input_sha256": expected_hashes,
        "model": model,
        "revision": revision,
        "vllm_version": vllm.__version__,
        "head_dtype": "float32" if fp32_head else "bfloat16",
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "cuda_version": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(),
        "adapter_remapped_tensor_count": remapped,
        "label_token_ids": {"yes": label_ids[0], "no": label_ids[1]},
        "kernel_download_seconds": kernel_seconds,
        "server_ready_seconds": ready_seconds,
        "unsupported_lora_warnings": warnings,
        "kernel_fallback_warnings": fallback_warnings,
        "head_fallback_warnings": head_fallback_warnings,
        "gate": gate,
        "route_difference_ids": route_differences,
        "adapters": results,
        "vllm_log_tail": tail(log_path),
    }


@APP.local_entrypoint()
def main(out: str = str(OUT), call_id: str | None = None, fp32_head: bool = False) -> None:
    path = Path(out)
    if fp32_head and path == OUT:
        raise ValueError("Use --out for the separate fp32-head report")
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    call_path = path.with_suffix(".call.json")
    if call_id is None and call_path.exists():
        raise FileExistsError(f"Refusing to overwrite {call_path}")
    expected = hashes(ROOT)
    if call_id:
        call = modal.FunctionCall.from_id(call_id)
    else:
        call = run.spawn(expected, fp32_head)
        call_id = call.object_id
        call_path.write_text(json.dumps({"function_call_id": call_id}, indent=2) + "\n")
        print(f"Modal function call: {call_id}", flush=True)
    try:
        while True:
            try:
                report = call.get(timeout=30)
                break
            except TimeoutError:
                print("vLLM dev parity is still running", flush=True)
    except Exception as error:
        report = {
            "status": "failed",
            "function_call_id": call_id,
            "error": f"{type(error).__name__}: {error}",
        }
    report["function_call_id"] = call_id
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {path}: {report['status']}")
    if report["status"] != "passed":
        raise SystemExit("vLLM parity gate failed; inspect the saved report")
