# Code organization and engineering quality review (CODEORG01)

- **Reviewed commit:** `df428f29583c075f5b3bff5eb41922e0d49becb0` (product code identical to the
  slice-audit commit `ffbaf5a6`: `git diff ffbaf5a6 df428f29 -- engine tests tools frontend Makefile
  pyproject.toml .github` is empty).
- **Scope:** operator directive B45 (`docs/build/planning/v09/code-organization/directive.md`); ticket
  `docs/tickets/115c_CODEORG01__code-organization-readability-and-engineering-quality-review.md`.
- **Status:** findings, target and plan are **proposed**. No product code has changed. Nineteen
  corrective tickets (CODEORG02, 03A, 03B, 04, 05A, 05B, 06, 07, 08, 09, 10A, 10B, 11A, 11B, 12A, 12B,
  13A, 13B, 14) implement them before ADMIN01A2. A repair round after the grouped independent review
  (2026-11-26) changed the plan as recorded in ADR-070 and the dated section at the end; the fixes
  after the independent recheck are recorded in ADR-071, and the final fixes in ADR-072.
- **Machine-readable data:** [review/inventory.json](review/inventory.json) (every tracked path),
  [review/findings.json](review/findings.json) (every finding, disposition and landing),
  [review/module-map.json](review/module-map.json) (exact current-to-target map),
  [review/baseline-support.json](review/baseline-support.json) (measured support modes).
  Checks: [review/check_review.py](review/check_review.py) and its removal-sensitive controls
  [review/test_check_review.py](review/test_check_review.py).

## Verdict

The code inside the packages is careful: invariants are explicit, byte pins are verified before
use, refusals are typed and the tests are thorough. The organization is not at that standard. A
reader cannot find a capability from its name, because production packages and public symbols are
named after the tickets that built them; several layers depend in the wrong direction; four
packages repeat the same installer and loader machinery; two files (`identity.py`,
`frontend/src/client.ts`) and two tests (`client.test.ts`, one 905-line Playwright test) hold too
many responsibilities; and about a third of the Python test lines are filed by review round. All
of this is fixable by moving and consolidating code without changing behaviour, which is what the
corrective tickets do.

This is a judgment from the evidence below, not a score or a comparison with any named company.

## Coverage (AC1)

Every one of the 4,421 tracked paths at the reviewed commit is accounted for in
`review/inventory.json`, either as an explicit entry or under a prefix group with a reason:

| Class | Entries | Who read it |
|---|---|---|
| production (Python, TS, templates, CSS) | 89 | foundation-src (43), app-src (46) slice auditors, in full |
| test | 96 | foundation-tests and app-tests slice auditors, in full |
| test-support | 21 | same, in full |
| config, guide, tool | 17 | app-src / app-tests auditors, in full (`docs/README.md`, `docs/build/README.md` included) |
| live-tool outside the roots | 2 | integration worker: `docs/build/planning/v09/code-organization/measure.py` (full), `docs/build/planning/v09/admin01a-split/registry_inputs.py` (imports, I/O and function list) |
| pinned-resource (SQL, JSON) | 5 | content excluded; SHA-256 pins, loaders and wheel packaging checked |
| generated (wire binding, two locks) | 3 | generator `--check` and lock tooling checked |
| design-contract / planning-record / build-memory targets outside the roots | 57 | content excluded; each is an exact file (one deliberate directory: `docs/adr`, listed whole by `measure.py`) with exactly the files that reference it |
| historical-helper | 4 | the D-CODEORG01-1 scripts (see below) |
| groups (`docs/research/`, `docs/design/`, `docs/planning/`, `docs/build/`, `docs/tickets/`, `docs/adr/`, spec files) | 4,137 paths | excluded: historical/specification/build-memory material, with reasons |

The four slice reports (`docs/build/reports/reviews/CODEORG01-slice-audit/`) read every handwritten
production, test and frontend file in full; this worker read the reports in full, the package
interfaces, the identity/installer/registry/settings sources needed for the decisions, and the two
outside-root tools. The union is the coverage; the independent reviewer checks it.

