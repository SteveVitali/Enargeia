# ADR-144: DISC02 repair round 2: seed locators bound to the independently reviewed catalog version

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC02 (124) repair round 2, branch `disc02-fix2` from f7824964 (PR #68)
- **Requirement ids:** REQ-P2-DISC-0002, REQ-P2-DISC-0003 (unchanged layers; D-DISC02-4,
  D-DISC02-6)
- **Spec:** C201 §5 (triage; "retirement stops future scheduling"), §6 ("already admitted"
  portals), I02 (a URL is not identity), I09 (per-field freshness); F1 "discovery/collector roles
  do not self-admit"; ADR-140 (the admission desk; triage by a non-author), ADR-139 §1 (tenant
  scope), ADR-143 §§1, 2, 4, 7 (narrowed or completed here; ADR-143 is immutable), ADR-128 §1
  (amended here, §4)
- **Inputs:** the focused re-review of repair round 1 (ef774113..f7824964): NEW MAJOR-A,
  MINOR-A, MINOR-B, MINOR-C and the NITs

## Context

ADR-143 §1 admitted a seed at any locator of the use review's catalog object's *current head*
`metadata_observation_refs`. That field is plain catalog content: the object's own tenant may
revise it at any time (`SourceCatalog.revise_object`, `c201_ui01_5`), a revision keeps the
object's readiness, and a use review judges only the policy request, never a catalog version. The
re-review's HTTP probe showed one `author` session revise its admitted object to record
`http://169.254.169.254/latest/meta-data` (202), seed it (202), create a campaign routed there
(202) and iterate (202): the run read the target. A locator added after admission by the same
tenant was admitted by nobody, so a hold, denial or revocation on the source behind that URL did
not apply (re-review MAJOR-A; MINOR-C is its documentation half).

