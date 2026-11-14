"""One dev-only L4 call for the locked accelerated Transformers repeat gate.

Run only after the exact upload and GPU call are authorized:
    modal run scripts/modal_phase3_transformers_repeat.py
No test, OFAC XML, or OpenSanctions pair files are uploaded.
"""

import json
import math
import platform
import subprocess
import sys
from pathlib import Path

import modal
from scripts.phase3_transformers_repeat_plan import (
    ADAPTER,
    PACKAGES,
    PRIVATE_INPUT,
    REMOTE_UPLOAD,
    RESULTS,
    ROOT,
    sha256,
)

PLAN = RESULTS / "phase3_transformers_repeat_plan.json"
OUT = RESULTS / "phase3_transformers_repeat_raw.json"
APP = modal.App("atlas-phase3-transformers-repeat")
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(*PACKAGES)
    .run_commands(
        "python -c 'import torch; import causal_conv1d_cuda; "
        "from transformers import AutoModelForCausalLM, AutoTokenizer; import peft'"
    )
)
image = image.env({"PYTHONPATH": "/root/src:/root", "PYTHONUNBUFFERED": "1"})
for relative in REMOTE_UPLOAD:
    image = image.add_local_file(str(ROOT / relative), f"/root/{relative}")
image = image.add_local_dir(str(ADAPTER), "/root/models/judge_sft_3epoch_seed0")


def verify_files(root: Path, plan: dict, *, uploaded_only: bool = False) -> None:
    if tuple(plan["image_packages"]) != PACKAGES:
        raise ValueError("The locked image packages changed")
    required = (
        {
            *REMOTE_UPLOAD,
            *(relative for relative in plan["file_sha256"] if relative.startswith("models/")),
        }
        if uploaded_only
        else set(plan["file_sha256"])
    )
    required.discard("data/results/phase3_transformers_repeat_plan.json")
    if not required <= set(plan["file_sha256"]):
        raise ValueError("The upload contains a path absent from the lock")
    for relative in sorted(required):
        path = root / relative
        if not path.exists() or sha256(path) != plan["file_sha256"][relative]:
            raise ValueError(f"Locked dev input or source changed: {relative}")


@APP.function(
    image=image,
    gpu="L4",
    cpu=2,
    memory=16384,
    volumes={"/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 60 * 2,
)
def run(expected_plan_sha256: str) -> dict:
    root = Path("/root")
    remote_plan = root / "data/results/phase3_transformers_repeat_plan.json"
    if sha256(remote_plan) != expected_plan_sha256:
        raise ValueError("Uploaded repeat plan differs from local lock")
    plan = json.loads(remote_plan.read_text())
    verify_files(root, plan, uploaded_only=True)
    if (
        len(plan["query_ids"]) != 3704
        or len(plan["routed_negative_ids"]) != 422
        or plan["independent_model_processes"] != 3
        or plan["policy"]["judge_threshold"] != 4.6061
    ):
        raise ValueError("The fixed dev repeat cohort or cutoff changed")
    inputs = json.loads((root / PRIVATE_INPUT.relative_to(ROOT)).read_text())
    if [row["id"] for row in inputs["rows"]] != plan["query_ids"]:
        raise ValueError("Uploaded caption-only queries differ from the lock")
    starts = []
    for index in range(plan["independent_model_processes"]):
        output = Path(f"/tmp/atlas-transformers-start-{index + 1}.json")
        log = Path(f"/tmp/atlas-transformers-start-{index + 1}.log")
        with log.open("w") as target:
            try:
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "scripts.phase3_transformers_repeat_worker",
                        "--input",
                        str(root / PRIVATE_INPUT.relative_to(ROOT)),
                        "--output",
                        str(output),
                    ],
                    cwd=root,
                    stdout=target,
                    stderr=subprocess.STDOUT,
                    timeout=60 * 35,
                    check=True,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                tail = "\n".join(log.read_text(errors="replace").splitlines()[-35:])
                raise RuntimeError(f"Process {index + 1} failed: {error}\n{tail}") from error
        log_text = log.read_text(errors="replace").lower()
        if "falling back" in log_text or "causal_conv1d" in log_text and "fallback" in log_text:
            raise RuntimeError(f"Accelerated convolution fell back in process {index + 1}")
        item = json.loads(output.read_text())
        if set(item["scores"]) != set(plan["query_ids"]) or not all(
            math.isfinite(value) for value in item["scores"].values()
        ):
            raise ValueError(f"Process {index + 1} has incomplete scores")
        if not item["runtime"]["causal_conv1d_cuda_file"]:
            raise ValueError("Compiled causal_conv1d extension was not loaded")
        starts.append(item)
        print(f"Accelerated process {index + 1}/3 completed", flush=True)
    return {
        "status": "scored",
        "scope": "Three fresh model processes on fixed routed dev shortlists only",
        "plan_sha256": expected_plan_sha256,
        "gpu": starts[0]["runtime"]["gpu"],
        "modal_python": platform.python_version(),
        "starts": starts,
    }


@APP.local_entrypoint()
def main(call_id: str | None = None) -> None:
    if OUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUT}")
    call_path = OUT.with_suffix(".call.json")
    if call_id is None and call_path.exists():
        raise FileExistsError(f"Refusing to overwrite {call_path}")
    plan = json.loads(PLAN.read_text())
    verify_files(ROOT, plan)
    if call_id:
        call = modal.FunctionCall.from_id(call_id)
    else:
        call = run.spawn(sha256(PLAN))
        call_id = call.object_id
        call_path.write_text(json.dumps({"function_call_id": call_id}, indent=2) + "\n")
        print(f"Modal function call: {call_id}", flush=True)
    try:
        while True:
            try:
                result = call.get(timeout=30)
                break
            except TimeoutError:
                print("Accelerated Transformers dev repeats are still running", flush=True)
    except Exception as error:
        result = {"status": "failed", "error": f"{type(error).__name__}: {error}"}
    result["function_call_id"] = call_id
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"Saved {OUT}: {result['status']}")
    if result["status"] != "scored":
        raise SystemExit("Accelerated Transformers repeat failed; inspect the raw report")
