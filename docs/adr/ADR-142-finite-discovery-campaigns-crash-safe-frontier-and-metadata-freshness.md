# ADR-142: Finite discovery campaigns, a crash-safe frontier and per-field metadata freshness

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC02 (124), branch `disc02-work` from f87952aa
- **Requirement ids:** REQ-P2-DISC-0002, REQ-P2-DISC-0003, REQ-P2-ADMIN-0007 (engineered and
  fixture-verified layers; the staging-verified and later legs stay at their gates,
  D-DISC02-2, D-DISC02-4)
- **Spec:** docs/tickets/124_DISC02__finite-discovery-campaigns-and-metadata-freshness.md (AC1,
  AC2, AC3, AC-UI, AC-AUTH; the 2026-12-22T15:31:16Z dispatch note); packet
  `docs/build/planning/v09/packets/DISC02/` (06 §§1, 3, 6; 10 §§3-7, 17; C201 `Campaign`,
  `FrontierEntry`, `MetadataObservation`, `FieldObservation`, `BudgetBinding`, `x_invariants`
  I01-I30; E201 C201-UI05/UI07, `SeedDraft`, `MetadataCheckDraft`, `ControlInput`); ADR-106,
  ADR-125, ADR-133 §5, ADR-136, ADR-139 §1, ADR-140

## Context

C201-UI05 owns eleven operations (campaign list, detail, history and frontier reads; create,
revise, iterate, pause, resume and cancel; seed) and C201-UI07 two (a catalog object's metadata
freshness read and a `MetadataCheckDraft` authoring command). C201 §6 asks for a recurrent finite
frontier separate from refresh, with provenance, dedup/expansion atomicity, scope and stop reasons
and cell fairness, whose crash can neither lose children nor exceed the root budget; per-field
metadata freshness where a 304 revalidates only the exact retained representation; and typed
drift events. J01-1 (C201 I21) needs candidates produced from an admitted seed, never a
prepopulated final catalog. The landed sole owners are: the admission desk and its use reviews
(sealed F1 `UseEvaluation`s with their exact `UseRequest`, DISC01B), the one evaluator
(`evaluate_use`), the one catalog (`SourceCatalog`, readiness `discovered`), the one kernel and
scheduler (`engine.execution`, `engine.scheduling`, root ledgers owned by root jobs) and the
shared command protocol. No installed table holds campaigns, frontiers or observations, and the
core contract schemas are locked.

## Decision

1. **A library `engine.discovery`** (layer `discovery -> admission, source_catalog, use_policy,
   execution, control, codec`), named by responsibility: `vocabulary`, `documents`, `records`,
   `sources`, `frontier`, `freshness`, `campaigns`, `stepping`. It owns no second registry,
   evaluator, catalog, scheduler, budget ledger, validator or serializer: digests go through
   `engine.codec.owner_digest` (`logical-artifact/1`), the closed `Campaign` decoder reuses the
   catalog's one reader of the shared C201 base definitions (now public as
   `engine.source_catalog.C201Reader`/`plain_copy`), candidates are recorded with
   `SourceCatalog.create_object`, and every act is judged by `evaluate_use`.
2. **Seeds and admission per act.** A seed (`c201_ui05_11`) cites a desk use review of the
   caller's tenant whose act is a metadata read (`access_document`, `METADATA_ACTS`) and which
   permits now; it names that review's catalog object. A campaign's `metadata_admission` cites such
   a review too. Every discovery fetch re-evaluates the seed's exact recorded `UseRequest` at the
   act's own time (never a cached permit): a non-permit keeps the entry `policy_blocked` with the
   evaluator's reasons (AC1), an unknown answer ends the attempt without a change, and a denied
   campaign admission stops the iteration `authority_lost`. Seed `SeedDraft.coverage_cell_ref`
   (an E201 Ref) is compared with the campaign's C201 cells by kind, id, version and digest.
