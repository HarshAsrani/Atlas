"""What does the judge actually answer? Run on the GPU you score on (modal_judge.py::probe).

Run:  python scripts/probe_judge.py [--model Qwen/Qwen3.5-2B]
For a handful of obvious pairs prints the end of the prompt, the 8 most likely next tokens with
probabilities, and the probability mass on Yes and No. If the top token is not Yes or No, or the
mass on them is small, the Yes/No log-odds score is measuring noise and the prompt needs fixing.
"""

import argparse

import torch

from atlas.judge import load_local, prompts, yes_no_ids

p = argparse.ArgumentParser()
p.add_argument("--model", default="Qwen/Qwen3.5-2B")
args = p.parse_args()

PAIRS = [
    ("NORATEC HOLDINGS LTD", "NORATEC HOLDINGS LTD"),
    ("Hasan AL-SHABAN", "AL-SHABAN, Hasan"),
    ("Mohammed Al-Shaban", "Muhammad AL-SHABAN"),
    ("Maria Silva", "Oleg PETROV"),
    ("NORATEC HOLDINGS LTD", "ACME TRADING CO LTD"),
    ("Hasan AL-SHABAN", "Hasan AL-SHABAN"),
]
tok, model, device = load_local(args.model)
yes, no = yes_no_ids(tok)
texts = prompts(tok, PAIRS)
print("prompt ends with:", repr(texts[0][-120:]))
for (q, c), text in zip(PAIRS, texts, strict=True):
    enc = tok([text], return_tensors="pt").to(device)
    with torch.no_grad():
        probs = model(**enc, logits_to_keep=1).logits[0, -1].float().softmax(-1)
    top = probs.topk(8)
    shown = ", ".join(
        f"{tok.decode([i])!r} {v:.3f}" for v, i in zip(top.values, top.indices, strict=True)
    )
    print(f"\n{q!r} vs {c!r}\n  top: {shown}")
    print(f"  P(Yes) {probs[yes]:.4f}  P(No) {probs[no]:.4f}  mass {probs[yes] + probs[no]:.3f}")
