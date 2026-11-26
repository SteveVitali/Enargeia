# CODEORG01 slice report — `foundation-src`

Reviewed commit `ffbaf5a64f583c62c939f889b78f9877faacd558` in `/Users/stevenvitali/Enargeia-wt/codeorg-base` (read-only).
Slice: `git ls-files engine/foundation engine/__init__.py` = **48 tracked files** (43 Python, 4 pinned SQL, 1 pinned JSON).
All paths below are relative to the worktree. "O" = observation (checkable fact); "J" = judgment.

Method: the slice auditor built the import graph (AST script over all tracked `*.py`, inbound and outbound edges,
dotted-string references) and ran the pin and resource checks itself. The 43 Python files were read in full, each
line-numbered, by three forks of the same auditor. Each fork had the same brief and wrote raw notes: group A covered
storage installers plus the package `__init__`s, group B fund02+fund04 and group C fund03. The auditor then spot-checked
the load-bearing evidence lines (lock-key preimage, `_mint` import, the registry↔entitlement lazy import,
isolation→installer imports, `catalog.py:313`, the four SQL and one JSON sha256 values against their code pins).

## 1. Coverage table

| path (under `engine/`) | classification | read in full? | bytes |
|---|---|---|---|
| `__init__.py` | handwritten production (docstring only) | yes | 33 |
| `foundation/__init__.py` | handwritten production (docstring only) | yes | 53 |
| `foundation/amend01/__init__.py` | handwritten production | yes | 2262 |
| `foundation/amend01/installer.py` | handwritten production | yes | 15242 |
| `foundation/amend01/policies.py` | handwritten production | yes | 10435 |
| `foundation/fund01_1/__init__.py` | handwritten production | yes | 1595 |
| `foundation/fund01_1/apply.py` | handwritten production (test-only applier) | yes | 2221 |
| `foundation/fund01_1/artifact.py` | handwritten production | yes | 5329 |
| `foundation/fund01_1/inventory.py` | handwritten production | yes | 10172 |
| `foundation/fund01_1/sql/j1_base_lines_0001_1213.sql` | pinned resource | excluded: byte-pinned business SQL; pin + loader checked | 87374 |
| `foundation/fund01_1/sqlsplit.py` | handwritten production | yes | 5780 |
| `foundation/fund01_2/__init__.py` | handwritten production | yes | 2370 |
| `foundation/fund01_2/definition.py` | handwritten production | yes | 13948 |
| `foundation/fund01_2/installer.py` | handwritten production | yes | 22287 |
| `foundation/fund01_2/manifest.py` | handwritten production | yes | 8617 |
| `foundation/fund01_2/sql/j1_tail_lines_1214_1853.sql` | pinned resource | excluded: byte-pinned; pin + loader checked | 86744 |
| `foundation/fund02/__init__.py` | handwritten production | yes | 3391 |
| `foundation/fund02/cjson.py` | handwritten production | yes | 17369 |
| `foundation/fund02/conformance.py` | handwritten production (vector oracle + pinned loader) | yes | 7434 |
| `foundation/fund02/producers.py` | handwritten production | yes | 9301 |
| `foundation/fund02/profiles.py` | handwritten production | yes | 23120 |
| `foundation/fund02/refs.py` | handwritten production | yes | 12787 |
| `foundation/fund02/values.py` | handwritten production | yes | 2515 |
| `foundation/fund02_1/__init__.py` | handwritten production | yes | 2949 |
| `foundation/fund02_1/artifacts.py` | handwritten production | yes | 12289 |
| `foundation/fund02_1/definition.py` | handwritten production | yes | 5161 |
| `foundation/fund02_1/installer.py` | handwritten production | yes | 32982 |
| `foundation/fund02_1/sql/d201_schema.sql` | pinned resource | excluded: byte-pinned; pin + loader checked | 64866 |
| `foundation/fund02_1/sql/platform_overlay.sql` | pinned resource (AM-01 amended copy) | excluded: byte-pinned; pin + loader checked | 84757 |
| `foundation/fund03/__init__.py` | handwritten production | yes | 2418 |
| `foundation/fund03/authorization.py` | handwritten production | yes | 15431 |
| `foundation/fund03/browser.py` | handwritten production | yes | 18736 |
| `foundation/fund03/catalog.py` | handwritten production | yes | 16443 |
| `foundation/fund03/context.py` | handwritten production | yes | 4246 |
| `foundation/fund03/identity.py` | handwritten production | yes (1654 lines, 3 chunks) | 74203 |
| `foundation/fund03/isolation.py` | handwritten production | yes | 18485 |
| `foundation/fund03/opaque.py` | handwritten production | yes | 2477 |
| `foundation/fund03/passwords.py` | handwritten production | yes | 2790 |
| `foundation/fund03/services.py` | handwritten production | yes | 7766 |
| `foundation/fund04/__init__.py` | handwritten production | yes | 2370 |
| `foundation/fund04/catalog.py` | handwritten production | yes | 12502 |
| `foundation/fund04/entitlement.py` | handwritten production | yes | 3149 |
| `foundation/fund04/evaluate.py` | handwritten production | yes | 24856 |
| `foundation/fund04/records.py` | handwritten production | yes | 12952 |
| `foundation/fund04/registry.py` | handwritten production | yes | 26968 |
| `foundation/fund04/rules.py` | handwritten production | yes | 5387 |
| `foundation/fund04/schemas.json` | pinned resource (extraction of F1/F2/F3/F6 selectors) | excluded: content; top-level metadata + loader checked | 57057 |
| `foundation/fund04/schemas.py` | handwritten production | yes | 9435 |

Totals: 43 handwritten production files read in full (490,256 bytes). 5 pinned resources were excluded from content
review, with their pins and loaders checked.

Pin check (O, `shasum -a 256` at the commit; all match their code pins):
- `j1_base…sql` `88bc676d…1edf` = `BASE.sha256` `fund01_1/artifact.py:54`.
- `j1_tail…sql` `6d8c5bc5…70fd` = `TAIL.sha256` `fund01_2/manifest.py:55`. The whole-file `INTEGRATED` is at
  `manifest.py:78-86`, with `sequence_sha256` at :84.
- `d201_schema.sql` `ea84e76e…c480` = `D201_SCHEMA.sha256` `fund02_1/artifacts.py:80`.
- `platform_overlay.sql` `cdffa6b4…ad19` = `PLATFORM_OVERLAY.sha256` `fund02_1/artifacts.py:67`. The AM-01 substitution
  record is at :125-137.
