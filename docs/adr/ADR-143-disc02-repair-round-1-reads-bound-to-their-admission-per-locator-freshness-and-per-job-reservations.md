# ADR-143: DISC02 repair round 1: reads bound to their admission, per-locator freshness and per-job reservations

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC02 (124) repair round 1, branch `disc02-fix1` from ef774113 (PR #68)
- **Requirement ids:** REQ-P2-DISC-0002, REQ-P2-DISC-0003, REQ-P2-ADMIN-0007 (unchanged layers;
  D-DISC02-2, D-DISC02-4)
- **Spec:** the DISC02 contract and packet (C201 §6, I01-I04, I09, I17; interface-contracts
  `policy-current`; F1 "discovery/collector roles do not self-admit"); ADR-142 (corrected here: it
  is pushed and immutable); ADR-124 §6 (pseudonyms); ADR-128 §1 (owner-declared exhausted roots,
  operator decision B70); ADR-139 §1 (tenant scope)
- **Inputs:** the independent review (MAJOR-1..3, MINOR-1..7, NITs) and the adversarial audit
  (M1..M4, MINOR-1..5, NITs) of ef774113

## Context

The review and the audit found that ef774113 read any absolute locator under any permitting
metadata review of the caller's tenant and recorded it as that review's object (review MAJOR-2,
audit M1), let tier-0 rechecks and a removed seed's open entries bypass a revision's narrowing
(review MAJOR-3, audit MINOR-1), renewed one locator's representation from a 304 at another and
let a failed answer's validator back a later 304 (audit M2, review MINOR-1), let a running attempt
read past its own kernel reservation after pause → revise → resume (review MAJOR-1, audit M3),
and named a nameless candidate by its raw locator in the catalog every tenant reads (audit M4).
Each finding was reproduced on a copy of ef774113: the probes of both reports, and the new tests
below fail there (25 of them; the others pin guards that already held).

## Decision

1. **Every read is bound to its admission (review MAJOR-2, MAJOR-3; audit M1, MINOR-1).** A
   narrowing default until the operator rules on D-DISC02-6:
   - A seed is admitted only at a locator its use review's catalog object records for its
     metadata now: the `locator_id` of one of the object's current `metadata_observation_refs`
     of kind `metadata_observation`, compared normalized (`seed_locator_not_admitted`, 422). The
     object's own tenant records it (a catalog revision); a URL never establishes identity
     (C201 I02) and a name or another evidence kind admits nothing.
   - A campaign's seeds lie on its own `allowed_route_refs` at create and every revision
     (`seed_route_not_allowed`, 422). No seed is route-exempt; `_seed_route` is gone.
   - Each step reads an entry only on the campaign's current routes (every depth), while the
     entry's seed is in the current head (`seed_removed`), under the review of the current seed
     that covers it (`_covering`): its own seed when on that seed's origin, else the campaign's
     first current seed on the entry's origin (`review_not_covering`). A seed entry is read only
     while its object still records its locator (`seed_locator_not_admitted`), so a seed read is
     the object's observation only while that binding holds. A review therefore covers the
     admitted portal's origin, never a third-party host a page links to.
   - These three stop reasons are kept unexpanded and carried (`UNEXPANDED_REASONS`), so a
     revision that adds a covering seed reads them later.
   - A `MetadataCheckDraft`'s use review must name exactly the drafted object
     (`metadata_use_not_of_object`, 422; audit MINOR-2). Its `connector_ref` stays unresolved: no
     connector owner exists (D-DISC02-3).
2. **Freshness is keyed by the exact locator (audit M2; review MINOR-1, MINOR-7).** An
   observation records the read's locator fingerprint (`Observation.locator`, and an
   `evidence_object` `locator-<fp>` input ref, the frontier's own name for it; never the locator).
   Every comparison is against the previous observation of the same locator: a 304 renews only the
   locator's latest *validated* observation (a new representation or an exact revalidation, the
   only observations that carry a validator), alternating pages of one object raise no drift, and
   `retained_validator`, `validated`, `latest_of` and `due` take the locator. A failed,
   restricted or unavailable answer and a 304 that renewed nothing record no validator. A locator
   is due when a field of its latest observation is due or, with no field, once `recheck_after`
   has passed. The `locator` argument defaults to `None` (one unnamed stream) for callers that read
   one representation.
3. **Each attempt is bounded by its own job's reservation (review MAJOR-1, MINOR-5; audit M3).**
   The reservation an attempt's job was admitted with is frozen per job id
   (`reservation(realm, iteration, job_id)`); `FrontierStepHandler` reserves and runs each job with
   its own (`run_iteration(..., reservation=)`), so a later resume's larger worst case never
   bounds an earlier job. A pause advances the iteration's generation; a run that began before it
   stops at its next step (`paused`) even when the campaign was resumed since, after reporting
   every read it made. A resume computes, admits the kernel job and only then changes the
   iteration's limits and reservation (a refused or unknown admission changes nothing).
