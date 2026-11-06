"""Serve a small model with vLLM on Modal (Gate 1).

Deploy:  modal deploy src/atlas/serving/modal_app.py
Policy (docs/DECISIONS.md D-001): GPU containers scale to zero. No warm GPUs.

NOTE: pin versions below were not verified in CI; confirm the vllm/modal
versions work on first deploy and update the pins.
"""

import modal

MODEL_NAME = "Qwen/Qwen2.5-1.5B-Instruct"
GPU = "L4"  # cheapest GPU that comfortably fits a 1-3B model; revisit after smoke test
PORT = 8000

app = modal.App("atlas-vllm")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "vllm==0.8.5", "transformers>=4.51.1,<5", "huggingface_hub[hf_transfer]"
    )  # transformers 5 breaks vllm 0.8.5 tokenizer
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1"})
)

hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/root/.cache/huggingface": hf_cache},
    min_containers=0,  # D-001: no warm GPUs
    scaledown_window=120,  # seconds idle before the container (and GPU billing) stops
    timeout=60 * 10,
)
@modal.concurrent(max_inputs=16)
@modal.web_server(port=PORT, startup_timeout=60 * 10, requires_proxy_auth=True)
def serve():
    import subprocess

    subprocess.Popen(
        [
            "vllm", "serve", MODEL_NAME,
            "--host", "0.0.0.0",
            "--port", str(PORT),
            "--max-model-len", "2048",
            "--gpu-memory-utilization", "0.85",
        ]
    )  # fmt: skip