- `fund04/schemas.json` `cccb4fbb…5c47`. **No code pin** exists for these bytes. `fund04/schemas.py:33-38`
  `SOURCE_SHA256` pins only the upstream `docs/design/F*_artifacts/P01_contract.json` sources, and only tests
  re-verify those (`tests/engine/foundation/fund04/test_schemas.py:37-59`).
- The design-source files behind each SQL pin (J1 `P01_schema.sql` 45f3d52f, overlay source 6ab3d5b1, D201-schema
  ea84e76e) exist tracked and match by hash.
- Three database-deparse digests depend on a live PG18 and were **not re-run**: `INTEGRATED_DEFINITION_SHA256`
  `fund01_2/definition.py:39`, `STORAGE_DEFINITION_SHA256` `fund02_1/definition.py:34` and `AM02_POLICY_DIGEST`
  `amend01/installer.py:68`.

Loaders (O): all four SQL files and `schemas.json` load through `importlib.resources.files(__package__)`:
`fund01_1/artifact.py:86`, `fund01_2/manifest.py:150`, `fund02_1/artifacts.py:238` and `fund04/schemas.py:63`.
Wheel config: `pyproject.toml` `[tool.hatch.build.targets.wheel] packages = ["engine"]`. `.gitignore` excludes none of
these files. Whether the wheel actually contains them was **not** built or verified.

## 2. Responsibility map

Dependency graph within the slice (O, from AST):
`fund01_1 ← fund01_2 ← fund02_1 ← fund03.isolation ← amend01`. Separately, `fund02` (no engine imports) ←
`fund04.{evaluate,schemas}`, and `fund03.authorization ← fund04.evaluate`. There is one runtime cycle,
`fund04.registry ↔ fund04.entitlement`, broken by a function-local import at `registry.py:501`.
No foundation module imports `engine.data|semantics|admin`.

| package / module | owns (domain terms) | public symbols imported by other packages (importers) | engine imports | resources / repo paths | wheel? |
|---|---|---|---|---|---|
| `engine/__init__.py`, `engine/foundation/__init__.py` | Docstrings only. `foundation` says "Denied physical storage foundation (FUND01.*)" (`foundation/__init__.py:1`), which is stale: the package also holds codecs, security and use-policy | — | — | — | yes |
| `fund01_1` | Pinned first 1213 lines of the J1 core-schema SQL (`artifact`); generic SQL statement splitter (`sqlsplit`); pg_catalog inventory of declared vs installed objects, plus the fail-closed `LATER_GUARDS` probe (`inventory`); test-only `apply_base_fragment` (`apply`) | `Statement`, `split_statements`, `SqlSplitError`, `BASE`, `BaseArtifact`, `load_base`, `assembly_binding`, `verify_assembly_binding`, `catalog_interface`, `catalog_objects`, `declared_objects`, `missing_later_guards`, `refuse_incomplete_installation`, `SchemaObjects` → fund01_2.{definition,installer,manifest}, fund02_1.{artifacts,installer}; tests | none | `sql/j1_base…sql` via `__package__`; `docs/research/J1_artifacts/P01_schema.sql` is provenance metadata only | yes |
| `fund01_2` | Reassembles and verifies the full J1 core schema (`g2_contract`, `j1_contract`) as base + tail (`manifest`); definition snapshot/digest machinery, `safe_search_path`, `non_owner_privileges`, typed projections (`definition`); atomic `install`/`dry_run`/`verify_installation`/`require_complete_installation`/evidence plus `MIGRATION_LOCK_KEY` (`installer`) | package: `INTEGRATED`, `INTEGRATED_DEFINITION_SHA256`, `assemble`, `definition_digest`, `declared_function_bodies`, `installed_*`, `InstallationReport`, `MIGRATION_LOCK_KEY`, `verify_installation` → fund02_1. Submodules: `.definition.{safe_search_path,SAFE_SEARCH_PATH,SCHEMAS,non_owner_privileges}` → fund02_1.installer, amend01.installer, fund03.isolation; `.installer.{MIGRATION_LOCK_KEY,InstallationReport}` → amend01, fund03.isolation; `tests/conftest.py` (`j1_db`) | fund01_1 | `sql/j1_tail…sql` via `__package__` | yes |
| `fund02_1` | Installs and verifies the platform overlay schema (`platform_contract`) and the engine storage schema (`engine_p2`, "D201"), its catalog registration row, the AM-01 byte substitution and the declared J1 delta | `NEW_SCHEMAS`, `require_complete_installation`, `verify_installation` → fund03.isolation; `tests/conftest.py` (`storage_db`, `storage_factory`); tests | fund01_1, fund01_2 (+ `.definition` submodule) | `sql/platform_overlay.sql`, `sql/d201_schema.sql` via `__package__` after `removeprefix(f"{_PKG}/")` (`artifacts.py:236`). `docs/design/...` and `docs/build/planning/.../AM-2026-11-17-operator-rulings.md` are metadata only | yes |
| `fund02` | Engine codecs: strict engine-cjson/1 parser and canonical encoder (`cjson`); the 14 D201 digest profiles plus 12 owner-record subject projections (`profiles`); typed D201/C201/C202 refs and schema-ID constants (`refs`); decimal/currency literals (`values`); producer-codec identities and ref↔body binding checks (`producers`); D201 codec/digest vector oracle plus the general `load_source(bytes, sha256, name)` pinned loader (`conformance`) | `cjson.{Json,JsonNumber,CodecError,MAX_NESTING_DEPTH,MAX_NUMERIC_TOKEN,parse,encode}` → data00f0, data00f1, data00j0, sem00f, admin01a1.accounts, fund04. `refs.*` → data00f1, data00j0 (schema IDs), sem00f, admin01a1.account_contract, fund04.evaluate. `producers.*` → data00f0.adapter, data00f1.{a3,factory,resolution}, sem00f.journey. `conformance.load_source` → admin01a1.{catalog,account_contract}. `profiles`/`values` → tests only | none | none at runtime. `conformance.py:21-24` `D201_CONTRACTS_PATH`/`D201_FIXTURES_PATH` are constants read by test conftest (`ROOT / path`). The admin callers read `docs/` themselves (checkout-only on their side) | yes |
| `fund03` | Security. `catalog`: permission/role/operation/lifecycle/limits vocabulary plus E201 authoring permissions. `context`: `SecurityContext` plus mint seal. `authorization`: ReleaseCheck/NoticeReleaseCheck, `Decision` seal, `CurrentControl` and `UNAVAILABLE_UNTIL_OPS01`. `identity`: in-process `IdentityAuthority` covering signup, mailbox verification, sessions, API keys, account actions, recovery, email change and rate limits. `opaque`: secrets, identifiers, HMAC `DigestKey`. `passwords`: Django hasher wrapper. `services`: service credentials plus support grants plus agent tool allowlist. `browser`: route classes, origin proof, CSP, Django settings and middleware. `isolation`: PG runtime roles/grants, isolation verifier, `tenant_transaction` | → admin01a1.accounts (`passwords`, `LIMITS`, `ROLE_PERMISSIONS`, `SecurityContext`, `SafeFailure`, `new_identifier`); .reader (`CurrentAuthority`, `context_problem` [not in `__all__`], `LIMITS`, `OWNING_COMMAND`, `authoring_permission`, `SecurityContext`, `IdentityAuthority`); .routes (`RequestClass`, `Route`, `RouteTable`); .runtime (`Delivery`, `IdentityAuthority`, `DigestKey`); .settings (`DJANGO_SECURITY_SETTINGS` + dotted middleware string); .urls (`SafeFailure`, `new_identifier`). `authorization.CurrentControl` → fund04.evaluate. `isolation.{RUNTIME_FUNCTIONS,RoleBinding,IsolationVerificationError,require_isolated_installation,verify_isolation}` → amend01; `tests/conftest.py` | `isolation` → fund01_2.{definition,installer}, fund02_1 | none. Importing the package pulls Django (`passwords.py:16`) via eager `__init__.py:26` | yes |
| `fund04` | Source-use policy: F1 UseEvaluation evaluator, F2 PolicyBinding gate, F3 gate failure, seal (`evaluate`); append-only in-process `PolicyRegistry` (`registry`); vocabularies and declared readings (`catalog`); typed F1 views plus time/freeze helpers (`records`); scope rules (`rules`); entitlement bounds (`entitlement`); its own closed JSON-Schema-subset validator over `schemas.json` (`schemas`) | **No production consumer** (O: none in `engine/` outside fund04). Tests: `tests/engine/foundation/fund04/*`, `tests/engine/data/data00f0/test_repair01c_second_audit.py` (`fund04.schemas`, validator parity), one `tests/engine/semantics` import | fund02.cjson, fund02.refs.NativeRef, fund03.authorization.CurrentControl | `schemas.json` via `__package__`, loaded at import (`schemas.py:89`) | yes |
| `amend01` | Row-level-security policy migration "AM-02": writer-only tenantless path for `validated_writer`, forced tenant RLS on 9 `engine_p2` tables; generated policy SQL (`policies`); apply/verify/require (`installer`) | `tests/conftest.py` (`amended_db`, `amended_factory`); tests | fund01_2.{definition,installer}, fund03.isolation | none | yes |

