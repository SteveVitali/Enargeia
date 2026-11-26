# CODEORG01 slice audit — `foundation-tests`

Commit reviewed: `ffbaf5a6` in `/Users/stevenvitali/Enargeia-wt/codeorg-base` (read-only; no tests run).
Slice: every tracked file under `tests/engine/foundation/` (55 files) plus `tests/conftest.py`. `tests/__init__.py`,
`tests/engine/__init__.py` and `tests/engine/conftest.py` **do not exist** (no `__init__.py` anywhere under `tests/`;
pytest runs with `--import-mode=importlib`, `pyproject.toml:32`).

Method. The auditor read `tests/conftest.py` and all seven package `conftest.py` files in full. The 48 test modules
(~560 KB) were split across four parallel fresh reader contexts, each instructed to read every line of its files and
return per-file maps, duplication pairs and path:line evidence; all four reported full reads with nothing skipped. The
auditor spot-checked load-bearing claims against the source (fund02 `test_recheck.py:123-142`, `test_ownership.py:28-40`,
`test_review_corrections.py:150-177`; fund03 `test_challenge_transitions.py:18-32`, `test_repair01d_decisions.py:231,246`,
`test_isolation_pg.py:43-52,107`, `test_identity.py:279`, `test_threat_coverage.py:72-78`; fund01/amend01
`test_rls_pg.py:262-273`, the three `SET ROLE` sites; fund02_1 `test_install_pg.py:205-214,279-318`) and ran mechanical
greps/AST scans for imports, path literals, ID tokens, fixtures and markers. Totals: 630 test functions, 133
`parametrize` decorators.

## 1. Coverage table

Paths below are relative to `tests/engine/foundation/` except `tests/conftest.py`. "delegated full read" = read line by
line by a reader context for this audit (see Method); no file was excluded.

| Path | Classification | Read in full? | Bytes |
|---|---|---|---|
| `tests/conftest.py` | test support-fixture | yes (auditor) | 13673 |
| `amend01/conftest.py` | test support-fixture | yes (auditor) | 8854 |
| `amend01/test_apply_pg.py` | handwritten test | yes (delegated full read) | 16249 |
| `amend01/test_policies.py` | handwritten test | yes (delegated full read) | 7252 |
| `amend01/test_rls_pg.py` | handwritten test | yes (delegated full read) | 15775 |
| `fund01_1/conftest.py` | test support-fixture | yes (auditor) | 10335 |
| `fund01_1/test_apply_guards.py` | handwritten test | yes (delegated full read) | 1616 |
| `fund01_1/test_artifact.py` | handwritten test | yes (delegated full read) | 7447 |
| `fund01_1/test_base_behavior_pg.py` | handwritten test | yes (delegated full read) | 14913 |
| `fund01_1/test_base_pg.py` | handwritten test | yes (delegated full read) | 11979 |
| `fund01_1/test_sqlsplit.py` | handwritten test | yes (delegated full read) | 2343 |
| `fund01_2/conftest.py` | test support-fixture | yes (auditor) | 13695 |
| `fund01_2/test_detection_pg.py` | handwritten test | yes (delegated full read) | 6277 |
| `fund01_2/test_install_offline.py` | handwritten test | yes (delegated full read) | 3009 |
| `fund01_2/test_install_pg.py` | handwritten test | yes (delegated full read) | 14357 |
| `fund01_2/test_integrated_guards_pg.py` | handwritten test | yes (delegated full read) | 21518 |
| `fund01_2/test_manifest.py` | handwritten test | yes (delegated full read) | 9726 |
| `fund02/conftest.py` | test support-fixture | yes (auditor) | 2662 |
| `fund02/test_cjson.py` | handwritten test | yes (delegated full read) | 8610 |
| `fund02/test_e1_repairs.py` | handwritten test | yes (delegated full read) | 19924 |
| `fund02/test_ownership.py` | handwritten test | yes (delegated full read) | 35326 |
| `fund02/test_producers.py` | handwritten test | yes (delegated full read) | 4584 |
| `fund02/test_profiles.py` | handwritten test | yes (delegated full read) | 23202 |
| `fund02/test_recheck.py` | handwritten test | yes (delegated full read) | 6149 |
| `fund02/test_refs.py` | handwritten test | yes (delegated full read) | 7933 |
| `fund02/test_review_corrections.py` | handwritten test | yes (delegated full read) | 8920 |
| `fund02/test_second_audit.py` | handwritten test | yes (delegated full read) | 13985 |
| `fund02/test_storage_seam_pg.py` | handwritten test | yes (delegated full read) | 2312 |
| `fund02/test_values.py` | handwritten test | yes (delegated full read) | 2229 |
| `fund02/test_vectors.py` | handwritten test | yes (delegated full read) | 7538 |
| `fund02_1/conftest.py` | test support-fixture | yes (auditor) | 1579 |
| `fund02_1/test_artifacts.py` | handwritten test | yes (delegated full read) | 11986 |
| `fund02_1/test_install_pg.py` | handwritten test | yes (delegated full read) | 25798 |
| `fund02_1/test_preflight_offline.py` | handwritten test | yes (delegated full read) | 2985 |
| `fund02_1/test_schema_pg.py` | handwritten test | yes (delegated full read) | 24504 |
| `fund03/conftest.py` | test support-fixture | yes (auditor) | 7070 |
| `fund03/test_account_effects.py` | handwritten test | yes (delegated full read) | 10720 |
| `fund03/test_action_inputs.py` | handwritten test | yes (delegated full read) | 1764 |
| `fund03/test_authorization.py` | handwritten test | yes (delegated full read) | 14014 |
| `fund03/test_browser.py` | handwritten test | yes (delegated full read) | 14142 |
| `fund03/test_catalog.py` | handwritten test | yes (delegated full read) | 5679 |
| `fund03/test_challenge_transitions.py` | handwritten test | yes (delegated full read) | 10759 |
| `fund03/test_generation_transitions.py` | handwritten test | yes (delegated full read) | 12167 |
| `fund03/test_identity.py` | handwritten test | yes (delegated full read) | 30701 |
| `fund03/test_isolation_pg.py` | handwritten test | yes (delegated full read) | 14337 |
| `fund03/test_mailbox_evidence.py` | handwritten test | yes (delegated full read) | 4068 |
| `fund03/test_repair01d_decisions.py` | handwritten test | yes (delegated full read) | 12957 |
| `fund03/test_services.py` | handwritten test | yes (delegated full read) | 5266 |
| `fund03/test_threat_coverage.py` | handwritten test | yes (delegated full read) | 5383 |
| `fund04/conftest.py` | test support-fixture | yes (auditor) | 14423 |
| `fund04/test_codec_bounds.py` | handwritten test | yes (delegated full read) | 4614 |
| `fund04/test_evaluate.py` | handwritten test | yes (delegated full read) | 27390 |
| `fund04/test_gate.py` | handwritten test | yes (delegated full read) | 9432 |
| `fund04/test_registry.py` | handwritten test | yes (delegated full read) | 21628 |
| `fund04/test_schemas.py` | handwritten test | yes (delegated full read) | 5521 |
| `fund04/test_storage_seam_pg.py` | handwritten test | yes (delegated full read) | 3453 |

