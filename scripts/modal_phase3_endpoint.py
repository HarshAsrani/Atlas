"""Proxy-authenticated Phase 3 endpoint. Deploy only after reviewing the frozen plan.

    python -m scripts.phase3_endpoint_plan
    modal deploy scripts/modal_phase3_endpoint.py

The five path parameters have independent L4 container pools. No test or gated pairs are uploaded.
"""

import json
import time
import uuid
from pathlib import Path

import modal
from scripts.phase3_endpoint_core import PATHS
from scripts.phase3_endpoint_plan import (
    DEPLOY_FILES,
    GATEWAY_PACKAGES,
    MODEL_DIRS,
    OUT,
    PACKAGES,
    ROOT,
    sha256,
)

app = modal.App("atlas-phase3-research-endpoint")
CACHE = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
GATEWAY_INSTANCE_ID = uuid.uuid4().hex

gpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(*PACKAGES)
    .run_commands(
        "python -c 'import torch; import causal_conv1d_cuda; "
        "from transformers import AutoModelForCausalLM, AutoTokenizer; import peft'"
    )
    .env(
        {
            "PYTHONPATH": "/root/src:/root",
            "PYTHONUNBUFFERED": "1",
            "ATLAS_ENDPOINT_PLAN_SHA256": sha256(OUT),
        }
    )
    .add_local_dir(str(ROOT / "src"), "/root/src")
)
for relative in DEPLOY_FILES:
    gpu_image = gpu_image.add_local_file(str(ROOT / relative), f"/root/{relative}")
for name in MODEL_DIRS:
    gpu_image = gpu_image.add_local_dir(str(ROOT / "models" / name), f"/root/models/{name}")
gpu_image = gpu_image.add_local_file(str(OUT), "/root/data/results/phase3_endpoint_plan.json")
gateway_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(*GATEWAY_PACKAGES)
    .env({"PYTHONPATH": "/root"})
    .add_local_file(
        str(ROOT / "scripts/phase3_endpoint_core.py"), "/root/scripts/phase3_endpoint_core.py"
    )
    .add_local_file(
        str(ROOT / "scripts/phase3_endpoint_plan.py"), "/root/scripts/phase3_endpoint_plan.py"
    )
    .add_local_file(
        str(ROOT / "scripts/phase3_router_policy.py"), "/root/scripts/phase3_router_policy.py"
    )
    .add_local_file(
        str(ROOT / "scripts/phase3_transformers_repeat_plan.py"),
        "/root/scripts/phase3_transformers_repeat_plan.py",
    )
    .add_local_file(str(OUT), "/root/data/results/phase3_endpoint_plan.json")
)


@app.cls(
    image=gpu_image,
    gpu="L4",
    cpu=2,
    memory=16384,
    volumes={"/root/.cache/huggingface": CACHE},
    secrets=[modal.Secret.from_name("huggingface")],
    min_containers=0,
    max_containers=2,
    scaledown_window=120,
    timeout=600,
)
class PathWorker:
    path: str = modal.parameter()

    @modal.enter()
    def setup(self):
        setup_start = time.perf_counter()
        import os

        import torch
        from scripts.phase3_endpoint_plan import verify_files
        from scripts.phase3_live_inference import EncoderScreen, QwenJudge
        from scripts.phase3_router_policy import RouterPolicy

        from atlas.baselines import listed_strings
        from atlas.seeds import load_seeds

        if self.path not in PATHS:
            raise ValueError("Unknown locked endpoint path")
        root = Path("/root")
        plan_path = root / "data/results/phase3_endpoint_plan.json"
        if sha256(plan_path) != os.environ["ATLAS_ENDPOINT_PLAN_SHA256"]:
            raise ValueError("The endpoint plan changed after image construction")
        plan = json.loads(plan_path.read_text())
        if tuple(plan["paths"]) != PATHS or tuple(plan["packages"]) != PACKAGES:
            raise ValueError("The endpoint path or runtime lock changed")
        verify_files(root, plan["deployment_sha256"])
        policy = plan["policy"]
        self.policy = RouterPolicy(
            policy["encoder_threshold"], policy["radius"], policy["judge_threshold"]
        )
        torch.manual_seed(0)
        torch.cuda.manual_seed_all(0)
        listed = listed_strings(load_seeds(str(root / "data/raw/treasury/sdn_enhanced.xml")))
        model = "mmbert_base_f0" if self.path == "mmbert_comparison" else "enc_f0"
        self.screen = EncoderScreen(str(root / "models" / model), listed)
        self.judge = None
        if self.path.startswith("qwen_"):
            # The compiled extension must load before any Qwen timing is accepted.
            import causal_conv1d_cuda  # noqa: F401

            reference = json.loads((root / "data/results/qwen_base_reference.json").read_text())
            adapter = "judge_sft" if self.path == "qwen_1epoch_shadow" else "judge_sft_3epoch_seed0"
            self.judge = QwenJudge(
                reference["model_id"], str(root / "models" / adapter), reference["revision"]
            )
        torch.cuda.synchronize()
        self.setup_ms = 1000 * (time.perf_counter() - setup_start)
        self.container_id = uuid.uuid4().hex

    @modal.method()
    def infer(self, query: str, request_id: str) -> dict:
        import resource

        import torch
        from scripts.phase3_endpoint_core import evaluate

        output = evaluate(
            self.path, query, self.screen, self.judge, self.policy, torch.cuda.synchronize
        )
        output.update(
            {
                "request_id": request_id,
                "container_id": self.container_id,
                "setup_ms": self.setup_ms,
                "gpu_peak_mib": torch.cuda.max_memory_allocated() / (1024 * 1024),
                "worker_rss_peak_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                "policy_version": "D-028-active/D-046-shadow-v1",
            }
        )
        return output


@app.function(
    image=gateway_image,
    cpu=1,
    memory=1024,
    min_containers=0,
    max_containers=2,
    scaledown_window=120,
    timeout=150,
)
@modal.concurrent(max_inputs=16)
@modal.fastapi_endpoint(method="POST", requires_proxy_auth=True)
def screen(item: dict):
    from fastapi import HTTPException

    path = item.get("path")
    query = item.get("query")
    request_id = item.get("request_id") or uuid.uuid4().hex
    plan_hash = sha256(OUT)
    if path not in PATHS or not isinstance(query, str) or not query.strip() or len(query) > 256:
        raise HTTPException(400, "Expected a locked path and a nonempty query of at most 256 chars")
    if not isinstance(request_id, str) or len(request_id) > 80:
        raise HTTPException(400, "Invalid request_id")
    if item.get("plan_sha256") != plan_hash:
        raise HTTPException(409, "Endpoint plan does not match the caller")
    start = time.perf_counter()
    try:
        result = PathWorker(path=path).infer.remote(query, request_id)
    except Exception as exc:
        raise HTTPException(503, f"Endpoint worker unavailable: {type(exc).__name__}") from None
    result["gateway_ms"] = 1000 * (time.perf_counter() - start)
    result["gateway_container_id"] = GATEWAY_INSTANCE_ID
    result["plan_sha256"] = plan_hash
    result["notice"] = "Research demonstration only; not for compliance decisions"
    return result