Checkout-only edges touching the slice (O): the fund02 vector tests read `docs/design/engine-phase2/D201-*.json`, the
fund03 test conftest reads `docs/build/planning/v09/packets/FUND03/contracts.json` (`tests/.../fund03/conftest.py:30,128`),
and `fund04/test_schemas.py` re-hashes the `docs/design/F*` sources. Production foundation code reads no repo-relative
path.

## 3. Naming

| current name | real responsibility | candidates | rationale / note |
|---|---|---|---|
| `engine/foundation/` | Grab-bag layer of four domains (storage schema, codecs, security, use policy) | Drop as a container; promote each domain (e.g. `engine/database`, `engine/codec`, `engine/security`, `engine/policy`) | J: "foundation" is a layer label, not a responsibility, and its docstring is stale (FUND01.* only) |
| `fund01_1` | Pinned core-schema base SQL + SQL splitter + catalog inventory | Split: `database/sql_script.py`, `database/catalog_inventory.py`, core-schema step resource | Three unrelated jobs grouped by originating ticket |
| `fund01_2` | Install/verify the core contract schemas | `database/migrations/core_schema`, `core_schema_installer` | — |
| `fund02_1` | Install/verify the platform overlay + engine storage schemas | `database/migrations/engine_storage`, `platform_and_engine_schema` | — |
| `amend01` | Tenant RLS + writer policy migration | `database/migrations/row_security`, `tenant_rls_policies` | "amend01" names a process event, not content |
| `fund02` | Canonical JSON, digest profiles, typed refs | `engine/codec` (or `engine/canonical`) | ADR-007 already says "codec" |
| `fund03` | Authentication, authorization, transport security, DB isolation | `engine/security` (possibly split identity/access) with isolation moved to `database` | ADR-008 title states the three concerns |
| `fund04` | Source-use policy authority/evaluator | `engine/policy`, `engine/source_use`, `engine/usage_policy` | F2/F3 vocabulary is "PolicyBinding/PolicyGateFailure" |
| `sql/j1_base_lines_0001_1213.sql`, `j1_tail_lines_1214_1853.sql` | Two halves of one canonical core-schema file | `core_schema.base.sql` / `core_schema.tail.sql` | Line ranges are provenance. **Filename is inside the pinned `artifact_path`** (see -10) |
| `sql/d201_schema.sql` | Engine storage schema | `engine_storage.sql` | Same `artifact_path` caveat. `platform_overlay.sql` is fine |
| `J1_DELTA`, `j1_delta_problems` | Declared changes the engine schema makes in core schemas | `CORE_SCHEMA_CHANGES`, `core_schema_change_problems` | — |
| `D201_SCHEMA`, `D201_HANDLE_REGISTRATION`, `D201_CONTRACTS_*`, `D201_SEARCH_PATH` | Engine storage artifacts/constants | `ENGINE_SCHEMA`, `SOURCE_RECORD_HANDLE_REGISTRATION`, `ENGINE_CONTRACTS_*` | — |
| `AM02_POLICY_DIGEST`, `AM_01`/`SOURCE_AMENDMENTS` | RLS policy shape digest; page-token-guard byte fix | `ROW_SECURITY_POLICY_DIGEST`, `PAGE_TOKEN_GUARD_FIX` | — |
| `LATER_GUARDS`, `LaterGuard`, `missing_later_guards` | Tail-only objects proving install completeness | `COMPLETENESS_GUARDS`, `missing_completeness_guards` | — |
| `SUCCESSORS`, `SuccessorArtifact`, `load_successor`, `SuccessorIntegrityError` | SQL artifacts installed after core | `STORAGE_ARTIFACTS`, `load_storage_artifact` | — |
| `BaseIdentity.completion_owner = "FUND01.2"` (`fund01_1/artifact.py:49`) | Ticket ID stored as data | Remove or a domain value | Not in the binding fields; check evidence use before changing |
| `cjson` | engine-cjson/1 codec | keep, or `canonical_json` | **Legitimate spec codec ID** (`CODEC_ID "engine-cjson/1"`) |
| `profiles` | Digest subject profiles | `digest_profiles`, `digests` | Ambiguous alone |
| `producers` | Producer-codec identities + ref/body binding checks | `bindings`, `artifact_identity` | — |
| `values` | Decimal/currency literal validation | `literals` (matches `LiteralError`) | "value" is overloaded in a JSON codec |
| `conformance` | Vector oracle + production pinned loader | Split: `load_pinned_json` → codec; vectors → `codec/vectors` or test support | — |
| `C201Ref`, `C201Digest`, `C202ArtifactRef`, `PortVersionRef`, `PortNativeRef`, `*_SCHEMA_ID` | Refs whose wire identity is defined by contracts C201/C202/D201 | Domain aliases such as `ObservationRef`/`ArtifactRef` | **Spec contract IDs**, which also appear in wire `kind`/`$id`. Integrator decides; values are immutable |
| `F1_URI`, `F2_URI`, `F3_URI`, `F6_URI`, `USE_EVALUATION` | Schema URIs (use authority, policy binding, gate failure, lineage) | `USE_AUTHORITY_SCHEMA`, `POLICY_BINDING_SCHEMA`, `GATE_FAILURE_SCHEMA`, `LINEAGE_SCHEMA`, `USE_EVALUATION_SCHEMA` | URI strings fixed; Python names free |
| `UNAVAILABLE_UNTIL_OPS01` (`fund03/authorization.py:59`) | Fail-closed CurrentControl witness | `CONTROL_UNAVAILABLE`, `DENY_ALL_CONTROL` | Future ticket ID in a public symbol; keep the same object |
| `catalog.py` ×3 (fund03, fund04, `admin01a1`) | Permissions vocabulary / policy vocabulary / E201 catalog | fund03 → `permissions.py` (+ `lifecycles.py`, `limits.py`); fund04 → `vocabulary.py` | Three meanings for one name |
| `fund04/evaluate.py` | Evaluator + gate + seal + adapters | `evaluation.py` + `gate.py` | Verb module name next to functions `evaluate_use`/`fund03.authorization.evaluate` |
| `fund03/opaque.py` | Secrets, identifiers, HMAC verifier | `tokens.py`, `opaque_secrets.py` | Avoid `secrets.py` (shadows stdlib) |
| `fund03/services.py` | Service credentials (+ support grants, agent allowlist) | `service_credentials.py`, plus `support_access.py`, `agent_sandbox.py` | "services" reads as a service layer |
| `fund03/browser.py` | HTTP transport security + Django adapter | `http_security.py` / `browser_security.py` (spec term); adapter → web package | — |
| `fund03/isolation.py` | PG roles/grants + `tenant_transaction` | `database/isolation.py`, `db_roles.py` | — |
| `fund03/context.py` | `SecurityContext` + mint seal | `security_context.py` | — |
| `G3_PERMISSIONS`, `G3_ROLE_PERMISSIONS`, `J1_CUSTOMER_PERMISSIONS` (`fund03/catalog.py:21,30,85`) | Permission layers by source contract | `BASE_PERMISSIONS`, `CUSTOMER_PERMISSIONS` | Spec-layer IDs; defensible with provenance |
| Legitimate terms (keep) | DB schema names `g2_contract`, `j1_contract`, `platform_contract`, `engine_p2`; role names (`serving_gateway`, `validated_writer`…); `app.tenant_id`; `passwords`, `authorization`, `identity`, `manifest`, `platform_overlay`, RLS, `search_path` | — | Storage/wire identities or plain domain words |
| Tests (pointer for the test slice) | `fund02/test_e1_repairs.py`, `test_recheck.py`, `test_review_corrections.py`, `test_second_audit.py`; `fund03/test_repair01d_decisions.py`; `fund04/test_codec_bounds.py` | Behavior names | Grouped by review round, not behavior. Bodies not read here |

