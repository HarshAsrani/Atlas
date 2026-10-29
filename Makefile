.PHONY: final final-seed hardening arm-a3 arm-a1 arm-a2 compare-arms install install-encoder lint format test check deploy smoke pairs verify report gate2 tables
export PYTHONUNBUFFERED := 1  # show progress lines at once when piped to tee
V := /tmp/atlas_verify

install:
	pip install -e ".[dev,serve,analysis]"
install-encoder:  # training and local scoring of the encoder and the Qwen judge
	pip install -e ".[dev,encoder]"
lint:
	ruff check .
format:
	ruff format .
test:
	python -m pytest
check: lint
	ruff format --check .
	python -m pytest
deploy:
	modal deploy src/atlas/serving/modal_app.py
smoke:
	python scripts/smoke_test.py --url "$(ATLAS_URL)"

# Full-size dev set (D-014). The test set is built once, by hand (docs/REPRODUCE.md); never from make.
pairs:
	python scripts/make_pairs.py --split dev --recall 700 --panel 3000 --tag dev
	python scripts/make_attacked.py --tag dev

# Rebuild every deterministic dev artifact into $(V) and compare with the committed files (no GPU, no key).
verify:
	rm -rf $(V) && mkdir -p $(V)
	python scripts/make_split.py --out $(V)/split.csv
	cmp $(V)/split.csv data/splits/split_v1.csv
	python scripts/make_pairs.py --split dev --recall 700 --panel 3000 --tag dev --out-dir $(V)
	python scripts/make_attacked.py --tag dev --pairs-dir $(V)
	for f in recall panel weak ambiguous attacked; do cmp $(V)/dev_$$f.csv data/pairs/dev_$$f.csv; done
	python scripts/score_systems.py --tag dev --pairs-dir $(V) --out-dir $(V) --systems jw,jw_norm,tokenset,tokenset_norm
	for s in jw jw_norm tokenset tokenset_norm; do cmp $(V)/dev_scores_$$s.csv data/results/dev_scores_$$s.csv; done
	@echo "verify: all deterministic dev files match the committed ones"

# Dev reports from the committed score files (CPU only; the bootstrap takes minutes).
report:
	python scripts/report_baselines.py
	python scripts/report_baselines.py --panel-labels data/audit/dev_panel_labels.csv --drop all
	python scripts/report_baselines.py --panel-labels data/audit/dev_panel_labels.csv --drop high
gate2:
	python scripts/gate2_compare.py --tag dev --panel-labels data/audit/dev_panel_labels.csv --mde 7
tables:
	python scripts/audit_estimate.py
	python scripts/fpr_table.py --panel-labels data/audit/dev_panel_labels.csv

# D-027 encoder hardening, arms A1 and A2, unattended (Mac; about an hour). Settings as encoder_v1: batch 32.
# Run as: caffeinate -i make hardening 2>&1 | tee hardening.log   (see docs/week4/HARDENING.md)
hardening: arm-a1 arm-a2 compare-arms
arm-a1:
	python scripts/make_train_pairs.py --mine-from models/encoder_v1 --name triplets_a1
	python scripts/train_encoder.py --triplets data/train/triplets_a1.csv --batch 32 --half --out models/enc_a1
	python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_a1 --encoder-name enc_a1
arm-a2:
	python scripts/make_train_pairs.py --mine-from models/encoder_v1 --weak-boost 3 --stack 0.3 --name triplets_a2
	python scripts/train_encoder.py --triplets data/train/triplets_a2.csv --batch 32 --half --out models/enc_a2
	python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_a2 --encoder-name enc_a2
compare-arms:
	python scripts/compare_arms.py --baseline encoder_norm --arms enc_a1_norm,enc_a2_norm --panel-labels data/audit/dev_panel_labels.csv
# D-027 arm A3 (fusion over the A2 encoder; scoring only, minutes). Baseline for the comparison is A2.
arm-a3:
	python scripts/score_fusion.py --encoder models/enc_a2 --weights 0,0.1,0.25,0.5,0.75 --name a3 --check-against enc_a2_norm
	python scripts/compare_arms.py --baseline enc_a2_norm --arms a3w10_norm,a3w25_norm,a3w50_norm,a3w75_norm --panel-labels data/audit/dev_panel_labels.csv --out-name a3_compare

# D-028 final configuration: A2 recipe + fusion w = 0.25, seeds 0, 1, 2 (about 1 hour on the Mac).
# Run as: caffeinate -i make final 2>&1 | tee final.log   (see docs/week4/FINAL_RUN.md)
final-seed:
	python scripts/make_train_pairs.py --seed $(SEED) --mine-from models/encoder_v1 --weak-boost 3 --stack 0.3 --name triplets_f$(SEED)
	python scripts/train_encoder.py --triplets data/train/triplets_f$(SEED).csv --seed $(SEED) --batch 32 --half --out models/enc_f$(SEED)
	python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_f$(SEED) --encoder-name enc_f$(SEED)
	python scripts/score_fusion.py --encoder models/enc_f$(SEED) --weights 0,0.25 --name f$(SEED) --check-against enc_f$(SEED)_norm
final:
	$(MAKE) final-seed SEED=0
	$(MAKE) final-seed SEED=1
	$(MAKE) final-seed SEED=2
	python scripts/compare_arms.py --baseline encoder_norm --arms f0w25_norm,f1w25_norm,f2w25_norm --panel-labels data/audit/dev_panel_labels.csv --out-name final_compare
	python scripts/seed_summary.py
