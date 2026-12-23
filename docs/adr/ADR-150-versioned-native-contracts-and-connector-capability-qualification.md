# ADR-150: Versioned native contracts and connector capability qualification

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC03A (125), branch `disc03a-work` from 0c66acff
- **Requirement ids:** REQ-P2-DISC-0005 (engineered and fixture-verified layers; the
  staging-verified leg is the mounted fixture run only; the runtime, source, native, human and
  autonomy legs stay at their gates, D-DISC03A-4)
- **Spec:** docs/tickets/125_DISC03A__versioned-native-contracts-and-connector-qualification.md
  (AC1, AC2, AC-UI, AC-AUTH; the 2026-11-17 amendment; the 2026-12-23T07:48:34Z dispatch note);
  packet `docs/build/planning/v09/packets/DISC03A/` (06 §§3, 4, 7; 10 §§3-7, 17; C201
  `Capability`, `StreamContract`, `NativePreservationProfile`, `NativeIdentity`,
  `NativeSchemaRevision`, the three R2 correction instances, `x_invariants`; F2 and F1 invariants;
  E201 C201-UI03, `ConnectorDraft`, `CapabilityProbeDraft`, `ConnectorTestManifest`,
  `ControlInput`); ADR-125, ADR-133 §5, ADR-136, ADR-139, ADR-140, ADR-142, ADR-147

## Context

C201-UI03 owns seventeen operations over four record kinds: stream contracts (list, inspect,
history, create, revise, retire), native schemas (list, inspect, history, create, revise),
connector profiles (list, inspect, history, create, revise) and capability probe plans (create).
C201 §7 asks that connector and parser versions and the actually observed capabilities be pinned
to a deployment, stream and epoch: documentation may propose a capability, never activate it,
and unsupported capabilities are typed failures, not empty answers. C201 I29 and 06 §4 ask that
native preservation precede, and never be, canonical semantics. The 2026-11-17 amendment binds
every `EgressPlan` to the qualified connector and stream plan, with SEC01's type and no second
guard (D-SEC01-2 leg (a)). The landed sole owners are the source catalog (catalog objects,
source groups, `register_member_kind`), the admission desk and its use reviews over the sole
policy evaluator, the shared command protocol and SEC01's egress guard. No durable home exists
for these records, no probe executor and no route owner.

## Decision

1. **One library, `engine.native_contracts`** (layer
   `native_contracts -> admission, source_catalog, use_policy, egress, codec`): `NativeContracts`,
   the in-process append-only registry of the four kinds (D-DISC03A-1 owes the durable store; no
   object is added to the locked core-contract schemas), with opaque identifiers, versions
   identified by the codec's `logical-artifact/1` digest of the recorded document without its
   `ref` (subject `contract`, or `schema` for a native schema revision), head compare-and-set
   (a C201 document's `ref`, an E201 draft's `expected_previous`), append-only events and
   tenant-private records (ADR-139 §1, ADR-133 §5: another tenant's record is absent; a grant
   without a tenant is 403 `platform_scope_required`, D-OPS03-10).
2. **Closed decoders over the one C201 reader.** `decode_stream_contract`,
   `decode_native_schema`, `decode_preservation_profile` and `capability_problems` read their
   exact C201 definitions, the shared base definitions through
   `engine.source_catalog.C201Reader` (no second reader); the E201 drafts are read by the
   workbench owner with the shared `FieldReader` (the E201 `Ref` reader is ADMIN01's). Tests
   check every member set and enum against the pinned contracts and every accepted or refused
   document against the one schema validator over an extended registry (an oracle, never a
   second production validator).
3. **Qualification is the only enabling state (AC1).** `qualify(realm, stream, capability, now)`
   returns a sealed `Qualification` only when the stream's current version (of a live stream of
   the caller's tenant; an `expected` version must be the head) claims the capability
   `qualified` for its own deployment (`system_ref`, the publishing system, still current), the
   claim has not expired, every cited `capability_observation` is re-read now through the probe
   executor's `CapabilityObservations` seam and matches exactly the capability, deployment, API
   version, stream, source epoch and connector version and found it qualified and unexpired, the
   stream is bound to its native schema's current revision at the stream's own source epoch and
   to its connector profile's current version, which claims the capability, and the stream's
   policy evaluation (a recorded desk use review of the tenant for an acquisition act over the
   stream's catalog objects) permits now under the one evaluator. Every other state is a typed
   `QualificationRefused` (`capability_documented_only`, `capability_observed`,
   `capability_unsupported`, `schema_epoch_mismatch`, `connector_superseded`, `use_deny`, ...);
   an unanswered owner is `unavailable` (503), never qualified. Authoring checks the same claims:
   an `observed` or `qualified` claim needs matching observations (so one can be claimed only by a
   revision, after the stream exists), a `qualified` one an expiry no later than its evidence;
   a connector profile's and a probe plan's claims are documentation only
   (`claim_beyond_documentation`).
4. **Stream contracts reference, never identify.** Catalog references name exact current objects
   of the right kind (C201 I02); `schema_ref` and `connector_ref` are bound only when they name a
   native schema revision of this very stream or the tenant's connector version, else recorded as
   cited and unbound (shown as `schema_unbound`/`connector_unbound`; an unbound stream qualifies
   nothing: missing closure blocks dispatch); a revision keeps its native namespace (another
   namespace is another stream); cited references are never all-zero placeholders (the
   D-DISC01B-11 rule); `owner_id` and the envelope's producer are server-assigned pseudonyms.
5. **Native preservation (AC2).** A native schema revision is recorded as the source states it:
   no declared type, no units, no codebook, a candidate key and `unknown` drift are kept, never
   filled in; recording it never changes its stream (the stream binds it by its own revision);
   a revision that changes the fields cannot claim `none` drift; `decode_preservation_profile`
   enforces the profile's `const` members and refuses any canonical predicate (the
   `R2-no-canonical-preload` correction). No ontology, mapping or review owner is reachable from
   the package (its layer edges; a test scans the imports). Where a preservation profile is
   recorded is the native acceptance owner's (DISC03C); only the decoder is here.
6. **Streams are source-group members (D-DISC01A-9, D-DISC01A-6).** `register_stream_members()`
   installs the stream resolver in the one catalog. The catalog's `MemberResolver` now receives
   the group's tenant (`(realm, tenant_id, ref)`, and `SourceCatalog.member_state(..., tenant_id=)`)
   so another tenant's stream is `absent` to the group: it can neither be probed nor frozen into
   it (the D-DISC01A-9 re-review note). Object members are unchanged.
7. **Probe plans are plans.** `CapabilityProbeDraft` names an exact current catalog object and the
   tenant's current connector version, probes only capabilities that connector claims, and cites
   a use review of the tenant for its class's own act (`metadata_only`: `access_document`;
   `admitted_bounded_sample`: `acquire_once`) covering that object. Nothing is fetched, no job is
   admitted and no budget is reserved: execution, its root and its observations are the probe
   executor's (D-DISC03A-2; I28).