Total: 56 files, 624,732 bytes. No pinned/generated resources live inside the slice. The tests do read pinned
resources outside it by repository path (§6).

## 2. Responsibility map

All test directories have the same name as the production package they test. Each directory's real subject is listed
below together with the production modules it imports. The import lists come from an AST scan.

| Test package | What it actually verifies (domain terms) | Engine imports (by package) | Cross-test imports / resource reads |
|---|---|---|---|
| `tests/conftest.py` | The PostgreSQL 18 harness for the whole repo: a session server (Docker `PG_IMAGE`, or `ENARGEIA_TEST_PG_DSN`) and `PgCluster`, which creates and drops throwaway databases and NOSUPERUSER roles. It also builds three layered committed databases: `j1_db` (core contract schema), `storage_db` (core schema + PostGIS + storage schema) and `amended_db` (storage + runtime roles + isolation + tenant RLS policies), each with a factory. Its module-level helpers are `assert_not_superuser`, `create_postgis`, `build_storage_database`, `create_runtime_roles` and `build_amended_database`. | Imports are lazy, inside functions: `fund01_2.install`, `fund02_1.install`, `fund03.isolation.{RUNTIME_FUNCTIONS, RoleBinding, administrator_statements, apply_isolation}`, `amend01.apply_amendment`. | It is also imported as a module: `tests/test_pg_teardown.py:81` (`from tests import conftest`, uses `DSN_ENV`, `shutil`, `subprocess`, `pg_dsn.__wrapped__`) and `tests/harness/anonymous_volume.py:26,74,79` (loads it as a pytest plugin by path). `tests/test_harness_config.py:14` greps it for the image digest. Fixture consumers outside the slice: `tests/engine/data/data00j0/test_catalog_pg.py` (`pg_cluster`, `storage_db`). |
| `fund01_1/` (6 files) | The byte-pinned "base" SQL fragment (lines 1-1213 of the original schema): byte and line identity against the packet copy, statement splitting, apply preconditions (server version, transaction state, autocommit), the live catalog equal to the declared inventory, no grants, and every base guard (RLS, immutability, deferred cycles, refund capacity). | `fund01_1` (only, 20 names), including `artifact._read_packaged_bytes`. | Its conftest provides `base_db`, `base_conn`, `empty_conn` (a tuple), `Seed`, `sha`, `seed` and `rejected`. `test_artifact.py:30` reads `ROOT/…/packets/FUND01.1/P01_schema-1-1213.sql`. |
| `fund01_2/` (6) | The installer and verifier for the complete core schema (base + tail): manifest and assembly equal the original schema file, installation evidence, refusals, the advisory lock, rollback, drift detection, and the integrated guards (document catalog, payment RLS, reconciliation, invoice fence, refunds). | `fund01_2` (25), `fund01_1` (15). Private: `installer._execute`, `artifact._read_packaged_bytes`. | Its conftest provides `j1_conn`, `empty_db`, `empty_conn` (a bare connection), a second `Seed`, `sha`, `seed` and `rejected`. `test_manifest.py:42-43` reads `docs/research/J1_artifacts/P01_schema.sql` and `…/packets/FUND01.2`. |
| `fund02/` (13) | The sole canonical JSON codec (engine-cjson/1): number and string canon, bounds, the 14 digest profiles, typed refs, decimal literal values, producer codecs and the pinned D201 vectors. It also holds a **repo-wide AST lint**, which checks that only one codec owner exists across `engine/` (`test_ownership.py:25-648`), and a ticket-packet reconstruction check. | `fund02` (43). It also imports `engine.semantics.sem00f`, `engine.data.data00f0.sources`, `engine.data.data00j0` (`test_e1_repairs.py:41,337-338`) and `fund02_1`. | From the conftest: the `ROOT` constant and SHA-pinned oracle fixtures (`d201_*`, `c201_contracts`, `c202_contracts`, `examples`, `vectors`). Test modules import other test modules: `test_recheck.py:19` imports `test_review_corrections`. `test_e1_repairs.py:44`, `test_review_corrections.py:24-29`, `test_second_audit.py:31` and `test_recheck.py:21` import `test_ownership` (including the private `_DigestScan` and `_needs_digest_review`). It hard-codes 8 `engine/foundation/...` file paths (§6). |
| `fund02_1/` (5) | The storage-schema installer (platform overlay + engine storage schema after the core schema, PostGIS as a prerequisite): pinned SQL plus exactly the one declared amendment, the J1 delta, evidence, refusals, concurrency, 25 drift cases, and the installed schema's privileges, RLS, constraints and page-token guard. | `fund02_1` (35), `fund01_2` (5), `fund01_1` (3). Private: `installer._within`, `installer._execute`, `artifacts._read`. Harness-private: `pg_cluster._admin` (4 sites). | Its conftest provides `owner_conn`, `admin_conn` (superuser), `target` and `target_conn`. `test_artifacts.py` reads `…/packets/FUND02.1` and `docs/design/engine-phase2/D201-inputs.json`. `test_install_pg.py` reads `docs/design/platform_v0_4/storage/platform_overlay.sql`. |
| `fund03/` (14) | Security: the permission/role/operation catalog against the pinned packet; ReleaseCheck/SecurityContext authorization; the identity authority (signup, mailbox proof, sessions, reauthentication, API keys, account actions, password reset/change, email change, recovery); Django browser transport (origin, CSRF, method closure, headers); service credentials; DB isolation on real PG; and a threat-coverage meta-test. | `fund03` (52). It also imports `engine.admin.admin01a1.reader` and calls `reader._current` (`test_repair01d_decisions.py:231,246`), and `fund02_1.verify_installation`. Roughly 100 private-attribute reads of `IdentityAuthority` stores (`_principals` ×16, `_by_mailbox` ×15, `_proof_row` ×11, …). | Its conftest **configures Django process-wide when it is imported** (`conftest.py:97-123`) and registers `sys.modules["fund03_test_urls"]`. It also holds the global `EFFECTS` list, `packet_contracts()` (reads `docs/build/planning/v09/packets/FUND03/contracts.json`, SHA-pinned), `AlwaysAvailable`, `Owner`, `make_owner`, `later`, `T0`, `ORIGIN`, `authority` and `owner`. Test modules import from `test_challenge_transitions` (`stores`, `MAILBOX`, `PASSWORD`): `test_action_inputs.py:8`, `test_identity.py:22`, `test_repair01d_decisions.py:19`, `test_generation_transitions.py:232,277`. |
| `fund04/` (7) | The use-policy registry and evaluation: appointments, resource lifecycle, decisions and supersession, holds, exceptions, delegation and entitlements; the `evaluate_use` allow/deny matrix; the execution-time gate recheck and sealing; the closed record validator and vendored schema pins; codec bounds when sealing; and an evaluation row in the core contract catalog on PG. | `fund04` (42), `fund02` (5), `fund03.authorization` (2), `fund01_2` (1). Private imports: `evaluate._canonical`, `schemas._resolve`, `schemas._check_keywords`, `schemas._is_integer`, `schemas._date_time`. | Its conftest is a roughly 400-line builder library (`World`, `decision_json`, `scope_json`, `field_policy_json`, `transition_json`, `value_input`, `LIFECYCLE_PATH`, refs `R1..`, `FP_*`, `ENT`), imported with `from .conftest import` by 6 modules (with 4 more inline re-imports in `test_evaluate.py`). `test_schemas.py:55-56,66` reads the core schema SQL and `docs/design/F1_artifacts/P01_contract.json` by literal path. |
| `amend01/` (4) | The tenant row-level-security amendment applied to an isolated database: exact policy text and table sets, apply/dry-run/refusals, the composing verifier against tampering, and behavioural RLS (writer vs owner vs 8 runtime roles across tenantless/t1/t2 rows). | `amend01` (18), `fund03.isolation` (4), `fund02_1.load_successor`, `fund01_2.MIGRATION_LOCK_KEY`. Private: `installer._amendment_objects`, `_policies`, `_rls`. | Its conftest provides a module-scoped `world`: a committed, granted and seeded database built with `session_replication_role=replica`. It also provides `connect`, and the SQL seed helpers `validated_record`, `query_session`, `engine_delivery` and `receipt`, which `test_rls_pg.py:25` imports. |