Two independent oracles back the inventory: `git ls-tree` at the reviewed commit (every path must be
covered exactly once) and dependency edges discovered from source text (Python imports, dotted
module strings, repository-relative path literals, and `Path` `/` expressions folded from string
constants such as `PLAN / "effective-index.json"` or `ROOT / PLANNING / "fit.json"`, in engine,
tests, tools, frontend, CI, Makefile and the two live tools; a module imported after
`sys.path.insert(dir)` counts as `dir/<module>.py`). Every outside-root file that code depends on
must have its own entry naming exactly the files that reference it; a directory entry is refused.
Where a file name is computed at run time (`BASE / name`, `DESIGN / (name + ".json")`,
`f"{name}-owner-overlay.json"`), static analysis stops at the directory, and a small explicit table
(`computed_references` in inventory.json, 7 rows) names the exact files, read from the code (for
example the five `_NAMES` of the capability catalog). The checker refuses a computed or
directory-level reference with no table row, and a table row its source no longer has. The controls
remove a real engineering tool, a real runtime resource (`docs/design/engine-phase2/C202-contracts.json`),
a real live tool (imported after a `sys.path` insert), a real guide, a file reached only through a
folded constant (`docs/build/planning/v09/effective-index.json`), a consumer reached through a folded
constant, and a computed-reference row, and each is reported (see Verification).

*Correction (repair round, 2026-11-26).* The first version of this section claimed exact outside-root
coverage, but the checker matched only literal paths: it missed the folded and computed names above,
kept twelve whole directories as entries (`docs/build/planning/v09`, `docs/design/engine-phase2`,
`docs/design/platform_v0_5`, packet directories, …) and left `catalog.py` out of the consumers of
`effective-index.json` and `operation-owners.json`. The repaired checker and inventory fix this.

### Directive dimensions

