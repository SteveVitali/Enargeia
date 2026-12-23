PR-Identity: DISC03A

# DISC03A — versioned native contracts and connector qualification (C201-UI03)

Implements docs/tickets/125_DISC03A__versioned-native-contracts-and-connector-qualification.md
(chain row 125), including the 2026-11-17 amendment (every `EgressPlan` only from the qualified
connector and stream plan, D-SEC01-2 leg (a)). Requirement: **REQ-P2-DISC-0005**
(MET-ENGINEERED(D-DISC03A-4): engineered and fixture-verified; mounted fixture for AC-UI).
Decision: ADR-150.

## Summary

### `engine.native_contracts`

New layer `native_contracts -> admission, source_catalog, use_policy, egress, codec`.

- **`NativeContracts`:** the in-process, tenant-private, append-only registry of stream contracts
  (C201 `StreamContract`), native schemas (C201 `NativeSchemaRevision`), connector profiles (E201
  `ConnectorDraft`) and capability probe plans (E201 `CapabilityProbeDraft`). Opaque ids, codec
  digests, head compare-and-set, server-owned members replaced.
- **Stream contracts reference, never identify:** exact current catalog objects of the right
  kind; the native namespace is fixed; `schema_ref`/`connector_ref` are bound only to a native
  schema of this stream or the tenant's connector version, else cited and unbound; no placeholder
  digests; the policy evaluation is a recorded acquisition use review of the tenant over the
  stream's objects.
- **Qualification (AC1):** `qualify` issues a sealed `Qualification` only for a `qualified` claim
  of the stream's own deployment whose cited observations, re-read through the probe executor's
  seam, match the exact capability, deployment, API version, stream, epoch and connector; with
  the schema bound at the stream's epoch and the connector current and claiming it; and with the
  use review permitting now under the one evaluator. Every other state is a typed refusal.
  Connector and probe claims are documentation only.
- **Native preservation (AC2):** native fields are recorded as the source states them
  (unresolved meaning kept, nothing coerced); recording a schema never changes its stream;
  `decode_preservation_profile` refuses canonical predicates and the semantic consts.
- **`EgressPlan` from a qualification only:** `egress_plan`/`plan_egress` build SEC01's type over
  the route admitted for the connector's exact origin policy; `plan_ref` names the qualified plan;
  byte bounds take the connector's minimum; no second guard. The egress boundary test lists the
  adopters.
- **Stream members:** `register_stream_members()`; the catalog's `MemberResolver` now receives
  the group's tenant, so another tenant's stream is absent to a group.

### `engine.workbench.native_contracts`

The 17 C201-UI03 operations on the shared protocol (eight handlers, two draft kinds' reads, nine
reads), routes `NATIVE_CONTRACT_ROUTES`, typed 503 in the shipped runtime. Each stream state shows
every claimed capability's qualification now. Panel `NativeContractsPanel` in the catalog module;
browser server ops `connect_native_contracts`, `observe_capability`,
`lose_native_contracts_answer`; spec `native-contracts.spec.ts`.

## Acceptance criteria

| AC | Layer | Evidence |
|---|---|---|
| AC1 | fixture-verified | tests/engine/native_contracts/test_qualification.py, test_stream_contracts.py, test_drafts.py |
| AC2 | fixture-verified | test_native_preservation.py; test_documents.py (the three R2 corrections) |
| AC-UI | staging-verified (mounted fixture only) | tests/engine/workbench/native_contracts/test_native_contract_routes.py; frontend/tests/browser/native-contracts.spec.ts |
| AC-AUTH | engineered | test_documents.py closure walk and member/enum/oracle checks |

## Verification (local; CI pending)

- `make lint` PASS; `uv run mypy --platform linux` Success (300 files).
- pytest non-pg affected suites: 2630 passed (162 new); frontend unit 234 passed; Playwright: the
  new spec 4 passed, affected catalog/layout specs 33 passed.
- Worker mutants: 22, all killed (two after added tests).

## Deferrals

New: D-DISC03A-1 (durable store), -2 (probe execution and observations), -3 (admitted-route
owner), -4 (REQ-P2-DISC-0005 later legs, kind P), -5 (preservation profile recording, DISC03C),
-6 (shell bundle headroom). Notes: D-SEC01-2 (leg a met), D-DISC01A-9 and D-DISC01A-6 (PARTIAL),
D-DISC01B-7, D-DISC02-3, D-DISC02-4 (unchanged).

No grant, role or policy (F-018); no network, source, held data or paid call.

## Repair round 1 (ADR-151)

The independent review (CHANGES REQUIRED: F1 MAJOR) and the adversarial audit (seven latent
findings, one UI finding) of 5ea43054 are repaired on `disc03a-fix1`:

- **Coverage (F1, L3):** a stream's use review must cover its publisher, dataset, every
  distribution and every data service; each uncovered object is named.
- **Fresh plans only (L1, F4):** `plan_egress` is gone. `NativeContracts.egress_plan` qualifies
  afresh, asks the route seam bound with the registry and builds the plan with a private builder,
  all under one lock; the egress boundary test pins that only that builder makes a plan and only
  `egress_plan` calls it. SEC01's `EgressPlan` is unchanged and carries no validity: the
  collector asks again before each fetch (D-SEC01-2 (b)).
- **Forgery (L2):** `Qualification` is sealed by identity (copies, replacements, rebuilt and
  rewritten values are not sealed); the route comes only from the bound seam and must be exactly an
  `AdmittedRoute`.
- **Origin policy (L4):** a connector's `origin_policy_ref` is an exact versioned `OriginPolicy`;
  the route is asked for and checked against that reference and the stream's deployment
  (`AdmittedRoute.deployment_ref`).
- **Claims, currency, observations (F2/L6, F3/L5/N4, L7/N1):** only a `documented_only` connector
  claim for the stream's deployment counts (also for probe plans); every listed catalog object must
  be current at qualification, read for the caller's tenant; an observation answer must be the
  cited id and not dated in the future.
- **Retirement basis (U1):** the panel sends only the operator's chosen E201 kind and entered ID;
  the server refuses any other kind (422 `retirement_basis_kind`).
- **Smaller:** NUL text refused (400); a new source epoch cannot claim `none` drift; library writes
  need a tenant; dead retired branches removed; the generic authoring test asserts 403 exactly;
  tests for the review's survivors r9, r10, r27, r29, d2, o2, o3, o4, o6; ADR-150 §2 narrowed to
  the C201 decoders.
- **Deferrals:** new D-DISC03A-7 (dedicated draft forms with a version diff; bundle budget); notes
  on D-SEC01-2, D-DISC03A-1/-2/-3/-6 and D-ADMIN01A2-2 (cross-referenced).
- **Verification:** see docs/build/runs/DISC03A.md, "Repair round 1": new tests fail on a copy of
  5ea43054 (42 of 53; the 11 others pin guards that held); 35/35 single-guard mutants killed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
