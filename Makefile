PYTHON ?= python3

.PHONY: install lint format test check deploy smoke
install:
	$(PYTHON) -m pip install -e ".[dev,serve]"
lint:
	$(PYTHON) -m ruff check .
format:
	$(PYTHON) -m ruff format .
test:
	$(PYTHON) -m pytest
check: lint
	$(PYTHON) -m ruff format --check .
	$(PYTHON) -m pytest
deploy:
	$(PYTHON) -m modal deploy src/atlas/serving/modal_app.py
smoke:
	$(PYTHON) scripts/smoke_test.py --url "$(ATLAS_URL)"
