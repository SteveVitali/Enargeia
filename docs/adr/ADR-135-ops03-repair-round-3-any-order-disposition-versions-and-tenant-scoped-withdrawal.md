# ADR-135: OPS03 repair round 3: any-order disposition versions and tenant-scoped withdrawal

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** OPS03 (121) repair round 3, branch `ops03-fix3` from 8f7a6363
- **Requirement ids:** REQ-POL-0002, REQ-POL-0005 (engineered and fixture-verified layers only;
  the staging-verified and live-executed layers stay at their gates, D-OPS03-4, D-OPS03-5)
- **Spec:** docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md
  (AC2, AC3); packet `docs/build/planning/v09/packets/OPS03/` (F6 §§3, 5); ADR-133, ADR-134
- **Amends:** ADR-134 §§1, 2, 4 and the replay order it kept, as stated below (ADR-134 is pushed
  and immutable)

## Context

The independent re-review of repair round 2 (69be004f..06bf3b3c, merged e3a05da9; READY WITH
MINORS) found three minors and nits, all latent (nothing is connected in the shipped runtime).
MINOR-1: ADR-134 §2 refused a disposition version at or below the head, so if RD@3 (retain)
arrived before RD@2 (delete) the delete was refused and never erased, while the other arrival
order erased for good; a manifest pinned to a version that arrived late could never resolve.
MINOR-2: ADR-134 §1 justified per-artifact state across tenants only for erasure, but the code
applied withdrawal and supersession from another tenant's manifest too: tenant-b's restrict on
its private manifest withheld tenant-a's private manifest of the same bytes, refused tenant-a's
new manifest of them (`output_withdrawn`) and so told tenant-a about tenant-b's run. MINOR-3: an
unversioned output kind cannot be "rebuilt to a new version" (a reading). Nits: a version past the
interpreter's integer-string limit raised a bare `ValueError`; replay of a withdrawn and corrected
manifest said only `corrected` while release said `withdrawn`; a coarse residual could name a
manifest the directive does not affect. The coordinator's mutant (`_strongest(found, ...)` →
`found or ...` in `_output_state`) survived the suite. Each finding was reproduced with the
re-review's probes on 8f7a6363 before repair.

## Decision

1. **Any unseen disposition version is accepted; the head is the highest (corrects ADR-134 §2).**
   A version is still a canonical decimal integer (`version_not_ordered` otherwise) and at most
   `MAX_VERSION_DIGITS` (64) digits (`version_too_long`, a `RecordRejected`; versions are ordered
   by length then text, never converted to an integer). A known ref with the same body is returned
   unchanged and with another body is `immutable`; any other version is accepted whatever its
   arrival order, the ID's versions are kept in version order and its head is the highest.
   Erasure stays "any version decided delete" (ADR-133 §3), which now holds in every arrival
   order, and a manifest pinned to a version that arrives late resolves once it is recorded
   (until then it is `retention_missing`, fail-closed). `version_not_newer` is gone. Reason: the
   rejected alternative of ADR-134 §2 is the one that keeps both properties; refusing out-of-order
   versions moved the recording-order dependence onto delete decisions.
2. **Only erasure crosses tenants (corrects ADR-134 §1, last sentences).** The per-artifact state is
   computed for a viewer: `artifact_withdrawal(artifact, tenant_id=None)` and
   `withdrawal(ref, tenant_id=None)` (a tenant-private manifest is viewed as its own tenant).
   `ARTIFACT_WIDE = {"erased"}`: an erasing manifest counts whoever's it is (erasure governs the
   bytes). `withdrawn` and `superseded_by_correction` count only from a manifest the viewer may
   see, a shared (tenantless) one or one of the viewer's own tenant. The viewer is the release
   audience's tenant at `release`, the caller's tenant at `restore` and `replay` (the manifest,
   its closure members and its input artifacts), and the new manifest's own tenant at recording
   (`admit`). So another tenant's withdrawal or correction neither withholds nor refuses a
   caller's manifest, nor is it reported to it; the tenant that ran it still sees it, on its own
   manifests and on a shared manifest of the same bytes. No response names another tenant's run or
   manifest: a withheld release carries only a state (`erased`) and no barrier, replay and restore
   carry state words only, and a recording refusal names only the new manifest.
