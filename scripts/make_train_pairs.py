"""Build the encoder's training triplets from TRAIN entities (baseline 1; D-009, D-016).

Run:  python scripts/make_train_pairs.py [--seed 0] [--clean-per-seed 2] [--attacked-per-seed 1]
        [--weak-boost 3] [--stack 0.3] [--mine-from models/encoder_v1] [--name encoder_triplets]
Writes data/train/<name>.csv (anchor, positive, negative, entity_id, source) and
<name>_manifest.json (counts, SHA-256 of XML, split file, code and output). Same seed, XML and
split give a byte-identical file. Dev and test entities are never used. The defaults rebuild the
v1 triplets. D-027 arms: A1 = --mine-from (hard negatives from that encoder, needs the `encoder`
extra), A2 = A1 plus --weak-boost 3 --stack 0.3.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from atlas.attacks import normalize
from atlas.seeds import DEFAULT_XML, load_seeds, name_index
from atlas.trainpairs import build_triplets, swap_negatives

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=0)
p.add_argument("--clean-per-seed", type=int, default=2)
p.add_argument("--attacked-per-seed", type=int, default=1)
p.add_argument("--weak-boost", type=int, default=1, help="times likelier to pick a weak attack")
p.add_argument("--stack", type=float, default=0.0, help="share of attacked anchors with 2 attacks")
p.add_argument("--mine-from", help="encoder directory: take hard negatives from its neighbours")
p.add_argument("--name", default="encoder_triplets")
p.add_argument("--device", choices=["mps", "cuda", "cpu"])
p.add_argument("--xml", default=DEFAULT_XML)
p.add_argument("--split-file", default="data/splits/split_v1.csv")
p.add_argument("--out-dir", default="data/train")
args = p.parse_args()


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


seeds = load_seeds(args.xml)
with open(args.split_file, newline="") as f:
    split = {r["id"]: r["split"] for r in csv.DictReader(f)}
train = [s for s in seeds if split[s["id"]] == "train"]
rows = build_triplets(
    train,
    name_index(seeds),
    args.seed,
    args.clean_per_seed,
    args.attacked_per_seed,
    args.weak_boost,
    args.stack,
)
if args.mine_from:  # D-027 arm A1: neighbours under the trained encoder (folded like scoring)
    from atlas.encoder import encode, load

    tok, model, device = load(args.mine_from, args.device)
    fold = lambda t: normalize(t).casefold()  # noqa: E731
    names = encode(tok, model, [fold(s["name"]) for s in train], device)
    anchors = encode(tok, model, [fold(r["anchor"]) for r in rows], device)
    top = []
    for i in range(0, len(rows), 1024):
        top += (anchors[i : i + 1024] @ names.T).topk(8, dim=1).indices.tolist()
    rows = swap_negatives(rows, train, top)

out = Path(args.out_dir)
out.mkdir(parents=True, exist_ok=True)
path = out / f"{args.name}.csv"
manifest_path = out / f"{args.name}_manifest.json"
if (
    args.name in {"triplets_f0", "triplets_f1", "triplets_f2"}
    and out.resolve() == Path("data/train").resolve()
    and (
        path.exists()
        or manifest_path.exists()
        or Path("data/results/dev_final_summary.json").exists()
    )
):
    raise SystemExit(f"D-028 triplets are frozen: {path}; choose a separate --name or --out-dir")
with open(path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
manifest = {
    "seed": args.seed,
    "weak_boost": args.weak_boost,
    "stack": args.stack,
    "mined_from": args.mine_from,
    "train_entities": len(train),
    "triplets": len(rows),
    "entities_with_a_triplet": len({r["entity_id"] for r in rows}),
    "by_source": dict(sorted(Counter(r["source"] for r in rows).items())),
    "xml_sha256": sha(args.xml),
    "split_sha256": sha(args.split_file),
    "code_sha256": {
        m: sha(f"src/atlas/{m}.py") for m in ["trainpairs", "attacks", "perturb", "split"]
    },
    "output_sha256": sha(path),
}
manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in manifest.items() if not k.endswith("sha256")}, indent=2))