| Directive §3 dimension | Findings |
|---|---|
| naming (directories, modules, symbols, local) | FOUNDATION-SRC-01, -11, -12, -22; APP-01, -09, -19, -20; FOUNDATION-TESTS-01, -10, -11, -13; APP-TESTS-20 |
| cohesion and package depth | FOUNDATION-SRC-02, -16, -17, -25, -26, -27, -29, -33; APP-04 |
| dependency direction and cycles | FOUNDATION-SRC-04, -09, -13; APP-05, -14; FOUNDATION-TESTS-08; APP-TESTS-03 |
| API boundaries | FOUNDATION-SRC-05, -14, -21; APP-16, -28 |
| sole-owner reuse / duplication | FOUNDATION-SRC-03, -08, -15, -28; APP-02, -10, -11, -12, -17, -18; FOUNDATION-TESTS-05, -20; APP-TESTS-05, -22 |
| domain vs transport/storage | FOUNDATION-SRC-07; APP-15 |
| mutable state and side effects | FOUNDATION-SRC-18, -19, -31; FOUNDATION-TESTS-06; APP-TESTS-15 |
| error handling and types | FOUNDATION-SRC-23, -24; APP-23 |
| large mixed-responsibility files | FOUNDATION-SRC-06; APP-06, -07, -26; APP-TESTS-09, -11 |
| frontend structure | APP-07, -18, -28; APP-TESTS-10, -12 |
| test readability and isolation | FOUNDATION-TESTS-02, -04, -07, -14, -15, -16, -17, -18, -21; APP-TESTS-01, -02, -04, -06, -13, -14, -18, -19 |
| tooling consistency | APP-21, -22, -24; FOUNDATION-TESTS-03, -12, -19; APP-TESTS-07, -08, -16, -17; INT-01 |
| documentation | APP-08, -27; FOUNDATION-TESTS-15 |
| invariants a move must preserve | FOUNDATION-SRC-10 (and each report's §6, carried into module-map.json and the contracts) |

## Findings (AC2)

107 findings: the 105 from the slice reports plus two from this integration (INT-01, INT-02). Each
has exact evidence, consequence, disposition and landing in `review/findings.json`:

| | accept | adapt | reject | route |
|---|---|---|---|---|
| major (37) | 29 | 8 | 0 | 0 |
| minor (70) | 52 | 13 | 3 | 2 |

Every major finding lands in a corrective ticket before ADMIN01A2. The adaptations change the
correction, not the problem:

- **FOUNDATION-SRC-02** one `engine.database` package with ordered step subpackages, but no new
  composed installer (PostGIS needs an administrator between steps; a combined call would be new
  functionality).
- **FOUNDATION-SRC-07** the Django middleware/settings move to `engine.security.middleware`; the HTTP
  status in `SafeFailure`/`Decision` stays (it is part of the ADR-008 safe-failure contract).
- **FOUNDATION-SRC-08** the policy-record validator stays a separate, named boundary; its
  consolidation is already routed to REPAIR01A (F-030).
- **APP-03** synthetic-fixture code becomes `engine.synthetic`, which production may not import,
  rather than moving to `tests/`: DATA03B (production) consumes the generation inputs.
- **APP-05** one checkout locator `engine.checkout`; support mode stays checkout-only.
- **FOUNDATION-TESTS-07 / APP-TESTS-04** named seams only where a planned split needs them; other
  private references move with their code and must still intercept.
- **APP-TESTS-07** planning packets stay where they are (pinned evidence) behind one lookup; the
  `registry_inputs` oracle is loaded by path without mutating `sys.path`.

Rejected (3, minor): FOUNDATION-SRC-17 (`profiles.py` is one cohesive table), FOUNDATION-SRC-33
(local helpers need no shared module), APP-25 (the anti-forgery scaffolding implements accepted,
tested REPAIR01C invariants). Routed (2): FOUNDATION-SRC-31 (unbounded rate-limit state, a
correctness defect → D-CODEORG01-3) and APP-13 (regex dialect at registration → D-CODEORG01-2).

### Cryptic names and their justification

Every ticket-coded runtime package has a semantic target (module-map.json): `fund02` → `codec`,
`fund01_1`/`fund01_2` → `database.core_contract` (+ shared `sql_script`, `catalog_inventory`),
`fund02_1` → `database.storage`, `fund03/isolation` → `database.isolation`, `amend01` →
`database.row_security`, `fund03` → `security`, `fund04` → `use_policy`, `data00j0`+`data00f0` →
`schemas` (+ `synthetic.contract_cases`), `data00f1` → `synthetic.corpus`, `sem00f` →
`synthetic.review_journey`, `admin01a1` → `workbench`. Ticket-coded symbols are renamed
(`f0_validator` → `schema_validator`, `prepare_a3_inputs` → `prepare_generation_inputs`,
`UNAVAILABLE_UNTIL_OPS01` → `CONTROL_UNAVAILABLE`, …).

Names kept on purpose, with the reason (for the reviewer to challenge): `C201Ref`, `C202ArtifactRef`,
`PortVersionRef` and the `*_SCHEMA_ID` constants (their wire `kind`/`$id` is that contract); `G3_*`,
`J1_CUSTOMER_PERMISSIONS` (permission layers named by their source contract); database schema names
`g2_contract`, `j1_contract`, `engine_p2`; operation IDs such as `arch_c01_4` and the generated
`Wire_arch_c01_4` type (wire identities); overlay stage values `O207`/`O208`; selection provenance
values `DATA00J0`/`DATA00F0` (documented provenance data). Contract-ID meanings were confirmed in the
canonical spec §0 (see architecture.md).

## D-CODEORG01-1: the 24 style issues in the REPAIR01D planning helpers

The probe (`docs/build/reports/reviews/ADMIN01A1-plan-r3/optional-docs-style.json`) found 24 Ruff
issues in `docs/build/planning/v09/admin01a1-repair-plan/{check_plan,materials,measure,
residual_checks}.py`: 15 E501, 2 F401, 2 RUF001, 2 RUF021, 1 E741, 1 I001, 1 SIM102. None is a
behaviour defect (the two unused imports are dead `json`/`sys`). All four files are listed in that
record's `SHA256SUMS`, so editing them would break the adopted record's hashes. Disposition
(INT-01): a deliberate exception — the files stay as frozen evidence, and conventions.md §35 now
requires committed helper scripts to pass explicit `ruff check`/`ruff format --check` before they
are frozen. The 194 other Python files under `docs/` are frozen review diagnostics and planning
records in the same position; `pyproject.toml` excludes `docs/` from the configured lint on purpose.
No corrective ticket is owed; the row closes at this ticket's close.

## Target, conventions and plan (AC3–AC5)

- [architecture.md](architecture.md): target tree, responsibilities, dependency rules, entry points
  with measured support modes, preserved identities, navigation exercises.
- [conventions.md](conventions.md): 37 rules, with checked versus judgment rules marked.
- [migration-plan.md](migration-plan.md): ticket order, per-ticket consumers, oracles,
  verification commands, rollback and compatibility decisions.
- [ADR-069](../adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md): layout,
  dependency rules, `artifact_path` re-pin, lock-key preimage, no aliases.
- Corrective contracts: installed as `docs/tickets/115f…115r` (drafts' history and the installation plan: `docs/build/planning/v09/code-organization/corrective/`).

`review/check_review.py map` checks the map mechanically against the reviewed tree: every current
module, resource and test directory has exactly one row; several sources share one target only with
one merge note; every import or dotted-string consumer of an `engine.*` name resolves to a mapped
module or symbol (wire permission names such as `engine.meaning` are listed as not modules); and the
current import graph, projected onto the target, satisfies the dependency rules with no layer cycle,
except for three edges the named tickets remove (the test-only base applier and the data00f0
re-exports of the case harness). It does not judge whether a name is good; that is the reviewer's.

## Verification

Run in the clean worktree `/Users/stevenvitali/Enargeia-wt/codeorg01` at `df428f29` plus this
change (dates from `date -u`):

| Check | Result |
|---|---|
| `make lint` (ruff, ruff format, mypy strict, wire `--check`, tsc+eslint) | PASS (baseline and final; see run ledger) |
| `make test` (pytest incl. PostgreSQL via Docker, node unit, Playwright) | see `docs/build/runs/CODEORG01.md` |
| `make test-pg-teardown` | see run ledger |
| `check_review.py inventory` / `map` | PASS / PASS |
| `test_check_review.py` (14 controls on an isolated copy with asserted module identity) | see run ledger |
| explicit `ruff check`, `ruff format --check`, `mypy --strict` on `docs/engineering/review/*.py` | PASS |
| wheel built and probed outside the checkout | wheel-owned: codec, database, security, use policy; checkout-only: schemas, synthetic, workbench (baseline-support.json) |

## Not verified here

- Subjective naming quality is not machine-checked; the independent reviewer judges it.
- The `landed` mode of `check_review.py` was, in the first version, exercised only on the reviewed
  tree. Since the repair round it is also exercised on a simulated ideal landing of every ticket
  (pass) and with one change row left unlanded (fail). Until the final fixes that meant only the
  first and last change row of each ticket, and one symbol row was not independently observable;
  since ADR-072 the self-test leaves every change row of every ticket unlanded in turn. Since the
  recheck fixes (ADR-071 §2) the map check also requires it to fail on the reviewed tree for every
  ticket. The simulation is a
  textual model of an ideal landing; it does not prove a real landing complete, and a real landing
  is first checked by CODEORG02.
- The three PostgreSQL deparse digests were re-verified only through the inherited test suite.
- `registry_inputs.py` was read at the interface level (imports, file reads, function list), not
  line by line; it is a documentary oracle whose content no corrective ticket edits.
