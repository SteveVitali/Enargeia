"""The local harness and CI test the same pinned server and the same commands."""

from __future__ import annotations

import re
from pathlib import Path

from tests.support import postgres
from tests.support.paths import REPO_ROOT

IMAGE = re.compile(r"postgis/postgis:[\w.-]+@sha256:[0-9a-f]{64}")


def test_ci_service_uses_the_harness_image() -> None:
    harness = set(IMAGE.findall(Path(postgres.__file__).read_text()))
    ci = set(IMAGE.findall((REPO_ROOT / ".github/workflows/ci.yml").read_text()))
    assert len(harness) == 1
    assert harness == {postgres.PG_IMAGE}
    assert ci == harness


def _job(name: str) -> str:
    """The text of one job of the workflow."""
    jobs = (REPO_ROOT / ".github/workflows/ci.yml").read_text().split("\njobs:\n", 1)[1]
    return re.split(r"^  (?=\w+:$)", jobs, flags=re.M)[1:][
        re.findall(r"^  (\w+):$", jobs, flags=re.M).index(name)
    ]


def test_ci_runs_the_makefile_targets() -> None:
    """The parts of the run together are `make lint` and the whole of `make test`, each once."""
    part = _job("part")
    assert "run: make setup" in part
    assert part.count("run: make ${{ matrix.targets }}") == 1
    assert "ENARGEIA_TEST_PG_DSN" in part
    named = re.findall(r"^ +targets: ([^#\n]+)", part, flags=re.M)
    parts = [t for line in named for t in line.split() if t != "-k"]
    recipe = (REPO_ROOT / "Makefile").read_text().split("\ntest:", 1)[1].split("\n\n", 1)[0]
    lines = recipe.splitlines()[1:]
    whole = [line.removeprefix("\t$(MAKE) ") for line in lines]
    assert all(line.startswith("\t$(MAKE) ") for line in lines)
    assert sorted(parts) == sorted(["lint", *whole])


PRETTIER = "prettier --check build.ts src tests playwright.config.ts eslint.config.js"
# What `make lint` runs, in its order. A step that is taken away is taken away here as well.
LINT = {
    "lint-ruff": "uv run ruff check .",
    "lint-format": "uv run ruff format --check .",
    "lint-mypy": "uv run mypy",
    "lint-wire": "uv run python tools/generate_workbench_wire.py --check",
    "lint-frontend": "npm --prefix frontend run lint",
    "lint-prettier": f"cd frontend && npx --no-install {PRETTIER}",
    "lint-review-ruff": "uv run ruff check $(REVIEW)",
    "lint-review-format": "uv run ruff format --check $(REVIEW)",
    "lint-review-mypy": "uv run mypy --strict $(REVIEW)",
    "lint-review-inventory": "uv run python $(REVIEW)/check_review.py inventory",
    "lint-review-map": "uv run python $(REVIEW)/check_review.py map",
    "lint-review-live": "uv run python $(REVIEW)/check_review.py live",
}


def test_lint_is_every_step_and_ci_reports_each_that_fails() -> None:
    """Each step is a target with one command, so `make -k` goes on after one that failed and still
    fails itself (ADR-351). A `-` before a command or a `|| true` would let it pass."""
    makefile = (REPO_ROOT / "Makefile").read_text()
    (steps,) = re.findall(r"^LINT_STEPS := ((?:.*\\\n)*.*)$", makefile, flags=re.M)
    assert steps.replace("\\\n", " ").split() == list(LINT)
    assert "\n.PHONY: $(LINT_STEPS)\n" in makefile
    assert re.findall(r"^lint: (.*?) *(?:##.*)?$", makefile, flags=re.M) == ["$(LINT_STEPS)"]
    found = re.findall(r"^(lint-[\w-]+):\n((?:\t.*\n)+)", makefile, flags=re.M)
    assert dict(found) == {name: f"\t{command}\n" for name, command in LINT.items()}
    assert "            targets: -k lint test-unit test-review  #" in _job("part")
    assert not re.search(r"^\.(IGNORE|ONESHELL)|^MAKEFLAGS", makefile, flags=re.M)


def test_the_two_python_parts_are_the_whole_suite() -> None:
    """The second part is whatever the first one leaves out, so no test is in neither or in both."""
    makefile = (REPO_ROOT / "Makefile").read_text()
    first = re.findall(r"^PYTHON_PART_1 := ((?:.*\\\n)*.*)$", makefile, flags=re.M)
    assert len(first) == 1
    paths = first[0].replace("\\\n", " ").split()
    assert paths and len(set(paths)) == len(paths)
    assert all(re.fullmatch(r"tests(/\w+)+", p) and (REPO_ROOT / p).is_dir() for p in paths), paths
    assert "\n\tuv run pytest $(PYTHON_PART_1)\n" in makefile
    assert "\n\tuv run pytest $(addprefix --ignore=,$(PYTHON_PART_1))\n" in makefile


def test_check_passes_only_if_every_part_did() -> None:
    """One part's failure, time limit or skip fails `check`, which is what the merge gate reads."""
    part, check = _job("part"), _job("check")
    assert "fail-fast: false" in part
    assert "continue-on-error" not in part + check
    assert "needs: part\n    if: always()" in check
    assert 'run: test "${{ needs.part.result }}" = success' in check


def test_the_part_that_validates_the_records_runs() -> None:
    """A condition on a part that does not exist would skip its steps in silence."""
    part = _job("part")
    conditions = re.findall(r"if: (.+)", part)
    assert conditions == ["matrix.part == 'records'"] * 3
    assert part.count("- part: records\n") == 1
    assert "--range" in part


def test_every_action_is_pinned_by_commit() -> None:
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    uses = re.findall(r"uses:\s*(\S+)", workflow)
    assert uses
    assert all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses), uses


def test_each_pr_head_is_checked_once() -> None:
    """pull_request covers every branch; push is limited to main (ADR-004)."""
    workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()
    triggers = workflow.split("\non:\n", 1)[1].split("\n\n", 1)[0]
    assert triggers == "  pull_request:\n  push:\n    branches: [main]"
