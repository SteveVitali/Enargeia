# ADR-134: OPS03 repair round 2: erasure by artifact, ordered heads and corrections that supersede

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** OPS03 (121) repair round 2, branch `ops03-fix2` from 69be004f
- **Requirement ids:** REQ-POL-0002, REQ-POL-0005 (engineered and fixture-verified layers only;
  the staging-verified and live-executed layers stay at their gates, D-OPS03-4, D-OPS03-5)
- **Spec:** docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md
  (AC2, AC3); packet `docs/build/planning/v09/packets/OPS03/` (F6 §§3, 5); ADR-130, ADR-133
- **Amends:** ADR-133 §§3, 5, 6 and its nits, as stated below (ADR-133 is pushed and immutable)

## Context

The focused re-review of repair round 1 (2410d95f..5e0e5f4f, merged fbbc44a2) found one major and
three minors. NEW-1 (AC3): erasure and withdrawal were keyed by manifest version only, so the
erased output came back through a second manifest that named the same bytes, or through a
snapshot item that paired those bytes with an unrelated clean manifest. MINOR-A: a disposition's
"current head" was the last version recorded, so recording an older, still-retaining version after
a newer, lapsed one re-opened retention. MINOR-B: a completed (or in-flight) correction was
honoured by replay only; restore and release still yielded the superseded body. MINOR-C: a
residual could rest on any affected manifest's disposition, not the one whose subject it kept.
Nits: the recovery read judged the plan's pinned disposition version rather than its head;
ADR-133 §5's wording on shared barriers; the policy registry failed closed on an exception raised
before anything reached the store; a cross-scope deadlock abort was `StoreUnavailable` rather than a
conflict. Each finding was reproduced with the re-review's probes on 69be004f before repair.

## Decision

1. **Erasure, withdrawal and supersession hold for the bytes (corrects ADR-133 §3).** The state
   ADR-133 §3 defines per manifest version now also holds per *output artifact*:
   `ProvenanceAuthority.artifact_withdrawal(artifact)` is the strongest state of any manifest whose
   output is that artifact, and `withdrawal(ref)` includes the state of the manifest's own output.
   `release` checks every manifest of the closure and every artifact the closure names (outputs and
   plain inputs), so a sibling manifest of erased bytes, or a root that uses them as an unparented
   input, is withheld. `restore` checks the snapshot's pairing: an item whose artifact is not its
   manifest's output is withheld with `artifact_not_the_manifests` (the pairing is an input that is
   checked, never trusted). Restore and replay add the artifact states of the closure's inputs
   (`input_withdrawn`). **Recording is refused too:** the authority gives its `LineageBook` an
   `admit` check, so a *new* manifest whose output is already erased, withdrawn or superseded is
   `RecordRejected` (`output_erased`, `output_withdrawn`, `output_superseded_by_correction`); a
   re-record of an already known manifest is unchanged (idempotent). Reason: release, restore and
   replay already hold without it, but a manifest that claims withheld bytes as a new output can
   only be a re-release of those bytes; a lawful re-release is a rebuilt output with a new artifact
   version, which records and releases normally. Inputs are not refused at recording: a manifest
   that truthfully records that it used withheld bytes is a lineage fact, and its output is
   withheld through the closure. The artifact state is not filtered by tenant: erasure governs the
   bytes, whoever's manifest names them; another tenant's manifest still answers only `tenant_scope`
   first, as before.
2. **A disposition's head is its highest version (corrects ADR-133 §3, "the last recorded
   version").** A disposition version must be a canonical decimal integer (`version_not_ordered`
   otherwise, so "02" is refused) and a new version must exceed the ID's current head
   (`version_not_newer`); a known ref with the same body is still returned unchanged. Recording
   order and version order are therefore the same, and the head never moves back to a version that
   still retains.
3. **A correction supersedes the old body everywhere (corrects ADR-133 §3, last sentence).** A
   manifest named by any run whose directive corrects or replaces it (any run state, like the
   withdrawal reading) is `superseded_by_correction`, the weakest of the three states
   (erased > withdrawn > superseded). `release` withholds it (`Withheld("superseded")`), `restore`
   withholds it (`superseded_by_correction`), `replay` answers `corrected` (as before, and now also
   for a sibling manifest of the same bytes), and what was derived from it is withheld
   (`input_superseded` on restore and replay; `superseded` on release). Reason: F6 §3 keeps
   superseded states unchanged and §5 reconciles outstanding directives before any release; the
   corrected value is a new output, and its descendants are rebuilt by the run's layers. This is a
   reading for the operator (D-OPS03-6).
