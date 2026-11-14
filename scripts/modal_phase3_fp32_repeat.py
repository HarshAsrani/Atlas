"""Repeat selected float32-head dev shortlists across three vLLM server starts.

The scored BF16 script remains untouched because its source hash is part of its report.
Run only after approving this new dev-only upload and L4 call.
"""

import csv
import hashlib
import json
import math
import os
import platform
import signal
import subprocess
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/results/phase3_vllm_fp32_repeat.json"
PORT = 8000
FILES = (
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/results/qwen_d028_1epoch/dev_candidates.csv",
    "data/results/qwen_d028_3epoch/dev_candidates.csv",
    "data/results/qwen_base_reference.json",
    "data/results/phase3_fp32_repeat_plan.json",
    "scripts/phase3_vllm_judge.py",
    "src/atlas/judge.py",
    "scripts/modal_phase3_fp32_repeat.py",
)
ADAPTERS = {"1epoch": "judge_sft", "3epoch": "judge_sft_3epoch_seed0"}
APP = modal.App("atlas-phase3-vllm-fp32-repeat")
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


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def selected_queries(root: Path, ids: set[str]) -> dict[str, str]:
    sources = (
        (FILES[0], "pair_id", "query"),
        (FILES[1], "attacked_id", "query_attacked"),
        (FILES[2], "name_id", "query"),
    )
    result = {}
    for relative, id_key, name_key in sources:
        for row in read_rows(root / relative):
            if row[id_key] in ids:
                if row[id_key] in result:
                    raise ValueError(f"Duplicate dev query ID: {row[id_key]}")
                result[row[id_key]] = row[name_key]
    if set(result) != ids:
        raise ValueError("Selected dev queries are missing")
    return result


