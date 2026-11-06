"""One-off Modal/vLLM smoke for the trained Qwen3.5-2B adapter; run only after SFT completes."""

import json
import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

import modal

MODEL = "Qwen/Qwen3.5-2B"
ADAPTER_NAME = "atlas-sft"
ADAPTER_DIR = Path("models/judge_sft")
PORT = 8000
GPU = "L4"
CASES = (
    ("latin_match", "Vladimir PUTIN", "PUTIN, Vladimir"),
    ("unicode_exact_arabic", "محمد الراشد", "محمد الراشد"),
    ("unicode_distinct_cyrillic", "Иван Петров", "Олег Сидоров"),
    # Dev-only pair where local zero-shot and SFT Yes/No score signs differ.
    ("dev_score_flip", "Aleksey JALOLOV", "Олег Алексеевич МИХАЙЛОВ"),
)

app = modal.App("atlas-serving-smoke")
hf_cache = modal.Volume.from_name("atlas-hf-cache", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm==0.32.0", "httpx")
    .env({"PYTHONPATH": "/root/src", "PYTHONUNBUFFERED": "1"})
    .add_local_dir("src", "/root/src")
    .add_local_dir(str(ADAPTER_DIR), "/root/adapter")
)


def tail(path: Path, lines: int = 80) -> str:
    return "\n".join(path.read_text(errors="replace").splitlines()[-lines:])


def prepare_vllm_adapter(source: Path, destination: Path) -> dict:
    """Remap text-only PEFT keys for vLLM's Qwen3.5 wrapper model path."""
    from safetensors.torch import load_file, save_file

    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    weights_path = destination / "adapter_model.safetensors"
    tensors = load_file(str(weights_path), device="cpu")
    source_prefix = "base_model.model.model."
    target_prefix = "base_model.model.model.language_model."
    remapped = {}
    for key, value in tensors.items():
        if key.startswith(source_prefix):
            key = key.replace(source_prefix, target_prefix, 1)
        remapped[key] = value
    renamed_count = sum(key.startswith(source_prefix) for key in tensors)
    if not renamed_count:
        raise RuntimeError(f"No text-only Qwen PEFT keys found to remap in {weights_path}")
    save_file(remapped, str(weights_path))
    return {
        "source_prefix": source_prefix,
        "target_prefix": target_prefix,
        "renamed_tensor_count": renamed_count,
    }


