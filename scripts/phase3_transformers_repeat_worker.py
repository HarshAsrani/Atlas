"""Score fixed dev shortlists in one fresh accelerated Transformers process."""

import argparse
import importlib.metadata
import json
import platform
import time
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)

    # Load libc10 before the compiled extension.
    import torch  # noqa: I001

    import causal_conv1d_cuda
    import peft
    import transformers

    from atlas.judge import load_local, local_scores

    if not torch.cuda.is_available() or not str(torch.version.cuda).startswith("12"):
        raise RuntimeError("The pinned CUDA 12 GPU runtime is unavailable")
    torch.manual_seed(0)
    torch.cuda.manual_seed_all(0)
    inputs = json.loads(args.input.read_text())
    base = inputs["base"]
    rows = inputs["rows"]
    if len(rows) != 3704 or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("The fixed routed dev cohort is incomplete")
    start = time.perf_counter()
    tok, model, device = load_local(
        base["model_id"],
        "cuda",
        "/root/models/judge_sft_3epoch_seed0",
        base["revision"],
    )
    setup_seconds = time.perf_counter() - start
    scores = {}
    start = time.perf_counter()
    for index, row in enumerate(rows, 1):
        if len(row["candidates"]) != 5:
            raise ValueError(f"Expected five candidates for {row['id']}")
        scores[row["id"]] = max(
            local_scores(
                [(row["query"], candidate) for candidate in row["candidates"]],
                tok,
                model,
                device,
            )
        )
        if index % 500 == 0:
            print(f"scored {index}/{len(rows)} dev shortlists", flush=True)
    torch.cuda.synchronize()
    args.output.write_text(
        json.dumps(
            {
                "scores": scores,
                "setup_seconds": setup_seconds,
                "score_seconds": time.perf_counter() - start,
                "runtime": {
                    "python": platform.python_version(),
                    "torch": torch.__version__,
                    "cuda": torch.version.cuda,
                    "transformers": transformers.__version__,
                    "peft": peft.__version__,
                    "causal_conv1d": importlib.metadata.version("causal-conv1d"),
                    "causal_conv1d_cuda_file": causal_conv1d_cuda.__file__,
                    "gpu": torch.cuda.get_device_name(),
                },
            },
            sort_keys=True,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
