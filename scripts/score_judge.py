"""Score the encoder's shortlist with a local LLM judge (baseline 2, D-019). Meant for the Mac.

Run:  python scripts/score_judge.py [--model Qwen/Qwen3.5-2B] [--tag dev] [--normalize]
        [--batch 16] [--limit N] [--device mps]
Input:  data/results/<tag>_candidates.csv (scripts/make_candidates.py) and the dev pair files.
Output: data/results/<tag>_judge_<name>[_norm]_pairs.csv (one row per query and candidate,
        appended as it goes, so an interrupted run resumes) and <tag>_scores_<name>[_norm].csv
        (id, kind, score = best pair score per query; the same layout as the other systems).
Score = logit(Yes) - logit(No) at the answer token; thinking off. --normalize shows the judge the
normalized query (the on/off ablation, D-016 item 14); pairs whose query it leaves unchanged
(about 83% on dev) reuse the raw run's score, so run the raw variant first.
Always check a --limit 200 run first. Pairs already in the pairs file are skipped (that is
how it resumes); --fresh rescores them.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from tqdm import tqdm

from atlas.attacks import normalize
from atlas.evalio import guard_test_outputs
from atlas.judge import best_per_query, load_local, local_scores

p = argparse.ArgumentParser()
p.add_argument("--tag", default="dev")
p.add_argument("--model", default="Qwen/Qwen3.5-2B")
p.add_argument("--adapter", help="PEFT adapter to apply to --model")
p.add_argument("--revision", help="immutable Hugging Face commit for both model and tokenizer")
p.add_argument("--normalize", action="store_true")
p.add_argument("--batch", type=int, default=16)
p.add_argument("--fresh", action="store_true", help="ignore and overwrite earlier pair scores")
p.add_argument("--limit", type=int, help="score only the first N pairs (a trial)")
p.add_argument("--pairs-dir", default="data/pairs")
p.add_argument("--out-dir", default="data/results")
p.add_argument("--device", choices=["mps", "cuda", "cpu"])
args = p.parse_args()

out = Path(args.out_dir)
name = args.model.split("/")[-1].lower().replace(".", "").replace("-", "_")
name += "_sft" if args.adapter else ""
name += "_norm" if args.normalize else ""
pairs_path = out / f"{args.tag}_judge_{name}_pairs.csv"
scores_path = out / f"{args.tag}_scores_{name}.csv"
env_path = out / f"{args.tag}_judge_{name}_env.json"
if args.tag == "test" and args.fresh:
    raise SystemExit("--fresh is disabled for test runs; resume the existing pair file instead")
if args.tag == "test" and args.limit is not None:
    raise SystemExit("--limit is disabled for test runs; score the complete frozen panel")
guard_test_outputs(args.tag, out, [scores_path])
queries = {}
for file, idc, qc, kind in [
    ("recall", "pair_id", "query", "clean"),
    ("attacked", "attacked_id", "query_attacked", "attacked"),
    ("panel", "name_id", "query", "neg"),
]:
    with open(Path(args.pairs_dir) / f"{args.tag}_{file}.csv", newline="") as f:
        queries |= {r[idc]: (kind, r[qc]) for r in csv.DictReader(f)}
with open(out / f"{args.tag}_candidates.csv", newline="") as f:
    cands = list(csv.DictReader(f))[: args.limit]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


inputs = {
    "model": args.model,
    "adapter": args.adapter,
    "revision": args.revision,
    "candidates_sha256": sha256(out / f"{args.tag}_candidates.csv"),
    "pairs_sha256": {
        kind: sha256(Path(args.pairs_dir) / f"{args.tag}_{kind}.csv")
        for kind in ("recall", "attacked", "panel")
    },
    "adapter_sha256": sha256(Path(args.adapter) / "adapter_model.safetensors")
    if args.adapter
    else None,
}
if args.tag == "test":
    if not args.revision:
        raise SystemExit("supplemental test judge scoring requires --revision")
    if pairs_path.exists():
        if not env_path.exists():
            raise SystemExit(f"cannot resume {pairs_path} without {env_path}")
        recorded = json.loads(env_path.read_text())
        if any(recorded.get(key) != value for key, value in inputs.items()):
            raise SystemExit(
                f"test scoring inputs changed since {env_path}; refusing to mix scores"
            )

shown = normalize if args.normalize else str
if args.fresh:
    pairs_path.unlink(missing_ok=True)


def read_pairs(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, newline="") as f:
        return {(r["id"], r["rank"]): float(r["score"]) for r in csv.DictReader(f)}


done = read_pairs(pairs_path)
if args.normalize:  # an unchanged query is the same prompt: reuse the raw run's score
    raw = read_pairs(Path(str(pairs_path).replace("_norm_pairs", "_pairs")))
    same = {
        (c["id"], c["rank"]): raw[c["id"], c["rank"]]
        for c in cands
        if (c["id"], c["rank"]) in raw and shown(queries[c["id"]][1]) == queries[c["id"]][1]
    }
    done = same | done
    print(f"{len(same)} pairs reused from the raw run (normalize left the query unchanged)")
todo = [c for c in cands if (c["id"], c["rank"]) not in done]
print(f"{len(cands)} pairs, {len(done)} done, {len(todo)} to score with {args.model}")

if todo:
    tok, model, device = load_local(args.model, args.device, args.adapter, args.revision)
    sane = local_scores(
        [("Vladimir PUTIN", "PUTIN, Vladimir"), ("Maria Silva", "Oleg PETROV")], tok, model, device
    )
    print(f"sanity (a match, then a non-match): {sane[0]:.2f}, {sane[1]:.2f}")
    if sane[0] <= sane[1] and not args.adapter:
        raise SystemExit("sanity check failed: the model did not load properly or ignores the task")
    import torch  # the library versions behind the scores (extra `encoder`)
    import transformers

    env = {**inputs, "device": device, "torch": torch.__version__}
    env["transformers"] = transformers.__version__
    if args.adapter:
        env["adapter"] = args.adapter
        env["sanity_match_score"] = sane[0]
        env["sanity_nonmatch_score"] = sane[1]
    env_path.write_text(json.dumps(env, indent=1))
    new = not pairs_path.exists()
    bar = tqdm(total=len(todo), unit="pair", smoothing=0.05)  # rate and time left
    with open(pairs_path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["id", "rank", "score"])
        step = args.batch * 4
        for i in range(0, len(todo), step):
            chunk = todo[i : i + step]
            pairs = [(shown(queries[c["id"]][1]), c["candidate"]) for c in chunk]
            scores = local_scores(pairs, tok, model, device, args.batch)
            w.writerows(
                (c["id"], c["rank"], f"{s:.4f}") for c, s in zip(chunk, scores, strict=True)
            )
            f.flush()
            done |= {(c["id"], c["rank"]): s for c, s in zip(chunk, scores, strict=True)}
            bar.update(len(chunk))
    bar.close()

best = best_per_query([(i, s) for (i, _), s in done.items()])
if args.tag == "test" and any(
    (candidate["id"], candidate["rank"]) not in done for candidate in cands
):
    raise SystemExit(
        "test shortlist is incomplete; resume the existing pair file before writing scores"
    )
with open(scores_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "kind", "score"])
    w.writerows((i, queries[i][0], f"{s:.4f}") for i, s in best.items() if i in queries)
print(f"{len(best)} queries -> {scores_path}")