Wheel vs checkout: every test package depends on the checkout. 7 slice files compute `ROOT = Path(__file__).resolve().parents[4]` and read `docs/…` or `engine/…` by path. The production imports work from an installed package, but the pin and oracle checks need the repository tree.

## 3. Naming

| Current name (kind) | Real responsibility | Candidate domain names | Rationale / note |
|---|---|---|---|
| `tests/engine/foundation/fund01_1/` (dir) | Tests of the byte-pinned base schema fragment, SQL splitting and apply | `…/schema/base/`, `…/contract_schema/base_fragment/` | Should mirror the production rename. The tests themselves have no reason to carry the ticket code. |
| `…/fund01_2/` | Tests of the complete core-schema installer/verifier | `…/schema/installer/`, `…/contract_schema/` | Same as above. |
| `…/fund02/` | Tests of the canonical JSON codec, digests and refs | `…/canonical_json/` (with `digests/`, `refs/`), `…/codec/` | The repo-wide sole-owner lint should leave this directory (FOUNDATION-TESTS-03). |
| `…/fund02_1/` | Tests of the storage-schema installer | `…/storage_schema/` | |
| `…/fund03/` | Tests of security (identity, authorization, browser transport, isolation) | `…/security/` with `identity/`, `authorization/`, `browser/`, `isolation/` | At 14 files, the largest test directory. It would split cleanly by production module. |
| `…/fund04/` | Tests of the use-policy registry, evaluation and gate | `…/use_policy/`, `…/data_use_policy/` | |
| `…/amend01/` | Tests of the tenant RLS policies | `…/tenant_row_security/`, `…/row_level_security/` | "amend" records history (an amendment), not a responsibility. |
| fixtures `j1_db`, `J1Db`, `j1_conn` | Committed DB with the complete core contract schema | `contract_schema_db`, `core_schema_db` | "J1" is a design-packet ID. It also survives as the DB schema name `j1_contract`, which is a database identity and stays. The fixture name does not need it. |
| fixtures `storage_db`, `StorageDb`, `storage_factory`, `build_storage_database` | Core schema + PostGIS + storage schema | names are fine; `storage_schema_db` is optional | Already domain-named. |
| fixtures `amended_db`, `AmendedDb`, `amended_factory`, `build_amended_database(amend=)` | Storage DB + runtime roles + isolation (+ tenant RLS policies) | `isolated_db` / `tenant_rls_db`; `amend=` → `with_tenant_policies=` | "Amended" only makes sense if you know the AMEND01 ticket. |
| fixture `base_db` / `BaseDb` (fund01_1) | DB holding only the base fragment | `base_fragment_db` | Acceptable. |
| fixture `world` (amend01, module scope, a granted and seeded PG database) and `world` (fund04, an in-memory `PolicyRegistry`) | Two unrelated things | `rls_world_db`; `policy_world` | They share a name in sibling directories (FOUNDATION-TESTS-10). |
| `empty_conn` (fund01_1: a `(conn, owner)` tuple, inside a transaction; fund01_2: an idle bare connection) | Connection to a fresh empty DB | `fresh_db_conn` with one shape | Same name, different types. |
| `Seed` ×2, `seed`, `rejected` (fund01_1/fund01_2) | SQL row builders / savepoint-must-fail helper | one `ContractRows` builder; `rejected` → `refused_in_savepoint` | Copies have already drifted (FOUNDATION-TESTS-05). |
| `fund03_test_urls` (sys.modules key) | Test-only Django URLconf | `security_test_urls` | Process-global name. |
| `AlwaysAvailable` (fund03) / `Available` (fund04) | Stub for the "current-control witness" that OPS01 will supply later | one shared `AlwaysAvailableControl` | Duplicated. admin01a1 has two more copies. |
| Test files `fund02/test_e1_repairs.py`, `test_review_corrections.py`, `test_second_audit.py`, `test_recheck.py` | Codec bounds, adversarial inputs, fixture identity subject, guard shapes and allowlist sites, named after review rounds | `test_cjson_bounds.py`, `test_cjson_adversarial_inputs.py`, `test_fixture_identity_subject.py`, `test_codec_guard_shapes.py`, `test_digest_allowlist.py` | Administrative names (FOUNDATION-TESTS-02). |
| `fund03/test_repair01d_decisions.py` | Redemption validity interval, hash-before-owner-check order, UTC-only clocks, email-change index; plus an admin reader test | merge into `test_challenge_redemption.py`; the reader test moves to admin tests | Named after a ticket. |
| `fund03/test_account_effects.py`, `test_action_inputs.py` | Token redemption for signup/reset; validation of stale account-action inputs | `test_token_redemption.py`, `test_account_action_validation.py` | Vague. |
| `fund02/test_ownership.py` | Repo-wide single-codec-owner lint + library-only surface + packet rebuild | `tests/architecture/test_codec_sole_owner.py` (+ split) | Three subjects in one file. |
| `fund02/test_storage_seam_pg.py` and `fund04/test_storage_seam_pg.py` | (a) digests fit the `engine_p2.digest` domain; (b) an F1 evaluation row's identity in the core-schema `validated_record` | `test_digest_fits_storage_domain_pg.py`; `test_evaluation_row_identity_pg.py` | Same file name, different seams (FOUNDATION-TESTS-13). |
| `fund01_1/test_apply_guards.py` | Apply preconditions (version, transaction state, autocommit) | `test_apply_preconditions.py` | "Guards" means SQL triggers elsewhere in the package. |
| `fund01_1/test_base_pg.py` | Catalog/privilege equality plus apply into an empty DB | `test_base_catalog_pg.py` + `test_base_apply_pg.py` | Mixes two subjects. |
| `fund02_1/test_artifacts.py`, `test_schema_pg.py`, `fund04/test_codec_bounds.py`, `fund04/test_schemas.py` | Packaged-SQL integrity; installed-schema behaviour; sealing limits; vendored schema pins + closed validator | `test_packaged_sql_integrity.py`, `test_installed_schema_pg.py`, `test_sealing_limits.py`, split `test_schema_pins.py`/`test_closed_validator.py` | Minor. |
| `_offline` suffix (`fund01_2/test_install_offline.py`, `fund02_1/test_preflight_offline.py`) | Offline preflight tests | drop the suffix | Every other offline file has no suffix. `_pg` + `pytestmark = pytest.mark.pg` is applied consistently (12/12 files). |
| Test function names containing IDs: `test_public_type_usage_is_revoked_f001` (`fund03/test_isolation_pg.py:107`), `test_apply_refuses_a_pre_am01_installation`, `test_am01_is_exactly_one_substitution_in_overlay_statement_59`, `test_manifest_stores_the_fund01_1_assembly_binding`, `test_the_guard_flags_the_shapes_the_second_audit_found` | — | state the invariant; keep the ID in the docstring | "AM-01", "D201", "C202" and "J1" are design-contract identities that appear in pinned bytes and DB names, so they are legitimate. "f001", "second_audit" and "fund01_1" are administrative. |

