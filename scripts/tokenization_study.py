"""Tokenization study (Week 4): how the judge and encoder tokenizers see scripts and attacks.

Run:  python scripts/tokenization_study.py [--n-per-script 62] [--tag dev]
Needs the `encoder` extra and the two tokenizer files from Hugging Face; no weights, GPU or API.
Names: dev seeds' primary and alias strings, grouped by script (about 500). Variants of each Latin
name: the code-point attacks (homoglyph, zero_width, unicode_norm), each also after `normalize`.
Per tokenizer and script: tokens, tokens per word, broken tokens (byte pieces or [UNK]). Per attack:
mean token inflation over the dev attacked queries, set beside the recall drop in dev_baselines.json
(Spearman, 12 attacks: descriptive). Writes data/results/tokenization.json. No test data.
"""

import argparse
import csv
import json
from collections import defaultdict
from statistics import mean

from atlas.attacks import ATTACKS, normalize
from atlas.encoder import DEFAULT_BASE
from atlas.seeds import DEFAULT_XML, load_seeds, rng_for
from atlas.tokstudy import script_of, token_stats

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--n-per-script", type=int, default=62)
p.add_argument("--seed", type=int, default=0)
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--judge-tokenizer", default="Qwen/Qwen3.5-2B")
p.add_argument("--encoder-tokenizer", default=DEFAULT_BASE)
p.add_argument("--out", default="data/results/tokenization.json")
args = p.parse_args()

from transformers import AutoTokenizer  # noqa: E402  (extra `encoder`)

TOKS = {
    "judge": AutoTokenizer.from_pretrained(args.judge_tokenizer),
    "encoder": AutoTokenizer.from_pretrained(args.encoder_tokenizer),
}
CODE_POINT_ATTACKS = ("homoglyph", "zero_width", "unicode_norm")

with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
by_script = defaultdict(set)
for s in load_seeds(args.xml):
    if split[s["id"]] == args.tag:
        for name in [s["name"], *s["aliases"], *s["native_names"]]:
            by_script[script_of(name)].add(name)
SCRIPTS = [
    k
    for k, v in sorted(by_script.items(), key=lambda kv: -len(kv[1]))
    if len(v) >= 30 and k != "NONE"
][:8]
names = {
    sc: sorted(by_script[sc], key=lambda n: rng_for(args.seed, n, "tokstudy").random())[
        : args.n_per_script
    ]
    for sc in SCRIPTS
}
print({sc: len(v) for sc, v in names.items()})

import transformers  # noqa: E402

out = {
    "env": {
        "transformers": transformers.__version__,
        "tokenizers": [args.judge_tokenizer, args.encoder_tokenizer],
    },
    "scripts": {},
    "attacks_on_latin": {},
    "per_attack": {},
}
for tname, tok in TOKS.items():
    for sc, ns in names.items():
        st = [token_stats(tok, n) for n in ns]
        out["scripts"][f"{tname}/{sc}"] = {
            "names": len(ns),
            "tokens_per_name": round(mean(s["tokens"] for s in st), 2),
            "tokens_per_word": round(mean(s["tokens_per_word"] for s in st), 2),
            "broken_share": round(sum(s["broken"] for s in st) / sum(s["tokens"] for s in st), 4),
        }
    for a in CODE_POINT_ATTACKS:
        infl, restored, n = [], 0, 0
        for i, name in enumerate(names.get("LATIN", [])):
            res = ATTACKS[a](name, rng_for(args.seed, f"{i}|{a}", "tokstudy"))
            if not res:
                continue
            clean, att = token_stats(tok, name), token_stats(tok, res[0])
            infl.append(att["tokens"] / clean["tokens"])
            restored += token_stats(tok, normalize(res[0]))["ids"] == clean["ids"]
            n += 1
        out["attacks_on_latin"][f"{tname}/{a}"] = {
            "names": n,
            "token_inflation": round(mean(infl), 3),
            "same_tokens_after_normalize": round(restored / n, 3),
        }

# every attack on the dev attacked queries: token inflation against the recall drop
with open(f"data/pairs/{args.tag}_attacked.csv", newline="") as f:
    att_rows = [r for r in csv.DictReader(f) if r["collision"] == "False"]
with open("data/results/dev_baselines.json") as f:
    base = json.load(f)


def spearman(x, y):
    def ranks(v):
        order = sorted(range(len(v)), key=v.__getitem__)
        r = [0.0] * len(v)
        for rank, i in enumerate(order):
            r[i] = rank
        return r

    rx, ry = ranks(x), ranks(y)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else float("nan")


attacks = sorted({r["attack"] for r in att_rows})
for tname, tok in TOKS.items():
    infl = {a: [] for a in attacks}
    for r in att_rows:
        infl[r["attack"]].append(
            token_stats(tok, r["query_attacked"])["tokens"]
            / token_stats(tok, r["query_clean"])["tokens"]
        )
    out["per_attack"][tname] = {a: round(mean(v), 3) for a, v in infl.items()}
    for system in ("encoder", "jw", "qwen35_2b"):
        if system not in base["per_attack"]:
            continue
        clean = base["systems"][system]["clean"]["recall"]
        drops = [clean - base["per_attack"][system][a] for a in attacks]
        out["per_attack"][f"spearman_{tname}_inflation_vs_drop_{system}"] = round(
            spearman([mean(infl[a]) for a in attacks], drops), 3
        )

with open(args.out, "w") as f:
    json.dump(out, f, indent=1)
print(json.dumps(out["attacks_on_latin"], indent=1))
