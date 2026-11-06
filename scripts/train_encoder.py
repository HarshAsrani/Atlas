"""Fine-tune the bi-encoder (baseline 1) on the training triplets. Meant for a laptop (Apple GPU).

Run:  python scripts/train_encoder.py [--epochs 2] [--batch 128] [--lr 2e-5] [--half]
        [--out models/encoder_v1]
Needs:  pip install -e ".[encoder]"  and the first run downloads the base model from Hugging Face.
Input:  data/train/encoder_triplets.csv (committed; build it with scripts/make_train_pairs.py).
Output: <out>/ (model + tokenizer, fp16 weights with --half) and <out>/train_log.json
        (hyperparameters, loss curve summary, versions, SHA-256 of the triplets, git commit).
See docs/TRAIN_ENCODER.md. Seeded, but GPU kernels are not bit-exact: expect small run-to-run drift.
"""

import argparse
import csv
import hashlib
import json
import subprocess
import time
from pathlib import Path

from atlas.encoder import DEFAULT_BASE, load, pick_device, train

p = argparse.ArgumentParser()
p.add_argument("--triplets", default="data/train/encoder_triplets.csv")
p.add_argument("--base", default=DEFAULT_BASE)
p.add_argument("--out", default="models/encoder_v1")
p.add_argument("--epochs", type=int, default=2)
p.add_argument("--batch", type=int, default=128)
p.add_argument("--lr", type=float, default=2e-5)
p.add_argument("--max-len", type=int, default=48)
p.add_argument("--seed", type=int, default=0)
p.add_argument("--device", choices=["mps", "cuda", "cpu"], help="default: the best available")
p.add_argument("--limit", type=int, help="use only the first N triplets (a quick trial run)")
p.add_argument(
    "--half", action="store_true", help="save fp16 weights (about 235 MB instead of 470)"
)
args = p.parse_args()

out = Path(args.out)
frozen_outputs = {Path(f"models/enc_f{seed}").resolve() for seed in range(3)}
if out.resolve() in frozen_outputs and (
    out.exists() or Path("data/results/dev_final_summary.json").exists()
):
    raise SystemExit(f"D-028 checkpoint is frozen: {out}; choose a new --out path")

with open(args.triplets, newline="") as f:
    rows = list(csv.DictReader(f))[: args.limit]
device = args.device or pick_device()
print(f"{len(rows)} triplets, base {args.base}, device {device}")
tok, model, _ = load(args.base, device)

start = time.time()
losses = train(rows, tok, model, device, args.epochs, args.batch, args.lr, args.seed, args.max_len)
seconds = time.time() - start

if args.half:
    model = model.half()
model.save_pretrained(out)
tok.save_pretrained(out)

import torch  # noqa: E402
import transformers  # noqa: E402

try:
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
except OSError:
    commit = ""
log = {
    "base": args.base, "device": device, "seconds": round(seconds, 1), "triplets": len(rows),
    "epochs": args.epochs, "batch": args.batch, "lr": args.lr, "max_len": args.max_len,
    "seed": args.seed, "half": args.half, "steps": len(losses),
    "base_revision": getattr(model.config, "_commit_hash", None),
    "loss_first_50": sum(losses[:50]) / max(1, len(losses[:50])),
    "loss_last_50": sum(losses[-50:]) / max(1, len(losses[-50:])),
    "torch": torch.__version__, "transformers": transformers.__version__, "git_commit": commit,
    "triplets_sha256": hashlib.sha256(Path(args.triplets).read_bytes()).hexdigest(),
    "weights_sha256": hashlib.sha256((out / "model.safetensors").read_bytes()).hexdigest(),
}  # fmt: skip
(out / "train_log.json").write_text(json.dumps(log, indent=2, sort_keys=True) + "\n")
first, last = log["loss_first_50"], log["loss_last_50"]
print(f"done in {seconds / 60:.1f} min: loss {first:.3f} -> {last:.3f}; saved to {out}")