Legitimate terms that only look cryptic: `D201`/`D202`/`C201`/`C202`/`E201` (identities of accepted design-contract
files, which appear in pinned bytes and digests); `j1_contract`, `g2_contract`, `engine_p2`, `platform_contract` (database
schema identities); `AM-01`/`AM-02` (declared source amendments with pinned digests); `G3-SEC-nn` (threat-catalog IDs
from the pinned FUND03 packet). Tests may keep these as references, provided each one carries a plain-language gloss.

## 4. Findings register

IDs are `FOUNDATION-TESTS-NN`. Each finding is tagged **Obs** (observation) or **Judg** (judgment).

**FOUNDATION-TESTS-01 · major · naming / layout.**
- *Evidence:* every test directory mirrors a ticket-coded production package: `tests/engine/foundation/{fund01_1,fund01_2,fund02,fund02_1,fund03,fund04,amend01}/`. AGENTS.md:165-166 codifies "tests mirror it under `tests/<area>/<ticket_pkg>/`". **Obs.**
- *Consequence:* to find the tests for "session revocation" or "digest profiles" you must already know the ticket sequence. A production rename that is not mirrored leaves the test tree using the old vocabulary.
- *Correction:* move the test tree in the same corrective ticket as each production rename, keeping the mirror rule but with domain names. Update the AGENTS.md convention line by a dated addition.
- *Consumers:* all 55 files, AGENTS.md, and `catalog.py:6`, which names `tests/engine/foundation/fund03/test_catalog.py` in a docstring.

**FOUNDATION-TESTS-02 · major · naming / test readability.**
- *Evidence:* files named after review rounds:
  - `fund02/test_e1_repairs.py`, `test_review_corrections.py`, `test_second_audit.py`, `test_recheck.py`, and `fund03/test_repair01d_decisions.py`.
  - Their section headers are opaque: "AC1/AC2/AC3" (`test_e1_repairs.py:84,200,267,352,428`), "finding 1/3/5" (`test_review_corrections.py:33,118,179`), "N-1/N-2/N-4" (`test_recheck.py:23,104,122`).
  - Their docstrings describe fail-before scaffolding: "Imports are limited to names that exist at `cba7c3f1`" (`test_recheck.py:5-7`, similarly `test_second_audit.py:5-7`).
  - One behaviour is spread across up to four files. Guard-evasion shapes are parametrized three times with the same body: `EVADING_SHAPES` (`test_e1_repairs.py:354/384`), `REVIEW_EVADING_SHAPES` (`test_review_corrections.py:35/92`), `SECOND_AUDIT_SHAPES` (`test_second_audit.py:197/267`). The redemption-interval invariant appears in both `test_repair01d_decisions.py:67-103` and `test_challenge_transitions.py:109-168`.
  - **Obs.**
- *Consequence:* a reader cannot tell which file owns an invariant, and every new review round adds another file.
- *Correction:* regroup by behaviour (candidate names in §3). Keep ADR and finding IDs as trailing provenance and remove the historical-commit scaffolding. Every original assertion must be preserved (directive §7).
- *Consumers:* run ledgers and ADR-022..025 and ADR-066 cite these paths historically. They are not rewritten.

**FOUNDATION-TESTS-03 · major · cohesion / dependency direction.**
- *Evidence:*
  - `fund02/test_ownership.py:25-648` is a roughly 620-line static-analysis tool (`_StringFolder`, `_DigestScan`, `codec_violations`) living in a test module.
  - Four other test modules import it, including private names (`_DigestScan` at `test_review_corrections.py:27`, `_needs_digest_review` at `test_e1_repairs.py:44`).
  - It pins allowlisted sites in *other* packages by literal path: `DUMPS_DIGEST_ALLOWLIST` (`test_ownership.py:32-95`) covers `engine/foundation/amend01/installer.py`, `fund01_2/{installer,manifest,definition}.py` and `fund02_1/{installer,artifacts}.py`.
  - `test_review_corrections.py:170-176` asserts on the exact source line `return hashlib.sha256(text.encode("utf-8")).hexdigest()` in `amend01/installer.py`.
  - **Obs.**
- *Consequence:* every corrective move or rename of amend01, fund01_2 or fund02_1 fails a codec test under fund02. The guard is architecture policy, but it is hidden inside one package's tests.
- *Correction:* move the lint into an importable, non-test support or tool module with public names (for example `tests/support/codec_guard.py`, or a checker under `tools/`). Drive it from one architecture test (for example `tests/architecture/test_codec_sole_owner.py`). Express the allowlist by module path in one table that the move tickets update in a single step.
- *Consumers:* `fund02/test_{e1_repairs,review_corrections,second_audit,recheck}.py`; ADR-022/024.

