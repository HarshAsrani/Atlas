"""Score saved D-028 dev shortlists with a float32-head vLLM fallback.

This is a separate fork of the scored BF16 script, whose source hash is preserved.
Run only after approving this exact dev-only upload and L4 job.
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
OUT = ROOT / "data/results/phase3_vllm_fp32_full_dev.json"
BF16_REFERENCE = ROOT / "data/results/phase3_vllm_bf16_full_dev.json"
PORT = 8000
FILES = (
    "data/pairs/dev_recall.csv",
    "data/pairs/dev_attacked.csv",
    "data/pairs/dev_panel.csv",
    "data/results/qwen_d028_1epoch/dev_candidates.csv",
    "data/results/qwen_d028_3epoch/dev_candidates.csv",
    "data/results/phase3_live_latency.json",
    "data/results/qwen_base_reference.json",
    "scripts/phase3_vllm_judge.py",
    "src/atlas/judge.py",
    "scripts/modal_phase3_fp32_dev.py",
)
ADAPTERS = {"1epoch": "judge_sft", "3epoch": "judge_sft_3epoch_seed0"}
APP = modal.App("atlas-phase3-vllm-fp32-full-dev")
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
        for block in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(block)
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


def query_map(root: Path) -> dict[str, tuple[str, str]]:
    sources = (
        (FILES[0], "pair_id", "query", "clean"),
        (FILES[1], "attacked_id", "query_attacked", "attacked"),
        (FILES[2], "name_id", "query", "negatives"),
    )
    result = {}
    for relative, id_key, name_key, kind in sources:
        for row in read_rows(root / relative):
            query_id = row[id_key]
            if query_id in result:
                raise ValueError(f"Duplicate dev query ID: {query_id}")
            result[query_id] = (kind, row[name_key])
    if len(result) != 10597:
        raise ValueError(f"Expected 10,597 saved dev queries, found {len(result)}")
    return result


def shortlist_map(path: Path, query_ids: set[str]) -> dict[str, list[str]]:
    found = {query_id: [] for query_id in query_ids}
    for row in read_rows(path):
        query_id = row["id"]
        if query_id not in found:
            raise ValueError(f"Unexpected candidate ID: {query_id}")
        if int(row["rank"]) != len(found[query_id]) + 1:
            raise ValueError(f"Nonconsecutive shortlist rank for {query_id}")
        found[query_id].append(row["candidate"])
    if any(len(names) != 5 for names in found.values()):
        raise ValueError("Every saved dev shortlist must have exactly five names")
    return found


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
        raise ValueError("Saved one- and three-epoch D-028 shortlists differ")
    queries = query_map(root)
    shortlists = shortlist_map(root / FILES[3], set(queries))
    sampled = json.loads((root / FILES[5]).read_text())["query_ids"]
    if len(sampled) != 300 or len(set(sampled)) != 300 or not set(sampled) <= queries.keys():
        raise ValueError("The previous 300-query dev sample is invalid")
    sampled_set = set(sampled)
    order = [*sampled, *(query_id for query_id in queries if query_id not in sampled_set)]

    base = json.loads((root / FILES[6]).read_text())
    tok = AutoTokenizer.from_pretrained(base["model_id"], revision=base["tokenizer_revision"])
    label_ids = yes_no_ids(tok)
    remapped = {
        epoch: prepare_adapter(root / "models" / name, root / "adapter-vllm" / epoch)
        for epoch, name in ADAPTERS.items()
    }
    log_path = Path("/tmp/atlas-phase3-fp32-dev.log")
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
                scores = {}
                for epoch, adapter in (("1epoch", "atlas-1"), ("3epoch", "atlas-3")):
                    for query_id in sampled[:10]:
                        score_top_five(
                            client,
                            base_url,
                            adapter,
                            queries[query_id][1],
                            shortlists[query_id],
                            label_ids,
                        )
                    values = {}
                    for index, query_id in enumerate(order, 1):
                        value = score_top_five(
                            client,
                            base_url,
                            adapter,
                            queries[query_id][1],
                            shortlists[query_id],
                            label_ids,
                        )
                        if not math.isfinite(value):
                            raise ValueError(f"Nonfinite {epoch} score for {query_id}")
                        values[query_id] = value
                        if index % 1000 == 0:
                            print(
                                f"{epoch}: scored {index}/{len(order)} dev shortlists", flush=True
                            )
                    scores[epoch] = values
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    logs = log_path.read_text(errors="replace").splitlines()
    warnings = [
        line
        for line in logs
        if "not in the model's supported LoRA target modules" in line
        or ("will be ignored" in line.lower() and "lora" in line.lower())
    ]
    fallback = [
        line
        for line in logs
        if ("causal_conv1d" in line.lower() and "fallback" in line.lower())
        or "falling back to slower pytorch" in line.lower()
        or ("head dtype" in line.lower() and "fallback" in line.lower())
    ]
    if warnings or fallback:
        raise RuntimeError(f"vLLM adapter or kernel warning: {warnings + fallback}")
    on_sixteenth_grid = {
        epoch: sum(
            abs(scores[epoch][query_id] * 16 - round(scores[epoch][query_id] * 16)) < 1e-4
            for query_id in sampled
        )
        for epoch in ADAPTERS
    }
    if any(count == len(sampled) for count in on_sixteenth_grid.values()):
        raise RuntimeError("Float32 head appears to have fallen back to the BF16 score grid")
    return {
        "status": "scored",
        "scope": "All saved D-028 dev top-five queries; no test scoring or calibration in this job",
        "input_sha256": expected_hashes,
        "query_count": len(order),
        "sample_first_ids": sampled,
        "model": base["model_id"],
        "revision": base["revision"],
        "tokenizer_revision": base["tokenizer_revision"],
        "head_dtype": "float32",
        "sample_on_sixteenth_grid": on_sixteenth_grid,
        "vllm_version": vllm.__version__,
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "python_version": platform.python_version(),
        "gpu": torch.cuda.get_device_name(),
        "label_token_ids": {"yes": label_ids[0], "no": label_ids[1]},
        "adapter_remapped_tensor_count": remapped,
        "kernel_download_seconds": kernel_seconds,
        "server_ready_seconds": ready_seconds,
        "scores": scores,
    }


@APP.local_entrypoint()
def main(out: str = str(OUT), call_id: str | None = None) -> None:
    path = Path(out)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    call_path = path.with_suffix(".call.json")
    if call_id is None and call_path.exists():
        raise FileExistsError(f"Refusing to overwrite {call_path}")
    expected = hashes(ROOT)
    if expected[FILES[3]] != expected[FILES[4]]:
        raise ValueError("Saved D-028 dev shortlists differ")
    previous = json.loads(BF16_REFERENCE.read_text())
    if previous["status"] != "scored" or any(
        previous["input_sha256"].get(relative) != value
        for relative, value in expected.items()
        if relative != "scripts/modal_phase3_fp32_dev.py"
    ):
        raise ValueError("The full-dev BF16 reference inputs differ from this fallback job")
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
                print("Full-dev float32-head scoring is still running", flush=True)
    except Exception as error:
        report = {
            "status": "failed",
            "function_call_id": call_id,
            "error": f"{type(error).__name__}: {error}",
        }
    report["function_call_id"] = call_id
    report["bf16_reference_sha256"] = digest(BF16_REFERENCE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Saved {path}: {report['status']}")
    if report["status"] != "scored":
        raise SystemExit("Float32-head dev scoring failed; inspect the saved report")
