# ADR-001: Python/uv toolchain, PostgreSQL 18 test harness and hosted CI

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND01.1
- **Requirement ids:** none (contributor only; operator decisions B3/B4)
- **Spec:** canonical v0.9.1 runtime selection (PostgreSQL 18, Python 3.13 services); J1 §7 candidate pins; G5 §4

## Context
FUND01.1 is the first code ticket. Later tickets (mostly a 256k-context worker) copy its layout,
harness and CI. The canonical spec selects PostgreSQL 18 and Python 3.13 and names candidate pins
(Python 3.13.18, psycopg 3.3.8) that are "not an executable verified full lock". The operator chose
hosted CI in this ticket (B3). The tests must run against a real PG18 without any shared or
production environment.

## Decision
- Python 3.13.18 (`.python-version`), project managed by `uv` 0.12.6 with a committed `uv.lock`;
  build backend hatchling 1.29.0. Runtime dependency `psycopg==3.3.8` (the spec's candidate pin);
  dev tools pinned exactly: psycopg-binary 3.3.8, pytest 9.2.0, ruff 0.17.5, mypy 2.4.1 (strict on
  `engine/` only). No Django or other framework until a ticket uses it.
- Layout `engine/<area>/<ticket_pkg>/` with tests mirrored under `tests/<area>/<ticket_pkg>/`
  (the planned anchors); pytest `--import-mode=importlib`, `--strict-markers`.
- PostgreSQL harness in `tests/conftest.py`: one server per session, either
  `ENARGEIA_TEST_PG_DSN` (CI service container) or a throwaway
  `postgis/postgis:18-3.6@sha256:4a43e3c3…89c4` container (index digest; image is linux/amd64 only,
  so local Apple-silicon runs use emulation) on a random loopback port, removed with
  `docker rm --force` at session end and started with `--rm`. Observed server:
  "PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) on x86_64-pc-linux-gnu". Throwaway databases and
  NOSUPERUSER NOBYPASSRLS roles come from `pg_cluster`; per-test connections roll back. A role
  connection sets its role at connection start (`-c role=...`), never by an in-transaction
  `SET ROLE` that a rollback would undo (silently restoring the superuser login and bypassing
  RLS), and `connect()` asserts `is_superuser = off`.
- Docker absent and no DSN: PostgreSQL tests **fail loudly**, never skip. The offline subset is an
  explicit choice (`make test-offline` = `pytest -m "not pg"`). A silent skip would let a green run
  claim database behaviour nobody executed.
- `Makefile` exports `UV_LOCKED=1` so `uv run` fails rather than re-locking. One command per task via `Makefile` (`setup`, `lint`, `test`, `test-offline`, `format`); CI runs
  the same targets.
- CI `.github/workflows/ci.yml`: one ubuntu-24.04 job on every push and pull request, actions
  pinned by commit SHA (checkout v7.0.1, setup-python v7.1.0 for the exact 3.13.18 interpreter, which
  uv 0.12.6 cannot download itself, setup-uv v10.3.3 with uv cache), PG18 service at the same
  digest, then the build-memory validator cloned from the public skills repo at
  `e981ec57d487a2c41d416672483b5a4df15b1233` in tree mode and history mode (PR: base..head;
  push: first-parent).

## Consequences
- Every later ticket gets real-PG18 tests for free and must keep `make lint` and `make test` green.
- The dev lock is a **test-environment lock only**. It is not the deployment lock/SBOM, licence or
  security qualification that G3/G5/G7 require before dependency installation for deployment; that
  stays with the runtime owners (RUNTIME.2 / OPS04) and HUMAN-H101 (see DEFERRALS D-FUND01.1-1).
- Push and pull_request both trigger, so a PR head is checked twice (accepted; cheap single job).
- Emulated amd64 PostgreSQL locally is slower than native; acceptable for current suite sizes.

## Alternatives considered
- Skip PG tests without Docker: rejected (silent false green).
- testcontainers-python: an extra dependency for what ~40 lines of subprocess code do.
- Plain `postgres:18` image (multi-arch): the operator named the PostGIS image, which later
  geospatial tickets need; one image avoids a second harness.
- pyright instead of mypy: either works; mypy is the common default and ships no Node runtime.

## Revisit trigger
A ticket needs Django/DuckDB/Node tooling, PostGIS publishes a native arm64 image, the runtime
owners freeze a deployment lock (align dev pins to it), or CI minutes become a constraint.
