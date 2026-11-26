# Migration plan: from ticket-named packages to the domain layout

Proposed by CODEORG01 (2026-11-26); each step is a corrective ticket with its own contract
(`docs/build/planning/v09/code-organization/corrective/`), fresh implementation and independent
review. Order, consumers and compatibility decisions are fixed here; contracts consume them. The
exact rows are in [review/module-map.json](review/module-map.json); decisions in
[ADR-069](../adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md).

## Principles

1. **Atomic per responsibility.** A ticket moves a package together with every consumer: imports,
   relative imports, dotted strings (Django settings/URLconf/middleware, `python -m`, subprocess
   child code), package resources, test directories, fixtures, Makefile/CI/tool references,
   AGENTS.md (dated note) and architecture.md. No "rename now, repair later" state; no alias tree.
2. **Behaviour is preserved, and proven preserved.** Every ticket keeps all original tests' intent,
   byte pins, digests, wire/database identities and single-object identities. Test edits are limited
   to import paths, fixture names, file locations and the explicitly listed changes in its contract.
3. **Rollback is an ordinary `git revert`** of the ticket's commits; no data migration, persisted
   state or external system depends on module paths (installers persist no evidence; ADR-069).
4. **Support modes do not change.** Wheel-owned stays wheel-owned (proven outside the checkout);
   checkout-only stays checkout-only (proven from the checkout layout).

## Order

```
CODEORG02 test support + guardrails
  -> CODEORG03 codec
  -> CODEORG04 database moves  -> CODEORG05 database internals + PG test support
  -> CODEORG06 security + control -> CODEORG07 identity by flow
  -> CODEORG08 use policy
  -> CODEORG09 schemas -> CODEORG10 synthetic -> CODEORG11 schema/synthetic test readability
  -> CODEORG12 workbench -> CODEORG13 frontend client + unit tests -> CODEORG14 browser tests
  -> ADMIN01A2
```

The chain is linear (stacked PRs). Hard prerequisites: 03 before 09/10 (shared JSON pointer and
pinned loader); 04 before 05 and 06 (isolation leaves security first); 06 before 08 (control
witness) and 07; 09 before 10 before 11; 12 before 13 before 14 (browser server path). 02 first
because every later ticket uses `tests/support` and the dependency-rules test.

