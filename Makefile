.DEFAULT_GOAL := help
.PHONY: help install check verify verify-freeze demo

help:
	@printf '%s\n' 'make install        Install local development dependencies' \
	  'make check          Run lint, format checks, and tests' \
	  'make verify         Rebuild and compare deterministic dev data (several minutes)' \
	  'make verify-freeze  Check historical supplemental inputs; restored models required' \
	  'make demo           Call the authenticated research endpoint'

install:
	python -m pip install -e ".[dev,serve,analysis]"

check:
	ruff check .
	ruff format --check .
	python -m pytest

# A fresh scratch directory avoids overwriting saved benchmark or test artifacts.
verify:
	@set -eu; \
	tmp=$$(mktemp -d "$${TMPDIR:-/tmp}/atlas-verify.XXXXXX"); \
	trap 'rm -rf "$$tmp"' EXIT HUP INT TERM; \
	python scripts/make_split.py --out "$$tmp/split.csv"; \
	cmp "$$tmp/split.csv" data/splits/split_v1.csv; \
	python scripts/make_pairs.py --split dev --recall 700 --panel 3000 --tag dev --out-dir "$$tmp"; \
	python scripts/make_attacked.py --tag dev --pairs-dir "$$tmp"; \
	for f in recall panel weak ambiguous attacked; do cmp "$$tmp/dev_$$f.csv" "data/pairs/dev_$$f.csv"; done; \
	PYTHONUNBUFFERED=1 python scripts/score_systems.py --tag dev --pairs-dir "$$tmp" --out-dir "$$tmp" --systems jw,jw_norm,tokenset,tokenset_norm; \
	for s in jw jw_norm tokenset tokenset_norm; do cmp "$$tmp/dev_scores_$$s.csv" "data/results/dev_scores_$$s.csv"; done; \
	printf '%s\n' 'All 10 deterministic development artifacts match.'

verify-freeze:
	python -m scripts.verify_freeze

demo:
	@test -n "$(ATLAS_ENDPOINT_URL)" || (printf '%s\n' 'Set ATLAS_ENDPOINT_URL first.' >&2; exit 1)
	python -m scripts.phase3_endpoint_demo --url "$(ATLAS_ENDPOINT_URL)"
