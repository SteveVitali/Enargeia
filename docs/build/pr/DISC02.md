PR-Identity: DISC02

# DISC02 — finite discovery campaigns and metadata freshness (C201-UI05/UI07)

Implements docs/tickets/124_DISC02__finite-discovery-campaigns-and-metadata-freshness.md (chain row
124). Requirement ids: **REQ-P2-DISC-0002**, **REQ-P2-DISC-0003**, **REQ-P2-ADMIN-0007**.
Decisions: ADR-142.

## Summary

- `engine.discovery` (new layer `discovery -> admission, source_catalog, use_policy, execution,
  control, codec`): `DiscoveryCampaigns`, finite discovery campaigns over seeds admitted by the
  admission desk's metadata use reviews; every fetch judged again by the one evaluator; candidates
  recorded in the one catalog; the crash-safe frontier (C201 queue, caps before enqueue, fair rank
  with an exploration share, fence-guarded leases, one atomic observation + disposition + children
  commit, recurrences that carry what their parent left unexpanded); `MetadataFreshness`
  (per-field clocks, a 304 renews only the exact retained representation, never row freshness,
  typed drift events, check drafts); the kernel bridge (each iteration attempt a child job of the
  campaign's budget root; `FrontierStepHandler` for the one scheduler).
- `engine.workbench.discovery`: the C201-UI05/UI07 owner on the shared command protocol (8
  commands via `with_handler` under the purpose `source discovery`, 5 reads, the
  `MetadataCheckDraft` kind's immutable read). The shipped runtime connects nothing
  (`Runtime.discovery` is `None`): every route is a typed 503.
- `engine.workbench.commands.StoredKinds`: one authored-artifact lookup shared by several
  in-process kind owners (the admission owner's `install` takes it too).
- Mounted `DiscoveryPanel` in the catalog module; browser server ops `connect_discovery`,
  `run_discovery`.

## Design (ADR-142)

- Sole owners only: no second registry, evaluator, catalog, scheduler, budget ledger, validator
  or serializer; the closed `Campaign` decoder reuses the catalog's one C201 base reader.
- Seeds and campaigns cite metadata (`access_document`) use reviews; each act is re-evaluated at
  its time; a non-permit keeps the entry `policy_blocked`.
- Campaign documents are proposals: identity, state and spend are the server's; the campaign's own
  limits and deadline bound every reservation and step cumulatively.
- Iterations are kernel child jobs of the campaign's root (never a new root), admitted before
  anything is recorded; the handler reports every read.
- Five named crash boundaries; candidate creation idempotent by its command id; a known locator is
  the same candidate in every iteration.
- In process (D-DISC02-1); no grant, role or policy (F-018).

## Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 admitted seed + empty catalog → candidate paths; denied/unexpanded kept | fixture-verified | fixture-verified | met | tests/engine/discovery/test_candidate_production.py, test_recurring_iterations.py |
| AC2 crash at every durable boundary; no lost child or duplicate expansion | fixture-verified | fixture-verified | met | tests/engine/discovery/test_frontier_crash_safety.py (5 boundaries × 3 visits), test_recurring_iterations.py (cancel after commit) |
| AC3 304 only the exact retained representation; row freshness and missing body distinct | fixture-verified | fixture-verified | met | tests/engine/discovery/test_metadata_freshness.py |
| AC-UI HTTP + mounted, every state | staging-verified | fixture-verified | met-engineered(D-DISC02-2) | tests/engine/workbench/discovery/test_discovery_routes.py; frontend/tests/browser/discovery-campaigns.spec.ts |
| AC-AUTH resolved owned interfaces | engineered | engineered | met | dependency rules (layer `discovery`), test_iteration_jobs_pg.py (real kernel and scheduler), reuse of `evaluate_use`, `create_object`, `owner_digest`, the shared protocol |
| Universal phase-gate AC | agentic | — | see run ledger | docs/build/runs/DISC02.md |

## Deferrals

Opened D-DISC02-1..6. Notes: D-DISC01A-1 (candidate production in the in-process catalog,
idempotent by command id), D-DISC01A-8, D-ADMIN01B-4 (`StoredKinds`), D-FUND06-1 (a second job
kind handler, unmounted), D-OPS02-1, D-AMEND01-2, D-OPS03-10, D-ADMIN01A1-2, D-ADMIN01B-3.

## Verification

- `make lint` exit 0; full `make test` exit 0 at 326d7618 (Python 6253 passed, review checker
  356, frontend unit 231, headless Chromium 144; 2026-12-22T18:07:21Z-18:53:09Z).
- 41 single-guard mutants on isolated copies: 39 killed, 2 argued safety-equivalent (M03, M38).
- In-run independent review NOT READY (6 major) → repaired; focused re-review NOT READY (1 major
  regression) → repaired; confirmation READY WITH MINORS → the minor repaired with a fail-before
  test.
- Details: docs/build/runs/DISC02.md#evidence-log.

## Repair round 1 (ADR-143)

The independent review (CHANGES REQUIRED) and the adversarial audit (unsafe path latent) of
ef774113 are repaired on `disc02-fix1`:

- Reads are bound to their admission: a seed only at a locator its use review's catalog object
  records, on the campaign's routes; each step reads only on the current routes, while its seed
  is current, under the review of a current seed covering the entry's origin (narrowing default,
  D-DISC02-6 for the operator).
- Freshness is keyed by the read's locator: no 304 renews another locator's representation, no
  false drift between pages of one object, a failed answer's validator never backs a 304, a
  field-less observation is still due.
- Each attempt is bounded by its own job's frozen reservation; a pause stops a running attempt at
  its next step; a resume admits before it changes anything.
- No locator becomes a shared catalog name; campaign versions record no principal; pause and
  cancel accept the campaign's own exhausted root; huge limits are refused up front (422);
  evidence ids cite recorded observations; the M38 path and the reviewer's eight surviving
  mutants are pinned by tests. The first run's M03/M38 equivalence claim is corrected (both are
  killed).
- Deferrals: D-DISC02-7 (F6 lineage of discovered metadata), D-DISC02-8 (nits); notes on
  D-DISC02-1, -3, -4, -6.
- Verification: `make lint` exit 0; full `make test` exit 0 (Python 6284, review checker 356,
  frontend unit 231, headless Chromium 144); single-guard mutants: the review's eight survivors,
  M03 and M38 10/10 killed; this round's 29: 26 killed, 3 argued equivalent
  (docs/build/runs/DISC02.md, "Repair round 1").

## Repair round 2 (ADR-144)

The focused re-review of round 1 (CHANGES REQUIRED) is repaired on `disc02-fix2`:

- Seed locators are bound to an independent review. A seed is admitted, and read, only at a
  locator recorded on both of these:
  - the exact catalog version that the object's latest triage approval reviewed. The approver
    never created or revised the object, and the desk's `reviewed_version` names that version;
  - the object's current head.

  A locator that the tenant records later needs another approval. The re-review's HTTP probe is
  now refused (422).
- An exact 304 no longer lifts a `restricted` marking recorded since the validated
  representation.
- The retired-object guard and the removed-seed recheck guard are pinned by tests.
- ADR-144 records that discovery's exhausted-root declaration amends ADR-128 §1. Ratification is
  owed (D-DISC02-6).
- Verification: `make lint` exit 0; full `make test` exit 0 (Python 6292, review checker 356, frontend
  unit 231, headless Chromium 144); mutants 10 of 11
  killed, 1 argued equivalent (docs/build/runs/DISC02.md, "Repair round 2").

## Repair round 3 (ADR-145)

The focused re-review of round 2 (READY WITH MINORS) is repaired on `disc02-fix3`:

- A seed whose locator is no longer admitted covers no page of its origin. This applies when the
  object is retired, when a later independent approval drops the locator, or when the head drops
  it. Before, only the seed page was refused; rechecks, carried entries and children of that
  origin were still read.
  - Every entry is now read under its own seed, or else under the campaign's first current seed on
    its origin that is still admitted. A seed's own page needs its own admission.
  - An entry that another still-admitted seed on the same origin covers is still read.
- `test_admitted_locators_are_the_objects_metadata_refs_only` now triages its decoy revision, so
  only the field and kind rule refuses the decoys. The re-review's two surviving mutants are
  killed.
- Recorded for the operator (D-DISC02-6): the independent approver is any other member of the
  object's tenant who holds `engine.catalog.triage`. So two members of one tenant together can
  admit a locator, which is intended under ADR-140. A locator that only another seed was withdrawn
  at is read as an ordinary page of a covered origin.
- Verification: `make lint` exit 0; focused discovery, admission and architecture tests 649 passed; the local full `make test` was stopped by the coordinator for disk space at about 87% of the Python suite (5533 passed, 0 failed) and was not rerun, so full-suite evidence is deferred to CI on the pushed head; mutants 12 of 13 killed, 1 equivalent
  (docs/build/runs/DISC02.md, "Repair round 3").

## Coordinator verification

- **Coordinator mutants.** Each ran on a `git archive` copy, with `engine.__file__` checked inside
  the copy, and every one was killed:
  - **First run (2799f6ca):** a 304 under another validator renews; a 304 with an expired body
    renews; any evaluation result permits.
  - **Round 1 (2cc0d705):** the seed locator is unchecked; a 304 at one locator renews another's;
    the latest reservation is read instead of the frozen one.
  - **Round 2 (f03a9504):** the locator is checked on the head only; on the reviewed version only;
    the earliest approval is used; no restriction carries over a 304.
  - **Round 3 (0bf01f0b):** a seed's admission is judged by the entry's own seed; retirement is
    ignored; a seed's own page is misidentified.
- **Independent review and adversarial audit** of the first run: CHANGES REQUIRED, and an unsafe
  path that was latent only, because nothing is connected in the shipped runtime. Seeds could fetch
  any URL, including 169.254.169.254; a 304 renewed across locators; reads went uncharged; a raw
  locator was shown to other tenants. All were repaired in round 1 (ADR-143).
- **Focused re-reviews:**
  - **Of round 1: CHANGES REQUIRED.** The seed binding was self-attested; fixed in round 2
    (ADR-144).
  - **Of round 2: READY WITH MINORS.** A withdrawn seed still covered its origin; a test had become
    vacuous; fixed in round 3 (ADR-145).
  - **Of round 3: READY WITH MINORS.** The remaining minors are recorded on D-DISC02-6 and -8.
- **CI:**
  - 51142821018 on ef774113: success.
  - 51161122993 on f7824964: success, and success again as a control re-run.
  - 51198942413 and 51211607801: failed only F-046. That is a wall-clock budget in an older schema
    test, decided by the runner's speed.
  - Operator decision B72 changed that test to CPU time (ADR-146).
  - 51226025106 on f3b98505: attempt 1 failed only one browser race test, a 30 s timeout untouched by DISC02 (watch); attempt 2 succeeded (Python 6296, review checker 356, Chromium 144).
- **Ready for the operator.** These are held for you:
  - **D-DISC02-6:**
    - ratify discovery's exhausted-root pause and cancel, which amend ADR-128 §1;
    - whether any other same-tenant holder of `engine.catalog.triage` counts as the independent
      approver;
    - whether a withdrawn locator may be read as an ordinary page under another admitted seed on
      its origin.

    Withdrawing a locator never makes its page unreadable; only campaign routes exclude pages.
  - **D-DISC02-4:** no networked `MetadataSource` before SEC01's egress guard.
  - **F-018 / D-OPS02-1:** grants.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
