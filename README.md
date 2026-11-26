# Enargeia

Canonical knowledge engine; U.S.-first, starting in NYC. The v0.9.1 build is in progress: a Python
engine (`engine/`) with PostgreSQL schemas, security, use-policy, codec and schema-validation
packages, and an engineering workbench (Django back end, React front end in `frontend/`).

## Quickstart

```sh
make setup        # locked Python (uv) and npm environments, headless Chromium (Node from .node-version)
make lint         # ruff, ruff format, mypy strict, wire check, tsc + eslint, prettier, review checker
make test         # pytest incl. PostgreSQL (Docker; never skipped), frontend unit and browser suites
make workbench    # the workbench at http://localhost:8000 (ENARGEIA_WORKBENCH_PORT to change)
```

## Code map and conventions

- [Architecture and code map](docs/engineering/architecture.md): where each responsibility lives, the
  dependency rules and the entry points. It shows the current layout and the reviewed target layout
  that the code-organization tickets are moving to.
- [Engineering conventions](docs/engineering/conventions.md): naming, modules, public APIs, errors,
  tests, frontend and generated files.
- [Code-organization review](docs/engineering/code-organization-review.md) and
  [migration plan](docs/engineering/migration-plan.md).

## Design and build records

- [Design](docs/2_canonical_design_spec_v0.9.1.md)
- [Reviewed handoff](docs/build/planning/v09/HANDOFF.md)
- [Build plan](docs/tickets/00_MANIFEST.md) and live state in [docs/build/LEDGER.md](docs/build/LEDGER.md)

Agents follow [AGENTS.md](AGENTS.md). Source, human and runtime gates remain binding.
