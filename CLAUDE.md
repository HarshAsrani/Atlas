# Atlas: working notes for Claude

Read first, in order: `docs/NEXT_SESSION.md`, `docs/PROJECT_PLAN.md`, `docs/GATES.md`, `docs/DECISIONS.md`, then the current week in `docs/weeks/`. They hold the state; do not rely on chat history.

Conventions
- **Ponytail mode** (smallest complete change, no over-engineering), but fully documented and repeatable: every experiment is one command, every random step uses `atlas.seeds.rng_for(seed, entry_id, category)`, and every run records seeds and data hashes.
- **No test-set or gold-slice use for tuning or selection.** Entity-level train/dev/test split comes first; the test set is scored once (D-007).
- **Do not edit decisions silently.** A change to a Decided item needs a new DECISIONS.md entry. Items marked Proposed/Open are confirmed with the owner first.
- Data: one source, the Treasury OFAC enhanced XML (public domain, see `data/README.md`); `sdn_enhanced.xml` is Git LFS. No other sanctions-data sources.
- Commit and push to the branch named in the session; never open a PR unless asked.
- Tests, `ruff check`, `ruff format --check` before pushing; coverage >=80% on core modules.
