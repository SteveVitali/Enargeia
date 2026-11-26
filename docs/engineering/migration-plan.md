# Migration plan: from ticket-named packages to the domain layout

Proposed by CODEORG01 (2026-11-26; repaired the same day after the independent review, ADR-070, and after its recheck, ADR-071); each step is a corrective ticket with its own contract
(installed as `docs/tickets/115f…115r`; installation plan in
`docs/build/planning/v09/code-organization/corrective/proposed-integration.md`), fresh implementation and independent
review. Order, consumers and compatibility decisions are fixed here; contracts consume them. The
exact rows are in [review/module-map.json](review/module-map.json); decisions in
[ADR-069](../adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md) and
[ADR-070](../adr/ADR-070-layout-repairs-synthetic-exception-names-and-landing-checks.md) and
[ADR-071](../adr/ADR-071-recheck-fixes-exception-names-identity-store-and-landing-gates.md).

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

Repaired 2026-11-26 after the independent review (ADR-070 §7): five tickets are split at coherent
seams so each fits one fresh run; unsplit tickets keep their numbers. After the recheck, CODEORG10
is split the same way (ADR-071 §3).

```
CODEORG02 test support + guardrails (+ review checker in make lint/CI)
  -> CODEORG03A codec package -> CODEORG03B codec tests by behaviour
  -> CODEORG04 database moves -> CODEORG05A shared migration modules -> CODEORG05B PG test support
  -> CODEORG06 security + control -> CODEORG07 identity by flow
  -> CODEORG08 use policy (+ engine/foundation removed)
  -> CODEORG09 schemas -> CODEORG10A review journey + contract cases (+ engine/semantics removed)
  -> CODEORG10B corpus + generation inputs (+ engine/data removed)
  -> CODEORG11A schema test readability -> CODEORG11B synthetic test readability
  -> CODEORG12A workbench package -> CODEORG12B workbench tests by behaviour
  -> CODEORG13A frontend modules + test layout -> CODEORG13B client unit tests by behaviour
  -> CODEORG14 browser tests
  -> ADMIN01A2
```

The chain is linear (stacked PRs). Hard prerequisites: 03A before 09/10 (shared JSON pointer and
pinned loader); 04 before 05A and 06 (isolation leaves security first); 06 before 08 (control
witness) and 07; 09 before 10A before 10B before 11A/11B; 12A before 13A before 14 (browser server path). 02
first because every later ticket uses `tests/support`, the dependency-rules test and the review
checker in the gates. `check_review.py map` simulates every ticket's ideal landing in this order;
`check_review.py landed --ticket <ID>` checks the real landing at the ticket's own head.

What the simulation proves, and what it does not: it is a textual model of an *ideal* landing (rows
applied, consumers renamed by text substitution, `absent` patterns overwritten by their `ideal`
text, `present` guards retargeted to theirs). `map` shows that each ticket's `landed` check passes
on that model and fails on the reviewed tree and before the ticket; the self-test
(`test_check_review.py`) leaves every change row of every ticket unlanded in turn and shows that
`landed` (or `map`, for a merge row) names it. It does not prove a real landing complete: `landed`
checks only what the rows name (paths moved, created or deleted, symbols bound, patterns absent,
retargeted guards present, no old name or path left). Behaviour, test intent and everything else
stay with each ticket's acceptance criteria, its suites and its independent review (ADR-071 §2,
ADR-072).

