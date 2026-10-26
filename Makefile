.PHONY: install lint format test check deploy smoke pairs
install:
	pip install -e ".[dev,serve]"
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
pairs:
	python scripts/make_pairs.py --n 200 --seed 0