## 4. Findings register

Major findings 01–10, minor findings 11–34.

**FOUNDATION-SRC-01 · major · naming.** *Observation:* the seven production packages are named by ticket: `fund01_1`,
`fund01_2`, `fund02_1`, `fund02`, `fund03`, `fund04` and `amend01`. Their docstrings open with ticket IDs, for example
`fund02/__init__.py:1` "FUND02 —" and `fund04/__init__.py:1`. Their umbrella `foundation/__init__.py:1` describes only
FUND01.* storage. *Consequence:* "where is canonical JSON / login / use policy / the schema installer" can only be
answered through the AGENTS.md ticket crosswalk or by grep. *Direction:* domain packages; see §3 and items 02, 04 and
07. *Consumers:*
- production: data00f0, data00f1, data00j0, sem00f and admin01a1 (6 modules);
- foundation internals;
- `tests/conftest.py` and about 150 test import edges;
- AGENTS.md engineering commands.

*Judgment:* the target names.

**FOUNDATION-SRC-02 · major · cohesion.** *Observation:* four sibling packages (`fund01_2`, `fund02_1`, `amend01`,
plus `fund03/isolation.py`) form one ordered database-migration chain: core schema → storage → grants → RLS. That
order is written down only in prose and in fixture chaining in `tests/conftest.py` (`j1_db` → `storage_db` → isolated
→ `amended_db`). *Consequence:* no single place states or runs "set up the database". *Direction:* one database owner
with named migration steps and a composed install entry point; keep each step's pinned checks. *Judgment.*

**FOUNDATION-SRC-03 · major · sole-owner/duplication.** *Observation:* the three installers repeat the same skeleton:
- `_run`: `fund01_2/installer.py:207-225`, `fund02_1/installer.py:259-279`, `amend01/installer.py:171-197`;
- isolation level + advisory lock: `fund01_2:233-235`, `fund02_1:286-288`, `amend01:176-177`;
- `_execute` error wrapping: `fund01_2:371-380`, `fund02_1:496-511`, `fund01_1/apply.py:44-52`;
- privilege/default-ACL query: `fund01_2:487-508` vs `fund02_1:606-641`;
- `_object_difference`: `fund01_2:424-430` vs `fund02_1:557-563`;
- schema-usable and function-body checks.

Byte verification also exists three times: `fund01_1/artifact.py:89-107`, `fund01_2/manifest.py:153-173` and
`fund02_1/artifacts.py:243-265`. *Consequence:* any hardening fix must be found and applied in three places, and
drift is already visible: `fund02_1` checks owner SUPERUSER/members and `fund01_2` does not. *Direction:* one
migration runner (transaction, lock, execute, report) and one pinned-SQL artifact verifier. **Keep both pinned
sequence-digest algorithms**: dict records in `manifest.py:231-234` and lists in `artifacts.py:272-275`. *Judgment*
on the fix.

**FOUNDATION-SRC-04 · major · dependency direction.** *Observation:*
- `fund03/isolation.py:46-49` imports the storage installers `fund01_2.definition`, `fund01_2.installer` and
  `fund02_1`;