8. **`EgressPlan` only from a qualification (D-SEC01-2 leg (a)).**
   `NativeContracts.egress_plan(...)` qualifies afresh and builds SEC01's `EgressPlan` with
   `plan_egress(qualification, route, now)`: the host and typed templates are the `AdmittedRoute`
   the connector's exact `origin_policy_ref` was independently admitted under (the route owner's
   `AdmittedRoutes` seam, none connected: D-DISC03A-3), the limits are the route's with the
   response byte bounds lowered to the connector's `max_response_bytes`, and `plan_ref` names the
   qualified plan. No stream statement, document or page text reaches a plan; a forged or
   expired qualification, another origin policy's route or an unadmitted one builds nothing; the
   plan's own checks are SEC01's. The egress library boundary test lists the two adopting
   modules (`ADOPTERS`).
9. **The C201-UI03 owner, `engine.workbench.native_contracts`.** `NativeContractsOwner` installs
   the eight command handlers with `with_handler` under the purpose `native contracts` and the
   `ConnectorDraft` and `CapabilityProbeDraft` kinds with `with_kind` for their immutable reads
   (their author permission is the owning command's, so the generic authoring create is 403);
   `read_native_contracts` serves the nine reads; routes `routes.NATIVE_CONTRACT_ROUTES`;
   `Runtime.native_contracts` is `None` in the shipped runtime (typed 503). A stream's
   `ResourceState` shows each claimed capability's qualification now (`qualified:<name>` links
   or `capability_<name>:<reason>` omissions; any omission is `partial`); a probe plan is
   `planned`, `partial`, `probe_not_executed`. Panel `frontend/src/catalog/native-contracts-panel.tsx`
   (wire `frontend/src/api/native-contracts.ts`); the browser test server adds
   `connect_native_contracts`, `observe_capability` and `lose_native_contracts_answer`.

## Consequences

- AC1 and AC2 are met at the fixture-verified layer, AC-AUTH at the engineered layer (the closure
  test), AC-UI at the staging-verified layer for the mounted fixture run only (direct HTTP and
  the mounted workbench over one handler; no runtime, source or human claim).
- Readiness past `rights_reviewed` (D-DISC01B-7), acquisition handlers in one worker (D-DISC02-3
  (a)) and probe execution stay with DISC03B and the probe executor: DISC03A runs nothing.
- The shell bundle is 151,272 of its 153,600 compressed-byte design target after this panel
  (measured by `layout-accessibility.spec.ts`); later panels need code splitting (recorded in the
  run ledger).

## Alternatives considered

- Trusting a submitted `qualified` status, or deriving it from the connector's claims: refused
  (documentation alone never enables; C201 §7).
- Binding a stream's schema by the schema's `stream_id` alone: refused (recording a schema would
  change the stream; the stream binds it by its own revision).
- Keeping the catalog's tenant-blind `MemberResolver`: refused (another tenant's stream could be
  probed or frozen into a group).

## Revisit trigger
- The probe executor that records actual capability observations (DISC03B, D-DISC03A-2).
- The admitted-route owner and the first fetch through SEC01 (DISC03B, D-DISC03A-3, D-SEC01-2 (b)).
- The durable authored-artifact store (D-DISC03A-1) and the native acceptance owner that records
  preservation profiles (DISC03C, D-DISC03A-5).
- A platform-scope authority for shared native contracts (D-OPS03-10).