@app.function(
    image=image,
    gpu=GPU,
    volumes={"/root/.cache/huggingface": hf_cache},
    secrets=[modal.Secret.from_name("huggingface")],
    timeout=60 * 30,
)
def run() -> dict:
    import httpx

    from atlas.judge import messages

    adapter_path = Path("/root/adapter-vllm")
    adapter_remap = prepare_vllm_adapter(Path("/root/adapter"), adapter_path)
    log_path = Path("/tmp/atlas-vllm-serving-smoke.log")
    cmd = [
        "vllm",
        "serve",
        MODEL,
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--max-model-len",
        "1024",
        "--gpu-memory-utilization",
        "0.85",
        "--language-model-only",
        "--no-enable-prefix-caching",
        "--enable-lora",
        "--max-loras",
        "1",
        "--max-lora-rank",
        "8",
        "--lora-modules",
        f"{ADAPTER_NAME}={adapter_path}",
    ]
    result = {
        "model": MODEL,
        "adapter": ADAPTER_NAME,
        "gpu": GPU,
        "vllm": "0.32.0",
        "prefix_caching": False,
        "adapter_key_remap": adapter_remap,
        "cases": {},
    }
    with log_path.open("w") as log:
        kernel_install_start = time.perf_counter()
        kernel_install = subprocess.run(
            ["vllm", "download-kernels"],
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=600,
            check=False,
        )
        result["kernel_install_seconds"] = time.perf_counter() - kernel_install_start
        if kernel_install.returncode:
            raise RuntimeError(f"vLLM kernel install failed:\n{tail(log_path)}")

        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            start = time.perf_counter()
            deadline = start + 600
            while time.perf_counter() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"vLLM exited early:\n{tail(log_path)}")
                try:
                    if httpx.get(f"http://127.0.0.1:{PORT}/health", timeout=2).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(2)
            else:
                raise TimeoutError(f"vLLM did not become ready in 600s:\n{tail(log_path)}")
            result["server_ready_seconds"] = time.perf_counter() - start

            with httpx.Client(timeout=120) as client:

                def ask(model: str, query: str, listed: str, with_logprobs: bool = True) -> dict:
                    payload = {
                        "model": model,
                        "messages": messages(query, listed),
                        "temperature": 0,
                        "max_tokens": 8,
                        "chat_template_kwargs": {"enable_thinking": False},
                    }
                    if with_logprobs:
                        payload.update({"logprobs": True, "top_logprobs": 20})
                    response = client.post(
                        f"http://127.0.0.1:{PORT}/v1/chat/completions",
                        json=payload,
                    )
                    response.raise_for_status()
                    body = response.json()
                    choice = body["choices"][0]
                    content = choice["message"]["content"].strip()
                    token_logs = (choice.get("logprobs") or {}).get("content") or []
                    logprobs = {}
                    first_token = None
                    if token_logs:
                        first = token_logs[0]
                        first_token = first["token"]
                        logprobs[first["token"]] = first["logprob"]
                        logprobs.update(
                            {
                                item["token"]: item["logprob"]
                                for item in (first.get("top_logprobs") or [])
                            }
                        )
                    return {
                        "text": content,
                        "valid_answer": bool(re.search(r"\b(yes|no)\b", content, re.IGNORECASE)),
                        "first_token": first_token,
                        "logprobs": logprobs,
                    }

                model_response = client.get(f"http://127.0.0.1:{PORT}/v1/models")
                model_response.raise_for_status()
                model_ids = [item["id"] for item in model_response.json().get("data", [])]
                result["served_model_ids"] = model_ids
                result["adapter_registered"] = ADAPTER_NAME in model_ids
                if not result["adapter_registered"]:
                    result["status"] = "failed"
                    result["failure_reasons"] = [f"{ADAPTER_NAME} was not listed by /v1/models"]
                    log.flush()
                    result["vllm_log_tail"] = tail(log_path)
                    return result

                # The first adapted call includes lazy model work; report it apart from warm calls.
                first = time.perf_counter()
                warmup = ask(ADAPTER_NAME, CASES[1][1], CASES[1][2])
                result["first_adapter_request_seconds"] = time.perf_counter() - first
                result["warmup_response"] = warmup["text"]

                max_logprob_delta = None
                for label, query, listed in CASES:
                    base = ask(MODEL, query, listed)
                    adapted = ask(ADAPTER_NAME, query, listed)
                    common = sorted(base["logprobs"].keys() & adapted["logprobs"].keys())
                    deltas = {
                        token: abs(base["logprobs"][token] - adapted["logprobs"][token])
                        for token in common
                    }
                    delta = max(deltas.values(), default=None)
                    if delta is not None:
                        max_logprob_delta = max(max_logprob_delta or 0.0, delta)
                    result["cases"][label] = {
                        "base_response": base["text"],
                        "adapter_response": adapted["text"],
                        "valid_yes_no_responses": base["valid_answer"] and adapted["valid_answer"],
                        "response_changed": base["text"] != adapted["text"],
                        "base_first_token": base["first_token"],
                        "adapter_first_token": adapted["first_token"],
                        "base_top_logprobs": base["logprobs"],
                        "adapter_top_logprobs": adapted["logprobs"],
                        "common_top_token_count": len(common),
                        "common_top_token_logprob_deltas": deltas,
                        "common_top_token_max_logprob_delta": delta,
                    }

                cases = result["cases"]
                dev_probe_changed = cases["dev_score_flip"]["response_changed"]
                logprob_effect = max_logprob_delta is not None and max_logprob_delta > 1e-5
                result["adapter_effect_detected"] = {
                    "dev_score_flip_response_changed": dev_probe_changed,
                    "any_response_changed": any(c["response_changed"] for c in cases.values()),
                    "logprob_change_detected": logprob_effect,
                    "max_common_top_token_logprob_delta": max_logprob_delta,
                }

                timings = {MODEL: [], ADAPTER_NAME: []}
                for model in timings:
                    for _ in range(3):
                        start = time.perf_counter()
                        ask(model, CASES[1][1], CASES[1][2], with_logprobs=False)
                        timings[model].append(time.perf_counter() - start)
                result["warm_request_seconds"] = {
                    model: {
                        "samples": samples,
                        "median": sorted(samples)[len(samples) // 2],
                        "max": max(samples),
                    }
                    for model, samples in timings.items()
                }

            log.flush()
            warnings = [
                line
                for line in log_path.read_text(errors="replace").splitlines()
                if "not in the model's supported LoRA target modules" in line
                or ("lora" in line.lower() and "will be ignored" in line.lower())
            ]
            result["unsupported_lora_warnings"] = warnings
            result["vllm_log_tail"] = tail(log_path)
            invalid_cases = [
                label
                for label, case in result["cases"].items()
                if not case["valid_yes_no_responses"]
            ]
            result["failure_reasons"] = []
            if invalid_cases:
                result["failure_reasons"].append(
                    f"Responses were not Yes/No in cases: {invalid_cases}"
                )
            if warnings:
                result["failure_reasons"].append(
                    f"vLLM reported unsupported adapter weights: {warnings}"
                )
            if not (
                result["adapter_effect_detected"]["dev_score_flip_response_changed"]
                or result["adapter_effect_detected"]["logprob_change_detected"]
            ):
                result["failure_reasons"].append(
                    "No adapter effect was visible on the dev score-flip prompt or "
                    "shared top-token log-probabilities"
                )
            result["status"] = "failed" if result["failure_reasons"] else "passed"
            return result
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()


@app.local_entrypoint()
def main(
    out: str = "data/results/serving_smoke.json",
    call_id: str | None = None,
) -> None:
    path = Path(out)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite {path}")
    if not (ADAPTER_DIR / "adapter_config.json").is_file():
        raise FileNotFoundError(
            f"SFT adapter is not ready at {ADAPTER_DIR}; wait for the dev-scoring job to finish"
        )

    call_path = path.with_suffix(".call.json")
    if call_id is None and call_path.exists():
        raise FileExistsError(f"Refusing to overwrite {call_path}")

    active_call_id = call_id
    try:
        if call_id:
            call = modal.FunctionCall.from_id(call_id)
        else:
            call = run.spawn()
            active_call_id = call.object_id
            call_path.write_text(
                json.dumps({"function_call_id": active_call_id, "output_path": str(path)}, indent=2)
                + "\n"
            )
            print(f"Modal function call: {active_call_id}")

        while True:
            try:
                result = call.get(timeout=30)
                break
            except TimeoutError:
                print("Serving smoke is still running on Modal")
    except Exception as exc:
        result = {
            "status": "failed",
            "model": MODEL,
            "adapter": ADAPTER_NAME,
            "gpu": GPU,
            "vllm": "0.32.0",
            "function_call_id": active_call_id,
            "remote_error": f"{type(exc).__name__}: {exc}",
        }
    result["function_call_id"] = active_call_id
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"wrote {path}")
    if result.get("status") != "passed":
        raise SystemExit("Serving smoke failed; inspect the saved diagnostics before retrying")