The re-review also found that a 304 to an earlier validator lifted a `restricted` marking a later
restricted answer had recorded (MINOR-A), and that two guards of round 1 had no test (MINOR-B:
the retired-object check of `_admitted_locator` and not starting a removed seed's due recheck).

Each finding was reproduced at f7824964 by tests that fail there: the four R1/R2 tests below fail
before the fix (the R3 tests pin guards that already held and fail under their removal).

## Decision

1. **A seed locator is admitted only on the version an independent step reviewed (MAJOR-A,
   MINOR-C).** `_admitted_locator(realm, object, locator)` holds exactly when (a) the catalog
   object is live (not retired), (b) the exact catalog version its **latest triage approval**
   reviewed records the locator (the `locator_id` of a `metadata_observation_refs` entry of kind
   `metadata_observation`, compared normalized), and (c) the current head still records it.
   - The reviewed version is the admission desk's own record:
     `CandidateAdmission.reviewed_version(realm, candidate)` returns the head that the latest
     `triage_approve` event saw (the event's `before`, a digest-exact catalog citation), as the
     catalog keeps it, or `None` (no approval yet, or the catalog no longer holds exactly that
     version). The desk already recorded that version; the new method only reads it. No second
     catalog or desk.
   - Why triage and not the use review: a triage `approve` is the one admission step bound to an
     exact catalog version (`target_not_head` otherwise) and made by an approver who never
     created or revised the object (`self_review`, ADR-140). A use review is requested by any
     member of the tenant and evaluates the F1 request only; it never names a catalog version, so
     it cannot vouch for what the object records.
   - Why the latest approval only: the latest independent review is the current reviewed
     statement of where the object's metadata lives. A later approval of a version without the
     locator withdraws it, and an unreviewed revision that records it again does not restore it.
   - Why the head too: a revision may still withdraw a locator without review (it only narrows),
     as ADR-143 §1 already read.
   - Consequences in use: a locator the object's own tenant records after the review admits no
     seed (`seed_locator_not_admitted`, 422) and a seed entry over it is never read
     (`_covering`, kept unexpanded). A new locator needs another independent triage approval of
     the version recording it. Approvals are finite (`discovered` → `provenance_checked` →
     `access_reviewed` → `rights_reviewed`); past `rights_reviewed` the reviewed locator set is
     fixed until a sample-run step exists, which fails closed.
   - SSRF is not this binding's job: a reviewer may approve a version naming any URL. Until SEC01's
     egress guard refuses non-public hosts, no networked `MetadataSource` may be connected
     (D-DISC02-4).
2. **A restriction recorded since the validated representation stands through its 304
   (MINOR-A).** An exact 304 renews the fields of the locator's latest validated observation
   (ADR-143 §2), but a field that the locator's latest observation marks `restricted` keeps
   `restricted`, with its check times renewed, until a new representation is acquired. The
   reading: a 304 says only that the bytes are unchanged since that validator. It says nothing
   about a restriction the source answered later, so it may renew only what the retained
   representation last validly said at that locator, and a restriction recorded since stands.
   The latest observation carries every restriction recorded since the validated one, because a
   failed answer, a mismatched 304 and now an exact 304 all keep `restricted` (`_mark`), and only
   a new representation resets the fields. A field a failed or unavailable check left `unknown`
   is still renewed: that check said nothing about the source, and the later successful exact
   revalidation supersedes it.
3. **Round 1's untested guards are pinned (MINOR-B).** Two tests pin them:
   `test_a_retired_object_admits_no_seed_and_its_seed_is_never_read` covers the retired-object
   check in `_admitted_locator`, and `test_a_removed_seeds_due_recheck_is_never_started` covers
   the `found is None` guard of tier 0 in `_seed_frontier`.
4. **Discovery's exhausted-root declaration amends ADR-128 §1 (re-review NIT, ratification
   owed).** ADR-143 §7 declared discovery's pause (`c201_ui05_7`) and cancel (`c201_ui05_9`)
   `accepts_exhausted_root`. ADR-128 §1 says "the jobs owner declares, and only for
   `EXHAUSTED_ROOT_COMMANDS = ("arch_c11_6", "arch_c11_8")`", and the AGENTS.md OPS02 repair
   round 2 note says "Only the jobs owner declares". This ADR records that ADR-143 §7 amended
   that sentence: a second owner declares, through the same `with_handler(...,
   accepts_exhausted_root=True)` mechanism, for two operations that only narrow (stop the
   frontier, record pending candidates, close entries) and spend nothing (no reservation,
   registration or charge). `absent` (422) and unknown control (503) are unchanged; resume and
   iterate keep the 429. The operator's ratification of this extension of B70 is owed
   (D-DISC02-6), and it is not marked ratified here. One residual is recorded there: a campaign
   whose root is `absent` cannot be paused or cancelled (422 before the owner), whereas before
   round 1 another root could be named.

### Flagged existing-test changes (intent kept)

- `tests/support/discovery.py` `DiscoveryWorld`: `SEED_URL` is recorded on the object *before*
  its independent triage (it was recorded after the review). `admit_locator(locator)` now
  records the locator and has the independent `assessor` triage that version, as an operator
  must now. The new `record_locator` revises unreviewed. Every existing test that admitted a
  second locator (`OTHER_SEED`, the mirror page) keeps its intent: a seed at an admitted
  locator. The `object_id` parameter moved to `record_locator`; no caller passed it.
- `tests/support/discovery.py` `metadata_admission` (the browser server's desk): an independent
  `assessor` triage approval of the version recording `SEED_URL` is added after the lifecycle
  walk. Before, the object had no triage at all.
- No assertion of an existing test changed.

## Consequences

- Discovery reads only locators that an approver who never authored the object saw on its exact
  version, and that the object still records, plus the pages of those origins on the campaign's
  routes. This corrects ADR-143's "Discovery reads only what an admission names", which held only
  if "names" included any later revision by the object's own tenant.
- The durable discovery store (D-DISC02-1) and the durable desk (D-DISC01B-1) must keep the
  triage approval's exact reviewed version, as the in-process desk does in its events.
- Single-guard mutants of this round's guards are recorded in docs/build/runs/DISC02.md
  ("Repair round 2").

## Alternatives considered

- Keep the current-head reading and state it exactly, gating `DiscoveryOwner` on the operator's
  ruling (the re-review's option 2): rejected. It leaves a self-admission path open in code
  (F1: "discovery/collector roles do not self-admit").
- Bind to any approved version, not only the latest: rejected. A locator a later independent
  review removed would come back by an unreviewed re-recording.
- Bind to the use review: rejected. It names no catalog version and has no independence rule.
- Record a separate "admitted locators" list on the desk: rejected. It would be a second
  statement of what the catalog version already records, and triage already binds that exact
  version.
- Lift `restricted` on an exact 304 and argue it: rejected. A 304 is evidence about bytes, not
  about the source's later policy answer.

## Revisit trigger

The operator's ruling on D-DISC02-6 (seed admission, the exhausted-root extension of B70), a
sample-run readiness step (which would add an independent review past `rights_reviewed`), SEC01
(egress guard), or the durable desk or discovery store (D-DISC01B-1, D-DISC02-1).
