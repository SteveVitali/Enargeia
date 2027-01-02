# One obvious entrypoint per task; CI runs the same targets. See AGENTS.md "Engineering commands".
.PHONY: setup lint format test test-python test-python-1 test-python-2 test-review test-unit test-offline check workbench workbench-build test-browser test-pg-teardown

# Every `uv run` fails instead of silently re-locking when pyproject.toml and uv.lock disagree.
export UV_LOCKED := 1

setup:  ## install the locked toolchain into .venv
	uv sync --locked
	cd frontend && npm ci --ignore-scripts --no-audit --no-fund
	cd frontend && npx --no-install playwright install --only-shell $(BROWSER_SYSTEM_DEPS) chromium

REVIEW := docs/engineering/review

lint:  ## ruff + format check + mypy (strict: engine/, tools/, tests/support/), Prettier, review checker (incl. live tree)
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run python tools/generate_workbench_wire.py --check
	npm --prefix frontend run lint
	cd frontend && npx --no-install prettier --check src tests playwright.config.ts eslint.config.js
	uv run ruff check $(REVIEW)
	uv run ruff format --check $(REVIEW)
	uv run mypy --strict $(REVIEW)
	uv run python $(REVIEW)/check_review.py inventory
	uv run python $(REVIEW)/check_review.py map
	uv run python $(REVIEW)/check_review.py live

format:  ## apply ruff fixes and formatting
	uv run ruff check --fix .
	uv run ruff format .
	cd frontend && npx --no-install prettier --write src tests playwright.config.ts eslint.config.js

test:  ## all tests; PostgreSQL tests need Docker or ENARGEIA_TEST_PG_DSN (never skipped)
	$(MAKE) test-python-1
	$(MAKE) test-python-2
	$(MAKE) test-review
	$(MAKE) test-unit
	$(MAKE) test-browser

# About half of the suite's time (ADR-329). The second part is everything else under tests/, so a
# new directory is always in exactly one of the two.
PYTHON_PART_1 := tests/engine/workbench tests/engine/synthetic tests/engine/current_control \
	tests/engine/canonical_commits tests/engine/use_policy

test-python: test-python-1 test-python-2  ## the Python suite, PostgreSQL tests included

test-python-1:  ## the directories of PYTHON_PART_1
	uv run pytest $(PYTHON_PART_1)

test-python-2:  ## every other Python test
	uv run pytest $(addprefix --ignore=,$(PYTHON_PART_1))

test-review:  ## the self-test of the review checker
	uv run pytest $(REVIEW)/test_check_review.py

test-unit:  ## the frontend unit tests
	npm --prefix frontend run test:unit

test-offline:  ## only tests that need no database
	uv run pytest -m "not pg"

check: lint test

workbench-build:
	npm --prefix frontend run build

workbench: workbench-build
	uv run python -m engine.workbench

test-browser: workbench-build
	npm --prefix frontend run test:browser

test-pg-teardown:
	uv run python tests/harness/anonymous_volume.py
