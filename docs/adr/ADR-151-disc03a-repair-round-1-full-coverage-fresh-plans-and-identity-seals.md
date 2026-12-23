# ADR-151: DISC03A repair round 1: full use-review coverage, fresh plans under one lock, identity seals and exact origin policies

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC03A (125), repair round 1, branch `disc03a-fix1` from 5ea43054 (draft PR #70)
- **Requirement ids:** REQ-P2-DISC-0005 (unchanged layers: engineered and fixture-verified; mounted
  fixture for AC-UI; later legs D-DISC03A-4)
- **Spec:** docs/tickets/125_DISC03A__versioned-native-contracts-and-connector-qualification.md
  (AC1, AC-UI, AC-AUTH; the 2026-11-17 amendment); 06 §§3, 4; C201 §7; ADR-150 (amended here, not
  edited); ADR-126 (NUL text); ADR-133 §5 (operator-entered panel values); ADR-149 (`PinnedPeer`
  identity seal); the independent review and the adversarial audit of 5ea43054

## Context

The review of 5ea43054 found one MAJOR (the stream's use review needed to cover only one of the
stream's catalog objects) and the audit seven latent findings on the qualification-to-egress
boundary DISC03B builds on: a public `plan_egress` that accepted a stale, copied or rewritten
`Qualification` and any caller-built `AdmittedRoute`; a route keyed by an unchecked, unversioned
`origin_policy_ref` not tied to the stream's deployment; connector claims counted whatever their
status; only the publishing system re-checked as current; observation answers partly checked;
and a retirement panel that sent a fabricated constant basis. Three ADR-150 claims overstated the
code: §2 (every document checked against the one validator), §3 (coverage and the connector's
claim) and §8 (a forged or stale qualification builds nothing; the exact origin policy).

## Decision

1. **The use review covers every object the stream acquires from.** A stream's
   `policy_evaluation` is accepted only when the review's candidates include its publisher, its
   dataset, every distribution and every data service; each uncovered object is reported at its
   own pointer (`catalog_object_not_covered`) beside `/policy_evaluation/id`
   `policy_evaluation_not_covering`. A stream never broadens a member's authority (06 §3). The
   publishing system (`system_ref`) is not a covered object: it is the deployment the claims, the
   observations and the admitted route are all bound to (§§4, 6), and it is re-checked as current.
   Coverage is checked at authoring; a review's candidates and a stream version are immutable, so
   it is not re-derived at qualification (the review's request is re-judged there, as before).
2. **ADR-150 §2 is narrowed.** The three C201 decoders are checked against the one schema
   validator over an extended registry (the oracle). The E201 draft readers (`decode_connector`,
   `decode_probe`) are checked against the pinned E201 member sets and enums and by direct
   refusal tests (`preserve_failures`, the `max_*` minimums); they have no oracle agreement test,
   because E201 is not a registered schema document and no second validator may be added.
3. **A plan is built only fresh, in one place, under one lock (corrects ADR-150 §8).**
   `NativeContracts.egress_plan` is the one path: under one acquisition of the registry lock it
   qualifies afresh, asks the route seam and builds with the private `_build_plan`. `plan_egress`
   is no longer exported, and `egress_plan` takes neither a route nor a qualification, so a stale,
   copied or rewritten qualification and a caller-built route never reach a plan; no change to the
   stream, schema or connector lands between the qualification and the build. SEC01's
   `EgressPlan` carries no validity and is not changed: a plan is a snapshot, and its consumer
   (DISC03B's collector) asks `egress_plan` again before each fetch and stops on any refusal
   (recorded on D-SEC01-2 (b) and D-DISC03A-2). `plan_ref` is unchanged.
4. **Exact origin policy per deployment.** A connector's `origin_policy_ref` must be an E201 `Ref`
   of kind `OriginPolicy` with a version and a digest (`origin_policy_kind`,
   `origin_policy_not_exact`). E201 defines no `OriginPolicy` body (the fixture state uses its own
   schema URI), so the kind and exactness are checked, not a schema URI. The `AdmittedRoutes` seam
   is asked for `(realm, tenant, exact origin policy ref, the stream's deployment ref)`, and
   `AdmittedRoute` gains `deployment_ref` (a field of DISC03A's own type, which has no production
   implementer yet): an answer of another origin policy or another deployment is refused
   (`route_not_the_connectors`, `route_not_the_deployments`), as is any answer that is not exactly
   an `AdmittedRoute` (`route_not_admitted_route`). The seam is bound when the registry is built
   (`NativeContracts(desk, observations, routes)`), never passed per call, so the route comes only
   from the route owner's seam; `AdmittedRoute` itself needs no seal.
5. **A connector claim counts only when it claims.** Only `documented_only` claims a capability;
   `unsupported`, `unknown` and `withdrawn` are the connector's own statement that it does not.
   Qualification needs the connector's current version to document the capability for the
   stream's own deployment, and a probe plan probes only `(capability, deployment)` pairs its
   connector documents (`connector_claim_missing`, `claim_not_in_connector`). ADR-150 §3's
   "which claims the capability" now means exactly this.
6. **Every listed object is current at qualification.** Besides the publishing system
   (`deployment_not_current`), the publisher, the dataset and every distribution and data service
   must still be current (`publisher_not_current`, `dataset_not_current`,
   `distribution_not_current`, `data_service_not_current`). Every catalog read passes the caller's
   tenant (review N4).
7. **The observation seam's answer is exactly the cited observation.** Its `observation_id` must
   equal the cited one (`capability_observation_unresolved`) and its `observed_at` must not be
   after now (`capability_observation_in_future`), at authoring and at qualification.
8. **Identity seals and the lock (review N6).** `Qualification` is sealed by identity, as SEC01's
   `PinnedPeer` (ADR-149): direct construction outside `_issue` is a `TypeError` (so is
   `dataclasses.replace`), and a copy, a deep copy, a pickle round trip, a value rebuilt from its
   slots or an issued value with a field rewritten in place is not `sealed`; `_build_plan` refuses
   it. The seal is an in-process tripwire, not a capability: the guard is that `_build_plan` is
   private and called only by `egress_plan` with the qualification it just issued (the egress
   boundary test pins both, with seeded controls). The observation seam, the desk, the evaluator
   and the route seam are read under the registry lock on purpose: releasing it would let the
   stream, schema or connector change between a qualification and its plan. The lock is
   re-entrant for a same-thread call back; the seams must not wait on another thread that takes
   this registry's lock (the catalog releases its own lock before calling a member resolver). A
   probe executor or route owner that needs such a call back is a revisit trigger.
9. **The retirement basis is operator-entered and of an E201 kind.** The panel no longer sends a
   constant: the operator chooses a kind from `DispositionRequest`, `RepairProposalDraft` or
   `DriftInspection` (each an E201 `$defs` entry; the server's `RETIREMENT_BASIS_KINDS`) and enters
   its ID; review and send stay disabled until both are given. The server refuses a basis of any
   other kind or under another schema URI (422 `retirement_basis_kind`) and still refuses a
   checkpoint (422 `checkpoint_unsupported`).
10. **Smaller repairs.** Stored text holding a NUL (a string or a member name) is refused before any
    change (`ContractShapeError` `nul_character`, 400 at the route, as ADR-126), in the registry
    rather than the C201 decoders so the decoders keep agreeing with the oracle. A native schema
    revision that changes its source epoch cannot claim `none` drift. Every library write needs a
    tenant (`platform_scope_required`; the route refused it already). The unreachable `*_retired`
    branches of bound schemas and connectors are removed (only streams retire). The generic
    authoring create test asserts 403 `forbidden` exactly.

## Consequences

- AC1's "actual authority" leg now holds over every acquired object, and D-SEC01-2 leg (a) holds
  through one path: no `EgressPlan` exists that a fresh qualification would refuse at the moment
  it is built. A plan can still go stale after it is built; that is the collector's re-ask duty.
- The fixture world binds three policy resources (dataset, publisher, distribution) and its
  acquisition review covers all three; tests that add an object to a stream now also need it
  covered.
- The shell bundle grew by about 50 compressed bytes (151,320 of 153,600); the dedicated
  `ConnectorDraft`/`CapabilityProbeDraft` form with a before/after diff does not fit and is
  deferred (D-DISC03A-7, with D-DISC03A-6 and D-ADMIN01A2-2).

## Alternatives considered

- Re-qualifying inside a public `plan_egress(qualification, route, now)`: refused; the caller would
  still choose the route, and an equal-looking qualification would still be accepted.
- Adding a `valid_until` to SEC01's `EgressPlan`: refused here (the type is SEC01's; an additive
  field needs SEC01's own ADR and every consumer of the guard to honour it); the snapshot rule and
  the consumer duty are recorded instead.
- Requiring one covering review per object: refused; the desk already records one review over an
  exact resource tuple, and its candidates are exactly the objects it judged.
- Sealing `AdmittedRoute`: unnecessary once the route comes only from the seam bound with the
  registry; the exact-type check refuses look-alikes.

## Revisit trigger

- DISC03B's collector and probe executor (D-DISC03A-2, D-SEC01-2 (b)): the re-ask before each
  fetch is wired, and any seam that must call back into this registry from another thread.
- The admitted-route owner (D-DISC03A-3): a real route record keyed by the exact origin policy
  version and deployment, and whether `OriginPolicy` gets an E201 or C201 definition.
- A change to SEC01's `EgressPlan` that adds a validity bound.
- The durable store (D-DISC03A-1), which must keep the NUL refusal and the identity of issued
  qualifications in process.