3. **The strongest sibling state is the one reported (pin).** `_output_state` keeps the strongest
   state of the bytes (erased > withdrawn > superseded), never the first manifest found: an erased
   sibling behind a corrected one is `erased` in `artifact_withdrawal`, `withdrawal`, release,
   replay and the recording refusal (`output_erased`). A regression test pins it and kills the
   coordinator's mutant.
4. **Replay follows release's strongest state (nit; corrects the replay order ADR-134 §3 kept).**
   Replay answers `erased` when erased; otherwise `corrected` only when a correction covers the
   manifest and no withdrawal holds for it or its closure (`withdrawn`, `input_withdrawn`);
   otherwise it is `unavailable` with every reason, including `superseded_by_correction` when a
   correction covers it too. Release already withholds a withdrawn and corrected manifest as
   `withdrawn`.
5. **A residual names only an affected manifest (nit; amends ADR-134 §4).** `ResidualBases` gains
   `affected` (every manifest the directive names). A residual that names a manifest outside it
   fails the layer with `residual_manifest_not_affected` whatever its basis, so a coarse residual
   on the barrier's control disposition may name an affected manifest or none, never another.

**Recorded, not repaired.** MINOR-3 is a reading for the operator (D-OPS03-6): an
`unversioned_owned_record` output (F2.NativeObservation, F3.EntityAnchor, F3.TenantReference)
has no version to rebuild to, so after any correct, replace, stop or restrict run names a manifest
with such an output, no manifest of that tenant's view may claim the identity again and every
manifest using it as an input stays withheld, in any run state. Behaviour is unchanged.

**Readings rejected.** None of the re-review's findings was judged wrong.

## Changed existing tests (intent kept, flagged)

- `test_a_dispositions_head_is_its_highest_version` (test_recovery_and_release.py): RD-keep@2
  recorded after RD-keep@3 is now accepted (was `version_not_newer`, §1); the test still asserts
  that the head stays @3 and the release is not executable, and now also that the versions are
  kept in order.

## Consequences

A delete decision erases whatever order its versions arrive in, a late pinned version resolves,
and an over-long version is a typed refusal. One tenant's withdrawal or correction stays that
tenant's (and the shared view's); erasure still holds for everyone. Replay and release agree on
the strongest state. Each repair has a regression test that fails on 8f7a6363 and single-check
mutants it kills (docs/build/reports/OPS03-proof/repair3-mutants.log). The durable F6 store
(D-OPS03-1) must keep the versions of each disposition ID in version order whatever their arrival
order, and each manifest's tenant for the viewer rule. All readings stay provisional (D-OPS03-6).

## Alternatives considered

- Keep refusing out-of-order versions and accept a late delete only: special-cases one decision
  and still leaves a late pinned version unresolvable.
- Record the cross-tenant reach as a reading (the re-review's second option): leaves one tenant's
  run observable to another through refusals and withheld releases; scoping is a small change.
- Scope erasure by tenant too: would let a tenant's manifest re-serve bytes another tenant's
  directive erased, contrary to ADR-134 §1's reason, which is kept.
- Make `tenant_id` required on `withdrawal`/`artifact_withdrawal`: every caller inside the package
  passes it; the default (the tenantless view, or the manifest's own tenant) keeps direct reads
  meaningful.

## Revisit trigger

The operator's REC.2 reading of D-OPS03-6 (per-artifact erasure across tenants, tenant-scoped
withdrawal and supersession, any-order disposition versions, unversioned outputs), a durable F6
store (D-OPS03-1), or a platform-scope rule for tenant barriers on shared data (D-OPS03-10).