**FOUNDATION-TESTS-04 · major · test isolation / API boundary of test support.**
- *Evidence:*
  - 26 slice modules use `from .conftest import …` (fund03 13, fund02 6, fund04 6, amend01 1); fund04 also has 4 inline re-imports in `test_evaluate.py:330,450,459,639`.
  - Test modules import other test modules: `fund02/test_recheck.py:19` (`from . import test_review_corrections as review`), the four `test_ownership` importers, and four fund03 modules importing `stores` from `test_challenge_transitions.py`.
  - With no `__init__.py`, all of this depends on pytest's importlib-mode package synthesis.
  - The shared harness types cannot be imported, so `pg_cluster` is annotated `Any` 54 times in tests. Fixture factories return `Any` (`tests/conftest.py:273,335`), and dataclass fields are `evidence: Any  # engine…` (`tests/conftest.py:207,234-235,293`).
  - **Obs.**
- *Consequence:*
  - Renaming or splitting one test file breaks unrelated test files.
  - Pytest documents importing a conftest as an anti-pattern; it can create a second module instance.
  - The harness API is untyped and undiscoverable.
  - A move that changes directory depth or import mode breaks collection.
- *Correction:*
  - Add an explicit support package, for example `tests/support/{postgres.py, contract_rows.py, policy_world.py, identity.py}`, as a real package with `__init__.py` or a `pytest_plugins` registration.
  - Keep `conftest.py` files to fixture declarations only, and export `PgCluster`, `J1Db` and the others as typed classes.
  - Consider type-checking `tests/` (mypy currently covers `files = ["engine"]` only, `pyproject.toml:47`).
- *Consumers:* every slice package; `tests/test_pg_teardown.py`; `tests/harness/anonymous_volume.py` (§6).

**FOUNDATION-TESTS-05 · major · duplication (sole-owner reuse in test support).**
- *Evidence:*
  - Two near-copy `Seed` builders: `fund01_1/conftest.py:69-266` and `fund01_2/conftest.py:62-330`. Each has `x`, `tenant_context`, `tenant`, `validated_record` and `refund_command`, plus job/realm/offer/assent chains.
  - A third seed path is `amend01/conftest.py:51-163`. A fourth is the inline SQL in `fund02_1/test_schema_pg.py`: the `schema_revision` insert appears 5 times (:98,:123,:147,:353,:414) and `_scope_and_commit` is repeated in `page_world`.
  - Several statements are copied 3-4 times: the `control_scope` insert (`fund01_1/conftest.py:94`, `fund01_2/conftest.py:78`, `amend01/conftest.py:57`), the `commit_point` insert, and the `validated_record` insert (fund01_1:124, fund01_2:118, amend01:131, `fund04/test_storage_seam_pg.py:53`).
  - The copies have already drifted. The offer's `valid_from` is `now()` at `fund01_1/conftest.py:209` but `now() - interval '1 day'` at `fund01_2/conftest.py:220`. `job_with_root_budget` has defaults at fund01_1:159 and none at fund01_2:173.
  - The connection fixture "connect as role → yield → rollback → close" is hand-written 9 times: `base_conn`, `empty_conn` ×2, `j1_conn`, `owner_conn`, `admin_conn`, `target_conn`, `amend01 pre_conn/amended_conn`, and local `conn` in both storage-seam files.
  - `sha()` is defined twice, `Conn = psycopg.Connection[Any]` 12 times, and a 64-hex constant twice (`SHA`, `D64`).
  - **Obs.** (The drift consequence is **Judg**.)
- *Consequence:* any contract-schema change needs 3-5 coordinated edits, and silent divergence makes failures hard to interpret.
- *Correction:* one row-builder module for the contract schema, owned next to the harness, with base and integrated variants. Add one `role_conn(db, role)` context manager or fixture on `PgCluster`.
- *Consumers:* fund01_1, fund01_2, fund02_1, amend01, fund04 PG tests.

**FOUNDATION-TESTS-06 · major · test isolation (process-global state).**
- *Evidence:*
  - `fund03/conftest.py:97-123` calls `settings.configure(...)`, `django.setup()` and `sys.modules["fund03_test_urls"] = …` at import time.
  - `tests/engine/admin/admin01a1/conftest.py:24` configures Django only `if not settings.configured`, then layers `override_settings`.
  - Pytest imports every collected conftest before any test runs. In a full run the fund03 configuration therefore always wins, and admin's own configuration branch only runs when admin tests are collected alone.
  - `EFFECTS` (`fund03/conftest.py:36`) is a module-global list. Only the `client` fixture in `test_browser.py:36` clears it; `test_browser.py:179,202` build `Client()` without clearing.
  - **Obs.** (The subset dependence is inferred from pytest semantics and was not run, **Judg**.)
- *Consequence:* test outcomes can depend on which directories are collected. Moving security or admin tests changes which configuration applies.
- *Correction:* one owner of the test Django configuration (a `pytest_configure` in the root conftest, or a support module), with per-package `override_settings`. Make `EFFECTS` a fixture-yielded recorder.
- *Consumers:* fund03 browser tests, all admin01a1 tests.

**FOUNDATION-TESTS-07 · major · test readability / API boundary (white-box coupling).**
- *Evidence:*
  - fund03 identity tests read about 100 private attributes of `IdentityAuthority`. `stores()` (`test_challenge_transitions.py:18-32`) snapshots 11 private stores by string name.
  - `test_generation_transitions.py:33-58,97-126` constructs `identity._Credential`, takes `a._lock`, calls `_prepare_advance`, and patches `type(obj).__setattr__` on production record classes (:48-56). `test_account_effects.py:213-230` patches `identity.require_transition` and restores it by hand.
  - Other packages import or patch private production symbols:
    - fund04: `_canonical`, `_resolve`, `_check_keywords`, `_is_integer`, `_date_time`.
    - fund02_1: `installer._within`, `_execute`, `artifacts._read`.
    - fund01_2: `installer._execute`.
    - fund01_1 and fund01_2: `artifact._read_packaged_bytes` (5 sites).
    - amend01: `installer._amendment_objects`, `_policies`, `_rls`.
  - **Obs.** (The share of affected tests is **Judg**: roughly 60% of the identity tests.)