3. **Campaign documents are proposals.** The server recomputes the envelope identity, the `ref`
   (`DiscoveryCampaign`, numbered versions, digest), the `state` and every budget dimension's
   `spent`/`reserved`/`unknown_expenditure` (spend is the kernel root ledger's). Readings fixed
   here: `seed_refs` name seeds as `evidence_object` EvidenceRefs; `allowed_route_refs` name
   allowed origins by their `id` (`scheme://host`); `ranking_policy_ref` must be the one
   implemented policy (`deterministic-initial-rank/1`); a campaign must reserve a nonzero
   exploration share or say discovery is disabled (and then a zero share); the required budget
   dimensions are `requests`, `attempts`, `wire_bytes` and `children` (a null limit or disabled
   execution leaves the campaign `blocked`, C201 I03); a revision names the exact head in its
   `ref`, keeps its budget root and is refused while running, cancelled or completed. Every state
   change appends a version, so heads stay exact for the shared admission's If-Match and the
   owner's compare-and-set. The campaign's own limits are enforced cumulatively across its
   iterations and attempts (C201 I04): an attempt's reservation never exceeds what is left of
   `requests`, `wire_bytes` and `children` (mapped to the G4 `requests`, `input_bytes` and the
   expansion count; `records` counts observations), a read is refused once `requests` or a
   worst-case read of `wire_bytes` is gone (`budget_exhausted`, the open entries kept
   `budget_exhausted`), a zero `children` limit disables expansion (`children_budget`), and the
   campaign's `absolute_deadline` stops an iteration (`deadline_reached`) and refuses a new one.
   `budget.owner_id` and `budget.revision` are kept as cited (adoption is the kernel's).
4. **Iterations run on the one kernel, charged to the campaign's root.** `c201_ui05_6` admits the
   iteration's attempt with `register_job` (`stepping.KernelIterations`) **before** recording
   anything: a child job of the job that owns the campaign's budget root ledger (sharing its root,
   limits and cancellation scope, charged one `child_jobs`), G4 kind `acquire` (G4's only kind for
   reading source representations), payload `discovery-iteration:<realm>/<iteration>`, effect key
   per iteration and start ordinal (a repeated admission is the same job), one lease key per
   iteration (so the kernel's fence is monotonic across its jobs). `FrontierStepHandler` is the
   `JobHandler` the one scheduler runs: its reservation is the iteration's worst case (every start
   and every admitted expansion read once at the source's byte bound), reserved before any read;
   it reports the actual usage of every read it made, whatever ended the run (a cancellation or a
   lost claim mid-read included); only a claim behind the frontier's fence before any read is a
   known no-effect `stale_fence` attempt. A resume admits the next attempt the same way.
   Cancelling a campaign never cancels the shared root cancellation scope; the next attempt sees
   the cancellation and stops, and the cancellation itself records every committed candidate
   (C201 I17). Every end of a run other than a pause stops the iteration (unknown current
   authority, a used attempt reservation, the budget, the deadline, an exhausted frontier, lost
   admission), so no iteration is left running without a job; the next iteration carries what its
   parent left unexpanded (open, paused, beyond a cap, denied) under its own caps.
5. **The frontier** follows C201 §6's queue (checked transitions; nothing leaves a closed state);
   caps apply before enqueue and a child beyond depth, outside the routes, of a discovery-disabled
   campaign or past the new-origin or candidate cap is recorded unexpanded with its reason; a
   second path to a locator adds provenance, never an entry (dedup fingerprint of the normalized
   locator); the rank is due rechecks, then known enumeration, then new candidates with their
   explicit exploration share, fair across cells then origins, the explanation naming every input.
   The observation, the entry's disposition, its children, a known object's metadata observation
   and a pending candidate are one commit (D201 atomicity A); a candidate's catalog object is
   created under the command id `discovery-candidate:<entry>` and recovery finds it by that id, so
   a crash at any of the five named boundaries (`after_lease`, `after_fetch`, `inside_commit`,
   `after_commit`, `after_catalog_create`) loses and duplicates nothing (AC2). Reads are
   at-least-once (a dead holder's unfinished read is repeated); a holder behind the frontier's
   fence is refused at the start and changes nothing later. A candidate becomes a catalog object
   only once its own metadata was read under a permitted act; unexpanded and denied candidates
   stay frontier entries. A locator the campaign already recorded is the same candidate in every
   later iteration (its entry names the object; no second object is ever created). A 304 to the
   exact retained representation lists the links recorded for that representation's digest (it
   is unchanged) only while its body is usable; otherwise the entry ends `not_modified`. A child is read only while its origin is still in
   the campaign's routes (checked at each step; a resume takes the current head's limits). A
   candidate the catalog refuses to record (for example a source name the codec refuses) keeps
   its entry with `candidate_not_recordable` and never blocks a later attempt.
6. **Freshness** (`MetadataFreshness`, AC3): a 304 renews an observation's fields only when the
   conditional request carried exactly the latest observation's validator and that body is still
   retained; it never upgrades an unknown, omitted or restricted field; otherwise it renews nothing
   (`validator_scope_mismatch`, `prior_body_unavailable`); a 304 to a request that carried no
   validator is outside every validator's scope. A read the step refused itself (over its byte
   bound, too many links) is not recorded as metadata. `row_freshness_claim` is always false
   and the row-evidence clock is the acquisition owner's seam, never written here. A change of an
   impactful field (download locator, schema, rights, grain, key, time, coverage) records a
   `MetadataImpactEvent`; a title change does not. A failed check is not a check. A recurring
   iteration rechecks its due candidates first (tier 0) with their retained validators.