def selected_shortlists(path: Path, ids: set[str]) -> dict[str, list[str]]:
    result = {query_id: [] for query_id in ids}
    for row in read_rows(path):
        if row["id"] in result:
            if int(row["rank"]) != len(result[row["id"]]) + 1:
                raise ValueError(f"Nonconsecutive shortlist rank for {row['id']}")
            result[row["id"]].append(row["candidate"])
    if any(len(names) != 5 for names in result.values()):
        raise ValueError("Every selected dev query must have five candidates")
    return result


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
def run(expected_hashes: dict[str, str]) -> dict:
    import httpx
    import torch
    import transformers
    import vllm
    from scripts.phase3_vllm_judge import prepare_adapter, score_top_five
    from transformers import AutoTokenizer

    from atlas.judge import yes_no_ids

    root = Path("/root")
    if hashes(root) != expected_hashes:
        raise ValueError("Uploaded dev inputs or adapters differ from local hashes")
    if expected_hashes[FILES[3]] != expected_hashes[FILES[4]]:
        raise ValueError("Saved D-028 shortlists differ")
    plan = json.loads((root / FILES[6]).read_text())
    ids = plan["query_ids"]
    if (
        len(ids) != plan["counts"]["query_union"]
        or len(set(ids)) != len(ids)
        or len(plan["routed_negative_ids"]) != 422
        or len(plan["near_cutoff_ids"]) != 90
        or plan["independent_server_starts"] != 3
        or plan["policy"]["judge_threshold"] != 4.5931
    ):
        raise ValueError("The predeclared float32-head repeat plan changed")
    queries = selected_queries(root, set(ids))
    shortlists = selected_shortlists(root / FILES[3], set(ids))
    base = json.loads((root / FILES[5]).read_text())
    tokenizer = AutoTokenizer.from_pretrained(base["model_id"], revision=base["tokenizer_revision"])
    label_ids = yes_no_ids(tokenizer)
    remapped = {
        epoch: prepare_adapter(root / "models" / name, root / "adapter-vllm" / epoch)
        for epoch, name in ADAPTERS.items()
    }
    command = [
        "vllm",
        "serve",
        base["model_id"],
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--revision",
        base["revision"],
        "--tokenizer-revision",
        base["tokenizer_revision"],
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
        "--hf-overrides",
        '{"head_dtype":"float32"}',
    ]
    with Path("/tmp/atlas-phase3-fp32-kernels.log").open("w") as log:
        kernel_start = time.perf_counter()
        subprocess.run(
            ["vllm", "download-kernels"],
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=600,
            check=True,
        )
        kernel_seconds = time.perf_counter() - kernel_start

    repeats = []
    for repeat_index in range(plan["independent_server_starts"]):
        log_path = Path(f"/tmp/atlas-phase3-fp32-repeat-{repeat_index + 1}.log")
        with log_path.open("w") as log:
            started = time.perf_counter()
            process = subprocess.Popen(
                command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
            )
            try:
                base_url = f"http://127.0.0.1:{PORT}"
                with httpx.Client(timeout=120) as client:
                    deadline = time.perf_counter() + 600
                    while time.perf_counter() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError(f"vLLM exited early:\n{tail(log_path)}")
                        try:
                            if client.get(f"{base_url}/health", timeout=2).status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(2)
                    else:
                        raise TimeoutError(f"vLLM readiness timed out:\n{tail(log_path)}")
                    ready_seconds = time.perf_counter() - started
                    served = {
                        item["id"] for item in client.get(f"{base_url}/v1/models").json()["data"]
                    }
                    if not {"atlas-1", "atlas-3"} <= served:
                        raise RuntimeError(f"Adapters absent from model list: {sorted(served)}")
                    for query_id in ids[:10]:
                        score_top_five(
                            client,
                            base_url,
                            "atlas-3",
                            queries[query_id],
                            shortlists[query_id],
                            label_ids,
                        )
                    scores = {}
                    for index, query_id in enumerate(ids, 1):
                        value = score_top_five(
                            client,
                            base_url,
                            "atlas-3",
                            queries[query_id],
                            shortlists[query_id],
                            label_ids,
                        )
                        if not math.isfinite(value):
                            raise ValueError(f"Nonfinite float32-head score for {query_id}")
                        scores[query_id] = value
                        if index % 100 == 0:
                            print(
                                f"repeat {repeat_index + 1}/3: scored {index}/{len(ids)}",
                                flush=True,
                            )
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
        warnings = [
            line
            for line in log_path.read_text(errors="replace").splitlines()
            if "not in the model's supported LoRA target modules" in line
            or ("lora" in line.lower() and "will be ignored" in line.lower())
            or ("causal_conv1d" in line.lower() and "fallback" in line.lower())
            or "falling back to slower pytorch" in line.lower()
        ]
        if warnings:
            raise RuntimeError(f"vLLM adapter/kernel warning: {warnings}")
        repeats.append({"ready_seconds": ready_seconds, "scores": scores})
        print(f"repeat {repeat_index + 1}/3: server stopped", flush=True)

    return {
        "status": "scored",
        "scope": "Three independent float32-head vLLM starts, fixed 496 dev queries; no test data",
        "input_sha256": expected_hashes,
        "plan_sha256": expected_hashes[FILES[6]],
        "model": base["model_id"],
        "revision": base["revision"],
        "tokenizer_revision": base["tokenizer_revision"],
        "head_dtype": "float32",
        "vllm_version": vllm.__version__,
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "python_version": platform.python_version(),
        "gpu": torch.cuda.get_device_name(),
        "label_token_ids": {"yes": label_ids[0], "no": label_ids[1]},
        "adapter_remapped_tensor_count": remapped,
        "kernel_download_seconds": kernel_seconds,
        "repeats": repeats,
    }


@APP.local_entrypoint()
def main(out: str = str(OUT), call_id: str | None = None) -> None:
    path = Path(out)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    call_path = path.with_suffix(".call.json")
    if call_id is None and call_path.exists():
        raise FileExistsError(f"Refusing to overwrite {call_path}")
    plan = json.loads((ROOT / FILES[6]).read_text())
    for relative, recorded in plan["input_sha256"].items():
        if digest(ROOT / relative) != recorded:
            raise ValueError(f"Repeat-plan input changed: {relative}")
    expected = hashes(ROOT)
    if call_id:
        call = modal.FunctionCall.from_id(call_id)
    else:
        call = run.spawn(expected)
        call_id = call.object_id
        call_path.write_text(json.dumps({"function_call_id": call_id}, indent=2) + "\n")
        print(f"Modal function call: {call_id}", flush=True)
    try:
        while True:
            try:
                report = call.get(timeout=30)
                break
            except TimeoutError:
                print("Pinned float32-head repeats are still running", flush=True)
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
    if report["status"] != "scored":
        raise SystemExit("Float32-head repeat failed; inspect the saved report")