- `amend01/policies.py:33` and `amend01/installer.py:48-54` import `fund03.isolation` back;
- `fund03/__init__.py:26` deliberately omits `isolation`.

*Consequence:* storage → security → storage-migration layering. Importing security's isolation pulls in psycopg and
all installers, and `RoleBinding`/`RUNTIME_FUNCTIONS` (role data needed by RLS) are owned by the security package.
*Direction:* put grant isolation with the database owner as a migration step. Put `RoleBinding` in a small module
that both depend on. Expose `tenant_transaction` (`isolation.py:336`) from the runtime DB-access owner. Pure security
should not import installers. *Consumers:* amend01, `tests/conftest.py`, `test_isolation_pg.py`. *Judgment.*

**FOUNDATION-SRC-05 · major · API boundary.** *Observation:* cross-package imports reach into submodules for names
the packages do not export:
- `fund01_2.definition.{SAFE_SEARCH_PATH,SCHEMAS,non_owner_privileges,safe_search_path}` (`fund02_1/installer.py:61-66`,
  absent from `fund01_2/__init__.py` `__all__`);
- `fund01_2.installer.{MIGRATION_LOCK_KEY,InstallationReport}` (`amend01/installer.py:46-47`, `fund03/isolation.py:47`);
- `fund02_1.artifacts.{deferred_body_check,POSTGIS_EXTENSION}`, which are not exported;
- the J1 `InstallationReport` reused as the storage and AM-02 report type (`fund02_1/installer.py:184`,
  `amend01/installer.py:101-146`);
- the private seal factory `_mint` imported across modules (`fund03/identity.py:42` from `context.py:82`) and
  monkeypatched by `tests/engine/admin/admin01a1/test_owner_eligibility.py:43`;
- `authorization.context_problem` (`:174`, not in `__all__` at :378-390) imported by `admin01a1/reader.py:10`.

*Consequence:* there are no stable seams, so a move breaks importers by path, and a split could silently create a
second seal sentinel. *Direction:* explicit public modules for shared migration primitives (report, lock key, search
path, definition snapshot); explicit seal ownership (authenticator and context together, or a documented internal
`mint` API); export `context_problem`.

**FOUNDATION-SRC-06 · major · large mixed-responsibility file.** *Observation:* `fund03/identity.py` is 1654 lines,
and one class runs from line 256 to 1641. Internal map:
- `SafeFailure`: 53-63;
- private store rows: 79-166;
- challenge timing: 168-211;
- `RateWindow`: 230-251;
- signup and mailbox verification, including public-wire adapters `_wire_challenge` 471 and `verify_mailbox_token` 558:
  302-627;
- sessions: 628-711;
- API keys: 713-811;
- account actions and suspend: 812-906;
- reset and compromise recovery: 907-1030;
- authorize: 1031-1049;
- "internals" (`_authenticate` 1099, `_revoke` 1311, generation advance 1350-1396, `_mutate` 1398): 1050-1467;
- **email change, placed after the internals banner**: 1468-1519;
- challenge helpers: 1520-1587;
- record readers: 1589-1641.

*Consequence:* storage dicts, domain rules, rate limiting and public-wire shaping are interleaved, so a reviewer cannot
find a flow by section. *Direction:* an `identity/` package split by flow over one store and lock, keeping
`IdentityAuthority` as the façade so the single-lock semantics and the import path survive. *Consumers:*
admin01a1.{accounts,reader,runtime,urls}; 8+ test modules. *Judgment* on the split.

**FOUNDATION-SRC-07 · major · domain vs transport.** *Observation:*
- `fund03/browser.py` mixes pure origin and route policy (37-299) with `DJANGO_SECURITY_SETTINGS` (302-322) and Django
  `BrowserSecurityMiddleware` (334-454);
- domain `identity.py:273` lazily imports `browser.parse_origin`;
- `SafeFailure` carries an HTTP `status` (`identity.py:53-63`);
- `authorization.py:36-44` has a `STATUS` code→HTTP map and `Decision.status` (:141).

*Consequence:* the admin transport cannot own its status mapping, and the security domain cannot be used without HTTP
and Django vocabulary. *Direction:* keep the pure transport-proof policy and move the Django adapter (middleware and
settings) to the web/admin transport package. Put origin parsing in a neutral module and map code→status at the edge,
keeping the exact codes and statuses. *Consumers:* admin01a1.{settings (dotted string :22), routes, urls, accounts};
`tests/engine/foundation/fund03/conftest.py:111` (dotted string). *Judgment.*

**FOUNDATION-SRC-08 · major · sole-owner/duplication.** *Observation:* there are two JSON Schema validators.
`fund04/schemas.py:154-217` is a hand-written subset that asserts `format: date-time`. `data00f0.f0_validator` is
described in AGENTS.md as "the only fixture-schema validator". The F2 schema `urn:enargeia:schema:F2:1.0.0` is held
twice: extracted into `fund04/schemas.json`, and in the DATA00J0 registry from the docs bytes. Only a cross-test keeps
the two validators in step (`tests/engine/data/data00f0/test_repair01c_second_audit.py:589-603`), and the documented
divergence is lone surrogates. *Consequence:* one schema URI has two authorities, and every validator fix needs two
implementations plus a parity test. *Direction:* integrator decides. Either fund04 validates through the shared
validator (with a format-assertion option), or fund04's validator is declared as the policy-record validator behind
a named, enforced boundary. *Judgment.*

**FOUNDATION-SRC-09 · major · dependency direction.** *Observation:* `fund04/evaluate.py:36` imports
`fund03.authorization.CurrentControl`, a one-method Protocol. Importing `fund03` eagerly imports Django through
`fund03/__init__.py:26` → `passwords.py:16`, so loading the policy evaluator loads Django. `release_policy`
(`evaluate.py:645`) adapts policy results to the FUND03 ReleaseRequest. fund04 has no production consumer yet.
*Consequence:* the policy domain depends on the security/transport package. *Direction:* move the control-witness
Protocol to a neutral operations/control owner and keep the adapter at the security edge. Severity is borderline
(*judgment*); it is rated major because it fixes the layering the target must encode.

**FOUNDATION-SRC-10 · major · invariant risk (blocks a naïve move).** *Observation:* package location and ticket IDs
are baked into identities:
- `BASE.artifact_path`, `TAIL.artifact_path` and `_PKG` hard-code `engine/foundation/fund01_1|fund01_2|fund02_1`
  (`fund01_1/artifact.py:53`, `fund01_2/manifest.py:54`, `fund02_1/artifacts.py:60-77`);