7. **`MetadataCheckDraft`** (`c201_ui07_2`) is authored only: immutable versions, the draft head by
   exact `expected_previous` compare-and-set, references resolved (the exact catalog object version,
   the caller's metadata use review, an observation of that object by the caller's tenant); its
   immutable read is the closed authoring kind installed with `with_kind`. Executing a check plan
   is owed (D-DISC02-3).
8. **Workbench owner** `engine.workbench.discovery` (purpose `source discovery`, routes
   `routes.DISCOVERY_ROUTES`, view `views/discovery.py`, `Runtime.discovery` `None` in the shipped
   runtime: typed 503). Tenant scope (ADR-133 §5, ADR-139 §1): campaigns, seeds, iterations,
   observations and check drafts belong to their tenant; another tenant's are absent (404), a
   grant without a tenant is 403 `platform_scope_required`; a campaign's budget root must be the
   guard's (the root the shared protocol checked) when it is created, revised, iterated or
   resumed; a pause or cancellation charges nothing and is never refused for the campaign's
   exhausted root. Several in-process kind owners share one
   authored-artifact lookup through `engine.workbench.commands.StoredKinds` (the registry keeps
   exactly one), and the admission owner's `install` takes it too.
9. **In process.** Campaigns, frontiers, observations and drafts live in one in-process registry
   behind its lock; the durable store is owed (D-DISC02-1), like the catalog's (D-DISC01A-1).
   No grant, role, policy or table is added (F-018). `engine.discovery` is the fourth permitted
   production importer of `engine.execution` (tests/engine/execution/test_disabled_kernel.py
   lists it, with `Runtime.discovery` `None`); nothing mounts it in the shipped runtime.

## Consequences

- AC1, AC2 and AC3 hold at the fixture-verified layer (tests/engine/discovery/); the kernel
  bridge is proved against the real kernel and scheduler in PostgreSQL (test_iteration_jobs_pg.py).
- AC-UI holds at the fixture layer (direct HTTP and headless Chromium, one handler); its
  staging layer waits for a real provider, current control and grants (D-DISC02-2).
- The browser client encodes safe integers only, so a fractional exploration share is sent by an
  API client, not the workbench form (D-DISC02-5).
- An `acquire` handler of the acquisition owner (DISC03A/B) and this one must be composed by
  payload before both are installed in one scheduler (D-DISC02-3).

## Alternatives

- A second in-process budget ledger for campaign steps: rejected (one root ledger, C201 I03).
- A new root job per iteration: rejected (a recurrence or resume would open new roots and hide
  past spend).
- Writing campaigns into `validated_record` rows now: rejected for this ticket (no writer grant,
  F-018; no reviewed storage home); owed with D-DISC02-1.
- Creating catalog objects for every listed candidate, read or not: rejected (an unread candidate
  has no metadata observation; it stays an unexpanded or queued frontier entry).

## Revisit trigger

The first durable discovery store (D-DISC02-1); the acquisition owner's `acquire` handler
(D-DISC02-3); an operator ruling on the readings of §§3, 5 (D-DISC02-6); SEC01's egress guard
before any non-fixture `MetadataSource`.
