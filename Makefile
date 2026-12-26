.PHONY: check full

PYTHON ?= python

# Lint, types and every test.
check:
	$(PYTHON) -m ruff check src tests
	$(PYTHON) -m ruff format --check src tests
	$(PYTHON) -m mypy
	$(PYTHON) -m pytest -q --cov --cov-fail-under=95

# The wheel as a product installs it: without AI, it needs nothing but Python.
full: check
	$(PYTHON) scripts/check_wheel.py