- `artifact_path` is in `_BINDING_FIELDS` (`artifact.py:110-120`) and so in installation evidence, which
  `verify_installation_evidence` compares (`fund01_2/installer.py:193-195`, `fund02_1/installer.py:237`);
- `_read` derives the resource name from `artifact_path` (`artifacts.py:236`);
- `MIGRATION_LOCK_KEY` hashes `b"enargeia:fund01.2:j1-integrated-installation"` (`fund01_2/installer.py:65-69`).

*Consequence:* moving or renaming the packages or SQL files changes the evidence identity and breaks verification of
stored evidence, unless provenance is decoupled from the package location. *Direction:* an explicit ADR decision.
Either keep the recorded `artifact_path` strings as frozen provenance separate from the resource lookup, or re-pin.
Keep the lock-key preimage literal; never re-derive it from a new name.

**FOUNDATION-SRC-11 · minor · naming.** Three `catalog.py` modules with three meanings: `fund03/catalog.py`
(permissions), `fund04/catalog.py` (policy vocabulary) and `engine/admin/admin01a1/catalog.py` (E201). Rename by
content.

**FOUNDATION-SRC-12 · minor · types/naming.** `VersionRef` names two different shapes: `fund02/refs.py:122`
{kind,id,version,digest} and `fund04/records.py:68` {id,version}. `fund04/evaluate.py` uses both packages. Rename the
F1 one (for example `RecordVersion`).

**FOUNDATION-SRC-13 · minor · cycle.** `fund04/registry.py:501` imports `.entitlement` inside a function, and
`entitlement.py:20-21` imports registry types under `TYPE_CHECKING`. That is a real runtime cycle. Move the value types
(`CustomerEntitlement`, `PolicySnapshot`, `DecisionEntry`, `Delegation`, `SourceHold`) out of `registry.py`.

**FOUNDATION-SRC-14 · minor · API boundary/errors.** `fund02/conformance.py:33` `load_source` is a general
pinned-bytes loader imported by production admin code (`admin01a1/catalog.py:17`, `account_contract.py:14`), yet it
lives in the D201 vector-oracle module (`conformance.py:1-9`) and raises a bare `ValueError` (:37), unlike the
package's typed errors. Move it to a resource/codec module with a typed error.

**FOUNDATION-SRC-15 · minor · duplication (pins/constants).** The D201-contracts sha256 `716a8564…` is pinned in four
places: `fund02/conformance.py:22`, `fund02_1/artifacts.py:167`, inside the `fund02_1/definition.py:45-48` SQL text
and `engine/data/data00j0/sources.py:89`. `D201_CONTRACTS_PATH` is defined twice (`conformance.py:21`,
`artifacts.py:166`), `ALLOWED_NON_OWNER_PRIVILEGE` twice (`fund01_2/installer.py:74`, `fund02_1/definition.py:73`),
`_declared_keys` (`amend01/installer.py:235`) duplicates `_policy_keys` (`policies.py:214`), and the comment-skip logic
exists twice (`fund01_1/inventory.py:205-218` is not nesting-aware, `sqlsplit.py:117-166` is). Use one
pinned-source table and single definitions.

**FOUNDATION-SRC-16 · minor · cohesion.** `fund04/evaluate.py` (690 lines) mixes request types, the evaluation
algorithm, the seal (`_SEALED` WeakKeyDictionary :209), the F2 gate (:590), the FUND03 adapter (:645) and the
identity adapters (:652-667). Split into evaluation, gate+seal and adapters. *Judgment* on cohesion, not size.

**FOUNDATION-SRC-17 · minor · cohesion.** `fund02/profiles.py` (546 lines) combines the profile registry with 12
owner-record projections for owners not yet built. Low priority; a per-family layout is an option. *Judgment.*

**FOUNDATION-SRC-18 · minor · mutable state.** `fund04/catalog.py:59,128,203` `ACT_DIMENSIONS`, `UNRESOLVED_USES`
and `FORWARD_TRANSITIONS` are plain `dict`s marked `Final`, while elsewhere the code uses `MappingProxyType`
(`fund02/profiles.py:81`). Freeze them.

**FOUNDATION-SRC-19 · minor · side effects.** `fund04/schemas.py:89` reads and parses `schemas.json` at import, and
`catalog.py:24-43` derives enums at import. The JSON bytes themselves are not hash-checked in code. Use a lazy cached
loader and pin the JSON digest, or record why it is not pinned.

**FOUNDATION-SRC-20 · minor · dead runtime data.** `fund04/catalog.py:167-184` `HISTORICAL_TORONTO_USE_DECISIONS`
is never consulted by the evaluator; only tests reference it. Move it to the tests or the docs.

**FOUNDATION-SRC-21 · minor · API breadth.** The `__init__` re-exports are broad. fund01_1 exports 23 names,
fund01_2 29, fund02_1 35 and amend01 21, including test-only pins (`J1_DELTA`, `SUCCESSORS`,
`TYPED_DOCUMENT_PROJECTIONS`). `fund02/__init__.py:22`, `fund03/__init__.py:26` and `fund04/__init__.py:25` also
re-export whole submodules, so every symbol has two import paths (for example, `admin01a1/accounts.py` imports
`CodecError` from both `fund02` and `fund02.cjson`). Meanwhile genuinely shared helpers are not exported (-05). Design
one public surface per package.

**FOUNDATION-SRC-22 · minor · documentation/naming.** Ticket IDs appear in production names, data and messages:
- `UNAVAILABLE_UNTIL_OPS01` (`authorization.py:59`; `identity.py:25,270`);
- `completion_owner="FUND01.2"` (`artifact.py:49`);
- "owned by FUND01.2" (`inventory.py:8,183`);
- consumer lists such as "Consumers (DISC01, DISC03, SEM04 …)" (`fund04/__init__.py:21-22`);
- "ADMIN01A1 mounts…" (`identity.py:8`).

Use domain wording and keep ticket/ADR IDs as provenance comments. Rename the sentinel but keep the object.

**FOUNDATION-SRC-23 · minor · error handling.**
- Installers: 13 exception classes with no common base (Installation/Storage/Amendment
  Refused/Failed/Verification, `BaseApplicationError`, `IncompatibleServerError`, `BaseIntegrityError`,
  `ManifestIntegrityError`, `SuccessorIntegrityError`, `SqlSplitError`, `IncompleteInstallationError`).
- Bare `RuntimeError` at `inventory.py:144`; bare `ValueError` in `verify_installation_evidence`
  (`fund01_2/installer.py:188-197`, `fund02_1/installer.py:234-253`).
- `assert row is not None` on database results (`fund01_2/definition.py:112`, `fund01_2/installer.py:320`,
  `fund02_1/installer.py:386,632`). These vanish under `-O`.