- *Consequence:* the corrective refactors this review will route, such as module splits or renaming private helpers, break tests even when behaviour is preserved. That weakens "all original tests' intent preserved" as the safety net. The in-process identity store is already scheduled for replacement (D-FUND03-2).
- *Correction:* add named test seams owned by the production module (an injectable byte reader or statement executor, a read-only state inspection API), or isolate the deliberate fault-injection tests in clearly named `*_fault_injection` modules. Refactor tickets must move private-symbol references in the same commit as the code.
- *Consumers:* fund03, fund04, fund02_1, fund01_x, amend01 tests.

**FOUNDATION-TESTS-08 · minor · dependency direction / test placement.**
- *Evidence:*
  - `fund02/test_e1_repairs.py:41,186` imports `engine.semantics.sem00f` and runs `journey_problems`. Lines `:337-338` import `engine.data.data00f0.sources.D202` and `engine.data.data00j0.J0_DOCUMENTS`.
  - `fund03/test_repair01d_decisions.py:229-256` tests `engine.admin.admin01a1.reader._current`, a private symbol of a higher-layer package.
  - **Obs.**
- *Consequence:* foundation tests break when data, semantics or admin change, and the admin reader's test cannot be found where its code lives.
- *Correction:* move these to the consumer packages' tests or to an integration/architecture test.
- *Consumers:* fund02, fund03, data, semantics, admin tests.

**FOUNDATION-TESTS-09 · minor · API boundary of the harness.**
- *Evidence:*
  - `tests/conftest.py:309` and `fund03/test_isolation_pg.py:52` append to the private `cluster._roles`.
  - `fund02_1/test_install_pg.py:279,291,305,318` call `pg_cluster._admin.execute`.
  - `fund03/test_isolation_pg.py:43-52` (`_binding`, `_create_roles`) re-implements `create_runtime_roles` (`tests/conftest.py:296-310`).
  - **Obs.**
- *Consequence:* the harness's cleanup contract is enforced only by convention.
- *Correction:* public `PgCluster.adopt_roles(...)` and `PgCluster.admin_execute(...)` (or `admin()` context manager); reuse `create_runtime_roles`.

**FOUNDATION-TESTS-10 · minor · naming (fixture collisions).**
- *Evidence:*
  - `empty_conn`: a tuple in `fund01_1/conftest.py:52-62`, an idle connection in `fund01_2/conftest.py:47-55`.
  - `world`: a module-scoped PG DB in `amend01/conftest.py:166`, an in-memory registry in `fund04/conftest.py:415`.
  - `owner_conn`: defined in `fund02_1/conftest.py:20` and again in `fund03/test_isolation_pg.py:91`.
  - `seed` and `rejected` are defined in two packages with different classes.
  - `T0` is `2026-01-05` in fund03, `2030-01-01` in fund04, and `now()-1min` in admin01a1.
  - `MAILBOX`/`PASSWORD` take different values in `fund03/test_account_effects.py:11,13` and `test_challenge_transitions.py:14-15`.
  - **Obs.**
- *Consequence:* consolidating or moving tests silently binds the wrong fixture.
- *Correction:* give each a unique, shape-describing name once shared support exists (FOUNDATION-TESTS-04).

**FOUNDATION-TESTS-11 · minor · naming (shared fixture vocabulary).**
- *Evidence:* `j1_db` and `amended_db`/`amended_factory`/`AmendedDb`/`build_amended_database(amend=)` (`tests/conftest.py:195-341`). The AGENTS.md lines 174, 185 and 210 instruct workers to use them. **Obs.**
- *Consequence:* the fixture vocabulary encodes design-packet and ticket history ("J1", "amended") instead of what the database contains.
- *Correction:* use `contract_schema_db`, `storage_db` (unchanged) and `isolated_db` or `tenant_rls_db`, and update AGENTS.md by a dated addition. Fixture names are a test-discovery contract (§6).

**FOUNDATION-TESTS-12 · minor · tooling / repository paths.**
- *Evidence:*
  - `ROOT = Path(__file__).resolve().parents[4]` appears in 7 slice files (3 conftests plus 4 test modules). 15 test files repo-wide use the same depth-coupled idiom.
  - The slice contains 48 hard-coded `"engine/…"` and `"docs/…"` path literals, for example `fund04/test_schemas.py:55-56`, which reads the core schema SQL by path instead of through the `fund01_1`/`fund01_2` artifact identities.
  - **Obs.**
- *Consequence:* any move that changes directory depth breaks pin tests at collection. Renaming a production directory requires a hunt for string paths.
- *Correction:* one `REPO_ROOT` in the support module. Resolve production files through module `__file__` or artifact identities, and keep design and packet paths in one table.

**FOUNDATION-TESTS-13 · minor · naming.**
- *Evidence:* `fund02/test_storage_seam_pg.py` (storage DB, `engine_p2.digest` domain) and `fund04/test_storage_seam_pg.py` (core-schema DB, `g2_contract.validated_record`, never touches the storage schema, :25,:36-61). **Obs.**
- *Consequence:* the identical names imply parallel coverage that does not exist.
- *Correction:* rename both after the behaviour they test (§3).

**FOUNDATION-TESTS-14 · minor · test isolation (rollback discipline).**
- *Evidence:*
  - `with pg_cluster.connect(...) as conn:` commits on a clean exit in psycopg 3. It is used on the shared committed `storage_db` at `fund02_1/test_install_pg.py:210-213,614-615`, where it is read-only today.
  - `SET ROLE` narrowing on fixture connections (`fund01_1/test_base_pg.py:184`, `fund01_2/test_detection_pg.py:132`, `test_integrated_guards_pg.py:438`) contradicts the harness guidance in `tests/conftest.py:90-92`. It is safe here only because the role is narrowed and the connection is then discarded.
  - The `fund02_1/conftest.py:4-5` docstring says `admin_conn` "never stands in for a privilege or RLS check", but `test_schema_pg.py:95-168` checks RLS through `admin_conn` + `SET LOCAL ROLE`.
  - `test_schema_pg.py:521-541` asserts that every table in the shared session DB is empty, so a future committing test elsewhere breaks it from a distance.
  - `fund03/test_isolation_pg.py:230` commits on a module-shared DB.
  - `test_isolation_pg.py:285,307,315` open connections without `with`.
  - **Obs.**
- *Consequence:* the harness promises that tests never share committed state (`tests/conftest.py:12-14`), but this is enforced only by convention.
- *Correction:* a single `role_conn` fixture that always rolls back. Open dedicated role connections instead of `SET ROLE`. Fix the docstring.