| Ticket | Moves / changes | Findings | Consumers that must change in the same ticket |
|---|---|---|---|
| CODEORG02 | `tests/support/` package (paths, postgres types, Django test config, codec guard); `tests/architecture/` (dependency rules with layer table and the empty synthetic-exception table, codec sole-owner guard, library-only entry points); harness tests into `tests/harness/`; pg-marker hook and `_offline` suffixes dropped; `prettier --check`, mypy on `tools/` and `tests/support/`, and the review checker (`inventory`, `map`, its self-test) in `make lint`/`make test`/CI; `engine/__init__.py` overview; `docs/README.md` start-here section | FOUNDATION-TESTS-03, -04, -06, -12, -19, -20; APP-08 (docs/README), APP-21, -22; APP-TESTS-06, -07, -16, -17 | every `parents[4]` test file; fund02 test modules importing `test_ownership`; fund03 and admin conftests; Makefile, pyproject, CI (`fetch-depth: 0`), `anonymous_volume.py`, `test_pg_teardown.py` |
| CODEORG03A | `fund02` → `engine/codec`; `json_pointer` (from data00j0, all consumers' results and exception types preserved) and `pinned` (from conformance) become the single owners; data00f1/sem00f/admin adopt them; codec tests moved as is | FOUNDATION-SRC-01 (codec), -14, -21; APP-02; FOUNDATION-TESTS-01 (codec); APP-TESTS-22 | all engine importers of fund02 (data, semantics, admin, fund04), codec guard allowlist, tests/engine/foundation/fund02 → tests/engine/codec |
| CODEORG03B | round-named codec tests regrouped by behaviour | FOUNDATION-SRC-34; FOUNDATION-TESTS-02 (codec), -08, -13, -16, -17, -21 | codec tests only |
| CODEORG04 | fund01_1, fund01_2, fund02_1, amend01, fund03/isolation → `engine/database/{core_contract,storage,isolation.py,row_security}`; SQL renamed; `artifact_path` re-pinned (historical literals kept as `retained_references`); lock key to `migration.py` with a permanent value test; `completion_owner` wording; fixture renames `j1_db`→`core_contract_db`, `amended_db`→`row_security_db`; test-only applier to tests/support | FOUNDATION-SRC-01 (db), -02, -04, -05 (db), -10, -21, -22, -25; FOUNDATION-TESTS-01 (db), -11, -18; APP-TESTS-07 (SQL paths) | tests/conftest.py fixtures, every database test, `fund04/test_schemas.py` and `data00j0/test_sources.py` SQL paths, codec guard allowlist, AGENTS commands |
| CODEORG05A | shared `migration.py` runner/report/errors, `definition.py`, `hygiene.py`, one pinned-SQL verifier, single constants | FOUNDATION-SRC-02, -03, -05, -15 (db constants), -23, -24, -25, -26; FOUNDATION-TESTS-07 (db seams) | database package internals and their fault-injection tests |
| CODEORG05B | one contract-row builder; `role_conn`; public harness methods; fixture names by shape (`absent` rows: no `Seed` builder, private harness attribute or `SET ROLE` narrowing left under `tests/engine/`) | FOUNDATION-TESTS-05, -09, -10, -14, -17, -18 | database tests and test support only |
| CODEORG06 | fund03 → `engine/security` (identity moved whole); light package root; `engine/control.py`; `middleware.py`, `limits.py`, `permissions.py`, `tokens.py`, `service_credentials.py`; identity-only admin tests to security tests; threat-coverage markers; child-process no-Django test | FOUNDATION-SRC-01 (security), -05, -07, -09, -11, -21, -22, -27, -28, -29, -32; FOUNDATION-TESTS-08, -15, -21; APP-TESTS-03 | fund04 evaluate import, admin01a1 imports and settings dotted middleware, security test conftest dotted middleware, database isolation import of `Decision` |
| CODEORG07 | `engine/security/identity.py` → `identity/` package split by flow behind one Django-free store interface (`authority.py` façade, lazy package root, ADR-071 §4); inspection seam for tests; identity tests regrouped, no test-to-test imports under `tests/engine/security/` | FOUNDATION-SRC-06, -30, -34; FOUNDATION-TESTS-02 (repair01d), -07, -17 | identity tests; `_mint`/`_Credential` patch targets in workbench tests |
| CODEORG08 | fund04 → `engine/use_policy`; `gate.py`, `registry_records.py`, `vocabulary.py`, `RecordVersion`; frozen tables; lazy pinned JSON; `engine/foundation` removed | FOUNDATION-SRC-01 (policy), -08, -11, -12, -13, -16, -18, -19, -20, -21, -22; FOUNDATION-TESTS-01, -10, -13, -16; APP-TESTS-03 (World builder) | data00f0 differential test imports, tests/engine/foundation/fund04 → tests/engine/use_policy |
| CODEORG09 | data00j0 + data00f0 validator/registry/sources → `engine/schemas`; one registry and selection table; `engine/checkout.py`; one D201 digest constant (owner `engine.codec.conformance`); data00f0 `__init__` stops re-exporting validator symbols | APP-01 (schemas), -02, -03, -04, -05, -09, -11, -12, -20, -24; FOUNDATION-SRC-15 (D201 constant), -21; APP-TESTS-04 | data00f0 case harness and data00f1 imports, admin account forms import, `engine.database.storage` D201 constant, tests of data00j0/data00f0 validator |
| CODEORG10A | sem00f and the data00f0 case harness → `engine/synthetic/{review_journey,contract_cases}`; `engine/synthetic` package root; `engine/semantics` and `engine/data/data00f0` removed; anti-forgery invariant stated in the `contract_cases/conformance.py` docstring (APP-25) | APP-01 (synthetic), -02, -03, -05, -09, -10, -20, -25; FOUNDATION-SRC-21; APP-TESTS-04 | tests of sem00f and the data00f0 adapter, data00f1's `sem00f`/`data00f0` imports, codec guard, closure guards; the data00f1 tests `conftest.py`, `test_ownership.py` (guard retargeted, ADR-072 `present` row), `test_review.py` and the schemas tests `test_consumers.py` (guard retargeted), `test_e1_repairs.py` (`sem00f_import_violations` retargeted), `test_companion.py`, `test_validator.py` |
| CODEORG10B | data00f1 → `engine/synthetic/corpus` (with the generation inputs); `engine/data` removed (APP-27); anti-forgery invariant stated in the `corpus/factory.py` docstring (APP-25) | APP-01 (synthetic), -02, -03, -05, -09, -10, -11, -20, -23, -25, -27; FOUNDATION-SRC-21; APP-TESTS-04 | tests of data00f1, codec guard, ownership guards, `tests/engine/synthetic/test_checkout.py` corpus cases |
| CODEORG11A | round-named schema tests (and the validator parts of the contract-case round files) regrouped; `tests/engine/schemas/support.py` | APP-TESTS-01, -02, -03, -04, -05, -14, -15, -19, -20 (schemas) | tests only |
| CODEORG11B | round-named synthetic tests regrouped; `tests/engine/synthetic/support.py` | APP-TESTS-01, -02, -04, -05, -14, -15, -18, -19, -20 (synthetic) | tests only |
| CODEORG12A | admin01a1 → `engine/workbench`; `views/`, per-page templates, `registration.py`, account operations by id, copy without ticket IDs; browser server → `tests/support/workbench_server.py` | FOUNDATION-SRC-11, -21; APP-01 (workbench), -05 (adopt), -06, -14, -15, -16, -17, -19 (template copy), -21 (port), -23, -26; APP-TESTS-04, -07 (oracle loading), -08 (move) | Makefile `workbench`, `tools/generate_workbench_wire.py` import, `shell.spec.ts` server path, browser server env, settings strings |
| CODEORG12B | workbench tests regrouped by behaviour with `support.py`; `test_mount.py` and `test_reader.py` dissolved; no test-to-test imports | APP-TESTS-01, -02, -05, -14, -15, -20 (workbench) | tests only |
| CODEORG13A | `client.ts` → `api/` + `polling/`; `index.tsx` → `shell/`; UI copy without ticket IDs; frontend tests → `unit/` and `browser/` (+ `browser/support/`); recursive discovery with non-zero guards; floating-promise lint | APP-07, -18 (naming), -19 (client copy), -28; APP-TESTS-12, -16 (lint) | `package.json` scripts, `playwright.config.ts`, `tsconfig.json`, `eslint.config.js`, Makefile prettier paths |
| CODEORG13B | `client.test.ts` split by behaviour over `client-fakes.ts` | APP-TESTS-01 (frontend), -05, -11, -14, -15, -19, -21 | unit tests only |
| CODEORG14 | `shell.spec.ts` split by feature with a signed-in-owner fixture; browser support modules (registration, CDP, response body); typed server protocol; D-REPAIR01D-2 hardening incl. the streamed byte-count cross-check | APP-TESTS-08 (protocol), -09, -10, -13, -18 (support spec), -21; INT-02 | browser specs and support only (plus the server's protocol enum and `Content-Length`) |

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
| Test fixture names (`j1_db`→`core_contract_db`, `amended_db`→`row_security_db`, …) | renamed in one step with every consumer and AGENTS |
| User-visible copy naming tickets | replaced in CODEORG12A/13A with the exact strings listed in their contracts |
| ADRs 001–068, executed contracts, run ledgers | unchanged; dated notes point to module-map.json |
