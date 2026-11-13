# Phase 3 entry points stay separate because the historical freeze hashes Makefile.
.PHONY: pairs-fetch pairs-screen pairs-components pairs-select pairs-overlap-audit \
	pairs-review pairs-stage1 pairs-review-check pairs-explore-split \
	pairs-explore-inputs pairs-explore-freeze pairs-explore-score \
	pairs-explore-report bf16-repeat-audit bf16-repeat-plan bf16-repeat-report \
	fp32-dev-compare fp32-repeat-plan fp32-repeat-score fp32-repeat-report \
	margin-diagnostic transformers-repeat-plan transformers-repeat-score \
	transformers-repeat-report

PAIRS = data/private/opensanctions_pairs_v1.json.gz

# Score-free gated source preparation. Run in order; each command refuses overwrite.
pairs-fetch:
	python -m scripts.phase3_opensanctions_fetch
pairs-screen:
	python -m scripts.phase3_opensanctions_pairs_screen --pairs $(PAIRS)
pairs-components:
	python -m scripts.phase3_opensanctions_components --pairs $(PAIRS)
pairs-select:
	python -m scripts.phase3_opensanctions_pairs_select --pairs $(PAIRS)
pairs-overlap-audit:
	python -m scripts.phase3_opensanctions_overlap_audit
pairs-review:
	python -m scripts.phase3_opensanctions_review --pairs $(PAIRS)
pairs-stage1:
	python -m scripts.phase3_opensanctions_stage1
pairs-review-check:
	python -m scripts.phase3_opensanctions_review_check
pairs-explore-split:
	python -m scripts.phase3_opensanctions_explore_split
pairs-explore-inputs:
	python -m scripts.phase3_opensanctions_explore_inputs
pairs-explore-freeze:
	python -m scripts.phase3_opensanctions_explore_freeze
# Paid gated-data upload. Run only after explicit approval of this exact Modal call.
pairs-explore-score:
	modal run scripts/modal_phase3_opensanctions_explore.py
pairs-explore-report:
	python -m scripts.phase3_opensanctions_explore_report

# Local dev repeat checks; the remote scorer requires its own explicit approval.
bf16-repeat-audit:
	python -m scripts.phase3_bf16_repeat_audit
bf16-repeat-plan:
	python -m scripts.phase3_bf16_repeat_plan
bf16-repeat-report:
	python -m scripts.phase3_bf16_repeat_report
fp32-dev-compare:
	python -m scripts.phase3_fp32_dev_compare
fp32-repeat-plan:
	python -m scripts.phase3_fp32_repeat_plan
# Paid dev-only upload. Submit only after this exact call is approved.
fp32-repeat-score:
	modal run scripts/modal_phase3_fp32_repeat.py
fp32-repeat-report:
	python -m scripts.phase3_fp32_repeat_report
margin-diagnostic:
	python -m scripts.phase3_margin_diagnostic
transformers-repeat-plan:
	python -m scripts.phase3_transformers_repeat_plan
# Paid dev-only L4 call; submit only after this exact upload is authorized.
transformers-repeat-score:
	modal run scripts/modal_phase3_transformers_repeat.py
transformers-repeat-report:
	python -m scripts.phase3_transformers_repeat_report