- Security: seven refusal shapes (`SafeFailure`, `Decision`+`STATUS`, `TransportDecision`, `ServiceAuthError`,
  `ContextShapeError`, `TransitionRefusedError`, and `PasswordPolicyError` re-wrapped via `str(exc)` at
  `identity.py:66-70`).

Direction: one migration error base, explicit checks instead of `assert`, and one documented safe-code convention.

**FOUNDATION-SRC-24 · minor · types.** The `Conn = psycopg.Connection[Any]` alias is declared three times
(`fund01_2/installer.py:202`, placed mid-file; `fund02_1/installer.py:88`; `amend01/installer.py:64`) and is mixed
with the spelled-out type in the same file. `amend01/installer.py:261-289` uses a 5-tuple `_PreState` and returns
`_PreState | str` (an error-as-string sentinel). Use one alias, a dataclass and an exception.

**FOUNDATION-SRC-25 · minor · cohesion.** Generic tools live inside the first ticket that needed them: the SQL lexer
(`fund01_1/sqlsplit.py`), catalog inventory (`fund01_1/inventory.py`, used by every installer) and the definition
snapshot machinery (`fund01_2/definition.py:108-272`, reused by fund02_1 and fund03; the docstring at :237-238 admits
it), next to J1-specific `TYPED_DOCUMENT_PROJECTIONS` (:43-95). Separate the generic modules.

**FOUNDATION-SRC-26 · minor · cohesion.** Reusable catalog-hygiene checks exist only in `fund02_1/installer.py`
(716 lines): `_FOREIGN_OBJECTS` :437-489 and `_UNDECLARED_PROPERTIES` :658-686. fund01_2 has a different
`_OTHER_OBJECTS` (:344-355). Share them in a hygiene module.

**FOUNDATION-SRC-27 · minor · cohesion.** `fund03/catalog.py:267-308` `Limits` mixes session/token limits with
fetch, parser and archive limits (`fetch_wire_bytes`, `parser_memory_bytes`, `archive_future_*` at 283-301) that no
fund03 code uses. The E201 authoring-kind permissions (:310-354) are a workbench concern. Split `limits` and place
the authoring permissions deliberately.

**FOUNDATION-SRC-28 · minor · sole-owner.** Three hand-maintained lists name the same runtime functions:
`fund03/catalog.py:52-99` (`SERVICE_ROLES`), `services.py:36-52` (`CAPABILITIES`) and `isolation.py:56-65`
(`RUNTIME_FUNCTIONS`/`DATABASE_FUNCTIONS`). Nothing in source cross-checks them; a test may (not verified). Derive one
from another, or assert equality.

**FOUNDATION-SRC-29 · minor · cohesion.** `fund03/services.py` combines the service credential registry (90-133),
support-grant policy (136-172) and the agent tool allowlist (175-186). Split or rename.

**FOUNDATION-SRC-30 · minor · readability.** `identity.py:200,436-499,589-625,1569-1576` re-validate the module's own
private rows with `vars(obj).get(...)` and `type(x) is not _Principal`, with no stated threat model. Document it once
or encapsulate validation in the store. *Judgment.*

**FOUNDATION-SRC-31 · minor · mutable state (correctness note; route to the identity owner, not an organization
fix).** `identity.py:233-251` `RateWindow` uses `defaultdict(deque)`, which creates a key on every `exceeded` call and
never evicts. The in-process store dicts (282-300) are unbounded apart from `_signups` (cap 4096, :363). The likely
landing is D-FUND03-2 (durable store).

**FOUNDATION-SRC-32 · minor · framework coupling.** `browser.py:433-441` uses Django private APIs
(`_check_token_format`, `_does_token_match`, `CsrfViewMiddleware._get_secret`). ADR-008 accepts this under the 5.2.19
pin. Isolate them in the Django adapter during the -07 move.

**FOUNDATION-SRC-33 · minor · cohesion.** `fund04/records.py:29-64` holds generic `aware`, `parse_time`, `freeze`,
`thaw` and `format_time` helpers. Fine locally; do not create a shared utility dumping ground unless a second owner
needs them. *Judgment*; no action unless reused.

**FOUNDATION-SRC-34 · minor · test readability (pointer; the test slice owns this).** The mirrored test directories
are named by ticket, and several files are named by review round: `fund02/test_{e1_repairs,recheck,review_corrections,
second_audit}.py`, `fund03/test_repair01d_decisions.py` (295 lines), and `fund04/test_codec_bounds.py` (a codec
concern in the policy suite). Seven fund03 test files target `identity.py`. The ownership oracles hard-code these
paths; see §6.

## 5. Navigation exercises

| question | current answer | knowledge needed today |
|---|---|---|
| Where is the database schema installed? | `fund01_2/installer.py:127` → `fund02_1/installer.py:162` → `fund03/isolation.py` (in the security package) → `amend01/installer.py:101` | Ticket order FUND01.2→FUND02.1→FUND03→AMEND01, known from AGENTS.md prose or the fixture chain in `tests/conftest.py`; 4 packages |
| Where are the tenant RLS policies? | Core: inside pinned SQL (`fund01_1/sql`, `fund01_2/sql`); engine: `amend01/policies.py:166-200` | That "amend01" means RLS |
| Where is the SQL statement splitter? | `fund01_1/sqlsplit.py` | That a generic lexer sits in the base-artifact ticket package |
| Where is a schema-shape digest? | `fund01_2/definition.py:39`, `fund02_1/definition.py:34`, `amend01/installer.py:68` | 3 files in 3 packages |
| Where is canonical JSON parsing? | `fund02/cjson.py:240` `parse` | FUND02 = codecs (crosswalk), or grep "engine-cjson" |
| Where is the digest profile for release-manifest/2? | `fund02/profiles.py:110` (`PROFILES`) + :369 `release_manifest_subject` | Crosswalk + "profiles" = digests |
| Where is source-use policy evaluation? | `fund04/evaluate.py:258` `evaluate_use`; gate :590 | Crosswalk; no production caller to follow |
| Where is session revocation? | `fund03/identity.py:699` logout, `_revoke` 1311, `_revoke_everything` 1315, generation advance 1350-1396 | fund03 = security, then scanning a 1654-line file; no `sessions` module |
| Where is login/authentication? | `identity.py:630` `login`, 707 `authenticate_session`, 1099 `_authenticate` (mints the context); transport `browser.py:334` | As above |
| Where is the permission catalog? | `fund03/catalog.py` | Choosing among three `catalog.py` |
| Where is tenant transaction isolation? | `fund03/isolation.py:336` `tenant_transaction` | Knowing it lives in security, not storage |
| Where is the Django security middleware? | `fund03/browser.py:334`, mounted by dotted string at `admin01a1/settings.py:22` | — |
| Where is policy-record schema validation? | `fund04/schemas.py:154` (vs shared `data00f0`) | Knowing that two validators exist |
| Find the matching test | `tests/engine/foundation/<pkg>/` mirrors packages. fund03: 7 files target `identity.py`; fund02 has 4 review-round files; cross-cutting ownership oracles sit in `fund02/test_ownership.py` | The ticket package name first; module-level mirroring is partial |