| Ticket | Moves / changes | Findings | Consumers that must change in the same ticket |
|---|---|---|---|
| CODEORG02 | `tests/support/` package (paths, postgres types, Django test config); `tests/architecture/` (dependency rules with layer table, codec sole-owner guard and allowlist table, library-only entry points); harness tests into `tests/harness/`; pg-marker hook; `prettier --check` in lint; mypy on `tools/` and `tests/support/`; `engine/__init__.py` overview | FOUNDATION-TESTS-03, -04 (support), -06, -12, -19, -20; APP-21 (lint/mypy), APP-22; APP-TESTS-06 (rule), -07 (lookup helper), -16, -17 | every `parents[4]` test file; fund02 test modules importing `test_ownership`; fund03 and admin conftests; Makefile, pyproject, CI (`tests/conftest.py` digest test path), `anonymous_volume.py`, `test_pg_teardown.py` |
| CODEORG03 | `fund02` → `engine/codec`; `json_pointer` (from data00j0) and `pinned` (from conformance) become the single owners; data00f1/sem00f/admin adopt them | FOUNDATION-SRC-01 (codec), -14, -34; APP-02; FOUNDATION-TESTS-02 (codec), -08 (codec part), -13, -16, -17, -21; APP-TESTS-22 | all engine importers of fund02 (data, semantics, admin, fund04), codec guard allowlist, tests/engine/foundation/fund02 → tests/engine/codec |
| CODEORG04 | fund01_1, fund01_2, fund02_1, amend01, fund03/isolation → `engine/database/...`; SQL renamed; `artifact_path` re-pinned; lock key to `migration.py`; fixture renames `j1_db`→`core_schema_db`, `amended_db`→`row_security_db`; test-only applier to tests/support | FOUNDATION-SRC-01 (db), -02, -04, -05 (db), -10, -22, -25 (sql_script, inventory); FOUNDATION-TESTS-01 (db), -11, -18 | tests/conftest.py fixtures, every database test, `fund04/test_schemas.py` and `data00j0/test_sources.py` SQL paths, codec guard allowlist, AGENTS commands |
| CODEORG05 | shared `migration.py` runner/report/errors, `definition.py`, `hygiene.py`, one pinned-SQL verifier; one contract-row builder; `role_conn`; public harness methods | FOUNDATION-SRC-03, -15 (db), -23, -24, -25, -26; FOUNDATION-TESTS-05, -07 (db seams), -09, -10, -14, -17, -18 | database package internals and database tests only |
| CODEORG06 | fund03 → `engine/security`; `engine/control.py`; `middleware.py`, `limits.py`, `permissions.py`, `tokens.py`, `service_credentials.py`; identity-only admin tests to security tests; threat-coverage markers | FOUNDATION-SRC-01 (security), -05, -07, -09, -11, -22, -27, -28, -29, -32; FOUNDATION-TESTS-08, -15, -21; APP-TESTS-03 | fund04 evaluate import, admin01a1 imports and settings dotted middleware, security test conftest dotted middleware, database isolation import of `Decision` |
| CODEORG07 | `engine/security/identity.py` → `identity/` package split by flow; inspection seam for tests; identity tests regrouped | FOUNDATION-SRC-06, -30; FOUNDATION-TESTS-02 (repair01d), -07, -17 | identity tests; `_mint`/`_Credential` patch targets in workbench tests |
| CODEORG08 | fund04 → `engine/use_policy`; `gate.py`, `registry_records.py`, `vocabulary.py`, `RecordVersion`; frozen tables; lazy pinned JSON | FOUNDATION-SRC-01 (policy), -08, -12, -13, -16, -18, -19, -20; FOUNDATION-TESTS-10, -13, -16; APP-TESTS-03 (World builder) | data00f0 differential test imports, tests/engine/foundation/fund04 → tests/engine/use_policy |
| CODEORG09 | data00j0 + data00f0 validator/registry/sources → `engine/schemas`; one registry and selection table; `engine/checkout.py` | APP-01 (schemas), -03 (reset seams), -04, -05, -09, -11, -12, -20, -24, -27; FOUNDATION-SRC-15 (schemas) | data00f0 case harness and data00f1 imports, admin account forms import, tests of data00j0/data00f0 validator |
| CODEORG10 | sem00f, data00f1, data00f0 case harness → `engine/synthetic/...` | APP-01 (synthetic), -03, -05 (adopt), -09, -10, -11, -20, -23 | tests of sem00f/data00f1/data00f0 adapter, codec guard, closure/ownership guards |
| CODEORG11 | regroup round-named schema/synthetic tests; support modules; no test-to-test imports | APP-TESTS-01, -02, -05, -14, -15, -18, -19, -20 (data) | tests only |
| CODEORG12 | admin01a1 → `engine/workbench`; `views/`, per-page templates, `registration.py`, account operations by id; browser server → `tests/support/workbench_server.py`; admin tests regrouped | APP-01 (workbench), -05 (adopt), -06, -14, -15, -16, -17, -19 (server copy), -21 (port), -23, -26; APP-TESTS-01/-02/-05 (admin), -07 (oracle loading), -08 (move) | Makefile `workbench`, `tools/generate_workbench_wire.py` import, `shell.spec.ts` server path, browser server env, settings strings |
| CODEORG13 | `client.ts` → `api/` + `polling/`; `index.tsx` → `shell/`; frontend tests → `unit/` and `browser/`; client fakes; recursive discovery with non-zero guards; floating-promise lint; UI copy without ticket IDs | APP-07, -18 (naming), -19, -28; APP-TESTS-01 (frontend), -05, -11, -12, -16 (lint), -19, -21 | `package.json` scripts, `playwright.config.ts`, `tsconfig.json`, `eslint.config.js`, Makefile prettier paths |
| CODEORG14 | `shell.spec.ts` split by feature with a signed-in-owner fixture; browser support modules (registration, CDP, response body); typed server protocol; D-REPAIR01D-2 hardening | APP-TESTS-08 (protocol), -09, -10, -13, -18 (support spec), -21; INT-02 | browser specs and support only (plus the server's protocol enum) |

## Verification each ticket runs (before and after)

Run in an owned worktree with its own environment
(`export UV_PROJECT_ENVIRONMENT=<worktree>/.venv`, Node from `.node-version`), disk above 5 GB:

1. **Before the change** (record outputs): `make lint`; `make test` (no PG skips); `make test-pg-teardown`
   when the harness or paths change; `python docs/engineering/review/check_review.py map` (PASS at
   the reviewed commit); the collected test inventory
   `uv run pytest --collect-only -q | sort > before.txt` and `npm --prefix frontend run test:unit`
   counts; pinned-digest table (`shasum -a 256` of every resource the ticket moves).
2. **After the change**: the same suites green; `python docs/engineering/review/check_review.py landed
   --ticket <ID> --rev HEAD` PASS (old paths gone, targets present, nothing names a moved module or
   path outside history); collected tests equal before, except the renames listed in the contract
   (a reviewed old→new test-id map, no lost test); resource digests equal; generated
   `wire.generated.ts` byte-equal (`make lint` runs `--check`).
3. **Support modes**: for wheel-owned packages, `uv build --wheel`, install with `--no-deps` into a
   fresh venv outside the checkout, expose the locked dependencies, and run the renamed equivalent of
   `docs/engineering/review/probe_support.py` with `python -I` from outside the checkout; for
   checkout-only entry points, run them from the checkout (`make workbench` start-up, browser suite).
4. **Guards still bite**: every import-ban, sole-owner, closure or ownership guard touched by the move
   is shown to fail on a seeded violation in a scratch copy (removal-sensitive control), then pass.
5. **Patch targets still intercept**: each monkeypatch target the contract lists is moved and shown
   to intercept (a fail-before control).
6. **Editable-import identity**: from the original checkout with `UV_PROJECT_ENVIRONMENT` unset,
   `uv run --frozen python -c "import engine; print(engine.__file__)"` prints the original
   checkout's `engine/__init__.py`.
7. **CI** on the actual pushed SHA (`ci-boundary.sh --pr <n> --stack`), compared with the provider
   head and the workflow run's `headSha`.

## Compatibility decisions

| Identity | Decision |
|---|---|
| Python import paths | change; no aliases (ADR-069 §7). Historical `docs/build/**` scripts that import old paths are records, not entry points. |
| `artifact_path` in base/tail/storage artifact identities | re-pinned to the new path; content digests unchanged; old evidence refused by the existing verifier (ADR-069 §5) |
| `MIGRATION_LOCK_KEY` | preimage bytes unchanged (ADR-069 §6) |
| SQL/JSON resource file names | renamed (`core_base.sql`, `core_tail.sql`, `engine_storage.sql`, `record_schemas.json`); bytes unchanged |
| `SqlArtifactIdentity.name` values (`platform_overlay`, `d201_schema`) | unchanged (they appear in evidence and messages) |
| Selection provenance values `DATA00J0`/`DATA00F0`, `FIXTURE_BODY_OWNER` values | unchanged; fields renamed to say they are provenance |
| Django settings names (`ENARGEIA_ROUTE_TABLE`, …), session keys, salts, cookie, route paths | unchanged |
| `tools/generate_workbench_wire.py` path | unchanged (the generated header names it) |
| Test fixture names (`j1_db`, `amended_db`, …) | renamed in one step with every consumer and AGENTS |
| User-visible copy naming tickets | replaced in CODEORG12/13 with the exact strings listed in their contracts |
| ADRs 001–068, executed contracts, run ledgers | unchanged; dated notes point to module-map.json |
