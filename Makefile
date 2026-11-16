# One obvious entrypoint per task; CI runs the same targets. See AGENTS.md "Engineering commands".
.PHONY: setup lint format test test-offline check

# Every `uv run` fails instead of silently re-locking when pyproject.toml and uv.lock disagree.
export UV_LOCKED := 1

setup:  ## install the locked toolchain into .venv
	uv sync --locked

lint:  ## ruff lint + format check + mypy (strict, engine/)
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

format:  ## apply ruff fixes and formatting
	uv run ruff check --fix .
	uv run ruff format .

test:  ## all tests; PostgreSQL tests need Docker or ENARGEIA_TEST_PG_DSN (never skipped)
	uv run pytest

test-offline:  ## only tests that need no database
	uv run pytest -m "not pg"

check: lint test
