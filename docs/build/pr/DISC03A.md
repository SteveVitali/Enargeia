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

🤖 Generated with [Claude Code](https://claude.com/claude-code)
