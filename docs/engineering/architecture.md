# Enargeia engine architecture and code map

This guide says where code lives, what each package owns and which way dependencies point. It is
maintained: every corrective ticket that moves code updates the **Current layout** section in the
same change. Decisions: [ADR-069](../adr/ADR-069-domain-named-engine-layout-and-move-compatibility.md).
Conventions: [conventions.md](conventions.md). Exact old-to-new map:
[review/module-map.json](review/module-map.json). Review evidence:
[code-organization-review.md](code-organization-review.md).

> **Status (2026-11-26, CODEORG01, repaired after independent review; ADR-070, ADR-071):** the layout below under *Target* is **proposed**. Nothing has
> moved yet. The *Current layout* section describes the tree at commit `df428f29`.
> **Update (CODEORG02, ADR-073):** the test layout's `tests/support/`, `tests/architecture/` and
> `tests/harness/` exist and the dependency rules are enforced on the live tree; no engine package
> has moved yet.
> **Update (CODEORG03A, ADR-075):** `engine/codec/` is in place (the codec, the one RFC 6901
> pointer and typed comparison, the one pinned-document loader); its tests are in
> `tests/engine/codec/`.
> **Update (CODEORG03B, ADR-077):** the codec tests are named by module (`test_canonical_json.py`,
> `test_digests.py`, `test_literals.py`, `test_producer_codecs.py`, …) and by behaviour
> (`test_canonical_json_bounds.py`, `test_adversarial_inputs.py`, `test_fixture_identity_subject.py`,
> `test_fixture_codec_bounds.py`, `test_codec_guard_shapes.py`, `test_digest_allowlist.py`,
> `test_digests_at_storage_boundary_pg.py`); no review-round file is left.
> **Update (CODEORG04, ADR-079):** `engine/database/` is in place: `core_contract/`, `storage/`,
> `isolation.py`, `row_security/` and the shared `sql_script.py`, `catalog_inventory.py`,
> `migration.py`; its docstring states the setup order. Tests are in `tests/engine/database/`; the
> fixtures are `core_contract_db`, `storage_db`/`storage_factory` and
> `row_security_db`/`row_security_factory`; the test-only base applier is
> `tests/support/database/base_fragment.py`.
> **Update (CODEORG05A, ADR-080):** the shared migration modules are in place: `migration.py` (the
> one runner every step runs through, the error base `MigrationError`, the `Connection` alias, the
> statement-executor seam), `pinned_sql.py` (the one packaged-SQL reader and pinned-SQL verifier
> with both statement-sequence digests), `definition.py` (the definition snapshot) and
> `hygiene.py` (foreign objects, undeclared properties, privileges); every database package and
> shared module pins its full `__all__`.
> **Update (CODEORG05B, ADR-081):** PostgreSQL test support: one core-contract row builder
> (`tests/support/database/contract_rows.py`, base and integrated variants), `PgCluster.role_conn`
> (always rolls back), `admin_execute` and `adopt_roles`; the root conftest fails a test that
> commits to the shared `storage_db`; database fixtures are named by shape (`core_rows`,
> `refused_in_savepoint`, `empty_db_conn`, `storage_owner_conn`, `rls_world`, …); the row-security
> world lives in `tests/engine/database/row_security/support.py`.
> **Update (CODEORG06, ADR-084):** `engine/security/` is in place (`permissions`, `limits`,
> `context`, `authorization`, `identity.py` moved whole, `tokens`, `passwords`,
> `service_credentials`, `browser`, `middleware`) with a light package root (identity names
> resolved lazily; `middleware` and `passwords` never imported by the root), and
> `engine/control.py` holds `CurrentControl` and `CONTROL_UNAVAILABLE` (formerly
> `UNAVAILABLE_UNTIL_OPS01`, the same object). Django is named by
> `engine.security.middleware.BrowserSecurityMiddleware`. Security tests are in
> `tests/engine/security/` (threat coverage by the registered `threat` marker);
> `tests/architecture/test_django_free_imports.py` proves in a child process that the installers,
> the policy evaluator, `engine.control`, `engine.codec` and `engine.security` load no Django.
> **Update (CODEORG07, ADR-085):** `engine/security/identity/` replaces `identity.py`: one module
> per flow (`signup`, `sessions`, `api_keys`, `account_actions`, `recovery`, `email_change`,
> `challenges`, `generations`) as mixins over `store.IdentityStore` (rows, indexes, the one lock,
> rate windows, record readers, the `snapshot` test seam; Django-free), composed by
> `authority.IdentityAuthority`; the package root resolves its eight names lazily. The child-process
> test also imports `engine.security.identity` and `engine.security.identity.store`. Identity tests
> are in `tests/engine/security/identity/` by flow, with `support.py` helpers; the security
> conftest declares fixtures only (helpers in `tests/engine/security/support.py`).
> **Update (CODEORG08, ADR-086):** `engine/use_policy/` replaces `engine/foundation/fund04`, and
> `engine/foundation/` is gone: `evaluation` (`evaluate_use`, requests, identity adapters), `gate`
> (the sealed `Evaluation`/`Binding`/`GateFailure`, the one `_SEALED` seal, `gate`,
> `release_policy`, the `PolicySource` protocol), `registry` + `registry_records` (value types; no
> registry/entitlement cycle), `records` (`RecordVersion`, formerly `VersionRef`), `vocabulary`,
> `scope_rules`, `entitlement`, `record_schemas` + `record_schemas.json` (pinned cccb4fbb…, read on
> first use; `$ref` through `engine.codec.resolve_pointer`). The package root exports every public
> name and resolves the schema-derived ones lazily; it binds the function `gate` (the module is
> `engine.use_policy.gate`). Tests are in `tests/engine/use_policy/` (fixture `policy_world`); the
> `World` builder and `Available` fake are `tests/support/use_policy.py`; the engine-module seal scan
> is `tests/support/single_objects.py`.
> **Update (CODEORG08 repair, ADR-087):** `SCHEMAS` and `sources()` are deep-frozen (mappingproxies
> and tuples; `thaw(...)` for plain JSON); each schema-derived enum is resolved once and bound;
> a definition or `$ref` must name a schema position. The root's `gate` is the function and shadows
> the module attribute: reach the module with `from engine.use_policy.gate import …`,
> `importlib.import_module("engine.use_policy.gate")` or `unittest.mock.patch`, never with
> `import engine.use_policy.gate [as g]` or a dotted `monkeypatch.setattr("engine.use_policy.gate.X")`
> (a scan in `tests/engine/use_policy/test_module_structure.py` refuses both).
> **Update (CODEORG09, ADR-088):** `engine/schemas/` replaces `engine/data/data00j0` and the
> registry/validator part of `engine/data/data00f0`: `documents` (five pinned documents; the D201
> pin is `engine.codec.D201_CONTRACTS_SHA256`), `selections` (one ordered table `SELECTIONS`, 114
> `DATA00J0` then 66 `DATA00F0` rows, provenance as data), `registry` (`schema_registry()`, the one
> registry; `inventory_diff`), `shape` (the public keyword vocabulary), `validator`
> (`schema_validator()`; jsonschema private API in one marked section) and `singleton`
> (`BuiltOnce`, one reset seam per singleton). `engine/checkout.py` locates checkout-only files by
> its marker. `engine/data/data00f0` keeps only the C202 case harness (CODEORG10A). Tests are in
> `tests/engine/schemas/` (slices of the table in `tests/support/schemas.py`).
> **Update (CODEORG10A, ADR-089):** `engine/synthetic/` is in place and `engine/semantics` and
> `engine/data/data00f0` are gone. The root holds `REALM` (`"synthetic-fixture"`, owned once) and
> imports no subpackage. `review_journey/` (formerly `engine/semantics/sem00f`): `load_journey`
> (formerly `load_fixture`), `source` (pin from `engine.schemas.C202`, read through
> `engine.checkout`), `records` (formerly `registry`: `FixtureRegistry`, `ArtifactSchemaAssignment`
> with `*_provenance` fields) and `integrity` (formerly `journey`: `journey_problems`,
> `IntegrityProblem`; the inline-binding locations are key paths, no pointer parse).
> `contract_cases/` (the former case harness): `check_contract_cases` (formerly
> `run_c202_adapter`), `CASE_ASSIGNMENTS`, `CASE_MEMBER_ORDER`, `CaseReport`, `CaseRefusal`,
> `CaseProblem`; modules `conformance` (formerly `adapter`; its docstring states the
> anti-forgery invariant), `assignments`, `member_order`. Tests are in
> `tests/engine/synthetic/{review_journey,contract_cases}/` and `tests/engine/synthetic/test_checkout.py`;
> the import-scan helper the module-name guards share is `tests/support/imports.py`. No known
> layer departure is left in the dependency-rules test.
> **Update (CODEORG10B, ADR-090):** `engine/synthetic/corpus/` is in place and `engine/data` is
> gone. `specs` (formerly `data00f1/corpus`: `CORPUS`, `CorpusSpec` with `*_provenance` owner
> fields, `CorpusSchemaAssignment`; the D201/D202 URIs come from `engine.schemas`), `factory`
> (`build_corpus`, `FixtureCorpus`, `EXPECTED_UNRESOLVED`, `CorpusProblem`,
> `corpus_inventory_problems` over `engine.schemas.inventory_diff`; its docstring states the seal
> invariant), `references` (formerly `resolution`), `sources` (read through `engine.checkout`) and
> `generation_inputs` (formerly `a3`: the five exception names `prepare_generation_inputs`,
> `GenerationInputs`, `GenerationInputsError`, `resolve_historical_scope_vector`,
> `HistoricalScopeUnavailable`). Tests are in `tests/engine/synthetic/corpus/`; its ownership guard
> uses the shared import scan over the package walked recursively. The synthetic-import exception
> table stays empty.
> **Update (CODEORG11A, ADR-091):** the schema tests are grouped by invariant. The round-named files
> are gone: `tests/engine/schemas/` holds `test_plain_json_instances`, `test_ref_memo_equivalence`,
> `test_numeric_limits`, `test_decisive_checks`, `test_nested_roots`, `test_ref_targets`,
> `test_review_journey_import_guard` (on the shared import scan), `test_pointer_parity`,
> `test_singleton_construction`, `test_public_immutability`, `test_validation_issue`,
> `test_construction_refusals` and `test_policy_validator_differential`, including the validator
> tests of the contract-case round files. Its conftest declares fixtures only (qualified names:
> `closure_companion`, `composed_registry`, `composed_validator`, `journey_fixture`, …); the
> decoders and builders are `tests/engine/schemas/support.py`, and the area is fixtures-only in
> `tests/architecture/test_support_imports.py`. `tests/support/deadlines.py` holds the portable
> `time_limit` (no `signal.SIGALRM`) and `output_after_ready` (formerly
> `tests/engine/synthetic/contract_cases/child_output.py`), tested in `tests/harness/test_deadlines.py`.
> **Update (CODEORG11B, ADR-093):** the synthetic-fixture tests are grouped by behaviour. The
> round-named files are gone: `tests/engine/synthetic/contract_cases/` holds `test_conformance`,
> `test_case_forgery`, `test_non_json_rows`, `test_member_order`, `test_pinned_assignments`,
> `test_report_passing`, `test_record_reads` and `test_consumers`; `tests/engine/synthetic/corpus/`
> holds `test_corpus`, `test_handles`, `test_corpus_seal`, `test_generation_inputs` (formerly
> `test_a3`), `test_c202_resolution`, `test_reference_resolution`, `test_source_pins`,
> `test_record_identity`, `test_record_schemas`, `test_inventory` and `test_ownership`. Shared fakes
> and builders are `tests/engine/synthetic/support.py`; the conftests declare fixtures only
> (`journey_fixture` once in `tests/engine/synthetic/conftest.py`), and the area is fixtures-only in
> `tests/architecture/test_support_imports.py`. `case_row`/`case_assignment` are
> `tests/support/contract_cases.py` and `c202_entry` is `tests/support/schemas.py`, shared by the
> schema and synthetic tests. `CaseOutcome`/`CaseReport.f0_validated` are `schema_validated`.
> **Update (CODEORG12A, ADR-094):** `engine/workbench/` is in place and `engine/admin/` is gone:
> `urls.py` is the URL table only; `views/` holds the per-route callable and transport checks
> (`dispatch`), the account pages (`accounts`), the shell pages and registration read (`shell`), the
> bundle files (`assets`) and the problem response (`problems`); `messages.py` the copy;
> `account_forms`, `account_operations` (rows selected by `operation_id`), `capability_catalog`,
> `registration` (it releases bytes, the view builds the response), `documents` (pinned documents
> parsed once), `routes`, `runtime`, `terms`, `settings` and `__main__` (`python -m
> engine.workbench`; the port is parsed once, in settings). One template per account page
> (`templates/account/*.html`) extends the `account.html` layout. Every checkout read goes through
> `engine.checkout`. The browser server is `tests/support/workbench_server.py`, run as a module by
> one constant in `frontend/tests/shell.spec.ts`; the workbench tests are in `tests/engine/workbench/`
> (regrouped by CODEORG12B). `engine.security.middleware` and `engine.security.passwords` are the
> security package's public framework modules: Django-loading modules its root never imports,
> imported by their own path (the dependency-rules test's `PUBLIC_FRAMEWORK_MODULES`, seeded
> controls). No known departure is left in that test.
> **Update (CODEORG12B, ADR-096):** the workbench tests are grouped by behaviour. `test_mount`,
> `test_reader`, `test_snapshot_and_terms` and `test_error_precedence` are gone:
> `tests/engine/workbench/` holds `test_account_forms`, `test_session_lifecycle`,
> `test_signup_terms_reference`, `test_registration_snapshot_loss`, `test_registration_read_disclosure`,
> `test_registration_read_refusals`, `test_registration_operation_guards`,
> `test_registration_release_boundaries` and the files already named by behaviour. Shared values,
> form helpers and the fixture witness/provider are `tests/engine/workbench/support.py`; the conftest
> declares fixtures only (`workbench_mount`, `workbench_client`, `registration_reader`).
> `tests/architecture/test_support_imports.py` now scans every module under `tests/`: none imports a
> conftest or a test module, in any import form (conventions rule 23, checked).
> **Update (CODEORG13A, ADR-098):** `frontend/src/client.ts` is gone. `api/` holds `errors`
> (`ReadError`), `json` (strict, bounded decoding), `registration` (`Evidence`, `Registration`) and
> `client` (`WorkbenchClient`); `polling/` holds `schedule` (`RetrySchedule`, `retryDelay`),
> `visibility`, `pool` (shared reads, deliveries, the poll-request registry) and `poll`; `shell/`
> holds the React components and the status copy. `src/workbench-client.ts` is the one public
> module the shell and the unit tests import. Frontend tests are `tests/unit/` (node:test, run by
> `tests/run-unit-tests.ts`, which fails an empty discovery), `tests/browser/` (Playwright, recursive)
> and `tests/browser/support/`; tests lint with type-aware `no-floating-promises`.
> **Update (CODEORG13B, ADR-099):** `frontend/tests/unit/client.test.ts` is gone. The client unit
> tests are grouped by behaviour next to the module that owns it: `tests/unit/api/` holds `json`,
> `registration`, `client`, `client-authority` and `body-disposal` tests (beside
> `response-lifetime` and `transport-refusal`); `tests/unit/polling/` holds `schedule`, `poll`,
> `poll-requests`, `retry-after`, `pool` and `visible-refresh` tests. Shared fakes are
> `tests/unit/client-fakes.ts`. The unit runner also refuses any `*.test.ts` under `tests/`
> outside `tests/unit/`, and lint requires each subtest to be awaited (or `void`ed).
> **Update (CODEORG14, ADR-100):** `frontend/tests/browser/shell.spec.ts` is gone. Browser specs are
> by feature over the signed-in-owner fixture (`support/fixtures.ts`: `server`, `accountFlows`,
> `credential`, `originGuard`, `owner`): `account-lifecycle`, `holder-journeys`,
> `registration-status`, `poll-refresh-races`, `session-end`, `layout-accessibility`,
> `no-js-fallback`. Support has one owner per concern: `support/registration.ts` (GET predicate,
> read tracker, hidden-document state machine, reload selection), `support/cdp.ts` (session,
> frame, drain, per-request records, loader-ID binding), `support/response-body/` (`observe`,
> `streamed`, `paused`), plus `account-flows`, `routes`, `sign-in-layout` and `workbench-server`
> (the launcher and the typed `ServerCommand` protocol, mirrored by `Op` in
> `tests/support/workbench_server.py`). Support self-tests sit beside their helpers
> (`support/*.spec.ts`, `support/response-body/response-body.spec.ts`). The subtest lint rule
> applies to `tests/unit/**` only and rejects `void` too.
> **Update (ADMIN01A2, ADR-102):** the common inspection library is `frontend/src/inspection/`
> (`display-state`, `bounds`, `state-notice`, `resource`, `paged-table`, `bounded-graph`,
> `draft-form`, and the two mounts `capability-inspector` and `activity-drawer`); consumers import
> it from `src/workbench-inspection.ts` only. `shell/unavailable-panels.tsx` is gone. The module
> list has one owner, `engine.workbench.routes.MODULES`, served in each shell page as the JSON
> element `#workbench-modules`; `shell/modules.ts` only parses it. Unit tests
> `frontend/tests/unit/{inspection,shell}/`; browser spec `common-inspection.spec.ts`.
> **Update (ADMIN01B, ADR-104):** the shared HTTP command protocol is `engine/workbench/commands/`
> (Django-free: `wire`, `fingerprint`, `admission`, `ledger`, `status`, `dispatcher`, `provider`,
> `service`, `submission`); its Django adapter is `engine/workbench/views/commands.py` and its five
> routes are `routes.COMMAND_ROUTES`. `registration.current_scope` is the one current-check path
> for reads and commands. Frontend: `src/api/commands.ts` (the command adapter of the one client,
> `WorkbenchClient.commands()`), `src/api/fingerprint.ts` (browser `http-command/1`),
> `src/commands/` (receipt, lookup and authoring/recovery panels, public through
> `src/workbench-commands.ts`). Tests `tests/engine/workbench/commands/`,
> `frontend/tests/unit/{api,commands}/`, browser spec `command-recovery.spec.ts`. No new package
> edge; no database writer.
> **Update (FUND06, ADR-106):** new package `engine/execution/`, the one durable-execution and
> original-root budget kernel (`vocabulary`, `budget`, `dependencies`, `leases`, `effects`,
> `retry`, `plans`, `context`, `refusals`, `transactions`), disabled: library and test entry
> points only, no grant, no dispatcher. New layer edge `execution → control, codec`. Tests
> `tests/engine/execution/`, support `tests/support/execution.py`.
> **Update (FUND05, ADR-122, ADR-123):** new package `engine/ontology/` (layer `ontology`, depends on
> the codec only): the operational ontology and type registry (`vocabulary`, `signatures`,
> `compatibility`, `registry`, `conformance`, `profiles`), library only. New edge
> `workbench → ontology`. The workbench gains `ontology_registry/` (the ONT-REG handlers and reads)
> and `inventory/` (the ARCH-C01 reads, incl. the operational capability GET), their adapters
> `views/ontology_registry.py` and `views/inventory.py` over the shared `views/owned_routes.py`
> (OPS01's `views/operations.py` uses it too), and `resources.py` (the E201 read shapes the
> owners share, moved from `operations/projection.py`). Frontend: `src/api/resources.ts` (shared
> read predicates, moved from `api/operations.ts`), `src/api/ontology.ts`,
> `src/commands/owned-resource.tsx` (shared reads and command review, moved from the operations
> panel), `src/ontology/` (`ontology-panel`, `version-editor`, `families`) and
> `src/inventory/inventory-panel.tsx`. Tests `tests/engine/ontology/`,
> `tests/engine/workbench/{ontology_registry,inventory}/`, support `tests/support/ontology.py`,
> browser spec `ontology-registry.spec.ts`. The shipped runtime connects nothing (typed 503).
> **Update (OPS02, ADR-125):** `engine/execution/` gains `inspection` (read-only snapshots:
> `read_job`, `list_jobs`, `read_attempts`, `read_journal`, `read_ledger`, `list_ledgers`,
> `read_ledger_journal`, `due_jobs`, `expired_claims`, `stored_policy_epoch`) and `adoption`
> (`budget_adoption`, `require_adopted`). New package `engine/scheduling/` (layer `scheduling`,
> depends on `execution` and `control`): `JobWorker`, the one scheduler (reclaim, adopted
> dispatch, heartbeat, outcome), and `JobHandler`. New edge `workbench → execution`: the job owner
> `engine/workbench/jobs/` (`store`, `projection`, `owner`; ARCH-C11/C12, C201-UI10/UI16), its
> adapter `views/jobs.py` and `routes.JOB_ROUTES`. Frontend: `src/api/jobs.ts`,
> `src/jobs/jobs-panel.tsx`. Tests `tests/engine/workbench/jobs/`, `tests/engine/scheduling/`,
> support `tests/support/jobs.py`, `tests/support/job_worker_process.py`, browser spec
> `jobs-budgets.spec.ts`. The shipped runtime connects no owner and starts no worker (typed 503).
> **Update (OPS02 continuation, ADR-126; 2026-12-02):** `engine/execution/` gains
> `decision_records` (`lock_root`, `record_decision`, `HeldRoot`: the next budget-decision
> revision of a held root, a restatement of its approved limits only); `transactions` gains
> `lock_jobs`, `charge_lookup`, `ChargedLookup`, `document_identity`; `inspection` gains
> `read_attempts_of`, `lane_load`, `list_job_ids`, `list_ledger_ids`; `adoption` enforces the
> decision invariants (`CASH_UNIT`, `DECISION_CURRENCIES`). `engine/workbench/jobs/` gains
> `list_pages` (signed list cursors, query manifests, 1 MiB pages), `work_items` (`c201_ui16_5`),
> `work_assignment` (`c201_ui16_7`), `budget_decisions` (`arch_c12_5`, `c201_ui16_6`, behind the
> `DecisionEvidence` seam), `origins` (`c201_ui10_1/2/4`, behind `OriginSource`), `rate_policies`
> (`c201_ui10_3`, behind `RateReferences`; in-process proposals) and `cost_readouts`
> (`c201_ui16_4`, behind an exact allocation policy). Frontend: `src/api/{work-items,origins,
> cost-readouts}.ts` (closed predicates; `src/api/resources.ts` gains the shared ones), and
> `src/jobs/{budget-detail,command-form,cost-readouts,facts,job-detail,list-paging,origins,
> record-list,records,work-assignment,work-items,work-words}` beside `jobs-panel.tsx`. Tests
> `tests/engine/workbench/jobs/` (by behaviour), support `tests/support/work_items.py`; browser
> specs `job-lists`, `job-operations`, `budget-decisions`, `origin-rates`, `work-and-costs`.
> The module-table rows above keep their wording; this note lists the additions. Every seam is
> absent in the shipped runtime (typed 503 on every route).
> **Update (OPS03, ADR-130, ADR-131; 2026-12-21):** new package `engine/provenance/` (layer
> `provenance`, depends on `use_policy` and `control`): the sole F6 authority — `records` (F6
> definitions, `accepted` through the policy-record validator), `lineage` (`LineageBook`:
> completeness, bounded impact), `barriers` (`BarrierBook`: install only under current control),
> `dispositions` (residual checks), `propagation` (the twelve layers, `AdapterRegistry`,
> `PropagationRuns`, `settle`), `recipients`, `recovery` (restore and replay from current state)
> and `authority` (`ProvenanceAuthority`, the all-input `release`). New edge
> `workbench -> provenance`: the UI17 owner `engine/workbench/containment/` (`owner`, `plans`;
> purpose `operations containment`), its adapter `views/containment.py` and
> `routes.CONTAINMENT_ROUTES`; the RecoveryPlanDraft decoder is `operations.decode_recovery_plan`.
> `engine.use_policy` gains `sealable_epoch`. Frontend: `src/api/containment.ts`,
> `src/containment/containment-panel.tsx`. Tests `tests/engine/provenance/`,
> `tests/engine/workbench/containment/`, support `tests/support/provenance.py`,
> `tests/support/containment.py`; browser spec `suppression-recovery.spec.ts`. The shipped runtime
> connects nothing (typed 503).
> **Update (OPS03 continuation, ADR-132; 2026-12-21):** `engine.use_policy` gains
> `durable_records`: `PolicyRegistry(..., store=)` hands each accepted write's F1
> SourceResource/FieldPolicy/AdmissionDecision records to a `RecordStore` before its in-process
> state commits; `DatabaseRecordStore` writes them (and sealed evaluations, `record_evaluation`) as
> `g2_contract.validated_record` rows with commit points, `supersedes` edges and `semantic_head`
> compare-and-set, through a psycopg connection the caller passes (no `engine.database` import;
> layer unchanged). Transitions, exceptions, delegations, holds and entitlements have no installed
> home and stay in process. Support `tests/support/policy_store.py`; the use-policy conftest runs
> every test on both backends; durable cases in `tests/engine/use_policy/durable/`.
> **Update (SEC01, ADR-147; 2026-12-23):** two new library packages, both `-> security, codec`
> (the G3 ceilings come from `engine.security.LIMITS`, plan digests and strict JSON from the
> codec). `engine/egress/` is the fetch egress guard: `plans` (`EgressPlan`, `EffectiveLimits`),
> `urls` (`build_request`, `check_url`, two parsers that must agree), `addresses` (the deny-range
> list), `resolution` (`resolve_and_pin`, `PinnedPeer`), `connection` (`open_connection`,
> `tls_context`), `redirects` (`redirect_decision`, `authorize_subrequest`), `budget`
> (`read_bounded`) and `classification` (`classify_response`). `engine/parser_sandbox/` is format
> admission (`formats.admit_format`), strict bounded JSON (`strict_json.bounded_json`), the
> hardened XML parser (`xml_parsing`), archive bounds (`archives.inspect_archive`, disabled) and
> the child-process runner (`runner.run_sandboxed`, the stdlib-only `bootstrap` script it runs,
> `entrypoints`); the root resolves the runner names lazily so a sandbox child never imports
> `subprocess`. Neither package is imported by production code yet (the connector planner,
> collector and extractor adopt them, D-SEC01-2). Tests `tests/engine/egress/`,
> `tests/engine/parser_sandbox/`; support `tests/support/egress.py`,
> `tests/support/network_guard.py`, `tests/support/sandbox_entrypoints.py`,
> `tests/support/threat_marks.py`.
> **Update (DISC03A, ADR-150; 2026-12-23):** a new library package `engine/native_contracts/`
> (`-> admission, source_catalog, use_policy, egress, codec`): `vocabulary`, `documents` (closed
> C201 `StreamContract`, `NativeSchemaRevision`, `NativePreservationProfile` and `Capability`
> decoders over the catalog's one `C201Reader`), `identity` (`ContractRef`, `version_digest`),
> `registry` (`NativeContracts`: stream contracts, native schemas, connector profiles, probe
> plans; the stream member resolver), `qualification` (the sealed `Qualification`, the
> `CapabilityObservations` seam) and `egress_planning` (`plan_egress`, the `AdmittedRoutes` seam;
> the first production adopter of `engine.egress`, D-SEC01-2 leg (a)). The workbench owner is
> `engine/workbench/native_contracts/` (`owner`, `projection`; `workbench -> native_contracts`),
> view `views/native_contracts.py`. The catalog's `MemberResolver` takes the group's tenant.
> Tests `tests/engine/native_contracts/`, `tests/engine/workbench/native_contracts/`; support
> `tests/support/native_contracts.py`.
> **Update (DISC03B, ADR-152; 2026-12-23):** a new library package `engine/acquisition/`
> (`-> native_contracts, admission, use_policy, egress, execution, control, security, codec`):
> `vocabulary`, `records` (the `Exchange`, `PageReader` and `OriginBudget` seams, the refusal),
> `documents` (F2 `RunPlan`/`PartitionPlan`/`FetchAttempt`/`EvidenceObject`/
> `TemporalAvailability` and C201 `Checkpoint` builders), `checkpoints` (resume bindings and
> response checks), `collector` (one request through `engine.egress`, a fresh egress plan each
> time; D-SEC01-2 leg (b)), `schedules` (`RefreshSchedules`), `runs` (`AcquisitionRuns`) and
> `stepping` (`KernelRuns`, `AcquisitionRunHandler`). `engine.scheduling` gains
> `PayloadHandlers` (one kind's owners by payload prefix). The workbench owner is
> `engine/workbench/acquisition/` (`owner`, `projection`; `workbench -> acquisition`), view
> `views/acquisition.py`. Tests `tests/engine/acquisition/`,
> `tests/engine/workbench/acquisition/`; support `tests/support/acquisition.py`.
> **Update (DISC04, ADR-158; 2026-12-23):** a new library package `engine/extraction/`
> (`-> acquisition, admission, use_policy, parser_sandbox, security, codec`): `vocabulary`,
> `geometry` (exact affine transforms and chains, R3 geometry honesty), `documents` (closed checks,
> R3 run rules, builders), `records` (the `Extractor` and `EvidenceSource` seams, the refusal),
> `parsing` (the one sandboxed parse of retained evidence; D-SEC01-2 leg (c)), `locators`
> (resolution against the exact retained representation), `registry` (`DocumentExtractions`) and
> `page_reading` (`JsonPageReader`, acquisition's sandboxed page reader). The workbench owner is
> `engine/workbench/extraction/` (`owner`, `projection`; `workbench -> extraction`), view
> `views/extraction.py`; the catalog panels share `frontend/src/catalog/record-panel.tsx`. Tests
> `tests/engine/extraction/`, `tests/engine/workbench/extraction/`; support
> `tests/support/extraction.py`.
> **Update (DATA02A, ADR-162, ADR-163; 2026-12-23):** a new library package
> `engine/canonical_commits/` (`-> execution, schemas, control, codec`), the single TX-A writer:
> `refusals` (`CommitRefusal`), `proposal` (the D201 `CanonicalChangeProposal` v2 decoder),
> `frontier` (cumulative frontiers, knowledge-vector validation), `subtypes` (the one subtype-
> validator dispatch port), `artifacts` (exact artifact resolution, the writer's logical
> artifacts), `acceptance` (`accept_change`, `commit_change`) and `inspection` (tenant snapshots).
> The workbench owner is `engine/workbench/commits/` (`owner`, `store`; `workbench ->
> canonical_commits`), view `views/commits.py`; the operations module mounts the ARCH-C03 panel
> as a configuration of `frontend/src/catalog/record-panel.tsx`. Tests
> `tests/engine/canonical_commits/`, `tests/engine/workbench/commits/`; support
> `tests/support/canonical_commits.py`.
> **Update (DATA02B, ADR-166, ADR-167; 2026-12-23):** a new library package
> `engine/native_handles/` (`-> canonical_commits, schemas, codec`), the `native_handle_registration`
> subtype of the canonical transaction: `documents` (the closed `NativeHandlePlan` decoder, the
> final `SourceRecordHandleV2`, the `NativeHandleAttachment` artifact, the C202 subject binding),
> `registry` (reads of the sole occurrence registry and accepted V2 batch members), `validator`
> (`NativeRegistrationValidator`), `registration` (`accept_registration`,
> `register_native_handles`: TX-A plus the handle rows in one transaction) and `reads`. The
> workbench owner is `engine/workbench/native_handles/` (`owner`; `workbench -> native_handles`),
> view `views/native_handles.py`; the knowledge module mounts the source-record drawer as a
> configuration of `frontend/src/catalog/record-panel.tsx`. Tests `tests/engine/native_handles/`,
> `tests/engine/workbench/native_handles/`; support `tests/support/native_handles.py`,
> `tests/support/native_handle_routes.py`.
> **Update (DISC03C, ADR-170, ADR-171; 2026-12-24):** a new library package
> `engine/native_acceptance/` (`-> acquisition, native_contracts, extraction, use_policy, execution,
> control, schemas, codec`), the completeness validator and acceptor of C201 §3: `vocabulary`,
> `records`, `documents` (the C201/F2 documents and the closed sidecar and `RebaselineDraft`
> decoders), `intake` (`NativeIntake`: preservation profiles, native intakes staged from finished
> runs, coverage, proposals, decisions and rebaseline proposals, in process), `acceptance`
> (`accept_batch`: the fenced acceptance transaction over the `engine_p2.native_*` rows),
> `stepping` (the kernel bridge) and `reads` (the batch inspection and the handle-seed handoff). The
> workbench owner is `engine/workbench/native_acceptance/` (`owner`, `projection`; `workbench ->
> native_acceptance`), view `views/native_acceptance.py`; the catalog module mounts the C201-UI13
> view as a configuration of `frontend/src/catalog/record-panel.tsx`. Tests
> `tests/engine/native_acceptance/`, `tests/engine/workbench/native_acceptance/`; support
> `tests/support/native_acceptance.py`.
> **Update (SEM01A, ADR-175; 2026-12-24):** a new library package `engine/semantic_intake/`
> (`-> admission, use_policy, schemas, codec`), the C202 consumer of closed C201 packets:
> `vocabulary`, `records` (the refusal type and the `References`, `NativeBatches` and
> `EvidenceInbox` seams), `documents` (closed packet decoding; receipt, need and view builders),
> `intake` (`SemanticIntake`: delivery, redelivery, current use) and `evidence` (`EvidenceViews`:
> task-scoped C202 views, selection receipts, evidence needs, validation), in process. It imports no
> acquisition, discovery or egress owner: an evidence need is a proposal only. The workbench owner is
> `engine/workbench/semantic_intake/` (`owner`, `projection`; `workbench -> semantic_intake`), view
> `views/semantic_intake.py`; the meaning module mounts the C201-UI14/SEM-C01 view as a
> configuration of `frontend/src/catalog/record-panel.tsx`. Tests `tests/engine/semantic_intake/`,
> `tests/engine/workbench/semantic_intake/`; support `tests/support/semantic_intake.py`.
> **Update (SEM01B, ADR-178; 2026-12-24):** a new library package `engine/semantic_knowledge/`
> (`-> semantic_intake, review_decisions, ontology, schemas, codec`), the C202 owner of source
> meaning profiles and domain knowledge packages: `vocabulary`, `records` (the refusal type and the
> `EvidenceSource`, `KnowledgeArtifacts` and `OntologyVersions` seams), `documents` (closed decoding,
> server identity), `profiles` (`SourceProfiles`, `ProfileReviewTarget`), `packages`
> (`KnowledgePackages`), `retrieval` (the bounded retrieval trace) and `evidence` (`IntakeEvidence`
> over `engine.semantic_intake`), in process. The workbench owner is
> `engine/workbench/semantic_knowledge/` (`owner`, `projection`; `workbench -> semantic_knowledge`),
> view `views/semantic_knowledge.py`; no panel is mounted (the shell bundle has no room, F-054).
> Tests `tests/engine/semantic_knowledge/`, `tests/engine/workbench/semantic_knowledge/`; support
> `tests/support/semantic_knowledge.py`.
>
> **Update (SEM01B repair round 1, ADR-179; 2026-12-24):** `engine.semantic_knowledge` adds
> `entry_use` (`DeskEntryUse`: a retrieval manifest entry's `use_scope_ref` judged through the
> admission desk's recorded use review and `engine.use_policy.evaluate_use`), so the layer is now
> `semantic_knowledge -> semantic_intake, review_decisions, ontology, admission, use_policy,
> schemas, codec`. `engine.review_decisions` honours a target's `single_decision` under its lock.
>
> **Update (SEM03A, ADR-182; 2026-12-24):** a new library package `engine/task_configuration/`
> (`-> semantic_knowledge, admission, use_policy, execution, schemas, codec`), the C202 owner of
> task policies, model programs, prompts and model observations: `vocabulary` (kinds, enumerations,
> `KERNEL_OF`: each `BudgetProfile` member's kernel dimension), `records` (the refusal type and the
> `BudgetProfiles`, `ProcessorAuthority`, `CitedReferences` and `RetrievalPackages` seams),
> `documents` (closed decoding, server identity), `budget` (`kernel_ceiling`: a budget in
> `engine.execution`'s dimensions), `processor` (`DeskProcessorAuthority` over the admission desk
> and `engine.use_policy.evaluate_use`) and `registry` (`TaskConfigurations`), in process. The
> workbench owner is `engine/workbench/task_configuration/` (`owner`, `projection`;
> `workbench -> task_configuration`), view `views/task_configuration.py`; no panel is mounted (the
> shell bundle has no room, F-054). Tests `tests/engine/task_configuration/`,
> `tests/engine/workbench/task_configuration/`; support `tests/support/task_configuration.py`.
>
> **Update (SEM02A, ADR-185; 2026-12-24):** a new library package `engine/semantic_rules/`
> (`-> schemas, codec`), the C202 owner of typed semantic rules, transforms and pinned operator
> registry versions: `vocabulary` (the closed operator vocabulary of the IR, condition and emission
> definitions; each transform operator's parameter variant; the expression bounds), `records` (the
> refusal type, `Citation` and the `PinnedArtifacts` seam), `documents` (closed decoding through
> the one validator, the closed `TransformRule` decoder, server identity), `expressions` (the
> bounded typed walk of a condition, the native-subject handle rule) and `registry`
> (`SemanticRules`), in process; nothing is compiled or executed. The workbench owner is
> `engine/workbench/semantic_rules/` (`owner`, `projection`; `workbench -> semantic_rules`), view
> `views/semantic_rules.py`; no panel is mounted (the shell bundle has no room, F-054). The JSON form
> of an exact decimal is now `engine.workbench.resources.servable` (shared with
> `engine.workbench.task_configuration`). Tests `tests/engine/semantic_rules/`,
> `tests/engine/workbench/semantic_rules/`; support `tests/support/semantic_rules.py`.
>
> **Update (SEM01C, ADR-188; 2026-12-24):** a new library package `engine/semantic_proposals/`
> (`-> semantic_knowledge, semantic_rules, review_decisions, ontology, schemas, codec`), the owner
> of mapping, joinability and ontology-extension proposals: `vocabulary`, `records` (refusal,
> versions, the `ProposalReferences` and `EmissionRules` seams), `documents` (C202 decoding through
> the rule owner's `decode_c202`, the closed E201 `OntologyExtensionDraft` decoder, identity),
> `book` (the append-only version store), `checks` (exact references through the rule, profile and
> evidence owners), `mappings` (`MappingProposals`, `MappingReviewTarget`), `joins`
> (`JoinabilityProposals`, `JoinReviewTarget`, `JoinContracts`), `pairs` (`judge_pair`, the per-pair
> guard), `extensions` (`OntologyExtensions`, `ExtensionTarget`; a shared candidate is handed to the
> one `OntologyRegistry`) and `references` (`ProposalProfileReferences`), in process; no mapping or
> join is executed. `engine.semantic_rules` gains `decode_c202`, `value_citations`,
> `value_selectors`, `freeze` and `SemanticRules.judge_citations` (its own judge, shared). The
> workbench owner is `engine/workbench/semantic_proposals/` (`owner`, `projection`;
> `workbench -> semantic_proposals`), view `views/semantic_proposals.py`; no panel is mounted (F-054).
> Tests `tests/engine/semantic_proposals/`, `tests/engine/workbench/semantic_proposals/`; support
> `tests/support/semantic_proposals.py`.
> **Update (SEM01A repair round 1, ADR-176; 2026-12-24):** current use is judged again at every act
> (redelivery and repeated delivery included) and read, over an admission bound to the packet's own
> sources (`SemanticIntake.admission`; the `References` seam adds `stream_sources`) and, for a native
> batch packet, to the stored batch's `store` evaluation (`SemanticIntake.batch_binding`).
> Nineteen
> corrective tickets implement the target before ADMIN01A2, in this order: CODEORG02, 03A, 03B, 04, 05A,
> 05B, 06, 07, 08, 09, 10A, 10B, 11A, 11B, 12A, 12B, 13A, 13B, 14 (ADR-070 §7, ADR-071 §3). Where this guide says a rule is
> *planned*, the named ticket adds the test; until then only `review/check_review.py map` checks the plan.
> **Update (DATA02C, ADR-191; 2026-12-25):** a new library package `engine/canonical_content/`
> (`-> canonical_commits, execution, schemas, codec`), the `ContentManifest` subtype of the
> canonical transaction: `categories` (the six D202 content categories and their allocation keys),
> `documents` (`ContentManifest`, `PartitionContent`, `DependencyManifest` and D201
> `EffectAllocationManifest`/`AllocationPartition` decoding through the one schema validator),
> `union` (`assemble`, the streamed verified union under `ContentLimits`), `handlers`
> (`ContentHandlers`, one registered semantic handler per category; a missing one refuses),
> `validator` (`ContentValidator`, its post-assignment `apply` phase), `staging` (`stage_content`
> under the staging job's current authority) and `inspection` (`inspect_content`,
> `inspect_staged`; internal, no route). `engine.canonical_commits` gains the validator `apply`
> phase, the subtype-phase integrity checks and `ARTIFACT_KIND_PRODUCERS`. No workbench owner and
> no panel (F-054; DATA02E). Tests `tests/engine/canonical_content/`; support
> `tests/support/canonical_content.py`.
> **Update (RES01A, ADR-195; 2026-12-25):** a new library package `engine/interpreter/`
> (`-> semantic_rules, schemas, codec`), the pure typed operator and interpreted-program runtime:
> `values` (the D202 `ValueResult` algebra, `value_result` rendering and its semantic checks),
> `logic` (Kleene logic with error, typed exact comparison), `decimals`, `units`, `dates`,
> `text`, `geometry`, `keys`, `codebooks`, `joins` (frame join semantics), `frame` (admitted
> cells checked by the one schema validator), `evaluation` (`Interpreter`: bind then a bounded
> postorder walk), `conditions` (D202 condition parameter artifacts), `bindings`
> (`RecordedRules`, the `RuleSource` over the one rule registry), `programs` (`run_program`
> through the `CompiledPrograms` seam, unavailable until SEM02B) and `pinned` (TZif zone rules and
> Unicode tables passed in). No route, panel, grant or schema object; nothing imports it in
> production. Tests `tests/engine/interpreter/`; support `tests/support/interpreter.py`.
> **Update (SEM02B, ADR-203; 2026-12-25):** a new library package `engine/semantic_programs/`
> (`-> semantic_proposals, interpreter, semantic_rules, schemas, codec`), the closed IR compiler
> and IR registry: `emissions` (`EmissionRuleRegistry`, the C202 `EmissionRule` owner and the mapping
> owner's `EmissionRules` seam), `manifests` (`DependencyManifests`: pinned, closed, acyclic
> `DependencyManifest` versions), `closure` (`walk_closure`/`draft_closure`: the exact transitive
> closure over a pinned manifest), `compiler` (`Compiler.prepare`: proposal, registry, compiler
> target, closure, joins, IR binding, determinism; `project_program`) and `programs`
> (`SemanticPrograms`: `compile` records an immutable `SemanticProgram` and `CompileRecord`,
> never an activation; `program` is the interpreter's `CompiledPrograms` seam, re-judged at every
> answer). The workbench owner `engine.workbench.semantic_programs` mounts `sem_c05_1/2/3/6`
> (purpose `semantic programs`; `Runtime.semantic_programs` is `None` in the shipped runtime:
> typed 503). No panel (F-054), schema object or grant. Tests `tests/engine/semantic_programs/`,
> `tests/engine/workbench/semantic_programs/`; support `tests/support/semantic_programs.py`.
> **Update (SEM02B repair round 1, ADR-204; 2026-12-25):** `semantic_programs` also depends on
> `task_configuration`: task policies, model programs and budget profiles are read exactly through
> `TaskConfigurations`. Only edge-cited emission rules and closure-reached model programs enter a
> program; the manifest states C201 refs and D202 VersionRefs; one `CurrentnessWalk` per compile.
> **Update (DATA00J2, ADR-209; 2026-12-25):** a new synthetic-fixture package
> `engine/synthetic/native_starting_state/` builds the D203 native starting state
> (`build_native_starting_state`: the twelve owned members of the pinned
> `D203-execution-journey.json`, checked through the one validator, the native-handle and packet
> intake owners' document rules, and the journey's digest, reference, join, clock and policy
> relations). It is the first synthetic package that consumes production owners: `synthetic`
> also depends on `native_handles`, `canonical_commits` (its `CommitRefusal`) and
> `semantic_intake`. `engine.native_handles` exports `SEED_MEMBERS` and `subject_binding`.
> Production still never imports `engine.synthetic`. Tests `tests/engine/synthetic/native_starting_state/`.
> **Update (DATA00J1, ADR-275, ADR-276; 2026-12-30):** two packages join `engine/synthetic/`.
> `execution_journey/` holds what the journey's three fixture factories share, moved out of
> `native_starting_state/`: the pinned bytes, exact selection, bounds, the sealed `JourneySlice`,
> the check runner, pinned findings and the workload-file reader. `semantic_artifacts/`
> (`build_semantic_artifacts`) checks the 59 semantic bodies and 22 imports of the pinned
> `D203-execution-journey.json` through the one validator, the static rules of their owners and
> the relations of the review, evaluation, promotion and activation chain. `synthetic` also depends
> on `semantic_rules`, `semantic_knowledge`, `semantic_proposals`, `semantic_programs`,
> `task_configuration` and `ontology`. Tests `tests/engine/synthetic/semantic_artifacts/`.
> Repair round 1 (ADR-277): `semantic_artifacts/other_producers.py` pins what the native starting
> state and the execution oracle's members state of the same things; a slice's seal is no public name
> (`tests/architecture/test_journey_seal.py`).

> **Update (ADMIN02, ADR-212, ADR-213; 2026-12-26):** no new layer or edge. `engine/security/grants.py`
> (`AuthorityGrants`, the scoped-grant book; Django-free) joins `security`. Three workbench owners join
> `workbench`: `engine/workbench/bulk/` (`e201_bulk_*`), `engine/workbench/access/` (`e201_access_*`,
> `duties.py`: the 28 pinned H5 duties) and `engine/workbench/filters/` (`e201_filters_*`), with adapters
> `views/{bulk,access,filters}.py`. `engine.workbench.commands` exports `require_budget_root`, `Guard` and
> `Scope`, and `Invocation` gains `security`. `JobsOwner.duty_work` and `work_items.duty_heads` serve the
> duty register. The durable identity store (ADR-214) will add `workbench -> database` by its own ADR.
> Tests `tests/engine/workbench/operator_surfaces/`, `tests/engine/security/test_authority_grants.py`.
>
> **Update (ADMIN02 continuations 3-4 and repair round 1, ADR-215, ADR-216; 2026-12-28):** no new layer or
> edge. `engine/database/identity_records.py` (`IdentityRecordStore`, the J1 backend of the public store seam
> `IdentityRecords`/`IdentityChange`/`RecordChange`/`StoredIdentity`, exported lazily from `engine.security`)
> joins `database` (`database -> security`, already allowed). Correction to the sentence above: the workbench
> is **not** wired to it, and no `workbench -> database` edge exists. Wiring and its edge ADR are D-ADMIN02-10.
> The same sentence in "Durable identity" below holds with that correction. `Invocation.security` is opt-in
> (`with_handler(..., reads_security=True)`). Only the bulk and access owners read it, as pinned by
> `tests/architecture/test_invocation_security_readers.py`. `engine.security.Approval` and
> `GRANT_SECONDS_MAX` join the grant book.
>
> **Update (OPS04 continuation, ADR-220, ADR-221; 2026-12-28):** a new library package `engine/release/`
> (layer `release -> control, codec`; Django-free, in process): `evidence` (exact evidence classes),
> `compatibility` (the sole compatibility matrix), `records` (closed G4 records and the G4 proposal digest,
> a reviewed codec-guard ALLOWLIST entry), `guard` (`check_release`), `repair` (`RepairLedger`, the nine G4
> steps), `operational` (`OperationalBook`) and `licenses` (`LicenseInventory`, `check_public_artifact`).
> New edge `workbench -> release`. The ARCH-C17/C18 owner is `engine/workbench/qualification/` (`owner`),
> view `views/qualification.py`, routes `routes.QUALIFICATION_ROUTES`; `inventory.metric_observation` (the
> closed G5 check) is now public. No panel (F-054, D-OPS04-8). Tests `tests/engine/release/`,
> `tests/engine/workbench/qualification/`; support `tests/support/qualification.py`.
>
> **Update (EVAL01A, ADR-225; 2026-12-28):** a new library package `engine/evaluation_design/`
> (layer `evaluation_design -> codec`; Django-free, in process): `vocabulary`, `documents` (the
> eleven closed E201 decoders, the server's identities), `records` (`DesignRefusal`, versions, the
> `ReviewerAuthorities` and `EvidenceAccess` seams), `freezing` (split derivation, the frozen frame)
> and `registry` (`EvaluationDesigns`). New edge `workbench -> evaluation_design`. The E201-EVAL
> owner is `engine/workbench/evaluation_design/` (`owner`, `projection`), view
> `views/evaluation_design.py`, routes `routes.EVALUATION_DESIGN_ROUTES`. No panel (F-054,
> D-EVAL01A-3). Tests `tests/engine/evaluation_design/`, `tests/engine/workbench/evaluation_design/`;
> support `tests/support/evaluation_design.py`.
>
> **Update (EVAL01B, ADR-230; 2026-12-29):** three more modules of `engine/evaluation_design/` (no
> new layer or edge): `study_documents` (the closed `StudyProtocolV1` decoder), `study_methods` (the
> SP-AUTHOR body rules, the exact binomial `tail_probability`, `protocol_blockers`) and
> `study_frame` (the join with the frozen frame). The workbench owner installs the kind on the
> generic authoring routes. No panel (F-054, D-EVAL01B-1).
>
> **Update (PROOF01A, ADR-234; 2026-12-29):** a new library package `engine/workload_profiles/`
> (layer `workload_profiles -> ontology, codec, checkout`; Django-free, in process, no writer):
> the first-workload contribution of the pinned D203 NYC native occurrence profiles through the
> existing ontology registry. Modules `vocabulary`, `source` (the pinned `D203-contracts.json`
> members), `registry_rows` (type/predicate rows), `profiles` (plans, occurrence identity),
> `admission` (the guard order over owner receipts), `source_links` (the `SourceRecordHandle`
> envelope), `modules` (H2/H3 template conformance and authoring) and `codebook` (PLUTO LandUse).
> `engine.ontology.LITERAL_TYPES` gains `geometry` and `native`. No new workbench owner, route or
> panel (F-054, D-PROOF01A-1); the authored modules use the ONT-REG routes. Tests
> `tests/engine/workload_profiles/`, `tests/engine/workbench/ontology_registry/test_nyc_type_modules.py`;
> support `tests/support/workload_profiles.py`.
>
> **Update (PROOF01A repair round 1, ADR-235; 2026-12-29):** the layer is now `workload_profiles ->
> ontology, schemas, codec, checkout` (the source-link envelope is validated by the one validator).
> `engine.ontology.OntologyRegistry` gains the module-family check seam
> (`register_family_check`): a family owner registers its conformance check for its module ids and
> `create`/`revise` run it on every write path; `engine.workload_profiles.register_workload_checks`
> registers the NYC one. The registry depends on no family owner.
>
> **Update (PROOF03A, ADR-238; 2026-12-29):** two more modules of `engine/evaluation_design/`
> (no new layer or edge): `milestone_documents` (the closed effective O207 + O208
> `MilestoneProtocolV1` decoder) and `milestone_rules` (the role table, the MP-AUTHOR body rules,
> threshold binding, `MilestoneRoleInputs`). The registry adds `milestone_protocol`,
> `milestone_pending`, `milestone_inputs` and the optional `CitedReferences` seam. A new workbench
> module `engine/workbench/evaluation_design/milestone_phases.py` holds `MilestonePhases`, the
> BR-PROOF guard over the trusted `Invocation.phase` (seams `RoleChain`, `CompleteReadiness`; none
> connected). `engine.workbench.commands.proof_phases` is the one BR-PROOF phase table. No panel
> (F-054, D-PROOF03A-1).
>
> **Update (SEM03B, ADR-242; 2026-12-29):** a new library package `engine/semantic_tasks/` (layer
> `semantic_tasks -> semantic_intake, task_configuration, execution, control, schemas, codec`;
> Django-free, in process, no writer, no grant, no network): `vocabulary`, `records` (refusal and
> the `Packets`, `ModelGateway`, `DeterministicProcedures`, `ToolServices`, `TaskJobs` seams),
> `documents` (closed `TaskInvocation` decoder, server identity, the structured-output envelope
> checked by the one validator), `broker` (`Broker`, the metered attempt), `tasks`
> (`SemanticTasks`: admission, cancel, retry, attempt, `TaskResult`, trace and usage records, the
> trusted O207 `DraftProductionV1`), `packets` (`IntakePackets`, the seam over the one semantic
> intake) and `stepping` (`KernelTasks`, `SemanticTaskHandler`: attempts are kernel child jobs of
> the task's one budget root). No provider client exists: a model call is only the gateway seam,
> which nothing connects. The SEM-C06/SEM-C13 workbench owner is
> `engine/workbench/semantic_tasks/` (`workbench -> semantic_tasks`). Tests
> `tests/engine/semantic_tasks/`, `tests/engine/workbench/semantic_tasks/`; support
> `tests/support/semantic_tasks.py`. No panel (F-054, D-SEM03B-2).
>
> **Update (EVAL02A, ADR-246; 2026-12-29):** a new library package `engine/evaluation_runs/` (layer
> `evaluation_runs -> evaluation_design, codec`; Django-free, in process, no writer, no grant):
> `vocabulary`, `records` (refusal and the `RunArtifacts`, `RunObservations`, `RunJobs` seams),
> `documents` (closed `EvaluationCharter` and `EvaluationRunRequest` decoders over the evaluation
> design's one field reader, `FIELDS`), `estimation` (every metric and weighting rule: accounting
> bounds, estimators, identification bounds, exact binomial bounds, dispositions) and `registry`
> (`EvaluationRuns`: charters, SP-RUN admission, the trusted C202 `EvaluationBinding` and E201
> `StudyReadout` per arm, current reliance). Truth comes only from
> `EvaluationDesigns.resolved_truth` (new). Tests `tests/engine/evaluation_runs/`; support
> `tests/support/evaluation_runs.py`. The SEM-C07, E201-EVAL readout and C201-UI18 owner is
> `engine/workbench/evaluation_runs/` (`workbench -> evaluation_runs`; tests
> `tests/engine/workbench/evaluation_runs/`). No panel (F-054).
>
> **Update (EVAL02A continuation 1, ADR-247; 2026-12-29):** the layer is now `evaluation_runs ->
> evaluation_design, execution, control, codec`: the kernel bridge `stepping` (`KernelRuns`,
> `EvaluationRunHandler`) is the package's only importer of `engine.execution`/`engine.control`. Runs are
> `normalize` child jobs of the charter's root; readouts are served only after the kernel commits.
>
> **Update (EVAL02C, ADR-254, ADR-255; 2026-12-30):** two modules join `engine/evaluation_runs/`:
> `locking` (the pure rules of an independent readout lock: branch, identity, readout structure,
> recorded authorship, appointment, cited evidence) and `states` (the recorded states, moved from
> `registry`). `EvaluationRuns` gains `lock_readout`, `invalidate`, `lock_blocker` and the
> `LockEvidence` seam. `CommandRegistry.with_handler` gains `stored_subject`. Layers are unchanged.

## What the engine is

The engine is the reusable knowledge engine of the canonical spec
(`docs/2_canonical_design_spec_v0.9.1.md`): pinned design contracts, a PostgreSQL storage schema,
security and use-policy authorities, a canonical JSON codec, a schema registry and validator, and the
first web application, an engineering workbench (Django back end, React front end in `frontend/`).

Design-contract IDs appear in code because they name external contracts. They are not package
names:

| ID | Contract (canonical spec §0 "Normative companions") |
|---|---|
| C201 | native observation and discovery schemas |
| C202 | semantic program and assertion-proposal schemas; also holds the populated review-journey fixture |
| D201 | engine storage DDL, transactions, query and results (database schema `engine_p2`) |
| D202 | operators, resolution and repair contracts |
| D203 | selected-workload and places contracts and fixtures |
| E201 | HTTP/OpenAPI, authoring, capability, routes and interaction contracts |
| F1–F6 | predecessor use-authority (F1 UseEvaluation), policy binding (F2), gate failure (F3) and retention/lineage (F6) contracts |
| J1, G2, G3 | predecessor core contract schema (`g2_contract`, `j1_contract`), its base and its security model |
| A3, O207, O208 | approved fixture-consumption amendment; owner overlay stages |

## Target layout (proposed)

```
engine/
  __init__.py          package overview
  checkout.py          locate checkout-only repository files (docs/, frontend/dist) without parents[N]
  control.py           current-control witness interface: CurrentControl, CONTROL_UNAVAILABLE
  codec/               canonical JSON (engine-cjson/1), digest profiles, typed refs, decimal literals,
                       producer codecs, RFC 6901 JSON pointer, pinned-document loading, D201 vectors
  database/            PostgreSQL schema installation and runtime isolation, in setup order:
    core_contract/       1. J1 core contract objects (base + tail SQL, manifest, installer)
                         -- administrator prerequisite: CREATE EXTENSION postgis SCHEMA public
    storage/             2. platform overlay + D201 engine storage objects
    isolation.py         3. runtime roles, PUBLIC revocations, isolation verifier, tenant_transaction
    row_security/        4. tenant row-level-security and the writer-only tenantless path (AM-02)
    policy_registry/     5. policy-registry journal schema with its own row security (B71, ADR-219)
    migration.py         shared: lock key, report, runner, errors, connection alias, executor
    pinned_sql.py        shared: packaged-SQL reader, pinned-SQL verifier, sequence digests
    definition.py        shared: definition snapshot and digest machinery
    sql_script.py        shared: SQL statement splitter
    catalog_inventory.py shared: declared vs installed catalog objects, completeness guards
    hygiene.py           shared: foreign-object and undeclared-property checks
  security/            accounts and access: permissions, limits, SecurityContext, ReleaseCheck,
                       identity/ (signup, mailbox, sessions, API keys, account actions, recovery,
                       email change; authority.py = the IdentityAuthority facade; store.py = the
                       Django-free store interface; lazy package root), tokens, passwords, service credentials,
                       browser transport policy; middleware.py = Django settings and middleware
  use_policy/          source-use authority: evaluation, gate and seal, registry, vocabulary,
                       records, scope rules, entitlement, record_schemas (+ packaged JSON)
  schemas/             pinned schema documents, one registry (schema_registry), shape checks,
                       one JSON Schema validator (schema_validator), plain-JSON instance rules
  synthetic/           synthetic-fixture realm (never imported by production packages):
    review_journey/      the populated C202 review journey: loader, records, integrity
    contract_cases/      C202 example cases checked against their schemas
    corpus/              shared fixture corpus, reference resolution, generation inputs (A3)
    execution_journey/   the pinned D203 journey: selection, bounds, seal, shared by its factories
    native_starting_state/ the journey's native members, checked
    semantic_artifacts/  the journey's semantic bodies and imports, checked
  execution/           durable execution and original-root budgets (disabled kernel): vocabulary,
                       budget (root ledger), dependencies, leases (fences, cancellation scopes),
                       effects (effect identity), retry, plans, context (current-control gate),
                       transactions (atomic writes over the installed J1/G2 job rows)
  scheduling/          the one job scheduler over the kernel: worker (JobWorker: reclaim, adopted
                       dispatch, heartbeat, outcome; coalesced wake-ups), handlers (JobHandler)
  source_catalog/      the source catalog (library): vocabulary, documents (closed C201 decoders),
                       identity (CatalogRef, version and membership digests), registry
                       (SourceCatalog: objects, frozen groups, source binding)
  review_decisions/    the shared review-decision domain: targets (ReviewTargets), decisions
                       (ReviewDecisionBook)
  admission/           candidate triage and exact per-use admission (library): records (inputs,
                       recorded values, refusal), desk (CandidateAdmission over the catalog and the
                       sole policy registry and evaluator)
  discovery/           finite discovery campaigns (library): vocabulary, documents (closed C201
                       Campaign decoder), records, sources (MetadataSource seam), frontier
                       (crash-safe fair frontier), freshness (per-field metadata freshness, check
                       drafts), campaigns (DiscoveryCampaigns), stepping (kernel bridge)
  egress/              the fetch egress guard (library): plans (EgressPlan, effective limits), urls
                       (build_request, check_url), addresses (deny ranges), resolution (pinning),
                       connection (pinned peer, TLS), redirects and subrequests, budget
                       (streaming read), classification (bounded response decisions)
  parser_sandbox/      untrusted-content parsing (library): formats (admission), strict_json,
                       xml_parsing (hardened, unreachable), archives (bounds; disabled), runner
                       (sandboxed child process), bootstrap (the child script), entrypoints
  native_contracts/    versioned native contracts (library): vocabulary, documents (closed C201
                       StreamContract/NativeSchemaRevision/preservation decoders), identity,
                       registry (NativeContracts, stream member resolver), qualification (sealed
                       Qualification, observation seam), egress_planning (EgressPlan from a
                       qualification over an admitted route)
  acquisition/         refresh schedules, acquisition runs and exact checkpoints (library):
                       vocabulary, records (seams, refusal), documents (F2/C201 run documents),
                       checkpoints (resume bindings), collector (one request through egress),
                       schedules (RefreshSchedules), runs (AcquisitionRuns), stepping (kernel
                       bridge)
  extraction/          document extraction and evidence locators (library): vocabulary, geometry,
                       documents, records (seams, refusal), parsing (the sandboxed parse),
                       locators (resolution), registry (DocumentExtractions), page_reading
                       (the sandboxed page reader)
  canonical_commits/   the single canonical transaction, effect and frontier kernel (library):
                       refusals, proposal (CanonicalChangeProposal v2), frontier (vectors),
                       subtypes (the one validator dispatch port), artifacts, acceptance (TX-A),
                       inspection (tenant snapshots)
  native_handles/      native handle registration and explicit legacy attachment (library):
                       documents (plan, handle, attachment), registry (occurrence reads),
                       validator (the native subtype), registration (TX-A + handle rows), reads
  canonical_content/   the content subtype: the streamed content union validator (library):
                       categories, documents, union (assemble, bounds), handlers (registered
                       semantic handlers), validator, staging, inspection
  native_acceptance/   native acceptance and the V2 batch handoff (library): vocabulary, records,
                       documents (C201/F2 documents, closed decoders), intake (NativeIntake),
                       acceptance (the fenced transaction), stepping (kernel bridge), reads
  semantic_intake/     semantic packet intake (library): vocabulary, records (refusal, seams),
                       documents (closed packet, receipt, need, view), intake (SemanticIntake),
                       evidence (EvidenceViews: selective receipts, needs, validation)
  semantic_knowledge/  source meaning profiles and knowledge packages (library): vocabulary, records
                       (refusal, seams), documents (closed decoding, identity), profiles
                       (SourceProfiles, ProfileReviewTarget), packages (KnowledgePackages),
                       retrieval (the bounded trace), evidence (IntakeEvidence)
  task_configuration/  task policies, model programs, prompts and model observations (library):
                       vocabulary, records (refusal, seams), documents (closed decoding, identity),
                       budget (kernel_ceiling), processor (DeskProcessorAuthority), registry
                       (TaskConfigurations)
  semantic_rules/      typed semantic rules, transforms and pinned operator registries (library):
                       vocabulary, records (refusal, PinnedArtifacts seam), documents (closed
                       decoding, identity), expressions (bounded condition walk), registry
                       (SemanticRules)
  semantic_proposals/  mapping, joinability and ontology-extension proposals (library): vocabulary,
                       records (refusal, seams), documents (decoding, identity), book, checks,
                       mappings, joins (and approved join contracts), pairs (per-pair guard),
                       extensions (ontology owner adjudication), references
  interpreter/         the pure typed operator and interpreted-program runtime (library): values,
                       logic, decimals, units, dates, text, geometry, keys, codebooks, joins,
                       frame, evaluation (Interpreter), conditions, bindings (RecordedRules),
                       programs (run_program, compiler seam), pinned (zone and Unicode tables)
  semantic_programs/   the closed IR compiler and IR registry (library): vocabulary, records
                       (refusal, CompilerTargets seam), emissions (EmissionRuleRegistry),
                       manifests (DependencyManifests), closure (exact closure walk), compiler
                       (Compiler), programs (SemanticPrograms, the CompiledPrograms seam)
  ontology/            the operational ontology and type registry (library): vocabulary (H1-H8,
                       D1-D8 application map, lifecycle), signatures (E201 OntologyVersion,
                       identity), compatibility, registry, conformance (C202 proposals), profiles
  evaluation_design/   evaluation frames, splits, rubrics, metric policies and labels (library):
                       vocabulary, documents (closed E201 decoders), records (refusal, seams),
                       freezing (split derivation, frozen frame), registry (EvaluationDesigns)
  workload_profiles/   first-workload native occurrence profiles and type modules (library):
                       vocabulary, source (pinned D203 members), registry_rows, profiles,
                       admission (guard order), source_links, modules (authoring), codebook
  semantic_tasks/      bounded semantic task execution (library): vocabulary, records (refusal,
                       seams), documents (closed invocation, output envelope), broker (Broker),
                       tasks (SemanticTasks, the trusted DraftProductionV1), packets
                       (IntakePackets), stepping (KernelTasks, SemanticTaskHandler)
  evaluation_runs/     evaluation charters, runs and trusted study readouts (library):
                       vocabulary, records (refusal, seams), documents (closed charter and run),
                       estimation (metric and weighting rules), states (recorded states),
                       locking (readout lock rules), registry (EvaluationRuns)
  economics/           all-in accounting, scenario branches and lifecycle/reuse decisions (library):
                       vocabulary, documents (closed EconomicScenario/CostReadout), scenarios
                       (ScenarioBook, branch readouts), accounting, growth, lifecycle
  method_comparison/   same-frame method comparison, promotion proposals and bounded
                       investigations (library): vocabulary, records (seams), frames, scopes, metrics, costs,
                       comparison, claims, investigations, registry (MethodComparisons)
  semantic_eligibility/ the one current semantic eligibility check (library): vocabulary, records,
                       ports, owners (LandedOwners), controls (StoredControls), check
                       (SemanticEligibility), assertions (AssertionEligibility handler)
  normalization/       the one native normalization and semantic execution kernel (library): records,
                       ports (UNCONNECTED), owners (StoredNative, StoredJobs), documents, admission,
                       joins, emission, kernel (Normalization), jobs (the payload of a job), kept
                       (RecordedAs, KeptRuns: previews and executions, and who may be told of them)
  semantic_acceptance/ the one act that accepts semantic proposals (library): records, act
                       (SemanticAcceptance), activation_row, accepted_rows, projection, envelopes,
                       accepted_content (what an accepted change holds, and whether its rows are whole),
                       use_gate (PolicyUseGate), owners (what landed owners answer)
  release/             runtime qualification and release control (library): evidence, compatibility
                       (the sole matrix), records (closed G4 records), guard (check_release), repair
                       (RepairLedger), operational (OperationalBook), licenses (LicenseInventory)
  workbench/           Django engineering workbench: __main__, settings, urls (table only),
                       views/ (dispatch, accounts, shell, assets, problems), routes, messages,
                       account_forms, account_operations, capability_catalog, registration,
                       documents, runtime, terms, templates/ (account.html layout, account/ pages)
frontend/
  src/ index.tsx, account.ts, shell/ (components), api/ (json, registration, client, errors),
       polling/ (schedule, visibility, pool, poll), inspection/ (common inspection library),
       commands/ (command panels), workbench-client.ts, workbench-inspection.ts,
       workbench-commands.ts, wire.generated.ts, workbench.css
  tests/unit/ (node:test, mirrors src/), tests/browser/ (Playwright specs), tests/browser/support/
tests/
  conftest.py          fixtures only (pg_cluster, core_contract_db, storage_db, row_security_db, ...)
  support/             importable test support: postgres harness types, contract rows, paths,
                       Django test configuration, workbench_server.py, fakes per area
  architecture/        dependency rules, codec sole-owner guard, library-only entry points
  harness/             PostgreSQL harness script and its tests
  engine/<package>/    mirrors engine/ (tests/engine/codec/, tests/engine/database/core_contract/, ...)
tools/generate_workbench_wire.py   E201 TypeScript wire generator (path unchanged)
```

### Package responsibilities and public entry points

| Package | Owns | Public entry points (target) | Support mode (measured baseline) |
|---|---|---|---|
| `engine.codec` | the sole engine-cjson/1 codec, digest profiles, typed refs, literals, producer-codec identities, JSON pointer and typed comparison, pinned-document loader, D201 vectors | `parse`, `encode`, `digest`, `owner_digest`, refs, `load_pinned_json`/`load_pinned_views`, `resolve_pointer`, `value_problems`/`typed_problems` (all from `engine.codec`); the module `engine.codec.conformance` | wheel-owned |
| `engine.control` | the current-control witness Protocol and the deny-all witness (OPS01 will own the implementation) | `CurrentControl`, `CONTROL_UNAVAILABLE` | wheel-owned |
| `engine.database` | ordered schema installation and runtime isolation | `core_contract.install/verify_installation/require_complete_installation`, `storage.*`, `isolation.apply_isolation/require_isolated_installation/tenant_transaction`, `row_security.apply_row_security/require_row_security` | wheel-owned (SQL via `importlib.resources`) |
| `engine.security` | permissions, security context, release checks, identity authority, browser transport policy | `IdentityAuthority`, `SecurityContext`, `evaluate`, `RouteTable`; the public framework modules (Django-loading, never imported by the root): `engine.security.middleware` (`BrowserSecurityMiddleware`, `DJANGO_SECURITY_SETTINGS`) and `engine.security.passwords` (the password policy and its `MIN_LENGTH`/`MAX_LENGTH`) | wheel-owned |
| `engine.use_policy` | F1/F2/F3 use evaluation, gate, registry | `evaluate_use`, `gate`, `PolicyRegistry` | wheel-owned (JSON via `importlib.resources`) |
| `engine.schemas` | pinned schema documents, the registry, the validator | `schema_registry()`, `schema_validator()`, `json_instance` | checkout-only (reads `docs/design`) |
| `engine.synthetic` | synthetic-fixture realm loaders and conformance | `review_journey.load_journey`, `contract_cases.check_contract_cases`, `corpus.build_corpus`, `corpus.prepare_generation_inputs`, `native_starting_state.build_native_starting_state`, `semantic_artifacts.build_semantic_artifacts` | checkout-only |
| `engine.workbench` | the workbench Django app | `python -m engine.workbench`, `engine.workbench.settings`, `engine.workbench.urls`; the Django-free package root: `catalog`, `Catalog`, `read_registration`, `RegistrationRead`, `ReadFailure`, `DiscoveryProvider`, `GrantScope`, `Subject`, `Evidence` | checkout-only (`docs/` contracts, `frontend/dist`) |
| `engine.scheduling` | the one job scheduler over the kernel: one scope's and tenant's ticks (reclaim, adopted dispatch, heartbeat, outcome) and the run loop | `JobWorker`, `JobHandler`, `Tick`, `Dispatch` (all from `engine.scheduling`) | wheel-owned by construction (library only; no entry point in the shipped runtime) |
| `engine.ontology` | the operational ontology and type registry: the eight families and the separate application map, closed module versions and their identity, the guarded lifecycle, compatibility and consumer incompatibility, count frames, proposal conformance and codebook intervals (in-process store) | `OntologyRegistry`, `decode_module_version`, `check_proposal`, `check_consumer`, `frame_count`, `ProfileBindings` (all from `engine.ontology`) | wheel-owned by construction (reads no checkout file; library only) |
| `engine.provenance` | the sole F6 authority: lineage manifests and their completeness, serving barriers (installed under current control), retention dispositions and residual checks, the twelve-layer propagation runs with their consumer adapters, recipient repair, restore and replay from current state, the all-input release check (in-process store) | `ProvenanceAuthority`, `LineageBook`, `BarrierBook`, `PropagationRuns`, `AdapterRegistry`, `LAYERS` (all from `engine.provenance`) | wheel-owned by construction (reads no checkout file; library only) |
| `engine.source_catalog` | catalog identities (opaque, never collapsed by equal names, URLs or bytes), closed C201 `CatalogObject`/`SourceGroup` decoders, version and membership digests, frozen source groups with per-member eligibility, the binding of policy resource ids to one catalog source (ADR-136) | `SourceCatalog`, `CatalogRef`, `decode_catalog_object`, `decode_source_group`, `CatalogRefusal` | wheel-owned |
| `engine.review_decisions` | the one review-target registry (one owner per exact kind) and the append-only book of C202 `SemanticReviewDecision`s with independence, exactness, rubric, evidence and kind-permission checks (ADR-138), each decision validated by the one schema validator before it is recorded (ADR-139 §5) | `ReviewTargets`, `ReviewTarget`, `ReviewDecisionBook`, `ReviewRequest`, `ReviewRefusal`, `EVIDENCE_ROLES` | checkout-only since ADR-139 (it validates through `engine.schemas`, which reads `docs/design`) |
| `engine.admission` | candidate triage and exact per-use admission over the source catalog and the sole policy registry and evaluator: metadata-review readiness steps behind the recorded F1 review, platform-scope resource binding, exact use reviews, admission proposal drafts, activation on current decisions, reliance re-evaluation (in-process desk; ADR-140) | `CandidateAdmission`, `TriageInput`, `UseReviewInput`, `ProposalBody`, `ActivationInput`, `AdmissionRefusal` (all from `engine.admission`) | wheel-owned by construction (reads no checkout file; library only) |
| `engine.discovery` | finite discovery campaigns over admitted seeds: closed C201 `Campaign` documents, seeds over desk use reviews, the crash-safe frontier (C201 queue, caps before enqueue, fair rank with an exploration share, fence-guarded leases, atomic observation + disposition + children commit), candidates recorded in the one catalog, per-field metadata freshness (exact-representation 304, drift events), metadata check drafts, and the kernel bridge (each iteration attempt a child job of the campaign's budget root, `FrontierStepHandler` for the one scheduler; in-process store; ADR-142) | `DiscoveryCampaigns`, `MetadataFreshness`, `KernelIterations`, `FrontierStepHandler`, `decode_campaign`, `DiscoveryRefusal` (all from `engine.discovery`) | wheel-owned by construction (reads no checkout file; library only) |
| `engine.egress` | the fetch egress guard: the immutable admitted network plan and its effective limits, request URLs from the plan only, the two-parser URL check, the deny-range list, resolution through an injected approved resolver with whole-set refusal and destination pinning, the pinned-peer TLS connection, redirect and subrequest revalidation, the streaming wire/decoded/ratio/time budget and the bounded response decision (ADR-147) | `EgressPlan`, `build_request`, `check_url`, `resolve_and_pin`, `open_connection`, `redirect_decision`, `authorize_subrequest`, `read_bounded`, `classify_response` (all from `engine.egress`) | wheel-owned by construction (reads no checkout file; library only, no real resolver or dialer) |
| `engine.parser_sandbox` | untrusted-content parsing: strict-JSON-only format admission against media type and magic, the bounded strict JSON parse over the codec, the hardened XML parser (no admitted plan reaches it), archive bounds (disabled; the future ZIP path inspected while streaming) and the sandboxed child-process runner with platform-honest limit reporting (ADR-147) | `admit_format`, `bounded_json`, `hardened_xml`, `inspect_archive`, `ArchivePolicy`, `run_sandboxed`, `SandboxLimits`, `STRICT_JSON` (all from `engine.parser_sandbox`) | wheel-owned by construction (the child script is packaged and read through `importlib.resources`) |
| `engine.native_contracts` | versioned native contracts and connector capability qualification: closed C201 stream contract, native schema and preservation decoders, the in-process registry of stream contracts, native schemas, connector profiles and capability probe plans (tenant-private, head compare-and-set), qualification against one exact stream, deployment and epoch (sealed; observations re-read; the use review judged again), the `EgressPlan` of a qualified stream plan over its admitted route, and the source-group stream member resolver (ADR-150) | `NativeContracts`, `Qualification`, `QualificationRefused`, `ContractRefusal`, `plan_egress`, `AdmittedRoute`, `CapabilityObservation`, `decode_stream_contract`, `decode_native_schema`, `decode_preservation_profile` (all from `engine.native_contracts`) | wheel-owned by construction (reads no checkout file; library only, no network) |
| `engine.acquisition` | known-stream refresh schedules separate from discovery (versioned E201 `ScheduleDraft`, due-slot identity, coalesced and missed slots recorded, run-now), acquisition runs of one exact qualified stream version (F2 plans, partitions, attempts and evidence; C201 checkpoints committed atomically with counters and the evidence manifest under the claim's fence; resume bindings; coverage with an unknown denominator), every request through the egress guard with a fresh egress plan and one origin token, and the kernel bridge (each run attempt a child job of its budget root; in-process store; ADR-152) | `RefreshSchedules`, `AcquisitionRuns`, `Collector`, `KernelRuns`, `AcquisitionRunHandler`, `AcquisitionRefusal` (all from `engine.acquisition`) | wheel-owned by construction (reads no checkout file; library only, no network of its own) |
| `engine.extraction` | document observations of retained acquisition evidence (read by exact identity and digest, never fetched), planned and executed extraction runs with R3 honesty (no invented page, geometry, box or time; a dishonest report quarantined whole), page and segment observations, task-critical field abstention, source locators resolved against the exact retained representation, independent extraction reviews, the one sandboxed parse of evidence and acquisition's sandboxed page reader (in-process store; ADR-158) | `DocumentExtractions`, `resolve`, `parse_evidence_json`, `JsonPageReader`, `PageShape`, `ExtractionRefusal` (all from `engine.extraction`) | wheel-owned by construction (reads no checkout file; library only, no network) |
| `engine.native_handles` | the `native_handle_registration` subtype: D201 `SourceRecordHandleV2` handles registered at actual positive commits through the sole occurrence registry, explicit V2 attachments of legacy F3 and registered handles, source and observation subjects, no semantic activation (ADR-166) | `NativeRegistrationValidator`, `accept_registration`, `register_native_handles`, `read_handle`, `decode_plan` (all from `engine.native_handles`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.canonical_content` | the `ContentManifest` subtype of the canonical transaction: the sole streamed content, allocation, key and reference union validator (inline or partitioned D202 content verified under finite bounds), registered per-category semantic handlers (a missing handler refuses; structure never substitutes), partitions bound to their real commits, content staging under current authority and internal content and partition inspection; no route or panel (ADR-191) | `ContentValidator`, `ContentHandlers`, `install_validator`, `assemble`, `stage_content`, `inspect_content`, `inspect_staged` (all from `engine.canonical_content`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.native_acceptance` | the completeness validator and acceptor of C201 §3: preservation profiles bound to exact stream versions, native-only `NativeObservationV2` intakes of finished acquisition runs under a current `extract` evaluation (duplicates kept, conflicts never last-row-wins, re-extraction keeping the capture clock), independent coverage verdicts, acceptance proposals checked against a separate `store` evaluation, one fenced acceptance transaction per proposal (a kernel child job of the run's budget root) writing the `NativeAcceptedBatchV2`, members, adapters and `NativeBatchReady` outbox row and advancing the comparable head only for a complete comparable frame, and the handle-seed handoff (in-process registry; ADR-170) | `NativeIntake`, `accept_batch`, `KernelAcceptances`, `NativeAcceptanceHandler`, `read_native_batch`, `handle_seeds`, `AcceptanceRefusal` (all from `engine.native_acceptance`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.semantic_intake` | the C202 consumer of closed C201 `SemanticPacket`s (metadata-only `source_understanding` and `native_batch_ready`, the batch resolved by exact identity through native acceptance's stored inspection), `ConsumerReceipt`s that never claim activation, task-scoped C202 `SemanticEvidenceView`s with their selection receipts, `EvidenceNeed` proposals that never fetch, and view validation; current use judged again by the one evaluator at every act and read (in-process; ADR-175) | `SemanticIntake`, `EvidenceViews`, `decode_packet`, `IntakeRefusal` (all from `engine.semantic_intake`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.semantic_knowledge` | the C202 owner of source meaning profiles (immutable `SemanticMappingProfile` versions keeping unresolved, hypothesis and contradicted claims, every support and contrary item cited from the exact current evidence view, the declared `propose` transition, the profile kind's review target in the one review-decision book: `reviewed` only over complete validated current evidence) and domain knowledge packages (immutable `DomainKnowledgePackage` versions over exact served ontology versions and exact authored artifacts, explicit definition conflicts and scoped overlays, retirement that stops new use, bounded retrieval traces keeping contrary hits, searched, unsearched and truncated entries and `no_candidate`; precedence by declared ontology scope, never rank) (in-process; ADR-178) | `SourceProfiles`, `ProfileReviewTarget`, `KnowledgePackages`, `IntakeEvidence`, `RetrievalTrace`, `KnowledgeRefusal` (all from `engine.semantic_knowledge`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.task_configuration` | the C202 owner of task configuration: immutable `TaskPolicyVersion` versions (finite and typed: an exact current `BudgetProfile` read in the kernel's dimensions, method and model budget agreeing, tools with tool calls, model programs exact, not awaiting revalidation, with the policy's input and result schemas and a current processor permission), `ModelProgramVersion` versions (a digest over our own configuration that never claims fixed hidden weights; an unknown provider revision stays null; every revision a challenger, a provider substitution visible), E201 `PromptVersion` versions (`expected_previous` compare-and-set) and `ModelCallReceipt` observations judged by the server against the declared identity (a changed observable requires revalidation) (in-process; no model is called; ADR-182) | `TaskConfigurations`, `kernel_ceiling`, `DeskProcessorAuthority`, `ConfigurationRefusal` (all from `engine.task_configuration`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.semantic_rules` | the C202 owner of typed semantic rules, transforms and pinned operator registry versions: immutable `OperatorRegistryVersion` versions binding each operator of the closed IR, condition and emission vocabulary once to exact reviewed contract and implementation artifacts and exact schemas (no SQL, Python, shell or network operator; a model operator is never deterministic), `TransformRule` versions bound to the exact contract a recorded registry version binds for their operator, with that operator's own closed parameter variant, and `SemanticRule` versions whose conditions are bounded and typed (a trusted native-subject handle never feeds a deriving operator); every reference exact, never a latest fallback; cited artifacts judged again at every read (in-process; nothing is compiled or executed; ADR-185) | `SemanticRules`, `decode_rule`, `decode_transform`, `decode_registry`, `RuleRefusal`, `PinnedArtifacts` (all from `engine.semantic_rules`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.semantic_proposals` | mapping, joinability and ontology-extension proposals: immutable C202 `MappingProposal` versions whose edges keep direction, partial and no-supported mappings and source-local extensions distinct (an unsupported narrowing abstains: a broad, approximate or unmapped edge emits only a source-qualified native value or nothing), `JoinabilityProposal` relation schemas (unknown cardinality or time and missing key authority refused), `ApprovedJoinContract` admissibility separate from pair truth with the per-pair shortcut guard (`judge_pair`: null-null, ambiguity, cardinality, unknown time and endpoint type refused), and E201 `OntologyExtensionDraft` drafts adjudicated by the ontology owner through the one review book (a shared candidate handed to the one ontology registry as a draft module version); every reference exact; nothing executed (in-process; ADR-188) | `MappingProposals`, `JoinabilityProposals`, `JoinContracts`, `OntologyExtensions`, `judge_pair`, `ProposalRefusal` (all from `engine.semantic_proposals`) | checkout-only (library only; validates through `engine.schemas`) |
| `engine.interpreter` | the pure typed operator and interpreted-program runtime: the D202 `ValueResult` algebra (five states, seven native nonpresent states, the program `null` constant), three-valued Kleene conditions (unknown and error never false), exact decimals and rational unit conversion, Gregorian dates under pinned TZif zone rules (an unknown zone stays local), pinned Unicode text normalization, pinned CRS/pipeline geometry (an unknown CRS abstains), ordered native keys, codebooks and join frame semantics; operators named by an exact registry version of the one rule registry; no network, file, clock, model or user code; nothing mounted (ADR-195) | `Interpreter`, `RecordedRules`, `run_program`, `value_result`, `join_frame`, `decode_condition_parameters` (all from `engine.interpreter`) | checkout-only (library only; validates through `engine.schemas`) |
| `engine.semantic_programs` | the closed IR compiler and IR registry: immutable C202 `EmissionRule` versions (the logical emission ABI an edge names; every cited rule and expression citation judged by the rule owner), pinned `DependencyManifest` versions (each `(kind, id)` once, closed, acyclic, never naming the program, compile, evaluation or activation that binds them; C201 refs kept by shape), and the compile act: a current compilable `MappingProposal` head, an exact current operator registry version, the compiler's pinned targets, the exact transitive closure (every reached reference an exact manifest entry, each body read and judged current by its own owner, each leaf a pinned artifact), approved joins of the proposal's joinability proposals, the IR bound by the one interpreter and determinism computed over the closure, recorded as an immutable `interpreted_ir_v1` `SemanticProgram` and its passed `CompileRecord` (never an activation); the interpreter's `CompiledPrograms` seam answering the exact program only while its compile still holds (in-process; ADR-203) | `SemanticPrograms`, `Compiler`, `DependencyManifests`, `EmissionRuleRegistry`, `walk_closure`, `ProgramRefusal` (all from `engine.semantic_programs`) | checkout-only (library only; validates through `engine.schemas`) |
| `engine.canonical_commits` | the sole TX-A writer: canonical commit groups and members, change sets, `canonical_change` effects and outcomes, accepted manifests, canonical heads and cumulative dependency frontiers; knowledge-vector validation; the one subtype-validator dispatch port (no installed subtype: never executed; ADR-162) | `decode_proposal`, `accept_change`, `commit_change`, `validate_vector`, `SubtypeValidators`, `CommitRefusal` (all from `engine.canonical_commits`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.execution` | the one durable-execution kernel: job states and transitions, root budget ledgers, dependencies, lease scopes and fences, cancellation scopes, effect identity, retry decisions, the atomic transactions over the installed J1/G2 job rows, read-only snapshots and budget adoption (mounted by `engine.scheduling` and `engine.workbench.jobs`; nothing granted) | `register_job`, `claim`, `renew`, `finish`, `cancel`, `reclaim`, `reconcile`, `promote`, `require_effect_authority`, `root_budget_state`, `RootLedger`, `LeaseScope`, `CurrentContext` (all from `engine.execution`) | wheel-owned by construction (reads no checkout file; library only, no entry point; not yet measured by a wheel build) |
| `engine.release` | runtime qualification and release control at the fixture layer: exact evidence classes, the sole runtime/configuration/schema/role compatibility matrix (candidates, lock, installed, observed database and roles), closed G4 repair, approval, release-decision and agent records with the G4 proposal digest, the release guard before and after deploy, the nine-step bounded repair ledger, operational records that keep their class, the separate software/data/fixture license inventory and the public-artifact control (in process; ADR-220) | `build_matrix`, `require_verified`, `check_release`, `RepairLedger`, `OperationalBook`, `LicenseInventory`, `check_public_artifact` (all from `engine.release`) | wheel-owned by construction (reads no checkout file; the caller passes the lock bytes; library only) |
| `engine.evaluation_design` | the E201 evaluation design: the six closed authored kinds (`expected_previous` compare-and-set), metric policies (an undefined gating threshold keeps a draft, never a default), split policies (server-derived assignment, partition and contamination refs; a failed check kept), rubrics, frame drafts frozen by an independent appointed freezer into an immutable version over every opportunity with disjoint dependence groups, labels of a frozen opportunity under a current appointment with readable evidence (supersession keeps history; a model proxy is never independent truth) and independent adjudication (in process; ADR-225) | `EvaluationDesigns`, `DesignRefusal`, `ReviewerAuthorities`, `EvidenceAccess`, the `decode_*` decoders (all from `engine.evaluation_design`) | wheel-owned by construction (reads no checkout file; library only) |
| `engine.semantic_tasks` | the trusted C202 semantic task orchestrator and broker: a `TaskInvocation` admitted only under its exact current task policy (that policy's own method, a subset of its tools, its sink, scope, result schema and budget, an exact allowed and available model program) before any untrusted input is read; each attempt a kernel child job of the task's one budget root inside a reservation of what remains of the one profile (an unknown outcome held at its whole reservation); zero caps, unknown prices and unauthorized cash dispatch nothing; packet sections are data envelopes; every answered model call a server-judged receipt; outputs checked by the one validator and never coerced; the `TaskResult`, trace and usage records and, from them only, the O207 `DraftProductionV1` (in process; no model is called; ADR-242) | `SemanticTasks`, `Broker`, `IntakePackets`, `KernelTasks`, `SemanticTaskHandler`, `TaskRefusal` (all from `engine.semantic_tasks`) | checkout-only (library only; validates through `engine.schemas`, which reads `docs/design`) |
| `engine.evaluation_runs` | the E201 evaluation charters (exact frozen frame, its split and metric policy, current arms and oracle, an exactly matching study protocol), SP-RUN run admission (exact current charter and protocol at the server's now, one final look, independent evaluator, the admitted root, a kernel job before any record) and the trusted per-arm accounting, C202 `EvaluationBinding` and E201 `StudyReadout` (truth only from the label owner; no lock, promotion or invented value; in process; ADR-246) | `EvaluationRuns`, `RunRefusal`, `compute_metric`, `released_bounds` (all from `engine.evaluation_runs`) | library only |
| `engine.economics` | the one arithmetic owner of all-in accounting (attempts, effects and payments apart; payments once with allocation views that never add; physical-person hours once; founder valuation separate; unknown wholes and unverified denominators null), the six-branch E201 `EconomicScenario`/`CostReadout` scenario arithmetic that never adds alternatives, the adopted-cap growth gate and shared-versus-specialized/reuse decisions (in process; ADR-250) | `ScenarioBook`, `scenario_readout`, `branch_table`, `attempt_totals`, `cash_report`, `work_hours`, `growth_readiness`, `method_decision`, `reuse_claim` (all from `engine.economics`) | library only |
| `engine.method_comparison` | the E201 same-frame comparison of one completed run's arms, judged again on every read (protocol, frame, split, oracle, truth basis, counted opportunities, groups, weights and units equal, or refused; the feature cutoff only inside the protocol, no evidence view; ADR-261 §5), its claim eligibility with every blocker named, append-only promotion proposals by an independent appointed reviewer on exactly the current readouts, and revisions of the "continuing bounded investigation" record; it activates nothing and writes no threshold, method, cost or exposure (in process; ADR-259) | `MethodComparisons`, `Comparison`, `PromotionProposal`, `InvestigationDraft`, `ArmMethods`, `ArmCosts` | library; tests `tests/engine/method_comparison/` |
| `engine.semantic_eligibility` | the one current eligibility check of a C202 activation: the whole pinned chain and every original head judged again on every call, inside the caller's transaction, never an operation, record, token or cached answer; the `assertion_effects` content handler over it; the unconnected owners (activation, promotion, replay, plans, authority, reviewer standing, control generation) are ports that answer unknown (ADR-265) | `SemanticEligibility`, `Act`, `Eligible`, `EligibilityRefusal`, `LandedOwners`, `StoredControls`, `UNCONNECTED`, `AssertionEligibility`, `PredicateOwners` | library; tests `tests/engine/semantic_eligibility/`, support `tests/support/semantic_eligibility.py` |
| `engine.normalization` | the one kernel that admits accepted native records and executes the current activated C202 program over them inside the caller's transaction, as the typed proposals of a D202 `NormalizeResult`: current activation, job, fence, root, cancellation and `derive` use judged before and after, one recorded result per effect key, each observation and pair judged by itself; it accepts, commits and grants nothing; the run effect store and the facts no record states are unconnected ports (ADR-270) | `Normalization`, `NormalizationRun`, `NormalizationRefusal`, `StoredNative`, `StoredJobs`, `UNCONNECTED`, `EmissionWords` | library; tests `tests/engine/normalization/`, support `tests/support/normalization.py` |
| `engine.semantic_acceptance` | the one act that accepts semantic proposals through the one canonical transaction: the activation judged first on every path and equal to its stored row, the accepted assertion rows, their exact D201 envelopes read back, the current-use gate over `evaluate_use`, and what landed owners can answer the assertion handler; it grants nothing and nothing constructs it (ADR-285) | `SemanticAcceptance`, `AssertionIdentity`, `AcceptedChange`, `read_accepted`, `read_accepted_assertion`, `PolicyUseGate`, `ReviewedUses`, `StoredHandles`, `OntologySignatures`, `StoredEvidence` | library; tests `tests/engine/semantic_acceptance/`, support `tests/support/semantic_acceptance.py`, `bound_uses.py`, `change_cases.py`, `accepted_group.py`, `scripted_registry.py` |
| `engine.relation_planning` | the one relation planner: a D202 `RelationPlan` decided by ten checks of its own over the registry, one approved join contract and what the owner of the records says; its apply hands one staged change to the one acceptance act; the `relation_plans` content handler and rows. It writes no assertion and grants nothing; the owners of pair facts, staged changes and apply evidence are unconnected ports (ADR-311 to ADR-313) | `RelationPlans`, `PlanApplication`, `PlanRelease`, `RelationHandler`, `RelationRows`, `PairObservations`, `ChangeStager`, `ApplyEvidence` | library; tests `tests/engine/relation_planning/`, support `tests/support/relation_planning.py`, `relation_plan_changes.py` |
| `engine.canonical_projections` | what the index rows cover of the accepted assertions, and the components of one generation: kinds and capabilities, coverage by predicate and operator, the component digests, `build` and `compare`, index states, and rebuild or validation as one kernel job (ADR-317 to ADR-319). It publishes nothing, moves no head, changes no accepted assertion and grants nothing | `build`, `compare`, `read_generation`, `coverage_at`, `GenerationCoverage`, `index_state`, `admit`, `IndexOperationHandler` | library; tests `tests/engine/canonical_projections/`, support `tests/support/canonical_projections.py`, `index_routes.py` |
| `engine.generation_releases` | the one writer of releases: what a generation's validation pins, TX-P (release, scopes, head, effect and outbox row in one transaction of the publisher's job), what may be told of a release now, what two releases pin differently, which generation may follow the served one, and the consumer domain `publications` (ADR-323 to ADR-327, ADR-330). It builds no component, accepts nothing, delivers nothing and grants nothing | `validate`, `publish`, `admit`, `ReleaseOperationHandler`, `may_be_told`, `require_rows`, `ReleaseGates`, `PublicationSources` | library; tests `tests/engine/generation_releases/`, support `tests/support/release_routes.py` |
| `engine.canonical_segments` | sealed Parquet sets of what one scope accepted in one range of commits, with an exact key index and an exact reverse index: the layouts and digests, the recorded plan, the proof of the whole set, the seal in one transaction, exact reading at one cut (ADR-332 to ADR-341). A second, verified representation of rows that stay the authority; it accepts nothing, deletes nothing and grants nothing | `SegmentSets`, `SegmentReader`, `SegmentStore`, `Range`, `cohorts`, `Authority`, `body_authority` | library; tests `tests/engine/canonical_segments/`, support `tests/support/canonical_segments.py` |
| `engine.resolution_candidates` | the one search for candidate pairs of entities: declared blocking policies, populations frozen by name, the frame of a task, the search by exact keys, the account of every pass and partition, and the run as one kernel job that the same task continues (ADR-342 to ADR-350). It writes no entity, judges no pair, measures no recall and grants nothing; the owner of resolution policies is unconnected | `declare_policy`, `freeze_population`, `admit`, `CandidateRunHandler`, `told_of`, `run_problems`, `PolicyStanding` | checkout-only (through `engine.schemas`); tests `tests/engine/resolution_candidates/`, support `tests/support/resolution_candidates.py` |

The support modes were measured, not assumed: the wheel was built at `df428f29`, installed outside the
checkout and each entry point probed ([review/baseline-support.json](review/baseline-support.json)).
Corrective tickets keep each mode; none adds standalone-wheel support for a checkout-only capability.

### Dependency rules

```
codec      control     checkout          (depend on no engine package)
   ^  ^       ^  ^         ^
   |  +-- security --------|---------+
   |        ^              |         |
   +---- database          |         |
   |  use_policy -> control, codec   |
   +-- schemas -> codec, checkout    |
        ^                            |
   synthetic -> native_handles, canonical_commits, semantic_intake, semantic_rules,
                semantic_knowledge, semantic_proposals, semantic_programs, task_configuration,
                ontology, schemas, codec, checkout
   workbench -> security, schemas, control, codec, checkout, current_control, ontology, execution,
                provenance, source_catalog, review_decisions, admission, discovery,
                native_contracts, acquisition, extraction, canonical_commits,
                native_handles, native_acceptance, semantic_intake, semantic_knowledge,
                task_configuration, semantic_rules, semantic_proposals, semantic_tasks
   execution -> control, codec
   scheduling -> execution, control
   ontology -> codec
   provenance -> use_policy, control
   source_catalog -> codec
   review_decisions -> schemas, codec
   admission -> source_catalog, use_policy, control, codec
   discovery -> admission, source_catalog, use_policy, execution, control, codec
   egress -> security, codec
   parser_sandbox -> security, codec
   native_contracts -> admission, source_catalog, use_policy, egress, codec
   acquisition -> native_contracts, admission, use_policy, egress, execution, control,
                  security, codec
   extraction -> acquisition, admission, use_policy, parser_sandbox, security, codec
   canonical_commits -> execution, schemas, control, codec
   native_handles -> canonical_commits, schemas, codec
   canonical_content -> canonical_commits, execution, schemas, codec
   native_acceptance -> acquisition, native_contracts, extraction, use_policy, execution,
                        control, schemas, codec
   semantic_intake -> admission, use_policy, schemas, codec
   semantic_knowledge -> semantic_intake, review_decisions, ontology, admission, use_policy,
                         schemas, codec
   task_configuration -> semantic_knowledge, admission, use_policy, execution, schemas, codec
   semantic_rules -> schemas, codec
   semantic_proposals -> semantic_knowledge, semantic_rules, review_decisions, ontology, schemas,
                         codec
   interpreter -> semantic_rules, schemas, codec
   semantic_programs -> semantic_proposals, interpreter, semantic_rules, schemas, codec
   evaluation_design -> codec   (workbench -> evaluation_design, ADR-225)
   semantic_tasks -> semantic_intake, task_configuration, execution, control, schemas, codec
                     (workbench -> semantic_tasks, ADR-242)
   evaluation_runs -> evaluation_design, codec   (workbench -> evaluation_runs, ADR-246)
   economics -> codec   (workbench -> economics, ADR-250)
   method_comparison -> evaluation_runs, evaluation_design, economics
                        (workbench -> method_comparison, ADR-259)
   semantic_eligibility -> semantic_programs, semantic_proposals, semantic_knowledge,
                        semantic_rules, task_configuration, evaluation_runs, evaluation_design,
                        canonical_content, canonical_commits, control, codec   (ADR-265)
   normalization -> semantic_eligibility, semantic_programs, semantic_proposals, semantic_rules,
                    interpreter, native_acceptance, native_handles, canonical_commits,
                    evaluation_design, execution, schemas, codec   (ADR-270)
                    (workbench -> normalization, ADR-280)
   semantic_acceptance -> semantic_eligibility, semantic_rules, evaluation_design, normalization,
                    native_acceptance, native_handles, ontology, admission, canonical_content,
                    canonical_commits, use_policy, control, schemas, codec   (ADR-285)
```

- Allowed: `security → control, codec`; `database → security, control, codec`;
  `use_policy → control, codec`; `schemas → codec, checkout`;
  `synthetic → native_handles, canonical_commits, semantic_intake, semantic_rules, semantic_knowledge, semantic_proposals, semantic_programs, task_configuration, ontology, schemas, codec, checkout` (ADR-209, ADR-276); `workbench → security, schemas, control, codec, checkout, current_control, ontology, execution` (ADR-125: the job
  owner `engine.workbench.jobs` mounts the kernel; ADR-112: the
  recovery and barrier owner `engine.workbench.operations` drives the controller; ADR-123: the
  ONT-REG owner `engine.workbench.ontology_registry` drives the registry);
  `execution → control, codec` (ADR-106: its transactions take a caller-owned connection);
  `ontology → codec` (ADR-122: the version identity and proposal refs are the codec's);
  `admission → source_catalog, use_policy, control, codec` and `workbench → admission` (ADR-140: the
  C201-UI06 owner `engine.workbench.admission` drives the admission desk);
  `scheduling → execution, control` (ADR-125: the one worker over the kernel);
  `provenance → use_policy, control` (ADR-130: the F6 authority; it calls the one gate and asks the
  one current-control witness); `workbench → provenance` (ADR-130: the UI17 owner);
  `source_catalog → codec` (ADR-136: catalog identities, frozen groups, source binding through a
  recorder the policy registry implements, so no `source_catalog → use_policy` edge);
  `review_decisions → schemas, codec` (ADR-138: the review targets and decision book; ADR-139 §5:
  each decision is validated by the one schema validator before it is recorded);
  `workbench → source_catalog, review_decisions` (ADR-137, ADR-138: their owners);
  `discovery → admission, source_catalog, use_policy, execution, control, codec` and
  `workbench → discovery` (ADR-142: campaigns over the desk's use reviews, the one evaluator,
  catalog and kernel; the C201-UI05/UI07 owner `engine.workbench.discovery`);
  `egress -> security, codec` and `parser_sandbox -> security, codec` (ADR-147: the fetch
  egress guard and the parser sandbox take the G3 ceilings from `engine.security.LIMITS` and
  the canonical bytes and strict parse from the codec; no second limits table or parser);
  `native_contracts -> admission, source_catalog, use_policy, egress, codec` and
  `workbench -> native_contracts` (ADR-150: stream contracts over exact catalog objects and the
  desk's use reviews judged again by the one evaluator, the `EgressPlan` built with SEC01's type
  from a qualification only; the C201-UI03 owner `engine.workbench.native_contracts`);
  `acquisition -> native_contracts, admission, use_policy, egress, execution, control, security,
  codec` and `workbench -> acquisition` (ADR-152: runs of qualified streams fetched only through
  `NativeContracts.egress_plan` and SEC01's guard, the plan's use review judged by the one
  evaluator, attempts as kernel child jobs of the run's root; the C201-UI08/UI09/UI11 owner
  `engine.workbench.acquisition`);
  `extraction -> acquisition, admission, use_policy, parser_sandbox, security, codec` and
  `workbench -> extraction` (ADR-158: documents of retained acquisition evidence read by exact
  identity and digest, the processor admission judged by the one evaluator at every act, every
  parse through the parser sandbox; the C201-UI12 owner `engine.workbench.extraction`);
  `canonical_commits -> execution, schemas, control, codec` and `workbench -> canonical_commits`
  (ADR-162, ADR-163: the one TX-A writer over the kernel's effect guard, the one current-control
  witness, the one codec and the one schema validator; the ARCH-C03 owner
  `engine.workbench.commits`); `native_handles -> canonical_commits, schemas, codec` and
  `workbench -> native_handles` (ADR-166, ADR-167: the native subtype installed in the kernel's
  one validator registry, the handle rows written in the kernel's TX-A transaction; the ARCH-C09
  read owner `engine.workbench.native_handles`); `canonical_content -> canonical_commits,
  execution, schemas, codec` (ADR-191: the content subtype installed in the kernel's one validator
  registry, every body judged by the one schema validator, staging under the kernel's effect
  guard; no workbench edge); `native_acceptance -> acquisition,
  native_contracts, extraction, use_policy, execution, control, schemas, codec` and `workbench ->
  native_acceptance` (ADR-170: intakes of finished acquisition runs parsed through the extraction
  owner's one sandboxed parse, every `extract` and `store` evaluation judged by the one evaluator,
  the deciding job a kernel child of the run's root under its fence, every document checked by the
  one schema validator; the C201-UI13 owner `engine.workbench.native_acceptance`);
  `semantic_intake -> admission, use_policy, schemas, codec` and `workbench -> semantic_intake`
  (ADR-175: packets admitted by a recorded desk use review judged again by the one evaluator, every
  record checked by the one schema validator, batches read through seams the workbench connects to
  native acceptance's own inspection; the C201-UI14/SEM-C01 owner `engine.workbench.semantic_intake`);
  `semantic_knowledge -> semantic_intake, review_decisions, ontology, schemas, codec` and
  `workbench -> semantic_knowledge` (ADR-178: evidence views read by exact ref through the intake
  owner, which judges current use again; the profile kind's review target registered in the one
  review-decision book; exact ontology versions from the one ontology registry; every profile
  checked by the one schema validator; the SEM-C02/SEM-C03 owner `engine.workbench.semantic_knowledge`);
  `task_configuration -> semantic_knowledge, admission, use_policy, execution, schemas, codec` and
  `workbench -> task_configuration` (ADR-182: retrieval packages compared by exact ref through the
  one knowledge package registry; processor permission a recorded desk use review judged again by
  the one evaluator; budgets in the kernel's own dimensions, never a second ledger; task policies
  and budgets checked by the one schema validator; the SEM-C06 configuration owner
  `engine.workbench.task_configuration`);
  `semantic_rules -> schemas, codec` and `workbench -> semantic_rules` (ADR-185: rules and
  registry versions checked by the one schema validator; every other cited artifact compared by
  exact identity through the `PinnedArtifacts` seam, never read; the SEM-C05 owner
  `engine.workbench.semantic_rules`);
  `semantic_proposals -> semantic_knowledge, semantic_rules, review_decisions, ontology, schemas,
  codec` and `workbench -> semantic_proposals` (ADR-188: proposals decoded by the one schema
  validator through the rule owner; rules, profiles and evidence views resolved exactly by their
  owners; reviews in the one review-decision book; extension signatures checked and shared
  candidates registered by the one ontology registry; the SEM-C04/SEM-C12 owner
  `engine.workbench.semantic_proposals`);
  `interpreter -> semantic_rules, schemas, codec` (ADR-195: expressions, programs, frames and
  results checked by the one schema validator; operators, transforms and condition rules read and
  judged current through the one rule registry, never a second registry, compiler or selector
  parser; no workbench owner);
  `semantic_programs -> semantic_proposals, interpreter, semantic_rules, schemas, codec` and
  `workbench -> semantic_programs` (ADR-203: programs, manifests, compile records and emission
  rules decoded by the one schema validator through the rule owner; pointers by the codec; proposals, joins, contracts,
  profiles and views read exactly by their owners; IR bound by the one interpreter, never a
  second compiler or evaluator; the SEM-C05 program owner `engine.workbench.semantic_programs`).
- Forbidden examples: `security → database` (until CODEORG04 `fund03.isolation` imported the installers),
  `use_policy → security` (until CODEORG06 the evaluator imported `fund03.authorization`; it now
  imports `engine.control`), any production
  package `→ synthetic`, any `engine` module `→ tests`.
- **Public framework modules** (ADR-094): a package whose root must stay Django-free (ADR-070 §3)
  exposes its Django-loading modules by their own path: `engine.security.middleware` and
  `engine.security.passwords`. Code outside the package imports them there; every other internal
  module is reached through the package root. The dependency-rules test lists them in
  `PUBLIC_FRAMEWORK_MODULES` and checks each entry imports Django and is never imported by its
  package root (seeded controls). Each entry names its exact workbench importers
  (`engine.workbench.settings` for `middleware`, `engine.workbench.account_forms` for
  `passwords`), which may take only names of the module's own literal `__all__` (ADR-095).
- One owner each: one codec, one schema registry, one schema validator, one identity authority, one
  use-policy evaluator and gate, one migration lock. `engine.use_policy.record_schemas` is the
  deliberate, documented second validator for policy records only (ADR-009, ADR-026–028). Since
  ADR-108 §8 it refuses lone surrogates as the shared validator does; it differs only in asserting
  `format: date-time`.
- **One named exception** (ADR-070 §1, names amended by ADR-071 §1): exactly one production module,
  the fixed A3 fixture adapter DATA03B creates, may import `prepare_generation_inputs`,
  `GenerationInputs`, `GenerationInputsError`, `resolve_historical_scope_vector` and
  `HistoricalScopeUnavailable` from `engine.synthetic.corpus`, and nothing else from
  `engine.synthetic`. It receives the sealed corpus from its caller. The exception
  is a row of `review/module-map.json` (`import_exceptions`) and of the dependency-rules test's
  exception table; any other production import of `engine.synthetic` fails.
- **Tests** (`tests/`, including the importable `tests/support/` layer) may import every engine
  package: database, security, control, codec, checkout, use_policy, schemas, synthetic and
  workbench (ADR-069 §2). `tests/support/workbench_server.py` runs the workbench, so it imports
  `engine.workbench`. No `engine` module imports `tests`.
- **No Django below the workbench** (ADR-070 §3). `database → security` exists only for
  `tenant_transaction`'s sealed `Decision`. `engine/security/__init__.py` imports only Django-free
  modules and resolves the identity names lazily (PEP 562 `__getattr__`), so importing an installer
  never imports `engine.security.passwords` or `engine.security.middleware`, and never loads Django.
  `engine/security/identity/__init__.py` is lazy the same way, and `identity/store.py` imports no
  flow module and no Django (ADR-071 §4). CODEORG06 proves it in a child process
  (`tests/architecture/test_django_free_imports.py`, with a seeded eager-middleware control);
  CODEORG07 added `engine.security.identity` and `engine.security.identity.store` to that test
  (seeded controls: an eager façade import in the identity root, `passwords` in the store).
- **Durable identity** (ADR-070 §4, ADR-071 §4, for ADMIN02): `engine.security.identity.store` owns
  the Django-free store interface; the PostgreSQL store will live in `engine/database/` (it implements a security
  interface, `database → security`); wiring it into the workbench needs a `workbench → database`
  edge, which ADMIN02 adds by its own ADR (cycle-free).
- **Names.** In package and module names "schema" means JSON Schema only (`engine.schemas`,
  `engine.use_policy.record_schemas`); SQL installers are named after what they install
  (`core_contract`, `storage`). PostgreSQL namespaces are "database schemas" in prose (ADR-070 §2).
- **Checked today:** the planned layout and these rules are checked by
  `review/check_review.py map` against the reviewed tree (projected onto the target), and each
  ticket's landing by `check_review.py landed`; `make lint` runs `inventory`, `map` and `live`
  (every module in the working tree is a map row, a planned file or inside a target package).
  `tests/architecture/test_dependency_rules.py` enforces the rules on the live tree: its layer
  table maps today's package paths to these layers, and today's departures are listed with the
  ticket that removes each (known edges, internal-module imports, ticket-named paths); each known
  import pins the exact names it takes, and the schema package's re-exports of the case harness
  count as synthetic. The synthetic-import exception table is empty and fails closed (ADR-073,
  ADR-074). `tests/architecture/test_codec_sole_owner.py` also refuses, outside `engine/codec/`,
  the RFC 6901 escapes `~0`/`~1` (a second pointer) and a hash module together with a JSON parse
  (a second pinned-document loader) (ADR-075).

### Resources and identities that moves must preserve

- Packaged SQL and JSON move with their loading module and keep their bytes and SHA-256 pins
  (`core_base.sql` 88bc676d…, `core_tail.sql` 6d8c5bc5…, `platform_overlay.sql` cdffa6b4…,
  `engine_storage.sql` ea84e76e…, `record_schemas.json` cccb4fbb…). `artifact_path` is re-pinned to
  the new location; the lock-key preimage is unchanged (ADR-069 §5–6).
- Database identities never change: schema names (`g2_contract`, `j1_contract`, `platform_contract`,
  `engine_p2`), roles, policies, functions, `app.tenant_id`, and the definition digests.
- Wire, digest and HMAC identities never change: codec IDs, profile IDs, schema URIs, problem URNs,
  operation IDs, route paths, cookie and session-key names, HMAC purpose labels and salts.
- Single objects: seals, sentinels, singletons and identity-compared classes (ADR-069 §8).
- Strings that look like modules but are wire permission names (`engine.meaning`, `engine.catalog`,
  `engine.evaluation`, `engine.operations`) are not rewritten by a textual `engine.` rename.
- `tools/generate_workbench_wire.py` keeps its path: its emitted header names it, so moving it would
  change `wire.generated.ts`.

## Current layout (`df428f29`)

| Current path | Responsibility | Target |
|---|---|---|
| `engine/codec/` (CODEORG03A) | codec: `canonical_json`, `digests`, `refs`, `literals`, `producer_codecs`, `json_pointer`, `pinned`, `conformance`; tests `tests/engine/codec/`, named by behaviour (CODEORG03B) | unchanged |
| `engine/database/` (CODEORG04, CODEORG05A) | setup steps in order: `core_contract/` (J1 base + tail SQL, manifest, installer, J1 definition facts), `storage/` (overlay + D201), `isolation.py` (runtime roles, isolation, tenant transaction), `row_security/` (AM-02 policies); shared `migration.py` (runner, error base, lock, executor), `pinned_sql.py`, `definition.py`, `hygiene.py`, `sql_script.py`, `catalog_inventory.py`; tests `tests/engine/database/` (seam helper `tests/support/database/seams.py`) | unchanged |
| `engine/security/` (CODEORG06, CODEORG07) | security: `permissions`, `limits`, `context` (mint seal), `authorization` (ReleaseCheck/NoticeReleaseCheck, `context_problem`), `identity/` (by flow: `signup`, `sessions`, `api_keys`, `account_actions`, `recovery`, `email_change`, `challenges`, `generations`; `store.py` the Django-free store and `snapshot` seam; `authority.py` the `IdentityAuthority` façade; lazy root), `tokens`, `passwords`, `service_credentials`, `browser` (transport policy), `middleware` (Django adapter, the one user of Django's private CSRF API); tests `tests/engine/security/`, identity tests by flow in `tests/engine/security/identity/` | unchanged |
| `engine/control.py` (CODEORG06) | current-control witness: `CurrentControl`, `CONTROL_UNAVAILABLE` | unchanged |
| `engine/use_policy/` (CODEORG08) | source-use authority: `evaluation`, `gate` (sealed outcomes, the one seal, the gate), `registry`, `registry_records`, `records`, `vocabulary`, `scope_rules`, `entitlement`, `record_schemas` (closed policy-record validator; packaged `record_schemas.json`, pinned, lazy); tests `tests/engine/use_policy/`, builders `tests/support/use_policy.py` | unchanged |
| `engine/schemas/` (CODEORG09) | JSON Schema: `documents`, `selections` (`SELECTIONS`, `SELECTION_INVENTORY`), `registry` (`schema_registry()`, `register`, `inventory_diff`, the oracles), `shape`, `validator` (`schema_validator()`), `singleton` (`BuiltOnce`); checkout-only; tests `tests/engine/schemas/`, provenance slices `tests/support/schemas.py`, grouped by invariant with `support.py` (CODEORG11A) | unchanged |
| `engine/checkout.py` (CODEORG09) | `repository_root()`: the directory holding `engine/` whose `pyproject.toml` declares `enargeia-engine`; the only checkout locator, used by `engine.schemas`, `engine.synthetic` (CODEORG10A, CODEORG10B) and `engine.workbench` (CODEORG12A) | unchanged |
| `engine/synthetic/` (CODEORG10A, CODEORG10B) | synthetic-fixture realm: `REALM`; `review_journey/` (`source`, `records`, `integrity`; `load_journey`), `contract_cases/` (`conformance`, `assignments`, `member_order`; `check_contract_cases`), `corpus/` (`specs`, `factory`, `references`, `sources`, `generation_inputs`; `build_corpus`, `prepare_generation_inputs`), `execution_journey/` (`source`, `problems`, `slices`, `workload_files`), `native_starting_state/`, `semantic_artifacts/` (`source`, `imports`, `bodies`, `answers`, `owners`, `other_producers`, `checks`, `findings`, `factory`; `build_semantic_artifacts`, given the loaded review journey); checkout-only; tests `tests/engine/synthetic/` | unchanged; tests regrouped CODEORG11B |
| `engine/ontology/` (FUND05) | the ontology and type registry: `vocabulary`, `signatures`, `compatibility`, `registry`, `conformance`, `profiles`; tests `tests/engine/ontology/` | unchanged |
| `engine/source_catalog/` (DISC01A) | the source catalog: `vocabulary`, `documents`, `identity`, `registry`; tests `tests/engine/source_catalog/` | unchanged |
| `engine/review_decisions/` (DISC01A) | the shared review decisions: `targets`, `decisions`; tests `tests/engine/review_decisions/` | unchanged |
| `engine/admission/` (DISC01B) | candidate triage and exact per-use admission: `records`, `desk`; tests `tests/engine/admission/`, support `tests/support/admission.py` | unchanged |
| `engine/discovery/` (DISC02) | finite discovery campaigns: `vocabulary`, `documents`, `records`, `sources`, `frontier`, `freshness`, `campaigns`, `stepping`; tests `tests/engine/discovery/`, support `tests/support/discovery.py` | unchanged |
| `engine/native_contracts/` (DISC03A) | versioned native contracts: `vocabulary`, `documents`, `identity`, `registry`, `qualification`, `egress_planning`; tests `tests/engine/native_contracts/`, support `tests/support/native_contracts.py` | unchanged |
| `engine/acquisition/` (DISC03B) | refresh schedules, acquisition runs and exact checkpoints: `vocabulary`, `records`, `documents`, `checkpoints`, `collector`, `schedules`, `runs`, `stepping`; tests `tests/engine/acquisition/`, support `tests/support/acquisition.py` | unchanged |
| `engine/scheduling/` (OPS02) | the one job scheduler: `worker` (`JobWorker`), `handlers` (`JobHandler`, `PayloadHandlers`); tests `tests/engine/scheduling/` (a separate worker process `tests/support/job_worker_process.py`) | unchanged |
| `engine/extraction/` (DISC04) | document extraction and evidence locators: `vocabulary`, `geometry`, `documents`, `records`, `parsing`, `locators`, `registry`, `page_reading`; tests `tests/engine/extraction/`, support `tests/support/extraction.py` | unchanged |
| `engine/workbench/` (CODEORG12A, ADMIN01B, OPS01, FUND05, OPS02, DISC01A, DISC01B, DISC02, DISC03A, DISC03B) | workbench: `urls` (table only), `views/` (`dispatch`, `accounts`, `shell`, `assets`, `problems`, `commands`, `operations`, `jobs`, `ontology_registry`, `inventory`, `owned_routes`, `source_catalog`, `review_decisions`, `admission`, `discovery`, `native_contracts`, `acquisition`, `extraction`), `commands/` (the shared HTTP command protocol, ADR-104), `operations/`, `jobs/` (the job and root-budget owner, ADR-125), `ontology_registry/`, `inventory/`, `source_catalog/` (C201-UI01/UI04 owner, ADR-137), `review_decisions/` (the shared review-decision handler, ADR-138), `admission/` (C201-UI06 owner, ADR-140), `discovery/` (C201-UI05/UI07 owner, ADR-142), `native_contracts/` (C201-UI03 owner, ADR-150), `acquisition/` (C201-UI08/UI09/UI11 owner, ADR-152), `extraction/` (C201-UI12 owner, ADR-158), `resources`, `messages`, `account_forms`, `account_operations`, `capability_catalog`, `registration`, `documents`, `routes`, `runtime`, `terms`, `settings`, `__main__`; `templates/` (`account.html` layout, `account/` pages, password partials, `workbench.html`); checkout-only; tests `tests/engine/workbench/` | unchanged; tests regrouped CODEORG12B |
| `frontend/src/` (CODEORG13A) | workbench client and shell: `api/` (`errors`, `json`, `registration`, `client`), `polling/` (`schedule`, `visibility`, `pool`, `poll`), `shell/` (components, status copy), `workbench-client.ts` (the one public module), entry points `index.tsx`, `account.ts`; tests `frontend/tests/{unit,browser,browser/support}/`, unit tests by behaviour in `tests/unit/{api,polling}/` with `tests/unit/client-fakes.ts` (CODEORG13B), browser specs by feature over `browser/support/fixtures.ts` (CODEORG14) | unchanged |
| `tests/engine/<area>/<ticket>/` | tests | `tests/engine/<package>/` with the package |
| `tests/support/` (CODEORG02) | importable test support: `use_policy` (the policy `World` builder and `Available` control fake, CODEORG08), `single_objects` (the engine-module seal scan, CODEORG08), `paths` (`REPO_ROOT`, packet and design locations), `postgres` (harness types, server, builders; `PgCluster.role_conn`/`admin_execute`/`adopt_roles`, `CommittedStateGuard`, CODEORG05B), `database/base_fragment.py` (the test-only base applier, CODEORG04), `database/contract_rows.py` (the one core-contract row builder, CODEORG05B), `database/seams.py`, `contract_cases.py` (`case_row`, `case_assignment`, CODEORG11B), `schemas.py` (the provenance slices and `c202_entry`, CODEORG11A, CODEORG11B), `workbench_server.py` (the browser suite's workbench server, run as a module, CODEORG12A), `pytest_session.py` (separate sessions for wiring tests), `django` (the one test configuration), `codec_guard`, `imports` (the AST import scan the module-name guards share, CODEORG10A), `ticket_ids` (the one ticket-ID token the module-name rule and the copy check share, CODEORG12A), `deadlines` (the portable `time_limit` and `output_after_ready`, CODEORG11A) | unchanged |
| `tests/architecture/` (CODEORG02) | dependency rules, codec sole-owner guard, library-only entry points | unchanged; each move ticket updates their tables |
| `tests/harness/` (CODEORG02) | PostgreSQL harness script and its tests (`test_harness_config.py`, `test_pg_teardown.py`); `test_deadlines.py` (CODEORG11A) | unchanged |

## Navigation and change exercises

Each exercise was traced in the source at `df428f29`; the target column is what a reader will find
after the corrective tickets, without knowing any ticket ID.

| Question | Today (what you must already know) | Target | Dependency implication |
|---|---|---|---|
| Where is session revocation? | `engine/foundation/fund03/identity.py:699` logout, `_revoke` :1311, generation advance :1350-1396 — "FUND03 = security", then a 1654-line file | `engine/security/identity/sessions.py` (logout, revoke) and `identity/generations.py`; façade `engine.security.IdentityAuthority` | Workbench imports only `engine.security`; no database import |
| Matching test? | `tests/engine/foundation/fund03/test_identity.py` + `test_authorization.py` + `test_generation_transitions.py`, and admin tests that drive the authority only | `tests/engine/security/identity/test_sessions.py` (+ generations) | — |
| Where is the codec/digest profile for `release-manifest/2`? | landed (CODEORG03A): `engine/codec/digests.py` `PROFILES`; at `df428f29` it was `engine/foundation/fund02/profiles.py:110`, subject :369 | `engine/codec/digests.py` | codec depends on nothing |
| Where is JSON Schema validation? | landed (CODEORG09): `engine/schemas/validator.py` `schema_validator()`, `engine/schemas/registry.py` `schema_registry()`; at `df428f29` it was `engine/data/data00f0/validator.py` (`f0_validator`), registry split over `data00j0/registry.py` and `data00f0/registry.py` | `engine/schemas/validator.py` `schema_validator()`; `engine/schemas/registry.py` `schema_registry()` | schemas → codec, checkout |
| Where is the fixture factory? | landed (CODEORG10B): `engine/synthetic/corpus/factory.py` `build_corpus`, fed by `engine.synthetic.review_journey.load_journey(realm=...)`; at `df428f29` it was `engine/data/data00f1/factory.py`, fed by `engine.semantics.sem00f.load_fixture` | `engine/synthetic/corpus/factory.py`, fed by `engine.synthetic.review_journey.load_journey` | production may not import `engine.synthetic` |
| Where is source-use policy evaluation? | landed (CODEORG08): `engine/use_policy/evaluation.py` `evaluate_use`, `engine/use_policy/gate.py` `gate`; at `df428f29` it was `engine/foundation/fund04/evaluate.py:258` `evaluate_use`, gate :590 | `engine/use_policy/evaluation.py`, `engine/use_policy/gate.py` | use_policy → control, codec (no security, no Django) |
| Where is the workbench transport? | route table `admin01a1/routes.py`, views inside `admin01a1/urls.py`, middleware `foundation/fund03/browser.py:334`, settings `admin01a1/settings.py` | `engine/workbench/{routes.py,urls.py,views/}`, `engine/security/middleware.py` | workbench → security; middleware named by one dotted string |
| Where is the database set up, in order? | landed (CODEORG04): the `engine/database/` docstring; at `df428f29` it was `fund01_2/installer.py:127` → `fund02_1/installer.py:162` → `fund03/isolation.py` → `amend01/installer.py:101` (order known from AGENTS prose or the fixture chain) | `engine/database/` docstring and subpackages `core_contract → storage → isolation → row_security` | database → security only for `tenant_transaction`'s sealed decision |
| Where is the Playwright server? | landed (CODEORG12A, CODEORG13A, CODEORG14): `tests/support/workbench_server.py`, named by one constant in `frontend/tests/browser/support/workbench-server.ts` (launcher, typed `ServerCommand` protocol mirrored by `Op`); at `df428f29` it was `frontend/tests/shell.spec.ts:50` → `tests/engine/admin/admin01a1/browser_fixture.py` | `tests/support/workbench_server.py`, named by one constant | — |
| Where is polling / Retry-After? | landed (CODEORG13A, CODEORG13B): `frontend/src/polling/poll.ts` `poll`, `frontend/src/polling/schedule.ts` `RetrySchedule`; tests `frontend/tests/unit/polling/` (`schedule`, `retry-after`, `poll`, …); at `df428f29` it was `frontend/src/client.ts:1152` `poll`, `:66` `RetrySchedule`, tests `client.test.ts:2574,2958-3588` | `frontend/src/polling/{poll,schedule}.ts`; `frontend/tests/unit/polling/` | `api/client.ts` → `polling/` (it pools and schedules with the polling primitives); `polling/poll.ts` → `api/errors.ts` only, never the client (ADR-098 §3) |

A change exercise: *add a digest profile*. Today (after CODEORG02, CODEORG03A and CODEORG03B):
edit `engine/codec/digests.py` and add its cases to `tests/engine/codec/test_digests.py`
(bounds in `test_canonical_json_bounds.py`, hostile inputs in `test_adversarial_inputs.py`); the
codec sole-owner allowlist is the path-keyed table in `tests/support/codec_guard.py`, tested in
`tests/engine/codec/test_digest_allowlist.py`. At `df428f29` it was `engine/foundation/fund02/profiles.py`,
`tests/engine/foundation/fund02/` and an allowlist hidden in `test_ownership.py`. Target: edit `engine/codec/digests.py`, add
a case to `tests/engine/codec/test_digests.py`; the sole-owner guard in
`tests/architecture/test_codec_sole_owner.py` needs no edit unless a new hashing site appears.

> **Update (EVAL03, ADR-250; 2026-12-29):** a new library package `engine/economics/` (layer
> `economics -> codec`; Django-free, in process, no writer, no grant): the closed E201
> `EconomicScenario`/`CostReadout` decoders and owner rules, the in-process `ScenarioBook`, scenario,
> actual-accounting, growth and lifecycle arithmetic. It never reserves, charges or authorizes
> spending (`engine.execution` stays the only spend record). Tests `tests/engine/economics/`; support
> `tests/support/economics.py` (the SHA-256-pinned F201 and G6 oracles). The owner of
> `e201_economicscenario_propose`, `e201_economicscenario_inspect` and `e201_cost_inspect` is
> `engine/workbench/economics/` (`workbench -> economics`; purpose `cost accounting`; routes
> `routes.ECONOMICS_ROUTES`; `Runtime.economics` is `None` in the shipped runtime: typed 503; tests
> `tests/engine/workbench/economics/`). No panel (F-054).
>
> **Update (EVAL03 repair round 2, ADR-252; 2026-12-30):** `engine/economics/` adds `quantities` (one
> computed quantity with the inputs that kept it unknown), `repair_burden` (correction, deletion and
> backfill work), `workload` (coverage, latency, query and storage) and `control_demand` (the G6
> planning fixture). They are library only, with no production caller (D-EVAL03-5).
>
> **Update (EVAL02B, ADR-259, ADR-260; 2026-12-30):** a new library package `engine/method_comparison/`
> (layer `method_comparison -> evaluation_runs, evaluation_design, economics`; Django-free, in process,
> no writer, no grant). It reads the evaluation registry's judged readouts, the frozen frame and the cost
> readouts, and never recomputes a metric. `engine.evaluation_runs` now exports its reviewer, appointment
> and evidence checks (`barred_reviewers`, `reviewer_appointed`, `require_evidence`, `check_readout`,
> `answered`) and `recorded_rows`. Tests `tests/engine/method_comparison/`; support
> `tests/support/method_comparison.py`. The owner of `e201_comparison_inspect`, `c201_ui18_2` and
> `c201_ui18_4` is `engine/workbench/method_comparison/` (purpose `method comparison`; routes
> `routes.METHOD_COMPARISON_ROUTES`; `Runtime.method_comparison` is `None` in the shipped runtime: typed
> 503; tests `tests/engine/workbench/method_comparison/`). List windows share
> `engine.workbench.resources.page_window`. No panel (F-054).
>
> **Update (EVAL02B repair round 1, ADR-261; 2026-12-30):** `engine/method_comparison/` adds `scopes` (an arm's
> scope against the predicate's `max_scope`). `engine.evaluation_design` adds `untouched_groups` (independent
> groups; a frozen stratum's `count` is rows) and `EvaluationDesigns.revision`/`still`;
> `engine.evaluation_runs` adds `EvaluatedState`, `evaluated_state`, `still` and `obligation_name`;
> `engine.economics` adds `charges_of`. No layer changes.
>
> **Update (EVAL02B repair round 2, ADR-262; 2026-12-30):** `engine.evaluation_design` adds
> `dependence_groups`, the one grouping of a whole frame. `untouched_groups` returns groups instead of a count
> for one cell, and `study_frame` checks a power plan's `n` with the same grouping. `engine.evaluation_runs`
> exports `reviewed_authorship`. No layer changes.
>
> **Update (EVAL02B repair round 3, ADR-263; 2026-12-30):** `engine/evaluation_design/` adds `independence`
> (`StudyGroups`, `study_groups`, `stated_groups`), the only count of independent groups, read through
> `EvaluationDesigns.study_groups`. `dependence_groups` and `untouched_groups` are removed. `engine.evaluation_runs`
> exports `independent_groups`; its metric, its lock and `engine.method_comparison` use that read. No layer changes.
>
> **Update (EVAL02B repair round 4, ADR-264; 2026-12-30):** `engine.evaluation_design` exports `unstated_dimensions`, and
> `engine.evaluation_runs` exports `EARLIER_COUNT`. The metric and the lock share one rule for a bound over all interval
> plans of an estimand (`engine/evaluation_runs/estimation.py`). No layer changes.
> **Update (SEM04E, ADR-265; 2026-12-30):** a new library package `engine/semantic_eligibility/` (Django-free,
> no writer, no operation, no grant): the one current semantic eligibility check of a C202 activation and
> the `assertion_effects` content handler over it. `engine.semantic_proposals` now exports
> `scope_problems`. Tests `tests/engine/semantic_eligibility/`; support
> `tests/support/semantic_eligibility.py`. Nothing constructs it in the shipped runtime (D-SEM04E-1).
>
> **Update (SEM04E repair round 1, ADR-267; 2026-12-30):** the check locks control scope rows as the canonical
> kernel does, and the handler compares each assertion's own scope with the activation's. The package exports
> `Replaced`. No layer changes.
>
> **Update (SEM04E repair round 2, ADR-268; 2026-12-30):** `engine/evaluation_runs/` asks the execution kernel outside
> its registry's lock, and a policy write in `engine/use_policy/durable_records.py` waits for a lock for a bounded time,
> so neither can wait for ever for a caller that holds control scope rows. No new module or layer.
>
> **Update (RES01B, ADR-270; 2026-12-30):** a new library package `engine/normalization/` (Django-free, no operation,
> route, worker or grant): the one kernel that admits accepted native records and executes the activated program over
> them inside the caller's transaction. `engine.interpreter` exports `BROAD_RELATIONS` and `RecordedRules.rule`,
> `engine.native_handles` exports `read_subject_binding`, `engine.semantic_eligibility` exports `require_scope`, and
> `engine.semantic_proposals` exports `UNKNOWN_TIME`. Tests `tests/engine/normalization/`; support
> `tests/support/normalization.py`. Nothing constructs it in the shipped runtime (D-RES01B-1, D-RES01B-2).
>
> **Update (RES01B repair round 1, ADR-271; 2026-12-30):** `engine.native_acceptance` exports `read_corrections`;
> `engine.semantic_eligibility` exports `current_transaction`, and `Eligible` carries `epochs`, the stored policy epoch
> of every scope of the act. No new module, layer or edge.
>
> **Update (RES01E, ADR-280; 2026-12-31):** the owner of `res_c01_1`, `res_c01_2`, `res_c01_3`, `res_c01_5` and
> `e201_semantic_execute` is `engine/workbench/normalization/` (purpose `native normalization`; edge `workbench ->
> normalization`; routes `routes.NORMALIZATION_ROUTES`; `Runtime.normalization` is `None` in the shipped runtime: typed
> 503). `engine/normalization/` adds `jobs` and `kept`, and `ports` the store `RunRecords`. `engine.workbench.jobs`
> exports its signed list pages (`ListQuery`, `PageCursors`, `serve_page`). The record views of the semantic packets and of
> normalization are an asset of their own (`frontend/src/catalog/record-views.ts`), loaded by `LoadedRecordPanel`. Tests
> `tests/engine/workbench/normalization/`; support `tests/support/normalization_routes.py`.
>
> **Update (RES01E repair round 1, ADR-281; 2026-12-31):** `engine/normalization/` adds `current_use`, the one statement
> of a run's current use; `RunRecords` adds `authorize`, `Runs` adds `served`. `engine.semantic_eligibility` exports
> `ObservedControl`, `engine.security` exports `is_path_segment`, and `engine.workbench.jobs` exports `Frame`. All record
> views of the shell are in `record-views.ts`. No new layer or edge.

> **Update (RES01E repair round 2, ADR-282; 2026-12-31):** no new module, layer or edge. `engine/workbench/resources.py`
> loses `history_parameters`; a normalization's history uses the signed cursors of `list_pages`.
>
> **Update (DATA02D, ADR-285; 2026-12-31):** a new library package `engine/semantic_acceptance/` (Django-free, no
> operation, route, worker or grant): the one act that accepts semantic proposals. `engine.canonical_commits.commit_change`
> takes `first`, `engine.native_acceptance` exports `read_observation`, `engine.canonical_content` exports `resolver`, and
> `engine.normalization` exports `covers`. Tests `tests/engine/semantic_acceptance/`. A test database can be a copy of
> another one (`PgCluster.database(copy_of=)`). Nothing constructs the act in the shipped runtime.
>
> **Update (DATA02D repair round 1, ADR-286; 2026-12-31):** one module in the same package, `accepted_content.py`; no new layer or
> edge. `commit_change` refuses a `first` that ended its transaction. Test support adds `change_cases.py`, `accepted_group.py` and
> `scripted_registry.py`.
>
> **Update (DATA02D repair round 2, ADR-287; 2026-12-31):** no new module, layer or edge. A read judges the stored content by its digest.
>
> **Update (RES01C, ADR-288 to ADR-290; 2026-12-31):** a new library package `engine/reconciliation/` (Django-free, no worker or grant):
> what accepted assertions say together, and support attachments. It is the one importer of `engine.semantic_acceptance`, and never of
> its act. The owner of `res_c08_1` to `res_c08_4` is `engine/workbench/reconciliation/` (edge `workbench -> reconciliation`; `Runtime.reconciliation`
> is `None` in the shipped runtime: typed 503). `engine/workbench/released_reads.py` holds the twice-judged read of normalization and
> reconciliation. Landed packages gain: `engine.semantic_acceptance` `ContentRows`, `StoredAssertions` and `SemanticAcceptance(rows=)`;
> `engine.canonical_content` `RecordReferences`; `engine.native_handles` `read_attachments`; `engine.normalization` `UsesNow`, `last_pass`
> and `every`; `engine.canonical_commits` `visible_group`. Tests `tests/engine/reconciliation/` and `tests/engine/workbench/reconciliation/`.
>
> **Update (RES04A, ADR-293 to ADR-297; 2026-12-31):** a new library package `engine/causal_lineage/` (Django-free, no worker, writer or
> grant): what rests on an accepted assertion, what a change of it reaches and what must be held. It reads the dependency rows that
> `engine.semantic_acceptance` writes in its act (`dependencies.py`), and implements F6's `SemanticImpact` port of `engine.provenance`. The
> owner of `res_c10_1` to `res_c10_5` is `engine/workbench/causal_lineage/` (edge `workbench -> causal_lineage`; `Runtime.causal_lineage` is
> `None` in the shipped runtime); `arch_c16_4` is `engine.workbench.operations`', which asks the seam `OperationsOwner(impact=)`.
> `decode_graph_input` moved from `engine.workbench.containment` to `engine.workbench.commands`. Tests `tests/engine/causal_lineage/`,
> `tests/engine/workbench/causal_lineage/` and `tests/engine/workbench/operations/test_barrier_impact.py`.
>
> **Update (RES04A repair round 1, ADR-298; 2026-12-31):** new modules `engine/semantic_acceptance/claims.py` and `engine/causal_lineage/nodes.py`; a new edge
> `causal_lineage -> schemas`, for the shapes of C202's stored bodies. `engine.provenance`'s `SemanticImpact.affected` takes the tenant of the question.
>
> **Update (RES04B, ADR-301 to ADR-304; 2026-12-31):** a new library package `engine/repair_runs/` (Django-free; no route, worker or grant): the one writer of `repair_run`, `repair_transition`,
> `repair_action` and `repair_outbox`. The table of state pairs is `transitions.py`; every SQL statement is in `rows.py`; the owners it asks are ports in `ports.py`, with those over F6 and the
> dependency graph in `adapters.py`. `engine.normalization` has a new port, `ReleaseHolds`, which `UsesNow` asks for every reader of accepted records; `StoredHolds` (`holds.py`) answers it from the open
> runs. `engine.release.RepairLedger` is another thing, the repair of code. Tests `tests/engine/repair_runs/`; support `tests/support/{repair_runs,release_holds}.py`.
>
> **Update (RES04B repair round 1, ADR-305; 2026-12-31):** no new module or edge in `engine/`. `Impacts` has a second question, `now`, over the new `DependencyGraph.impact_now`; the writer also appends `operation_effect_outcome`. New support `tests/support/repair_rows.py`, the
> repair tables in memory: the cases of `tests/engine/repair_runs/` that ask for `repairs` run over it and on PostgreSQL.

> **Update (RES04B repair round 2, ADR-306; 2027-01-01):** no new module or edge. `DependencyGraph.impact_and_graph` replaces `impact_now`; `engine.repair_runs` also reads what a recorded group accepted (`assertion_version`, `accepted_artifact`).

> **Update (RES04B repair round 3, ADR-307; 2027-01-01):** no new module or edge. `Impacts` has one more question, `never_accepted`; `engine.causal_lineage` exports `root_problem`. Tests `tests/engine/repair_runs/test_replaced_plans.py`.

> **Update (DATA02E, ADR-308, ADR-309; 2027-01-01):** a new library package `engine/content_inspection/` (Django-free; no worker, writer or grant), the one reader of accepted content: `reads.py` judges who may be told and
> compares the bodies, `stored.py` has every SQL statement. Layer `content_inspection -> semantic_acceptance` (only its name `ASSERTION`), `normalization`, `semantic_eligibility`, `canonical_content`, `canonical_commits`, `schemas`, `codec`.
> The owner of the three routes is `engine/workbench/content_inspection/` (`Runtime.content_inspection` is `None` in the shipped runtime). New `engine/workbench/path_names.py`: an artifact's kind, ID and version in one path
> segment, shared with the lineage routes. The view is `frontend/src/knowledge/content-records.ts`, in the asset loaded on demand. Tests `tests/engine/content_inspection/`, `tests/engine/workbench/content_inspection/`; support
> `tests/support/{content_inspection,content_routes}.py`.
>
> **Update (DATA02E repair 1, ADR-310; 2027-01-01):** `HeldNow.names` beside `blocks` (`engine/repair_runs/{containment,holds}.py`, asked through `UsesNow.unnamed`): what no causal graph reads is held when an open repair
> names it. `CHANGE_USES` in `engine/normalization/current_use.py` is the one path to the uses of a change, for `reconciliation` and `content_inspection`. An artifact's bytes are named by ID, kind and version; `path_names` names partitions and lineage artifacts.

> **Update (RES01D, ADR-311 to ADR-313; 2027-01-01):** a new library package `engine/relation_planning/` (Django-free; no worker, route or grant), the one relation planner. Its layer depends on `semantic_acceptance`, `semantic_eligibility`,
> `semantic_proposals`, `semantic_rules`, `interpreter`, `ontology`, `normalization`, `canonical_content`, `canonical_commits`, `schemas` and `codec`. The owner of `res_c07_1` to `res_c07_5` is `engine/workbench/relation_planning/`
> (`Runtime.relation_planning` is `None` in the shipped runtime). `engine.content_inspection` tells relation plans with their change. New exports: `endpoint_admits` (`ontology`), `subject_key`, `change_content` (`semantic_acceptance`),
> `VersionBook` (`semantic_proposals`), `decode_apply_input` (`workbench.commands`). The view is `frontend/src/knowledge/relation-plan-records.ts`, in the asset loaded on demand. Tests `tests/engine/relation_planning/`,
> `tests/engine/workbench/relation_planning/`; support `tests/support/relation_plan{ning,_changes,_routes}.py`.

> **Update (RES01D repair round 1, ADR-314; 2027-01-01):** new module `engine/relation_planning/questions.py`: what is open or accepted of one question, kept by question and not by plan. The layer's dependencies did not change.
> `CommitRefusal` (`engine.canonical_commits`) has the attribute `effect_absent`, which the kernel alone sets.

> **Update (DATA03A, ADR-316 to ADR-320; 2027-01-01):** new module `engine/semantic_acceptance/index_rows.py`: what the index rows of an accepted assertion are, written by the act, compared at every reading and written again by a rebuild;
> each names its computed projection receipt. A new library package `engine/canonical_projections/` (Django-free; no worker started, no route or grant). Layer `canonical_projections -> causal_lineage`, `semantic_acceptance`, `canonical_commits`, `execution`,
> `control`, `schemas`, `codec`. The owner of `arch_c10_1` to `arch_c10_5` and `arch_c04_7` is `engine/workbench/indexes/` (`Runtime.indexes` is `None` in the shipped runtime). The view is `frontend/src/operations/index-records.ts`, in the asset loaded on demand.
> Tests `tests/engine/canonical_projections/`, `tests/engine/workbench/indexes/`; support `tests/support/canonical_projections.py`, `tests/support/index_routes.py`.

> **Update (DATA03A repair round 1, ADR-321; 2027-01-01):** new modules `engine/canonical_projections/accounts.py` (what a generation rests on, and its numbers, never told), `record_store.py` (the one way in which the package stores a record) and
> `engine/semantic_acceptance/registry_entries.py` (what a projection asks of the registry). New exports: `restore`, `current_generation`, `require_every_scope`. `engine/workbench/indexes/owner.py` takes five value names of `engine.execution`. The layer's dependencies did not change.

> **Update (DATA03B, ADR-323 to ADR-328; 2027-01-02):** a new library package `engine/generation_releases/` (Django-free; no worker started, no route or grant). Layer `generation_releases -> canonical_projections, causal_lineage, native_acceptance, canonical_commits, execution, control, schemas, codec`.
> Its module `fixed_generation.py` is the one production importer of `engine.synthetic.corpus` (ADR-070 §1, ADR-327); the package root does not import it. `engine/canonical_projections` asks for the published heads before a rebuild takes their rows. The owner of `arch_c04_1` to `arch_c04_6` and `arch_c05_1` to `arch_c05_5` is
> `engine/workbench/generation_releases/` with `views/generation_releases.py` (`Runtime.generation_releases` is `None` in the shipped runtime). The views are `frontend/src/operations/release-records.ts`, in the asset loaded on demand. Tests `tests/engine/generation_releases/`, `tests/engine/workbench/generation_releases/`; support `tests/support/release_routes.py`.

> **Update (DATA03B repair round 1, ADR-330; 2027-01-02):** new module `engine/generation_releases/heads.py`: the serving head of a publication scope, and which generation may follow it. `engine/canonical_commits/artifacts.py` has the one path for a record that is registered with its exact body (`store_exact_record`, `EXACT_PROFILES`).
> `engine/canonical_projections/accounts.py` also keeps the policy epoch of each scope at the build (`epochs_at_build`). The layers' dependencies did not change.

> **Update (DATA06A, ADR-332 to ADR-339; 2027-01-02):** a new library package `engine/canonical_segments/` (Django-free; no route, worker or grant; no production importer). Its layer depends on `canonical_projections`, `canonical_commits`,
> `semantic_acceptance`, `causal_lineage`, `execution`, `control`, `schemas` and `codec`. `engine.canonical_commits` reserves three artifact kinds for it (`SegmentSetPlan`, `SegmentValidation`, `SegmentManifest`). New locked dependency:
> `pyarrow` 27.0.0, imported in `files.py` by the first file only. Tests `tests/engine/canonical_segments/`; support `tests/support/canonical_segments.py`.

> **Update (DATA06A repair round 1, ADR-340; 2027-01-02):** new module `engine/canonical_commits/use_parts.py`: what a use binding names, and whether the uses of a caller name all of it (moved down from `engine.generation_releases`, which
> imports it). The layer `canonical_segments` also depends on `canonical_content`, for the limits of the validator that accepted a change.

> **Update (RES02A, ADR-342 to ADR-349; 2027-01-02):** a new library package `engine/resolution_candidates/` (Django-free; no worker started, no route or grant). Its layer is in the dependency table of `tests/architecture/test_dependency_rules.py`.
> `engine.canonical_commits` reserves seven artifact kinds for it. The owner of `res_c02_1`, `_2`, `_3` and `_5` is `engine/workbench/resolution_candidates/` with `views/resolution_candidates.py` (`Runtime.resolution_candidates` is `None` in the shipped runtime).
> Repair round 1 (ADR-350): a search is complete only when every eligible entity was looked at by every declared pass that has to look at it and nothing is unknown; an index row that is missing stops it.
> The view is `frontend/src/knowledge/candidate-run-records.ts`, in the asset loaded on demand. Tests `tests/engine/resolution_candidates/`, `tests/engine/workbench/resolution_candidates/`; support `tests/support/resolution_candidates.py`, `resolution_candidate_rows.py`, `resolution_candidate_routes.py`.

> **Update (RES04E, ADR-353 to ADR-357; 2027-01-02):** the mounted repairs: `engine/workbench/repairs/` with `views/repairs.py` (`res_c09_1` to `_8`, `res_c14_1` to `_5`; `Runtime.repairs` is `None` in the shipped runtime). New edge: the workbench depends on `engine.repair_runs`.
> `engine/repair_runs/acting.py` gives a command its job, in one transaction. `engine/workbench/held_records.py` asks what open repairs hold, for the readers of commit receipts, native handles and native batches, each of which takes who answers (`holds`).
> The view is `frontend/src/knowledge/repair-records.ts`, in the asset loaded on demand. Tests `tests/engine/workbench/repairs/`, `tests/engine/repair_runs/test_acting.py`, `tests/engine/workbench/test_held_records.py`; support `tests/support/repair_routes.py`, `repair_rows.py`.
>
> **Update (RES04E repair round 1, ADR-358 and ADR-359; 2027-01-02):** `engine/workbench/repairs/refusals.py` has the
> status and the words of each refusal. `engine.repair_runs` exports `CommandDone`, `RootStanding`, `root_standing`,
> `change_accepted`, `has_room` and `answered`. The workbench's assets are built by `frontend/build.ts`: the component of
> the record views is the asset `record-panel.js`, which takes React and the shared parts from the running shell
> (`frontend/src/shell/shared.ts`). No new layer or edge.
>
> **Update (RES04E repair round 2, ADR-360; 2027-01-02):** `engine.repair_runs` exports `require_within_limits`, the
> limits that are asked of people's commands only. No new module or edge.
