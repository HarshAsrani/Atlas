"""Fetch the user-approved gated Pairs v1 archive without putting it in Git."""

import argparse
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub import hf_hub_download
from scripts.phase3_dev_router import sha256

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/private/opensanctions_pairs_v1.json.gz"
REPO = "sanctions-er-anon/opensanctions_pairs"
REVISION = "836dd9d1f0d91f479f275765ac428cca0a6f19cb"
EXPECTED_SHA256 = "4044cf5f6edb0d2cdccf11326063f905408224c3b2fe261baa0d779d80a0edd1"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    load_dotenv(ROOT / ".env")
    token = os.getenv("HF_TOKEN")
    if not token:
        raise ValueError("HF_TOKEN is absent; accept the dataset terms and configure .env")
    cached = Path(
        hf_hub_download(
            repo_id=REPO,
            repo_type="dataset",
            filename="pairs.json.gz",
            revision=REVISION,
            token=token,
            cache_dir="/tmp/atlas-hf-cache",
        )
    )
    digest = sha256(cached)
    if digest != EXPECTED_SHA256:
        raise ValueError(f"The pinned Pairs v1 archive hash differs: {digest}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    partial = args.out.with_name(args.out.name + ".partial")
    if partial.exists():
        raise FileExistsError(f"Refusing to overwrite {partial}")
    try:
        shutil.copyfile(cached, partial)
        if sha256(partial) != EXPECTED_SHA256:
            raise ValueError("Copied Pairs v1 archive hash differs")
        os.link(partial, args.out)
    finally:
        partial.unlink(missing_ok=True)
    print(f"Saved pinned Pairs v1 under ignored data/private/: {digest}")


if __name__ == "__main__":
    main()