**FOUNDATION-TESTS-15 · minor · documentation (opaque IDs in tests).**
- *Evidence:*
  - The entire docstring of `fund03/test_identity.py:279` is `"""G3-SEC-24."""`.
  - Other unexplained IDs: `test_..._f001` (`test_isolation_pg.py:107`), "D-FUND03-4 oracle" (`amend01/test_rls_pg.py:160`), "G5 O3" (`fund01_1/test_base_behavior_pg.py:156`), "AC1..AC7" and "AC-DISABLED" in module docstrings, "U01"/"U06" (`fund04/test_evaluate.py:495,598`), and "HUMAN-H101" (`fund02_1/test_install_pg.py:6`).
  - `fund03/test_threat_coverage.py:72-78` maps threat IDs to test names by grepping `def test_` lines in source text. This does not prove the tests are collected, and it misses tests in classes or in other directories.
  - **Obs.**
- *Correction:*
  - State each invariant in words and keep the ID as a reference.
  - Drive threat coverage from markers (`@pytest.mark.threat("G3-SEC-13")`) or from the collected items.
  - A move of fund03 tests out of one directory must update `HERE.glob` (§6).

**FOUNDATION-TESTS-16 · minor · test readability (weak or tautological assertions).**
- *Evidence:*
  - `fund02/test_recheck.py:135-142` compares `review._HASHING_ENTRIES` with a list built by the same function over the same inputs (`test_review_corrections.py:154-158`), so the comparison cannot fail.
  - `fund04/test_evaluate.py:483` asserts `step < len(LIFECYCLE_PATH)`, which always holds.
  - `fund04/test_gate.py:164-165` asserts only `R1.id == "R1"`.
  - `fund04/test_registry.py:279-280` has no assertion.
  - `fund04/test_storage_seam_pg.py:76` never reads back the accepted row.
  - **Obs.**
- *Correction:* replace with assertions that can fail (a mutation check), or remove.

**FOUNDATION-TESTS-17 · minor · test readability (structure).**
- *Evidence:*
  - Case loops inside a single test instead of `parametrize`: `fund02/test_cjson.py:84-92,106-115,171-183`; `test_profiles.py:352-366`; `test_e1_repairs.py:124-151`; `amend01/test_rls_pg.py:147-200,284-295` (lambdas, no ids).
  - if/elif fault ladders inside parametrized tests: `fund03/test_mailbox_evidence.py:41-72` (18 branches), `test_challenge_transitions.py:131-154`, and early-`return` "valid neighbour" cases in `test_repair01d_decisions.py`.
  - Dispatch on table-name strings: `amend01/test_rls_pg.py:269-272` picks the column with `"scope" in table` and then rewrites the statement.
  - Long tests that assert several claims: `fund03/test_account_effects.py:18-55`, `fund01_2/test_integrated_guards_pg.py:159-190`, `fund04/test_gate.py:168-195`, `fund02_1/test_artifacts.py:66-104`.
  - **Judg.**
- *Consequence:* the first failure hides the rest, and failure ids do not name the case.
- *Correction:* use parametrize with `pytest.param(..., id=)`, keep one claim per test, and use explicit per-row statements.

**FOUNDATION-TESTS-18 · minor · duplication (oracle constants).**
- *Evidence:*
  - The pinned digest `97a70b25…` is repeated at `fund02_1/test_artifacts.py:88` and `test_install_pg.py:130`.
  - `716a8564…` is hard-coded at `fund02_1/test_schema_pg.py:322`, although it is exported as `D201_CONTRACTS_SHA256`.
  - Counts repeated without a name: 131 policies (`amend01/test_policies.py:42`, `test_apply_pg.py:138,244`); 66/71/21 artifact rows (`fund02/test_e1_repairs.py:91,105,107,182`, `test_producers.py:41`); 78 packet roots (`test_ownership.py:743`).
  - `amend01/test_apply_pg.py:220` locates a statement by index (`statements[58]`).
  - fund03 tests hard-code the identity store's 4096 cap (`test_account_effects.py:164`), which is not exported in `LIMITS`.
  - **Obs.**
- *Correction:* name each oracle once with its source, and mark deliberate independent copies as such.

**FOUNDATION-TESTS-19 · minor · tooling consistency.**
- *Evidence:*
  - The `pg` marker is applied per file by convention. No collection hook fails a test that requests `pg_cluster` without the marker, and `make test-offline` relies on `-m "not pg"` (`Makefile:29-30`).
  - The `_offline` filename suffix is used in only 2 of the offline files.
  - Tests are outside mypy.
  - **Obs.**
- *Correction:* add a `pytest_collection_modifyitems` hook that adds or validates `pg` for any item using `pg_cluster`, drop `_offline`, and consider `mypy tests/support`.

**FOUNDATION-TESTS-20 · minor · duplication (repeated architecture checks).**
- *Evidence:* "the package publishes only library entry points" and pyproject checks appear in `fund01_1/test_artifact.py:168-198`, `fund01_2/test_manifest.py:224-244` (which omits `gui-scripts`), `amend01/test_policies.py:133-146`, `amend01/test_apply_pg.py:345-346` (an offline check inside a pg module), `fund02_1/test_artifacts.py:254-263` and `fund02/test_ownership.py` (around :687-690). **Obs.**
- *Correction:* one parametrized architecture test over the packages.

**FOUNDATION-TESTS-21 · minor · test robustness.**
- *Evidence:*
  - `fund02/test_e1_repairs.py:320` asserts `"RecursionError" not in` the source text of `cjson.py`, so a comment would break it.
  - `test_ownership.py:687` greps for `"open("`.
  - `fund02/test_producers.py:107-108` holds a tombstone comment about a removed test.
  - `fund03/test_catalog.py:21` loads the packet at import time, so a pin mismatch becomes a collection error rather than a test failure.
  - **Obs.**
- *Correction:* use AST checks, delete the tombstone, and load the packet in a fixture.

## 5. Navigation exercises

| Question | Path today | Knowledge required / cost |
|---|---|---|
| Where are the tests for session revocation? | `fund03/test_identity.py` (sessions, rotation, recovery), plus `test_authorization.py` (revocation and generation in ReleaseCheck) and `test_generation_transitions.py` | You need to know that FUND03 = security and then search 3 of 14 files. Nothing in the names says "session". |
| Where is the digest-profile test for the knowledge vector? | `fund02/test_profiles.py:348-366`, but adversarial and bound cases are also in `test_second_audit.py` and `test_e1_repairs.py` | You need FUND02 = codec and the history of the review rounds. |
| Why did a fund02 test fail when I edited `amend01/installer.py`? | `fund02/test_ownership.py:32-95` allowlist; `test_review_corrections.py:170-176` asserts an exact source line | You have to know a repo-wide lint lives in the codec tests. Non-obvious. |
| Where is the shared PG harness and how do I get a DB with RLS policies? | `tests/conftest.py`: `amended_db`/`amended_factory` | You have to know "amended" = AM-02 RLS policies (AGENTS.md:210). The fixture is typed `Any`. |
| How do I seed a valid contract-schema row? | Choose between `fund01_1/conftest.py` `Seed`, `fund01_2/conftest.py` `Seed`, `amend01/conftest.py` helpers and inline SQL in `fund02_1/test_schema_pg.py` | You must work out which of four drifting copies fits your schema state. |
| Where are the test helpers for identity (store snapshot, mailbox constants)? | `fund03/test_challenge_transitions.py:14-32` (inside a test module) | Discoverable only by reading imports in other tests. |
| Find the matching test for `engine/foundation/fund04/schemas.py` | `fund04/test_schemas.py` (vendored pins + validator), plus the private-helper tests there and pin equality in `test_storage_seam_pg.py:35-48` | The name mirrors, but coverage is split across files. |
| Which Django settings do security tests run under? | `fund03/conftest.py:97-123` at import time; admin overrides in `admin/admin01a1/conftest.py:24-49` | Requires knowing pytest's conftest import order. |