## 6. Invariants a move must preserve

- **Byte pins and verifiers.**
  - `BASE` (`fund01_1/artifact.py:52-64`, length/lines/statements and `verify_base_bytes` :89-107);
  - `TAIL`/`INTEGRATED` (`fund01_2/manifest.py:53-86`, dict-record `sequence_sha256`);
  - `PLATFORM_OVERLAY`/`D201_SCHEMA` (`fund02_1/artifacts.py:62-86`, list-shaped `sequence_digest`), plus the AM-01
    record (:125-137);
  - tail `first_line=1214` feeds statement `start_line` and so the sequence digests;
  - `schemas.json` sha256 `cccb4fbb…` and `SOURCE_SHA256`.
- **Package-relative resources.** `importlib.resources.files(__package__)` with `sql/<name>` or `schemas.json`
  (sites in §1). The resources must move with their loading module. The wheel ships them via hatch
  `packages=["engine"]` (not built here).
- **Location-encoded identities (-10).** The `artifact_path` strings are binding/evidence fields, asserted by tests
  (`fund02_1/test_install_pg.py:124`, `fund01_1/test_artifact.py:197`). The `MIGRATION_LOCK_KEY` preimage
  `enargeia:fund01.2:j1-integrated-installation` is shared by all installers, `fund03.isolation` and
  `amend01/test_apply_pg.py:257` (low 32 bits).
- **Database identities** (independent of Python paths):
  - schema names `g2_contract`, `j1_contract`, `platform_contract`, `engine_p2`;
  - policy names (`amend01/policies.py:94-100`), role and function names (`RUNTIME_FUNCTIONS`);
  - `app.tenant_id`, search path `pg_catalog, pg_temp`;
  - the three deparse digests (`INTEGRATED_DEFINITION_SHA256`, `STORAGE_DEFINITION_SHA256`, `AM02_POLICY_DIGEST`).
- **Seal authorities and sentinels, each exactly one object.**
  - `context._MINT` (:18), checked by `is_minted` (:89);
  - `authorization._SEAL` (:152), checked by `Decision.sealed` and by `isolation.tenant_transaction` (:347);
  - `services._AUTHENTICATED` (:61);
  - `fund04/evaluate.py` `_SEALED` WeakKeyDictionary (:209);
  - `UNAVAILABLE_UNTIL_OPS01`, also the default argument at `identity.py:270`;
  - `UNAVAILABLE_POLICY`; `cjson` `ZERO`;
  - `PolicyRegistry._authority_id`;
  - the MappingProxy singletons `PROFILES`, `SUBJECT_BUILDERS`, `PRODUCER_CODECS`.

  Class-identity checks (`type(ref) is NativeRef`, `producers.py:189`; `type(x) is not _Principal` in identity) mean a
  shim must re-export the same module objects and never re-execute a copy.
- **Monkeypatch target.** `engine.foundation.fund03.identity._mint`
  (`tests/engine/admin/admin01a1/test_owner_eligibility.py:43`).
- **Dotted import strings.** `"engine.foundation.fund03.browser.BrowserSecurityMiddleware"` at
  `engine/admin/admin01a1/settings.py:22` and `tests/engine/foundation/fund03/conftest.py:111`. Django settings names
  `ENARGEIA_ROUTE_TABLE`, `ENARGEIA_TRUSTED_ORIGIN`, `ENARGEIA_ALLOW_LOCAL_HTTP` (`browser.py:349-352`).
- **Strings that look like modules but are wire permission names.** `"engine.meaning"`, `"engine.evaluation"`,
  `"engine.catalog"`, `"engine.operations"` (`fund03/catalog.py:313`; for example `engine.meaning.author` in D203
  contracts). A textual `engine.` rewrite must not touch them.
- **Wire, digest and HMAC identities.**
  - codec IDs `engine-cjson/1` and `fixture-python-json-ascii/1`;
  - the 14 profile IDs with their verbatim payloads, and domain `b"enargeia/"`;
  - schema IDs (`urn:enargeia:phase2:D201:contracts:1`, C201, C202, `urn:enargeia:schema:F{1,2,3,6}:1.0.0`);
  - native kinds; `CodecError`/`SubjectError` code strings; F1 reason codes;
  - HMAC purpose labels (`credential:{kind}`, `challenge:{purpose}`, `effect:{purpose}`, `signup:session`,
    `recovery_proof`, `principal_scope`, `service:{role}`);
  - identifier prefixes (`prn_`, `tnt_`, `mem_` …) and the cookie `__Host-enargeia_session`.
- **Test and anti-duplication oracles that hard-code slice paths.** `tests/engine/foundation/fund02/test_ownership.py:33-70`
  (for example the count `("hashlib","MIGRATION_LOCK_KEY"): 1`), `test_e1_repairs.py:412-417`,
  `test_review_corrections.py:171` and `fund04/test_schemas.py:55-56`. The data00f0 test imports
  `engine.foundation.fund04.schemas` inside its functions. Shared fixtures (`j1_db`, `storage_db`, `storage_factory`,
  `amended_db`, `amended_factory`) live in `tests/conftest.py`. AGENTS.md engineering commands name
  `fund01_2.install`, `fund02_1.require_complete_installation`, `amend01.apply_amendment` and the `fund01_1/sql` pin
  rule.
- **Build hooks.** No Makefile, CI or `tools/` reference names a foundation path (grep). `pyproject` mypy
  `files=["engine"]` and pytest `testpaths=["tests"]` are path-agnostic.

## 7. What could not be verified / was not read

- Pinned SQL and `schemas.json` contents (excluded by design; hashes checked).
- The three PG deparse digests (no PostgreSQL run). No tests or wheel build were run, so the wheel's resource
  inclusion is inferred from the hatch config only.
- Test bodies were listed and grepped only; the test slice owns them. Whether a test cross-checks the three
  runtime-function lists (-28) is unknown. The content of `test_repair01d_decisions.py` is unknown.
- ADR bodies were not read beyond the first 40 lines of ADR-008. Intent claims rest on code, docstrings and AGENTS.md.
- The Python files were read by three forks of this auditor with an identical brief, then integrated here. The auditor
  directly re-verified the load-bearing lines listed under Method, not every cited line.
