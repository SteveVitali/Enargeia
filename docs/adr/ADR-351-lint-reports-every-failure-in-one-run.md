# ADR-351: `make lint` is twelve steps, and CI reports every one that fails

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A (164), change to the build tooling on the coordinator's order
- **Requirement ids:** none
- **Amends:** ADR-322 and ADR-329 (the part `records`). They stay as written.

## Context

The build host rarely has the free memory that its rule asks for before a check, so hosted CI is the first lint run of a ticket. `make lint` was one recipe of twelve commands and stopped at the first that failed. On this ticket two CI runs in a row stopped at one Ruff line each, and nobody learned what the format check, mypy or the checks after them would have said. Each hidden failure costs another run.

## Decision

1. Each of the twelve commands is a target of its own (`lint-ruff`, `lint-format`, `lint-mypy`, `lint-wire`, `lint-frontend`, `lint-prettier`, and six `lint-review-*`), listed in `LINT_STEPS`. `lint` depends on all of them, in the old order. The commands are unchanged.
2. The CI part `records` calls `make -k lint test-unit test-review`. With `-k`, make goes on after a step that failed, and still ends with an error, so the part fails as before.
3. `make lint` at a terminal keeps its meaning: it stops at the first failure. `make -k lint` shows them all.
4. The steps run one after another, since nothing passes `-j`.
5. `tests/harness/test_harness_config.py` has the list of the steps with the command of each, and fails if one is taken away, changed, or made unable to fail.

## Consequences

- One run of `records` names every step that fails. It takes longer when one does, up to its full time.
- One step can be run alone: `make lint-mypy`.
- A new check is two lines in the Makefile and one in the test.
- **Not covered:** the build-memory validator comes in steps of the workflow after this one, and is still skipped when this one fails.

## Alternatives considered

- **`-k` in the Makefile for everybody**: changes what `make lint` does at a terminal.
- **A step of the workflow for each command**: the workflow and the Makefile would each hold the list.
- **A CI part for each command**: each would pay for its own setup.

## Revisit trigger

The validator's result is hidden by a lint failure and costs a run, or `records` comes near its limit of 30 minutes.
