# E201 affected correction recheck

Recorded 2026-11-13T01:41:31.051033+00:00. Same independent reviewer: `/root/phase2_admin_api_review`.

**Disposition: all four substantive findings are closed at the design-contract level.** No material residual finding was found in the affected surface. Two narrow consistency corrections should be made before final installation; their checks are stated below. This is an independent review disposition, not canonical acceptance.

The original15 criteria and full review remain unchanged in E201-review.json. This pass covers R1–R4 corrections only. It reuses accepted C/D architecture and original E positive assurance rather than restarting their audits. The11 frozen outputs,7 accepted producer pins, correction handoff and correction report match their declared hashes. Exact inputs are in E201-recheck-inputs.json.

## E201-R1 — CLOSED_DESIGN

All18 formerly reference-only author families now bind closed typed writable input schemas and actual immutable read branches. All90 changed readout bindings reach their declared typed owner/readout schema in actual HTTP responses. Nine library kinds are declarative knowledge, retrieval, evaluation policy/manifests and connector tests; accepted batches, authority decisions and effect receipts are excluded. Owner routes generate guarded results. Connector create/read/revise preserves parser and max-response changes with retained versions. Assurance policy includes cadence/expiry/triggers/claim limits and separate assurance history. First maintenance plan create provides an ID before guarded verify/compact/purge. WorkInspection embeds original J1 work/origin/work/wait/cash, current effects and close obligations.

Exact anchors: `E201-contracts.json#/x-authoring-closure`; `E201-contracts.json#/x-readout-closure`; `E201-contracts.json#/$defs/AuthoringArtifactInput`; `E201-contracts.json#/$defs/AuthoredDocument`; `E201-contracts.json#/x-authoring-storage`; `E201-contracts.json#/x-authoring-kind-permissions`; `E201-journeys.json#/stateful_slices/4`.

## E201-R2 — CLOSED_DESIGN_WITH_N1_N2_ANNOTATIONS

Empty collection bootstrap is a current-authorized synchronous read, with bound target/principal/scope/policy/control/schema/head and at-most300-second expiry. It creates no business resource and does not replace owner CAS/fences. Lookup has no new key, If-Match, CommandContext or budget and exposes six closed outcome variants. Only complete retained linearizable absence allows exact same-key retry; unknown, expired, denied and conflict prohibit it. Found receipt equals original C6 receipt; R2 request equals original C6 request including headers/body/path. Declared fingerprint preimage hashes to the stated fingerprint. Read permissions and original operation permission are independently required. Two annotation corrections above do not require redesign.

Exact anchors: `E201-openapi.json#/paths/~1v1~1engine~1command-preconditions`; `E201-openapi.json#/paths/~1v1~1engine~1operations~1lookup`; `E201-contracts.json#/$defs/CommandPrecondition`; `E201-contracts.json#/$defs/LookupResult`; `E201-contracts.json#/x-http-command-identity`; `E201-contracts.json#/x-precondition-protocol`; `E201-journeys.json#/stateful_slices/5`; `E201-journeys.json#/stateful_slices/6`; `E201-journeys.json#/stateful_slices/7`; `E201-journeys.json#/lookup_negative_cases`.

## E201-R3 — CLOSED_DESIGN

Independent set comparison: actual84 capability IDs equal wire enum84; all79 producer IDs retained from reviewed baseline. ARCH-C19/C20 are representable. Counts are set-closure evidence only, not semantic completeness.

Exact anchors: `E201-contracts.json#/$defs/CapabilityDescriptor/properties/capability_id/enum`; `E201-capabilities.json#/capabilities`; `E201-capabilities.json#/producer_ids`.

## E201-R4 — CLOSED_DESIGN

Independently joined all43 actual steps to HTTP x-current-permission and per-slice actor operation allowlist; every join passes, including A3 validate, A5/D2 execute, C1 evaluation-create and C3 lock-readout. Declared realms/tenants and unsafe-request CSRF match actor grants. F0 and lookup additionally have target-operation permissions. Distinct author/evaluator/promotion principals and explicit independence persist; unauthorized author, permission-valid self-review and revoked original-operation cases reach the intended guard. Source-act authorization remains separate from roles.

Exact anchors: `E201-backend-fixture-state.json#/control_tables/exact_principal_grants`; `E201-journeys.json#/stateful_slices`; `E201-journeys.json#/authorization_negative_cases`.

## Narrow corrections before installation

### E201-N1

`E201-journeys.json#/stateful_slices/7/steps/1/at`.

R2 retains C6 at 2026-11-12T12:19:00Z, earlier than R1 authoritative absence checked_at 2026-11-12T12:20:01Z. The declared next_command is R2.

Set R2.at to an actual retry time after 12:20:01Z and before absence valid_until 12:21:00Z, e.g.12:20:02Z. Do not change original C6 request or its identity.

Affected check: R1 checked_at < R2.at < absence valid_until and token/session expiry; same C6/R2 request, key, If-Match, body, fingerprint and root; refresh downstream hashes. No request-body or receipt timestamps occur inside R2.

Dependent time anchors: `E201-journeys.json#/stateful_slices/7/steps/0/response/body/checked_at`; `E201-journeys.json#/stateful_slices/7/steps/0/response/body/absence/valid_until`; `E201-backend-fixture-state.json#/command_preconditions (step_id C6: issued_at12:19:00Z, expires_at12:24:00Z)`; `E201-backend-fixture-state.json#/control_tables/exact_principal_grants (R-absent,promotion_authority: authenticated_at11:59Z,expires_at next day12:00Z)`.

### E201-N2

`E201-openapi.json#/paths/~1v1~1engine~1command-preconditions/post/x-effect-contract/current_checks`.

Copied metadata says Lookup permission plus exact original operation permission. Actual x-current-permission and description say engine.commands.inspect plus requested-operation permission, matching F0.

Align precondition effect metadata with engine.commands.inspect plus the target operation exact current permission/scope; preserve lookup route separate permission. Align corresponding operation-contract guard projection if it carries the same text.

Affected check: Precondition route, corresponding x-operation-contracts guard, and F0 grants agree; lookup remains engine.operations.lookup plus original-operation permission. No broad review.

## Evidence limits

The root official OpenAPI3.1 structure check covers the exact abec098e… document and478unique operation IDs/path parameters. It does not validate SchemaObject semantics or execution. Author105shape and22static checks are reused with their stated limits; this reviewer independently checked route/schema reachability, registry sets, actor grants, retry equality and fingerprint bytes. No handlers, browser, accessibility/human tasks, source/provider calls or recovery were executed.

The28 inherited manual duties, human/AT and runtime gates remain in force. ER03 budgets and ER04 first proof remain undecided/unanswered; no final adoption follows from this review. Root alone performs canonical installation and acceptance.
