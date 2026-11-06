"""Train the single Case B judge-SFT ablation (D-030), using train entities only."""

import argparse
import csv
import hashlib
import json
import random
import time
from collections import defaultdict
from pathlib import Path

import torch
import torch.nn.functional as F
from peft import LoraConfig, TaskType, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

from atlas.judge import prompts, yes_no_ids

MODEL = "Qwen/Qwen3.5-2B"
DEFAULT_SEED = 0
TRIPLETS = 2500
EPOCHS = 1
BATCH_SIZE = 2
GRAD_ACCUM = 4
MAX_LENGTH = 256
LEARNING_RATE = 2e-4
WARMUP_FRACTION = 0.05
LORA_RANK = 8
LORA_ALPHA = 16
LORA_DROPOUT = 0.05

p = argparse.ArgumentParser()
p.add_argument("--triplets", default="data/train/triplets_a2.csv")
p.add_argument("--model", default=MODEL)
p.add_argument("--out", required=True)
p.add_argument("--seed", type=int, default=DEFAULT_SEED)
p.add_argument("--epochs", type=int, default=EPOCHS)
args = p.parse_args()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def examples_from_triplets(
    path: Path, seed: int = DEFAULT_SEED
) -> tuple[list[tuple[str, str, int]], list[str]]:
    grouped = defaultdict(list)
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not all(row.get(k) for k in ("anchor", "positive", "negative", "entity_id")):
                raise ValueError(
                    "Triplet file has a missing anchor, positive, negative or entity_id"
                )
            grouped[row["entity_id"]].append(row)
    entities = sorted(grouped)
    if len(entities) < TRIPLETS:
        raise ValueError(f"Need {TRIPLETS} distinct train entities; found {len(entities)}")

    rng = random.Random(seed)
    selected = sorted(rng.sample(entities, TRIPLETS))
    examples = []
    for entity in selected:
        row = rng.choice(grouped[entity])
        examples.extend(
            [
                (row["anchor"], row["positive"], 0),
                (row["anchor"], row["negative"], 1),
            ]
        )
    rng.shuffle(examples)
    return examples, selected


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("Judge SFT requires a CUDA GPU; this host has no supported GPU")
    out = Path(args.out)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite an existing SFT run: {out}")
    out.mkdir(parents=True)
    adapter_dir = out / "adapter"
    triplets_path = Path(args.triplets)
    examples, entities = examples_from_triplets(triplets_path, args.seed)

    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.backends.cuda.matmul.allow_tf32 = True
    started = time.monotonic()
    tok = AutoTokenizer.from_pretrained(args.model, padding_side="left")
    yes, no = yes_no_ids(tok)
    base = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.bfloat16).cuda()
    model = get_peft_model(
        base,
        LoraConfig(
            r=LORA_RANK,
            lora_alpha=LORA_ALPHA,
            lora_dropout=LORA_DROPOUT,
            target_modules="all-linear",
            bias="none",
            task_type=TaskType.CAUSAL_LM,
        ),
    )
    core = model.get_base_model()
    core.config.use_cache = False
    core.gradient_checkpointing_enable()
    core.enable_input_require_grads()
    model.train()
    model.print_trainable_parameters()

    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    if not trainable:
        raise RuntimeError("LoRA injected no trainable parameters")
    optimizer = torch.optim.AdamW(trainable, lr=LEARNING_RATE, weight_decay=0.01)
    prompt_texts = prompts(tok, [(query, listed) for query, listed, _ in examples])
    targets = [target for _, _, target in examples]
    order = list(range(len(examples)))
    steps_per_epoch = (len(order) + BATCH_SIZE * GRAD_ACCUM - 1) // (BATCH_SIZE * GRAD_ACCUM)
    total_steps = args.epochs * steps_per_epoch
    warmup_steps = max(1, round(total_steps * WARMUP_FRACTION))
    step = 0
    losses = []
    optimizer.zero_grad(set_to_none=True)

    def batch(indices):
        enc = tok(
            [prompt_texts[i] for i in indices],
            add_special_tokens=False,
            padding=True,
            truncation=True,
            max_length=MAX_LENGTH,
            pad_to_multiple_of=8,
            return_tensors="pt",
        ).to("cuda")
        labels = torch.tensor([targets[i] for i in indices], dtype=torch.long, device="cuda")
        return enc, labels

    # Check the pinned prompt, Qwen model, and all-linear LoRA target before training.
    check_enc, check_labels = batch(order[:BATCH_SIZE])
    check_hidden = core.model(**check_enc, use_cache=False).last_hidden_state[:, -1].float()
    check_weight = core.get_output_embeddings().weight[[yes, no]].float()
    check_loss = F.cross_entropy(check_hidden @ check_weight.T, check_labels)
    check_loss.backward()
    if not any(p.grad is not None and torch.isfinite(p.grad).all() for p in trainable):
        raise RuntimeError("LoRA compatibility check produced no finite adapter gradients")
    optimizer.zero_grad(set_to_none=True)
    del check_enc, check_labels, check_hidden, check_weight, check_loss
    torch.cuda.empty_cache()

    for epoch in range(args.epochs):
        random.Random(args.seed + epoch).shuffle(order)
        for start in range(0, len(order), BATCH_SIZE):
            enc, labels = batch(order[start : start + BATCH_SIZE])
            hidden = core.model(**enc, use_cache=False).last_hidden_state[:, -1].float()
            weight = core.get_output_embeddings().weight[[yes, no]].float()
            loss = F.cross_entropy(hidden @ weight.T, labels)
            (loss / GRAD_ACCUM).backward()
            losses.append(float(loss.detach()))
            if (start // BATCH_SIZE + 1) % GRAD_ACCUM == 0 or start + BATCH_SIZE >= len(order):
                step += 1
                if step <= warmup_steps:
                    lr = LEARNING_RATE * step / warmup_steps
                else:
                    lr = LEARNING_RATE * max(
                        0.0,
                        (total_steps - step) / max(1, total_steps - warmup_steps),
                    )
                for group in optimizer.param_groups:
                    group["lr"] = lr
                torch.nn.utils.clip_grad_norm_(trainable, 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                if step % 25 == 0 or start + BATCH_SIZE >= len(order):
                    recent_loss = sum(losses[-25 * GRAD_ACCUM :]) / len(losses[-25 * GRAD_ACCUM :])
                    print(
                        f"epoch={epoch + 1}/{args.epochs} step={step}/{total_steps} "
                        f"loss={recent_loss:.4f}",
                        flush=True,
                    )

    model.eval()
    model.save_pretrained(adapter_dir, safe_serialization=True)
    tok.save_pretrained(adapter_dir)
    import peft
    import transformers

    adapter_hashes = {
        path.name: sha256(path) for path in sorted(adapter_dir.iterdir()) if path.is_file()
    }
    run = {
        "model": args.model,
        "base_revision": getattr(base.config, "_commit_hash", None),
        "tokenizer_revision": tok.init_kwargs.get("_commit_hash"),
        "seed": args.seed,
        "train_triplets": str(triplets_path),
        "train_triplets_sha256": sha256(triplets_path),
        "sampled_entities": entities,
        "sampled_entity_count": len(entities),
        "pair_examples": len(examples),
        "label_counts": {"Yes": TRIPLETS, "No": TRIPLETS},
        "epochs": args.epochs,
        "batch_size": BATCH_SIZE,
        "gradient_accumulation": GRAD_ACCUM,
        "effective_batch_size": BATCH_SIZE * GRAD_ACCUM,
        "max_length": MAX_LENGTH,
        "learning_rate": LEARNING_RATE,
        "warmup_steps": warmup_steps,
        "lora": {
            "rank": LORA_RANK,
            "alpha": LORA_ALPHA,
            "dropout": LORA_DROPOUT,
            "target_modules": "all-linear",
        },
        "answer_token_ids": {"Yes": yes, "No": no},
        "final_step": step,
        "mean_train_loss": sum(losses) / len(losses),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "peft": peft.__version__,
        "gpu": torch.cuda.get_device_name(),
        "wall_seconds": time.monotonic() - started,
        "adapter_sha256": adapter_hashes,
    }
    (out / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    print(f"saved adapter to {adapter_dir}; run metadata: {out / 'run.json'}", flush=True)


if __name__ == "__main__":
    main()