4. **A residual names its manifest (corrects ADR-133 §6).** `Residual` gains `manifest` (an exact
   `RecordVersion`). `ResidualBases.subject` maps each affected manifest to its current disposition
   head. A residual rests on the disposition of the manifest it names, never a sibling's
   (`disposition_not_the_subjects`); a residual naming no manifest (`residual_names_no_manifest`)
   or an unaffected one (`residual_manifest_not_affected`) fails the layer; only a coarse residual
   may instead rest on the barrier's `control_retention_ref`, with or without a manifest.
5. **The recovery read judges the head (nit; corrects ADR-133 §5's wording).** The recovery-runs read
   requires the plan's pinned disposition version to be known and visible and then judges the ID's
   current head, as restore does (a plan naming RD@1 reads unresolved once RD@2 decides delete).
   ADR-133 §5 said the read counts "only the caller's own effective barriers"; it counts every
   effective barrier visible to the caller: the caller's tenant's and shared (tenantless) ones,
   which every tenant may see. Nothing in the code changed for that sentence.
6. **The registry fails closed only on an uncertain outcome; a deadlock abort is a conflict
   (nits; amends ADR-133's nits).** `RecordStore` gains `last_outcome_unknown`: the database store
   sets it to whether its last failed write had passed its last statement (a commit, or a savepoint
   the caller's transaction may still commit). On an exception that is not a store refusal the
   registry fails closed unless the store says exactly `False`; a store that does not say (no
   attribute) fails closed as before. An exception before any write is stored (a fault at the first
   statement, an interruption before it) leaves the registry serving. A `DeadlockDetected` abort
   before the last statement (two scopes' writers locking two objects in opposite order) is a
   `StoreConflict`: the transaction was rolled back and nothing is stored, so the registry keeps
   serving and the caller may retry. A real two-connection deadlock test pins it.

**Recorded, not repaired.** A tenant-scoped `artifact_set` or `resource_use` barrier on shared data
withholds it from every tenant (`Barrier.covers` ignores the scope tenant for those precisions;
pre-existing, fail-closed; D-OPS03-10, REC.2). Any withdrawing run withdraws for good, even one that
never advanced (ADR-133's stated reading; D-OPS03-6). Both are re-review nits, listed for the
operator.

**Readings rejected.** None of the re-review's findings was judged wrong.

## Changed existing tests (intent kept, flagged)

- `test_a_residual_its_disposition_forbids_fails_the_layer`,
  `test_a_residual_under_another_subjects_disposition_fails_the_layer` and
  `test_a_coarse_residual_may_rest_on_the_barriers_control_disposition_only` construct their
  residuals with `manifest=rv("LM-A")` (§4): without it they now fail earlier with
  `residual_names_no_manifest`; their asserted refusals are unchanged.

## Consequences

Erased, withdrawn and superseded bodies stay withheld whatever manifest or snapshot names them,
and a new manifest cannot re-claim them; dispositions cannot be laundered by recording order; a
residual is tied to its subject's own disposition. Each repair has a regression test that fails on
69be004f and single-check removal mutants it kills
(docs/build/reports/OPS03-proof/repair2-mutants.log). The F6 store stays in process, so the
durable F6 store (D-OPS03-1) must keep the artifact states, the ordered disposition versions and the
superseding runs. All readings stay provisional (D-OPS03-6).

## Alternatives considered

- Release/restore/replay by artifact only, without refusing at recording (the re-review's first
  option): sufficient for withholding, but leaves a lineage book that records new outputs that can
  never be served; refuse the output claim and keep the per-artifact check as the second layer.
- Refuse a new manifest that names withheld bytes as an *input*: refuses true lineage facts; the
  closure check withholds its output instead.
- Take the head as the maximum version without refusing out-of-order versions: also fixes MINOR-A,
  but an older version arriving later is then silently a non-head; refusing makes the order an
  invariant and keeps `disposition_versions` sorted.
- Supersede only on a completed correction: an in-flight correction would let restore yield the body
  the directive already says is wrong; the withdrawal reading (any run state) is used for the same
  reason.
- Infer a residual's manifest when the directive names exactly one: ambiguous as soon as a directive
  names two; an explicit field is checked.

## Revisit trigger

The operator's REC.2 reading of D-OPS03-6 (per-artifact erasure, recording refusal, supersession
across descendants, ordered disposition versions, residual manifests), a durable F6 store
(D-OPS03-1), or a platform-scope rule for tenant barriers on shared data (D-OPS03-10).
