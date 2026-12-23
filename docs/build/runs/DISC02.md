# DISC02 — finite discovery campaigns and metadata freshness

Spec: docs/tickets/124_DISC02__finite-discovery-campaigns-and-metadata-freshness.md (incl. the 2026-12-22T15:31:16Z coordinator dispatch note)
Base: f87952aa (DISC01B tip a780dd32 + the coordinator's DISC02 dispatch commit)
Branch: disc02-work (worktree /Users/stevenvitali/Enargeia-wt/disc02); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc01b while #67 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-22T15:32:58Z (the run's first recorded `date -u`)
Closed: 2026-12-22T18:56:02Z
ci: pending (coordinator records at push)

## Deferrals read

docs/tickets/DEFERRALS.md: the id/status/item index of every row (212 table lines) and, in full, every
row and dated note from D-DISC01A-1 to the end of the file, plus a keyword scan (DISC02, discovery
campaign, frontier, freshness, UI05, UI07, campaign). Rows naming this ticket: D-DISC01A-1 (its
trigger names "DISC02 candidate production" as the first ticket needing a restart-safe catalog).
Rows touched by this ticket's consumers: D-DISC01A-6/-8/-9, D-DISC01B-1/-8, D-OPS03-10, D-OPS02-1,
D-FUND06-1, D-ADMIN01B-4. LEDGER head read through OPEN FINDINGS (keyword scan of the 35 KB block:
F-012 fetch validator → SEC01/DISC03A, F-018 grants open), RETURN PASS and the last three PHASE LOG
entries.

## Requirements

- REQ-P2-DISC-0002: recurrent finite discovery frontier separate from refresh, with provenance,
  dedup/expansion atomicity, scope/stop reason and cell fairness; a crash cannot lose children or
  exceed the root budget.
- REQ-P2-DISC-0003: per-field metadata freshness and validator scope; metadata revalidation cannot
  refresh row evidence or revive an unavailable body; impactful drift yields an owned typed event.
- REQ-P2-ADMIN-0007: discovery steering: expose candidate-producing seeded campaigns/frontiers,
  ranking/exploration/stop budgets and current provenance, separately from refresh schedules
  (C201-UI05; UI06 is DISC01B's, UI08 later).
- Deliverables 1-4: C201 producer types and semantic validation over the sole owners; the 13
  operation handlers c201_ui05_1..11 and c201_ui07_1..2 with editor/inspector/history/error/recovery;
  exact refs/versions/digests and current operation/purpose guards; owned compound legs with all
  downstream gates preserved.

## Acceptance criteria

- AC1 (fixture-verified): admitted seed + empty final catalog → candidate paths; denied and
  unexpanded candidates preserved.
- AC2 (fixture-verified): crash at every durable boundary of frontier consume/candidate/child
  insertion; no lost children, no duplicate accepted expansion.
- AC3 (fixture-verified): a metadata 304 revalidates only the exact currently retained
  representation; row freshness and a missing body stay distinct.
- AC-UI (staging-verified required): direct HTTP and mounted workbench through every display state
  with the same handler; permission, scope, schema/digest, currentness, heads, wrong kind.
- AC-AUTH (engineered): every omitted producer body consumed through its landed owner interface.
- Universal phase-gate AC.

## Plan

New library `engine.discovery` (layer `discovery -> admission, source_catalog, use_policy,
execution, control, codec`), named by responsibility:

- `vocabulary`: C201 campaign/frontier/observation enums, the frontier transition table, the rank
  tiers, the metadata acts, the C201 → G4 budget-dimension map.
- `documents`: closed decoder of the C201 `Campaign` document (server-owned fields recomputed) and
  the C201 `FrontierEntry`/`MetadataObservation`/`FieldObservation` document builders.
- `records`: inputs, recorded values and `DiscoveryRefusal`.
- `sources`: the fixture-only `MetadataSource` seam (no network: the egress guard is SEC01).
- `frontier`: per-iteration frontier with deterministic rank, exploration share, weighted cell/origin
  fairness, caps before enqueue, fence-guarded leases and the atomic observation+disposition+children
  commit; named crash seam for fault injection.
- `freshness`: per-catalog-object metadata observations (304 rule, bodyless 304, drift impact
  events, untouched row freshness) and MetadataCheckDraft versions (expected_previous CAS).
- `campaigns`: `DiscoveryCampaigns` (in-process, tenant-owned): seeds over desk use reviews,
  campaign versions with head CAS, pause/resume/cancel, iterations, the per-act use re-evaluation
  through the one evaluator, candidates recorded in the one catalog (idempotent by command id).
- `stepping`: the kernel bridge — `KernelIterations` registers each iteration as a child job of the
  campaign's budget root (never a new root), `FrontierStepHandler` (a `JobHandler`) runs it under
  the claim's fence and reports actual usage.

Workbench owner `engine.workbench.discovery` (purpose `source discovery`; routes
`routes.DISCOVERY_ROUTES`; view `views/discovery.py`; `Runtime.discovery` None in the shipped runtime →
typed 503; `MetadataCheckDraft` kind via `with_kind` for its read). Frontend `DiscoveryPanel` in the
catalog module. Browser server op `connect_discovery`. ADR-142. DEFERRALS rows D-DISC02-*.

## Test matrix

| AC | tests (planned) |
|---|---|
| AC1 | tests/engine/discovery/test_candidate_production.py (empty catalog → candidates with paths; denied, route-blocked, depth/cap-unexpanded kept) |
| AC2 | tests/engine/discovery/test_frontier_crash_safety.py (fault at every named boundary, rerun, exactly-once children/candidates; stale fence refused) |
| AC3 | tests/engine/discovery/test_metadata_freshness.py (304 exact representation, bodyless 304, unknown not upgraded, row freshness untouched, drift event) |
| rank | tests/engine/discovery/test_frontier_rank.py (tiers, exploration share, cell/origin fairness, explanation) |
| campaign | tests/engine/discovery/test_campaigns.py (create/revise CAS/pause/resume/cancel/seeds/iterations/tenant scope) |
| kernel | tests/engine/discovery/test_iteration_jobs_pg.py (child of the root ledger, worker runs the handler, reservation settled) |
| AC-UI | tests/engine/workbench/discovery/test_discovery_routes.py; frontend/tests/browser/discovery-campaigns.spec.ts |
| docs | tests/engine/discovery/test_documents.py (decoder vs the one validator over an extended registry) |

## Progress

- 2026-12-22T15:40:11Z: recovery reads done; plan recorded.
- 34e4ecac: engine.discovery library + tests (checkpoint).
- 61aad28e: workbench owner, panel, browser server ops, ADR-142, D-DISC02-1..6, AGENTS note.
- In-run independent review (fresh context): NOT READY, 6 major, 7 minor, 2 nits.
- 9c2a9bbd: repairs of M1-M6 and minors 1, 3-7 with tests; MINOR-2 recorded on D-DISC02-6.
- Focused re-review (same reviewer context): NOT READY (1 major regression: pause/cancel refused
  under an exhausted root by the new root check; 4 minors; 1 nit).
- 61340e2f + following commit: root check only on iterate/resume; retained links per tenant and
  representation digest; carried entries charged to `children`; attempts limit `spent > limit`;
  resume reservation before limits; per-campaign dedup recorded on D-DISC02-6; mutant-killing
  tests (recurrence before rechecks, second campaign over an unchanged seed, blocked route).
- Second confirmation (same reviewer, scripts only while make test ran): READY WITH MINORS; all
  five repairs hold; one new minor (a refused start charged carried children) repaired in
  ebb69646 with a fail-before test (fails on 099e0d4c, passes after).
- First full `make test` (ebb69646): 1 failed / 6252 passed — the disabled-kernel guard pins the
  production importers of `engine.execution`; 78786ccf lists the discovery kernel bridge there
  (ADR-142 §9) and asserts `Runtime.discovery` is `None`.
- Second full `make test` (78786ccf): Python 6253 passed, checker 356, unit 231, browser 143
  passed / 1 failed — the browser campaign's `wire_bytes` limit (100) was below one worst-case
  read (4096), so the start was refused `budget_exhausted` as designed; 326d7618 raises the
  spec's byte limit (3 consecutive spec runs green).

## Gap table

Re-read of the ticket and packet at gap closure (2026-12-22T16:3xZ): no extraction drift; the
deliverables and AC list match the plan. Code follows architecture.md/conventions.md (new layer
`discovery` added to the dependency-rules table, module map and review checker; names by
responsibility; no assert in runtime code; tests mirror `engine/`).

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 producer types + semantic validation over sole owners | engineered | fixture-verified | met | engine/discovery/documents.py `decode_campaign` (oracle differential, test_campaign_documents.py), campaigns.py `_checked`; reuse of `C201Reader`, `owner_digest`, `evaluate_use`, `create_object`, `register_job` |
| D2 13 operation handlers + editor/inspector/history/error/recovery | staging-verified (AC-UI) | fixture-verified | met-engineered(D-DISC02-2) | engine/workbench/discovery/owner.py, projection.py; frontend/src/catalog/discovery-panel.tsx; test_discovery_routes.py (14), discovery-campaigns.spec.ts (2) |
| D3 exact schema/URN/version/digest; operation/purpose guards; closed kind | engineered | fixture-verified | met | `DISCOVERY_PURPOSE` via `with_handler`, `with_kind(MetadataCheckDraft)`, exact-ref checks (`campaign_ref_not_exact`, `catalog_object_ref_not_exact`), test_discovery_routes.py |
| D4 compound legs; downstream gates preserved | engineered | engineered | met | D-DISC02-2..6, ADR-142; no gate answered |
| AC1 | fixture-verified | fixture-verified | met | test_candidate_production.py, test_recurring_iterations.py |
| AC2 | fixture-verified | fixture-verified | met | test_frontier_crash_safety.py (5 boundaries × 3 visits + fence), test_recurring_iterations.py (cancel after commit) |
| AC3 | fixture-verified | fixture-verified | met | test_metadata_freshness.py (exact validator, unconditional 304, expired body, unretained body, unknown not upgraded, row clock untouched, drift, failed check) |
| AC-UI | staging-verified | fixture-verified | met-engineered(D-DISC02-2) | direct HTTP + headless Chromium with one handler; staging owed |
| AC-AUTH | engineered | engineered | met | dependency rules; kernel bridge against the real kernel/scheduler (test_iteration_jobs_pg.py) |
| REQ-P2-DISC-0002 | all layers at gates | fixture-verified | met-engineered(D-DISC02-4) | frontier + kernel bridge tests |
| REQ-P2-DISC-0003 | all layers at gates | fixture-verified | met-engineered(D-DISC02-4) | freshness tests |
| REQ-P2-ADMIN-0007 | design…human | fixture-verified (UI05 part) | met-engineered(D-DISC02-2, D-DISC02-4) | routes + panel; UI06 is DISC01B's, UI08 later |
| Out of scope respected | — | — | met | no network (fixture `MetadataSource`), no source/held data, no grant, no writer, no acquisition handler |
| Operating clauses (manifest) | — | — | met | clock from `date -u`; no living-record pins; append-only DEFERRALS/LEDGER; harness in header |

## Evidence log

- `make lint` exit 0 (ruff, format, mypy strict incl. tools/tests support, wire generator check,
  tsc + eslint + prettier, review checker inventory/map/live) at the final head.
- Library and route suites: `uv run pytest tests/engine/discovery tests/engine/workbench/discovery`
  → 143 passed (includes the PostgreSQL kernel test: a real `JobWorker` runs
  `FrontierStepHandler`; the root ledger shows requests 5, records 5, attempts 1, child_jobs 1,
  nothing outstanding).
- Browser: `npx playwright test tests/browser/discovery-campaigns.spec.ts` → 2 passed (headless
  Chromium; axe wcag2a/2aa/21aa/22aa clean before and after the journey).
- Frontend unit: `npm run test:unit` → 231 passed (incl. tests/unit/api/discovery.test.ts).
- Single-guard mutants on `git archive` copies of 326d7618 (`engine.__file__` asserted inside
  each copy; script /private/tmp/claude-501/s/242790496519/scratchpad/mutants/run.py): 41
  mutants, 39 killed, 2 survived and argued safety-equivalent: M03 (the commit's entry-lease check is
  implied by the entry state `fetching` plus the frontier-level holder/fence check: a newer
  claim moves every stale lease to `retry_wait` and a cancellation closes the entry) and M38
  (the entry-level unknown-authority stop is unreachable while the campaign-level check, judged
  first with the same witness, answers unknown first; the seed review cannot be absent in
  process).
- Full `make test` at 326d7618, 2026-12-22T18:07:21Z-18:53:09Z, exit 0: Python 6253 passed
  0 skipped (34:42), review checker 356 passed, frontend unit 231 passed, headless Chromium 144
  passed (9.7m).
- Build-memory validators: tree ✓ no violations (19 known reqindex/trace warnings); history
  `--range $(git merge-base origin/main HEAD)..HEAD` ✓ no violations.

## Evidence report

AC1 met (fixture-verified): candidates with parent paths from one admitted seed and an empty
catalog; route-, depth-, cap-, children- and disabled-unexpanded and denied entries kept with
their reasons. AC2 met (fixture-verified): five named boundaries × three visits, a fence-1
holder refused after fence 2, cancellation after a commit records owed candidates; no lost
child, no duplicate entry, expansion or catalog object; recurrences never re-record a candidate.
AC3 met (fixture-verified): exact-validator 304 only, unconditional 304 and expired/unretained
bodies renew nothing, unknown never upgraded, row clock untouched, drift events, failed checks.
AC-UI met-engineered(D-DISC02-2): direct HTTP and headless Chromium over one handler through
empty, success, stale (412), conflict (409), denied (403/404), unknown (503), outcome-unknown
lookup, partial (`iteration_running`, `unexpanded_entries`) and immutable history; staging owed.
AC-AUTH met (engineered): consumes the desk, `evaluate_use`, `SourceCatalog`, `owner_digest`,
`register_job`/`JobWorker`, the shared protocol; no second owner. Requirements stamped:
REQ-P2-DISC-0002, REQ-P2-DISC-0003, REQ-P2-ADMIN-0007 (fixture layer; later legs D-DISC02-4).
Deviations: ADR-142 (readings D-DISC02-6; browser integer-only fingerprint D-DISC02-5).

## Evidence report

(pending)

## Repair round 1 (2026-12-22T19:31:39Z-2026-12-22T20:22:00Z; ADR-143)

Harness: claude-code/claude-opus-5-5/subagent (fresh repair worker). Branch `disc02-fix1` from
ef774113 (PR #68 head), worktree /Users/stevenvitali/Enargeia-wt/disc02. Inputs: the independent
review (CHANGES REQUIRED: MAJOR-1..3, MINOR-1..7, NITs) and the adversarial audit (unsafe path
latent: M1..M4, MINOR-1..5, NITs) of ef774113.

| finding | repair | test (fails on ef774113 unless marked "pin") |
|---|---|---|
| R1 review MAJOR-2, audit M1: seed bound to nothing | seed only at a locator its review's object records (`metadata_observation_refs` `locator_id`), seeds on routes, every step under a covering current seed's review | test_admission_binding.py (9), routes `test_a_seed_off_its_reviews_object_is_refused_over_http` |
| R2 audit M2, review MINOR-1/-7: freshness per object | per-locator streams; only new or exactly revalidated observations carry a validator; field-less observations due | test_metadata_freshness.py (+10) |
| R3 review MAJOR-1/MINOR-5, audit M3: attempt past its reservation | per-job frozen reservation passed by the handler; pause generation stops an older run; resume admits before it changes | test_attempt_reservations.py (3 + 2 pins) |
| R4 review MAJOR-3, audit MINOR-1: rechecks/removed seeds bypass revisions | off-route rechecks recorded terminal at start; `seed_removed`; route check at every depth | test_admission_binding.py (recheck, removed seed) |
| R5 audit M4/MINOR-3: locator names, raw producer | neutral name; constant campaign producer | `test_a_nameless_page_is_never_named_by_its_locator`, `test_the_server_owns_identity_state_and_spend` |
| R6 audit MINOR-4: exhausted root | pause/cancel `accepts_exhausted_root`, campaign's own root required | `test_an_exhausted_root_never_blocks_pause_or_cancel` |
| R6 audit MINOR-5: huge limit 503 | `budget_limit_out_of_range` 422 | `test_a_huge_budget_limit_is_refused_up_front` |
| R6 review MINOR-3 M38 | already stopped; flip-witness pin | `test_control_lost_between_the_two_judgements_stops_the_iteration` (pin) |
| R6 review MINOR-2: evidence ids | observation recorded under the id the candidate cites; child cites parent's recorded observation; F6 lineage deferred (D-DISC02-7) | `test_evidence_ids_cite_the_records_they_name` |
| R6 review MINOR-4: K02/K08/K11/K16/K17/K20/K21/K25 | tests (pins) | freshness (K02, K08), recurring (K11, K16), reservations (K17), candidate production (K25), routes (K20, K21) |
| audit MINOR-2: check draft review | review must name the object | `test_a_check_draft_review_must_admit_its_own_object` |
| audit NIT: recovery lookup | filtered to the campaign's tenant | argued (N23 below) |

Correction to the evidence log above (append-only; the earlier text stays): the M03 and M38
claims ("39 killed, 2 argued safety-equivalent") were wrong. M03 is not equivalent and is killed
by the full suite (`test_recurring_iterations.py::test_a_cancellation_mid_read_reports_every_read_and_commit`;
the first run's mutant script ran it against test_frontier_crash_safety.py alone); re-run here on
a copy of the repair head: KILLED. M38 is reachable (a live witness that changes between the two
judgements) and is now killed by the new flip-witness test. The first run's tally is 40/41 killed
by the suite, 41/41 with this round's test. The PR body and the LEDGER PHASE LOG carry the same
claim; the LEDGER is the coordinator's. The duplicate `## Evidence report` heading holding
"(pending)" and the header's `ci: pending` are superseded by this section and the coordinator's CI
record.

Probes of both reports rerun against the repair head (same scripts, no edits): review p1 (job-1
reads 2 of its 4, stops `paused`), p2 and audit P1 (`seed_locator_not_admitted`), p3 (the failed
answer records no validator; the next read revalidates `v1` exactly), p4 (cancelled, every read
reported), p5 (`authority_unknown`, iteration stopped, campaign ready), p6 (the object cites the
observation recorded under the same id), p7 (no `other.example.test` read), audit P4
(`metadata_use_not_of_object`), P7 (`budget_limit_out_of_range`). Audit P2 needs both locators
admitted on one object now; its scenario is `test_a_seed_at_another_locator_of_the_object_never_revalidates_the_first`.

Mutants (single guard, each on a `git archive` copy of the repair head, `engine.__file__` asserted
inside the copy; script /private/tmp/claude-501/s/242790496519/scratchpad/fix1/mutants.py, suites
`tests/engine/discovery tests/engine/workbench/discovery -m "not pg"`):
- the review's eight survivors K02, K08, K11, K16, K17, K20, K21, K25 and M38, M03: 10/10 killed;
- 29 mutants of this round's guards (N01-N29): 26 killed, 3 argued equivalent: N05 (the step's
  route check at depth 0 is implied by seeds on routes, `_covering` requiring a current seed on
  the entry's origin, and off-route rechecks recorded terminal at start), N23 (the recovery
  lookup's tenant filter: command ids `discovery-candidate:<entry id>` are minted by the registry,
  so no other tenant's object carries one; defence in depth), N25 (`record` idempotent by
  observation id: no durable boundary lies between the record and the pending candidate's removal,
  so a second record of one id is unreachable in process; kept for D-DISC02-1).

Deferrals: D-DISC02-7 (F6 lineage) and D-DISC02-8 (nits: register under the lock, retained links
after expiry, `after_fetch` crash campaign spend, orphan job on a lost register answer, the
disabled-kernel allowlist) opened; notes on D-DISC02-1, -3, -4, -6, D-OPS02-1, D-AMEND01-2,
D-DISC01B-12.

Verification:
- `make lint` exit 0 (ruff, format, mypy strict, wire check, tsc/eslint/prettier, review
  checker inventory/map/live).
- Full `make test` at a9c3c5ef, 2026-12-22T19:36:51Z-20:21:40Z, exit 0: Python 6284 passed
  (34:32, PostgreSQL included), review checker 356 passed, frontend unit 231 passed, headless
  Chromium 144 passed (9.0m).
- New tests fail on a copy of ef774113 with the new test files (25 failed; the rest pin guards that
  held: K08, K11, K16, K17, K20, K21, K25, M38).
- Build-memory validators: tree no violations (19 known reqindex/trace warnings); history
  `--range $(git merge-base origin/main HEAD)..HEAD` no violations.

## Repair round 2 (2026-12-22T20:44:16Z-2026-12-22T23:31:00Z; ADR-144)

Harness: claude-code/claude-opus-5-5/subagent (fresh repair worker). Branch `disc02-fix2` from
f7824964 (PR #68 head), worktree /Users/stevenvitali/Enargeia-wt/disc02. Input: the focused
re-review of repair round 1 (CHANGES REQUIRED: NEW MAJOR-A, MINOR-A, MINOR-B, MINOR-C, NITs).

| finding | repair | test (fails on f7824964 unless marked "pin") |
|---|---|---|
| R1 MAJOR-A, MINOR-C: the seed binding is self-attested | a locator is admitted only if both the exact catalog version of the object's latest independent triage approval (`CandidateAdmission.reviewed_version`, the approval event's `before`) and the current head record it | `test_a_locator_the_tenant_records_after_the_independent_review_admits_nothing`, `test_no_locator_is_admitted_before_an_independent_approval`, `test_a_seed_is_read_only_while_the_latest_independent_review_saw_its_locator`, routes `test_a_locator_the_author_records_after_review_admits_no_seed_over_http`, `test_triage.py::test_the_reviewed_version_is_the_head_the_latest_approval_saw` |
| R2 MINOR-A: a 304 lifts `restricted` | the exact 304 keeps every field the locator's latest observation marks `restricted` (check times renewed) until a new representation | `test_a_restriction_recorded_since_the_validated_representation_survives_its_304` |
| R3 MINOR-B: untested guards | tests | `test_a_retired_object_admits_no_seed_and_its_seed_is_never_read` (pin), `test_a_removed_seeds_due_recheck_is_never_started` (pin) |
| R4 ADR-143 immutable; ADR-128 §1 | ADR-144 §4 records the amendment of ADR-128 §1; ratification owed (D-DISC02-6 note), not marked ratified | n/a |

Before the fix: with this round's tests on a `git archive f7824964` copy (`engine.__file__`
inside the copy), 6 tests fail (the five R1 tests and the R2 test) and 188 pass, the two pins
included.

The re-review's probes against the repair code:
- The HTTP probe `probes/test_rereview_http_probe.py`, run unchanged as a temporary test file
  that was then removed: the revision (`c201_ui01_5`) returns 202, and the seed (`c201_ui05_11`)
  returns **422 `invalid_semantics`** (`seed_locator_not_admitted`). There is no campaign and no
  read.
- The library probe `r1_self_recorded_locator.py` with `world.record_locator(TARGET)`: the seed is
  refused (`seed_locator_not_admitted`). Its unchanged `world.admit_locator` now includes an
  independent approval, so a reviewer-approved locator is admitted. That is SEC01's egress
  question, D-DISC02-4.
- `r3_restricted_then_304.py`: the 304 to `v1` after the restricted answer records `title`
  `restricted`.

Mutants: single guard, each on a `git archive` copy of the code commit, with `engine.__file__`
asserted inside the copy. The script is
/private/tmp/claude-501/s/242790496519/scratchpad/fix2/mutants.py, its log is `mutants.log`
beside it, and the suites are `tests/engine/discovery tests/engine/workbench/discovery
tests/engine/admission/test_triage.py -m "not pg"`. Result: 11 mutants, 10 killed, 1 argued
equivalent.
- P01: the head-only binding (round 1). Killed.
- P02: the reviewed version only, without the head. Killed.
- P03: no approval admits. Killed.
- P04: no retired check. Killed.
- P05: a removed seed's recheck is started. Killed.
- P06: the first approval instead of the latest. Killed.
- P07: any triage decision counts. Killed.
- P08: the approval's appended version instead of the reviewed head. Killed.
- P09: no digest check in `reviewed_version`. Equivalent. The cited `before` is the catalog's own
  head ref at the approval, catalog versions are immutable, and version numbers are unique per
  record, so a version found by number always has that digest. The check is defence in depth for
  the durable desk.
- P10: no restriction overlay. Killed.
- P11: the restriction is read from the validated observation, not the latest. Killed.

Deferrals: notes on D-DISC02-6 (the exact binding, the exhausted-root amendment of ADR-128 §1
owed ratification, the absent-root edge), D-DISC02-4, D-DISC02-1, D-DISC01B-1, D-DISC02-8 (the
re-review NITs f-h, not repaired), D-OPS02-1 and D-AMEND01-2. No new row.

Verification:
- `make lint` exit 0.
- Full `make test` at f55476e9. The first run (2026-12-22T20:50:31Z-22:26:22Z) failed one test:
  `tests/engine/current_control/test_cross_scope_pg.py::test_an_injected_failure_at_each_step_refuses_writes_nothing_further_and_stays_denied[deployment_head_changed_between_scopes]`,
  with `lease_expired`, a wall-clock lease that ran out under load late in the run. This round
  changes no code under `engine/current_control` or `engine/execution`, and the file passed 21/21
  on three separate reruns. `make` stopped at that failure, so the full suite was run again.
- Second full run, 2026-12-22T22:28:20Z-23:29:54Z, exit 0: Python 6292 passed (47:47, PostgreSQL
  included), review checker 356 passed, frontend unit 231 passed, headless Chromium 144 passed
  (12.0m).
- Build-memory validators: the tree check reports no violations (19 known reqindex/trace
  warnings). The history check over `--range $(git merge-base origin/main HEAD)..HEAD` reports no
  violations.

## Repair round 3 (2026-12-22T23:40:00Z-2026-12-23T00:50:00Z; ADR-145)

Harness: claude-code/claude-opus-5-5/subagent (fresh repair worker). Branch `disc02-fix3` from
a0e57973, worktree /Users/stevenvitali/Enargeia-wt/disc02. Input: the focused re-review of repair
round 2 (READY WITH MINORS: MINOR-1, MINOR-2, NIT-1, NIT-2).

| finding | repair | test (fails on a0e57973 unless marked) |
|---|---|---|
| MINOR-1: a withdrawn or retired seed still lets the rest of its origin be read | `_covering` (engine/discovery/campaigns.py:1016-1046) asks `_admitted_locator` of every current seed on the entry's origin for every entry. The entry is read under its own seed when that seed is admitted, else under the campaign's first current seed on the origin that is admitted. A seed's own page needs its own admission. When no seed there is still admitted, the entry is kept `seed_locator_not_admitted` | `test_a_seed_no_longer_admitted_covers_no_page_of_its_origin[retired]`, `[withdrawn_by_approval]`, `[removed_from_head]` (the re-review probe's three scenarios); `test_a_page_another_admitted_seed_on_its_origin_covers_is_still_read` (the over-blocking guard; it also fails at a0e57973 because there the withdrawn own seed's review was judged) |
| MINOR-2: `test_admitted_locators_are_the_objects_metadata_refs_only` vacuous | the test triages its decoy revision and asserts that the reviewed version is that revision and that it and the head carry the decoys; `SEED_URL` stays admitted | the same test (it passes at a0e57973; it bites through mutants M1 and M2 below) |
| NIT-1: "independent approver" is any other member of the tenant | recorded, not changed: D-DISC02-6 note (4), ADR-145 §3 | n/a |
| NIT-2 | already D-DISC02-8 (f); nothing new | n/a |

Before the fix: this round's test file on a `git archive a0e57973` copy (`engine.__file__` inside
the copy) gives 4 failed, 14 passed. The four failures are the three-way test (each reads
`/dataset/permits`, `/dataset/inspections` and `/dataset/archive-permits` in the second iteration)
and the two-seed test.

The rule and why it is the narrowest that meets the contract are in ADR-145 §1. The re-review's
one-line fix would have blocked an entry that another still-admitted seed on the same origin covers.
One reading for the operator is recorded in D-DISC02-6 (5): a locator that only another seed was
withdrawn at is read as an ordinary page of a covered origin.

Mutants: single guard, on a `git archive` copy of the code commit (the round-3 test file included),
with `engine.__file__` asserted inside the copy for every mutant. The script is
/private/tmp/claude-501/s/242790496519/scratchpad/fix3/mutants.py, its log is `mutants.log` beside
it, and the suites are `tests/engine/discovery tests/engine/workbench/discovery
tests/engine/admission/test_triage.py -m "not pg" -x`. Result: 13 mutants, 12 killed, 1 equivalent.
- M1 "any ref kind counts": killed by `test_admitted_locators_are_the_objects_metadata_refs_only`
  (it survived at a0e57973).
- M2 "locator anywhere on the version": killed by the same test (it survived at a0e57973).
- M3 no retired check, M4 the approval's `after`, M5 any triage event, M6 a removed seed's recheck
  started, M8 restriction read from the validated observation: each still killed.
- M7 no digest compare in `reviewed_version`: survives, equivalent (re-review §1, round 2 P09).
- M9, the round-2 `_covering` (only the seed page checked): killed by the three-way test.
- M10 no own-page clause: killed by the two-seed test.
- M11 no fallback to another admitted seed: killed by the two-seed test.
- M12 the first seed on the origin covers whether admitted or not: killed by the two-seed test.
- M13 the own seed not preferred: killed by the two-seed test.

Deferrals: notes on D-DISC02-6 (the completed covering rule; (4) the independent approver is any
other member of the tenant holding `engine.catalog.triage`; (5) the withdrawn-locator reading),
D-DISC02-1 and D-DISC01B-1 (per-step admission check), D-OPS02-1 and D-AMEND01-2. No new row.

Verification:
- Focused: `tests/engine/discovery tests/engine/workbench/discovery tests/engine/admission
  tests/engine/workbench/admission tests/engine/workbench/commands/test_exhausted_root_declaration.py
  tests/architecture` (PostgreSQL included): 649 passed.
- `make lint`: exit 0.
- Full `make test` NOT completed locally. The first run started 2026-12-22T23:54:57Z at c8c145f8.
  The coordinator stopped it (SIGINT to pytest) at 2026-12-23T00:40Z, at about 87% of the Python
  suite, inside `tests/engine/workbench/operations/test_cross_scope_operations_pg.py`, because free
  disk had fallen below the shared 12 GB line. At that point 5533 had passed and none had failed.
  I started a second run, then stopped it during collection on the coordinator's instruction, and
  it was not rerun. The frontend unit and headless Chromium suites did not run in this round.
  Full-suite evidence is deferred to CI on the pushed head.
- Build-memory validators: the tree check reports no violations (19 known reqindex/trace
  warnings). The history check over `--range $(git merge-base origin/main HEAD)..HEAD` (1fe7117a..)
  reports no violations (0 warnings).