4. **Rechecks and open entries follow the current head (review MAJOR-3; audit MINOR-1).** A due
   recheck off the current routes is recorded `terminal`/`route_not_allowed` when the iteration
   starts (never read); one whose seed was removed is not started; open entries of a removed seed
   are kept `seed_removed`.
5. **No cross-tenant disclosure (audit M4, MINOR-3).** A nameless page's candidate is named
   `unnamed discovered <kind>`, never by its locator (query strings, credentials or signed tokens
   never reach the shared catalog). A candidate's evidence ref carries no locator. A campaign
   version records the constant producer `discovery campaigns`, never a principal; who acted is
   kept on the version and shown only through the history's pseudonyms (ADR-124 §6).
6. **Evidence ids cite the records they name (review MINOR-2).** A read recorded as a
   MetadataObservation (a known object's, or a candidate's first) is made under that observation's
   id; a candidate's catalog object cites it, and recovery after a crash records it under the same
   id (`MetadataFreshness.record(observation_id=)`, idempotent). A child's `FrontierEntry` input is
   its parent read's recorded observation, none when the parent page is no catalog object's; the
   parent entry stays `parent_entry_id`. F6 lineage (`engine.provenance`) is not used: it owns the
   lineage of released outputs (manifests to admitted roots), and discovered metadata is not
   released; D-DISC02-7 owes it when a discovered observation feeds a release.
7. **The rest (audit MINOR-4, MINOR-5; review MINOR-3).** Pause (`c201_ui05_7`) and cancel
   (`c201_ui05_9`) are declared `accepts_exhausted_root` (`EXHAUSTED_ROOT_COMMANDS`): both stop
   spending and charge nothing, so a campaign whose root ran out can still be stopped; every
   control (and iterate) must name the campaign's own root (`budget_root_differs`, 422), so
   naming another root no longer sidesteps the 429. Resume and iterate keep the 429. B70 named
   the jobs owner's cancel and reconcile; discovery has no reconcile command (D-DISC02-3), and
   extending the reading to discovery's pause and cancel is put to the operator (D-DISC02-6). A
   budget limit above `MAX_BUDGET_LIMIT` (2^53 - 1) or below zero is refused at create/revise
   (`budget_limit_out_of_range`, 422) instead of an `OverflowError` (503) on every iterate. The
   M38 path (current control lost between the campaign's and the entry's judgement) already
   stopped the iteration; a flip-witness test now pins it. The candidate recovery lookup is
   filtered to the campaign's tenant.

### Flagged existing-test changes (intent kept)

- `tests/support/discovery.py`, `tests/engine/workbench/discovery/support.py` and the browser
  server's `metadata_admission` record `SEED_URL` on the reviewed object (`admit_locator`) before
  seeding, as an operator now must.
- `test_the_server_owns_identity_state_and_spend` asserts the constant producer (it asserted the
  principal `operator`).
- `test_a_cancellation_mid_read_reports_every_read_and_commit` runs the handler under the
  iteration's own registered job id (it used an arbitrary `job-a`, which no longer has a frozen
  reservation).
- `test_an_exhausted_root_never_blocks_pause_or_cancel` pauses and cancels under the campaign's
  own exhausted root (it relied on naming `another-root`, now 422) and checks resume keeps the 429.

## Consequences

- Discovery reads only what an admission names: the admitted locators of the reviewed objects
  and the pages of those origins on the campaign's routes. A campaign that wants a second host
  needs a seed admitted there (its own review). This is narrower than ADR-142 and may be widened
  only by the operator's ruling on D-DISC02-6.
- The durable discovery store (D-DISC02-1) must keep per-job reservations, the pause generation
  and per-locator observation streams.
- Single-guard mutants: the review's eight survivors and M38 are killed by new tests; M03 is
  killed by the full suite (ADR-142's run ledger claim corrected in docs/build/runs/DISC02.md).
  Of 29 mutants of this round's guards, 26 are killed and 3 argued equivalent (run ledger).

## Alternatives

- Keeping seeds permissive behind D-DISC02-6 (ADR-142): rejected, it fails open on a per-act
  authority boundary (any member with one metadata review reads any URL and overwrites the
  reviewed object's metadata).
- Binding a seed by native identity (a `url` namespace): rejected, a URL is not identity
  (C201 I02); `metadata_observation_refs` already say where the object's metadata was observed
  and are withheld from other tenants.
- Refusing a resume while an earlier attempt is in flight: rejected in favour of per-job bounds
  plus the generation stop, which need no knowledge of the scheduler's claims.
- Keeping discovered candidates tenant-private: not possible without changing the catalog's
  visibility rule (ADR-139 §1); page titles stay shared and the question goes to the operator
  (D-DISC02-6).

## Revisit trigger

The operator's ruling on D-DISC02-6 (seed admission, coverage, exhausted-root controls, shared
titles), SEC01 (egress guard; non-public hosts), or the durable discovery store (D-DISC02-1).
