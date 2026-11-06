.PHONY: final final-seed hardening arm-a3 arm-a1 arm-a2 compare-arms install install-encoder install-challengers lint format test check deploy smoke pairs verify report gate2 tables challengers-dev challengers-report challengers-test-freeze challengers-test challengers-test-finalize challengers-test-audit challengers-test-lock challengers-test-report
export PYTHONUNBUFFERED := 1  # show progress lines at once when piped to tee
V := /tmp/atlas_verify
RUN_ID ?= f
final_seed_name = $(if $(filter f,$(RUN_ID)),f$(1),$(RUN_ID)_$(1))
FINAL_SEED_ID = $(call final_seed_name,$(SEED))
FINAL_COMPARE = $(if $(filter f,$(RUN_ID)),final_compare,final_compare_$(RUN_ID))
FINAL_SUMMARY = $(if $(filter f,$(RUN_ID)),final_summary,final_summary_$(RUN_ID))
FINAL_FREEZE_FILE = $(if $(filter f,$(RUN_ID)),data/results/dev_final_summary.json,)
FINAL_SEED_FILES = $(foreach s,0 1 2,data/train/triplets_$(call final_seed_name,$(s)).csv models/enc_$(call final_seed_name,$(s)) data/results/dev_scores_enc_$(call final_seed_name,$(s)).csv data/results/dev_scores_$(call final_seed_name,$(s))w25_norm.csv)

install:
	pip install -e ".[dev,serve,analysis]"
install-encoder:  # training and local scoring of the encoder and the Qwen judge
	pip install -e ".[dev,encoder]"
install-challengers:  # local reporting, Modal runner, encoder training, and Qwen LoRA tooling
	pip install -e ".[dev,serve,encoder,judge-train]"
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
# Default names are frozen; use `make final RUN_ID=repro1` for a separate reproducible run.
final-seed:
	@for path in $(FINAL_FREEZE_FILE) data/train/triplets_$(FINAL_SEED_ID).csv models/enc_$(FINAL_SEED_ID) data/results/dev_scores_enc_$(FINAL_SEED_ID).csv data/results/dev_scores_$(FINAL_SEED_ID)w25_norm.csv; do \
		if [ -n "$$path" ] && [ -e "$$path" ]; then echo "refusing to overwrite frozen/existing output: $$path"; exit 1; fi; \
	done
	python scripts/make_train_pairs.py --seed $(SEED) --mine-from models/encoder_v1 --weak-boost 3 --stack 0.3 --name triplets_$(FINAL_SEED_ID)
	python scripts/train_encoder.py --triplets data/train/triplets_$(FINAL_SEED_ID).csv --seed $(SEED) --batch 32 --half --out models/enc_$(FINAL_SEED_ID)
	python scripts/score_systems.py --tag dev --systems "" --encoder models/enc_$(FINAL_SEED_ID) --encoder-name enc_$(FINAL_SEED_ID)
	python scripts/score_fusion.py --encoder models/enc_$(FINAL_SEED_ID) --weights 0,0.25 --name $(FINAL_SEED_ID) --check-against enc_$(FINAL_SEED_ID)_norm
final:
	@for path in $(FINAL_FREEZE_FILE) $(FINAL_SEED_FILES) data/results/dev_$(FINAL_COMPARE).json data/results/dev_$(FINAL_SUMMARY).json; do \
		if [ -n "$$path" ] && [ -e "$$path" ]; then echo "refusing to overwrite frozen/existing output: $$path"; exit 1; fi; \
	done
	$(MAKE) final-seed SEED=0
	$(MAKE) final-seed SEED=1
	$(MAKE) final-seed SEED=2
	python scripts/compare_arms.py --baseline encoder_norm --arms $(call final_seed_name,0)w25_norm,$(call final_seed_name,1)w25_norm,$(call final_seed_name,2)w25_norm --panel-labels data/audit/dev_panel_labels.csv --out-name $(FINAL_COMPARE)
	python scripts/seed_summary.py --compare-name $(FINAL_COMPARE) --models models/enc_$(call final_seed_name,0),models/enc_$(call final_seed_name,1),models/enc_$(call final_seed_name,2) --out-name $(FINAL_SUMMARY)

# Exploratory new-model comparison. This single Modal submission only runs dev scoring and training.
challengers-dev:
	gzip -cf data/raw/treasury/sdn_enhanced.xml > /tmp/atlas_sdn_enhanced.xml.gz
	modal run scripts/modal_model_challengers.py $(if $(CALL_ID),--call-id $(CALL_ID),)
# Regenerate metrics from saved scores; this target does not train or score a model.
challengers-report:
	python scripts/report_model_challengers.py

# One separately authorized supplemental test pass. Freeze first; never write original Gate 3 files.
challengers-test-freeze:
	python scripts/supplemental_freeze.py
challengers-test:
	python scripts/supplemental_freeze.py --check
	gzip -cf data/raw/treasury/sdn_enhanced.xml > /tmp/atlas_sdn_enhanced.xml.gz
	modal run scripts/modal_supplemental_challengers.py $(if $(CALL_ID),--call-id $(CALL_ID),)
challengers-test-finalize:
	python scripts/make_supplemental_audit.py finalize
challengers-test-audit:
	python scripts/make_supplemental_audit.py audit
challengers-test-lock:
	python scripts/lock_supplemental_audit.py
challengers-test-report:
	python scripts/report_supplemental_challengers.py