## 6. Invariants a move must preserve

- **Harness module identity and path.**
  - `tests/conftest.py` is imported as `tests.conftest` (`tests/test_pg_teardown.py:81`) and loaded by path as plugin `conftest` (`tests/harness/anonymous_volume.py:26,74,79`).
  - The teardown test patches `fixture.shutil.which`, `fixture.subprocess.run` and `fixture.DSN_ENV`, and calls `pg_dsn.__wrapped__`. Moving the harness into `tests/support/` must keep these attributes reachable from the module that defines `pg_dsn`, or update both consumers.
  - `tests/test_harness_config.py:14` greps `tests/conftest.py` for exactly one `postgis/postgis:…@sha256:` digest, which must equal `.github/workflows/ci.yml`.
  - The `pyproject.toml:33` marker description and `ci.yml:2` both name `tests/conftest.py`.
- **Fixture names as a cross-package contract.** `pg_cluster`, `pg_dsn`, `j1_db`, `storage_db`, `storage_factory`, `amended_db`, `amended_factory` are used outside the slice (`tests/engine/data/data00j0/test_catalog_pg.py`) and named in AGENTS.md:165-210. Renames must update all of them in one step, or keep an alias with a removal condition.
- **The PG image digest** in `tests/conftest.py:46-48` must stay equal to CI.
- **Harness safety semantics.**
  - Role connections set the role at connection start with `-c role=` (not `SET ROLE`), and `assert_not_superuser` runs on every role connection.
  - Throwaway names get unique `secrets.token_hex` suffixes, and `drop_all` drops databases before roles.
  - "pg tests fail, never skip" without Docker or a DSN (`tests/conftest.py:149-154`).
  - The layering order is J1 install → superuser `CREATE EXTENSION postgis SCHEMA public` → storage install → `administrator_statements` → `apply_isolation` → `apply_amendment`.
- **Depth-coupled `ROOT`.** Seven slice files compute `parents[4]`; the conftests do this at `fund02/conftest.py:20`, `fund03/conftest.py:29` and `fund04/conftest.py:26`. A test-tree move that changes depth must update them, or use a shared `REPO_ROOT`.
- **Pinned bytes read by tests.**
  - The tests check these SHA-256 pins: `fund02/conftest.py:22-23` (C201/C202 contracts) and `conformance.D201_*` (through production); `fund03/conftest.py:31` (the FUND03 packet `contracts.json`); `fund02/test_ownership.py` (`PACKET_CONTRACTS_SHA256`); fund01_1/fund01_2/fund02_1 packet copies; and `fund04/test_schemas.py` (vendored selectors).
  - They read 48 literal `engine/…`/`docs/…` paths (§4-12). A production directory rename must update the `DUMPS_DIGEST_ALLOWLIST` and `DUMPS_DIGEST_SITES` keys (`fund02/test_ownership.py:32-95`) and the literal paths in `test_e1_repairs.py`, `test_review_corrections.py` and `test_second_audit.py`, without weakening the guard.
- **Sources grepped by text or line.**
  - `test_review_corrections.py:170-176` requires an exact source line to occur once in `amend01/installer.py`.
  - `test_second_audit.py:300-307` does the same for `fund02_1/installer.py`.
  - `fund03/test_threat_coverage.py:14,72-78` globs `test_*.py` only in its own directory for threat-mapped names. Splitting fund03 tests into subdirectories requires changing that glob.
- **Process-global names.** The `sys.modules["fund03_test_urls"]` and Django `ROOT_URLCONF="fund03_test_urls"` pair (`fund03/conftest.py:102,123`), and the `ENARGEIA_ROUTE_TABLE` and `ENARGEIA_TRUSTED_ORIGIN` setting names.
- **Private production symbols referenced by tests** (FOUNDATION-TESTS-07 list, plus the 11 identity store names as strings in `fund03/test_challenge_transitions.py:20-32`). Renaming any of them must update the tests in the same commit. String-named attributes are not caught by import errors.
- **Import mode.** `--import-mode=importlib` and the absence of `__init__.py` are what make `from .conftest import` and `from . import test_review_corrections` work. Adding `__init__.py` files or changing the mode changes module identity, so it must be done together with FOUNDATION-TESTS-04.
- **Test discovery.**
  - `testpaths = ["tests"]` (`pyproject.toml:31`), `-m "not pg"` for `make test-offline`, and `pytestmark = pytest.mark.pg` in the 12 `_pg` files.
  - `xfail_strict` and `--strict-markers` are enabled, so a new marker such as `threat` must be registered.
- **Shared-state assumptions.** Session-scoped `j1_db`, `storage_db` and `amended_db` are committed once. `fund02_1/test_schema_pg.py:521-541` requires that no test commits rows into `storage_db`. The amend01 `world` is module-scoped and deliberately not grant-free, so it must never be passed to a verifier test (`amend01/conftest.py:168-170`).

## 7. What could not be verified / not read

- The auditor did not personally read the 48 test modules. Four fresh reader contexts read them in full, as described in Method, and the auditor spot-checked the most load-bearing findings. Per-file line citations not in the spot-check list rely on those reads.
- No tests were run. The Django subset-dependence (FOUNDATION-TESTS-06) and the "second conftest module instance" risk (FOUNDATION-TESTS-04) are inferred from pytest semantics, not observed.
- The roughly 60% share of identity tests that are white-box (FOUNDATION-TESTS-07) is a reader estimate.
- Production modules were read only at the public-interface level the tests touch, through greps. Whether the private symbols used by tests have public equivalents was not checked exhaustively.
- Files outside the slice were consulted only where named: `tests/test_pg_teardown.py`, `tests/test_harness_config.py`, `tests/harness/anonymous_volume.py`, `tests/engine/admin/admin01a1/conftest.py`, `tests/engine/data/data00j0/test_catalog_pg.py`, `pyproject.toml`, `Makefile` and AGENTS.md.
