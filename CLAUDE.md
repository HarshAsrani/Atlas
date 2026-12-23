# Atlas working conventions

Start with `README.md`, `REPRODUCE.md`, and `WHITE_PAPER.md`. Detailed historical decisions and experiment commands are preserved on `codex/research-archive`.

- Keep changes small, documented, and repeatable. Use `atlas.seeds.rng_for(seed, entry_id, category)` for random steps and record seeds and data hashes.
- Never tune on the test set or gold slice. The original and supplemental test scorers are closed; preserve their inputs and saved outputs.
- Record any change to an existing research decision explicitly. The original decision log is on the archive branch.
- The main benchmark uses the Treasury OFAC enhanced XML. Do not redistribute gated external data or private review records.
- Keep credentials and model weights out of Git. Run `make check` and relevant reproduction checks before pushing; core coverage target is at least 80%.
- Do not open a PR unless requested.
