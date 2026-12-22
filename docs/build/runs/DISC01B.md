# DISC01B — candidate triage and exact per-use admission

Spec: docs/tickets/123_DISC01B__candidate-triage-and-exact-per-use-admission.md (incl. the 2026-12-22T07:25:38Z coordinator dispatch note)
Base: cf6665de (DISC01A tip 97bef58b + the coordinator's DISC01B dispatch commit)
Branch: disc01b-work (worktree /Users/stevenvitali/Enargeia-wt/disc01b); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc01a while #66 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-22T07:27:56Z (mtime of the worktree environment's .venv/pyvenv.cfg, the run's first recorded action)
Closed: 2026-12-22T09:43:53Z
ci: pending (coordinator records at push)

## Deferrals read

The whole of docs/tickets/DEFERRALS.md (710 lines, read in four chunks). Rows this ticket owns or
meets: D-DISC01A-6 (bind_source caller and readiness transitions: DISC01B legs met, ready to flip to
PARTIAL at the next dated pass; same-day flip refused, F-005), D-REPAIR01A-2 (production caller
landed; stays PARTIAL for the DISC05 leg), D-DISC01A-9 (per-member admission now exists per
candidate; the UI04 preview display, streams and cost stay DISC03A/B). Notes on D-OPS02-1,
D-AMEND01-2, D-OPS03-10, D-FUND04-1/-4, D-ADMIN01A1-1/-2, D-ADMIN01B-1/-3/-4. New D-DISC01B-1..7.

## Requirements

- REQ-POL-0007: detect or receive material policy changes/withdrawals/expiry, preserve prior
  decisions, quarantine affected reliance, require review before resumed use without silently
  treating old terms as current (layers engineered, fixture-verified, staging-verified).
- REQ-P2-DISC-0004: per-use lifecycle with guarded discovery/sample/qualification/active/quarantine/
  suspension/retirement transitions and independent health/availability; no metadata-to-data
  admission shortcut (all layers at their gates).
- Deliverables 1-4: producer types/protocol and semantic validation reusing the sole registry,
  current control, policy and writer; the seven c201_ui06 handlers with editor/inspector/history/
  error/recovery; exact schema/version/digest handling and current operation/purpose guards; owned
  compound legs with downstream gates preserved.

## Acceptance criteria

AC1 (fixture-verified), AC2 (fixture-verified), AC-UI (staging-verified), AC-AUTH (engineered),
universal phase-gate AC.

## Plan

1. `engine.admission` library (CandidateAdmission; ADR-140 §§1-9) + `SourceCatalog.advance_readiness`.
2. `engine.workbench.admission` owner (four handlers, three reads, proposal kind read), routes, view,
   runtime slot (None), shell dataset.
3. Frontend AdmissionPanel; browser server ops; browser spec.
4. Architecture tables (layer `admission`), deferrals, ADR-140, AGENTS note.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/admission/test_independent_axes.py; test_triage.py (sample_run_required, health untouched); route `rows_not_acquired`; browser axes |
| AC2 | tests/engine/admission/test_use_review.py (actor, purpose, channel, processor, act, field, storage, time, resource, stale epoch, revoked term, control unavailable); test_activation.py (stale/withdrawn reliance) |
| AC-UI | tests/engine/workbench/admission/test_admission_routes.py (empty, success journey, history, stale 412/409, denied 403, wrong kind/inexact 404/422, tenant scope, shared 403, malformed 400, unknown 503, outcome unknown lookup, replay/conflict, paging); frontend/tests/browser/candidate-admission.spec.ts (blocked, parity, stale, denied, outcome unknown) |
| AC-AUTH | architecture dependency rules (no second evaluator/registry/codec); evaluate_use/record_transition/bind_source/body_sha256 reuse |
| REQ-POL-0007 | test_activation.py::test_a_policy_change_requires_review_before_resumed_use |

## Progress

- 88cb0325 library; 1c3546ea owner and route tests; ec1ed3ad view, server ops, ADR-140; then catalog
  seam tests, mutant-killing tests and proof logs (c9886385).

## Evidence log

- Fail-before: the new library and catalog tests on an isolated copy of base cf6665de fail at
  collection (5 errors: no `engine.admission`, no `advance_readiness`;
  docs/build/reports/DISC01B-proof/fail-before.log).
- Mutation: 28 single-guard mutants on an isolated copy of HEAD (`engine.__file__` inside the copy,
  PYTHONDONTWRITEBYTECODE=1), all killed after three tests were added for the first-run survivors
  (admissible reasons, stored-kind tenant, candidate-ref differs)
  (docs/build/reports/DISC01B-proof/mutants.log).

## Self-review

Mechanical: make lint 0 (ruff, format, mypy strict, tsc, eslint, prettier, review checker
inventory/map/live). Design pass by a fresh independent reviewer (below).

## Independent review

1. Fresh-context review of cf6665de..c9886385 (general-purpose subagent; self-reported effort
   medium; static reading, no test runs): NOT READY — 0 blocker, 8 major, 6 minor, 2 nit.
   Majors: cross-tenant ETag disclosure at the triage precondition; tenant commands writing
   shared F1 state (bindings, transitions) and a disclosing `resource_bound_elsewhere`; reject
   suspending the active use whatever proposal; multi-resource scopes passing the reasons check;
   lost commits reported as refusals and partial triage bindings; no binding of new versions
   after `rights_reviewed` and retired versions blocking; untested guards; missing deferral rows.
   Repaired in c9cb2521 and 158afd69 (ADR-140 §§3-6, 9): binding is a platform-scope act
   (`CandidateAdmission.bind`), F1 transitions need platform scope (403 `platform_scope_required`
   to tenants, D-OPS03-10), the other tenant's head counts no admission events, reject suspends
   only the proposal the activation rests on, every other scope resource must be active, unknown
   store outcomes re-raise, retired versions are skipped, independent author/evaluator/approver,
   a sealed-epoch check, exact field-policy digests, architecture.md rows, D-DISC01B-1..8, and a
   test for every guard (39/39 mutants killed).
2. Fresh-context focused re-review of c9886385..158afd69 (self-reported effort medium; static):
   READY WITH MINORS — all eight majors closed, no new blocker or major; 5 minors, 5 nits.
   Repaired in 24575eb4: `bind` writes one identity per resource id (no refusal after a write);
   a proposal an activation rests on is never revised (`proposal_activated`); the browser step
   relabelled (self-review branch); the D-DISC01B-6 row, the D-OPS03-10 note, the desk docstring,
   ADR-140 §§6, 9, architecture.md's allowed list and the AGENTS note aligned with the code.
   Two new tests fail on the pre-fix copy (fail-before.log). Not repaired (nits): the route
   Problem body names no guard (pinned in the library tests); `_bound` keyed per realm.

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| Deliverable 1: producer types/protocol, semantic validation, sole registry/control/policy/writer | engineered | engineered | met | engine/admission/; dependency rules; `evaluate_use`, `record_transition`, `bind_source`, `body_sha256` reused |
| Deliverable 2: seven handlers/reads with editor/inspector/history/error/recovery | staging-verified | fixture-verified | met-engineered(D-DISC01B-2) | engine/workbench/admission/; AdmissionPanel; route and browser tests |
| Deliverable 3: exact schema/URN/version/digest, current operation/purpose guards; known-kind dispatch stays ADMIN01 | engineered | engineered | met | closed decoders (FieldReader, F1 UseScope validator), purpose `candidate admission`, `with_kind` for the read only |
| Deliverable 4: owned compound legs; downstream gates preserved | per leg | fixture | met-engineered(D-DISC01B-4) | D-DISC01B-4 (staging suspend/resume, notification, source/human legs) |
| AC1 | fixture-verified | fixture-verified | met | test_independent_axes.py, test_triage.py, route `rows_not_acquired` |
| AC2 | fixture-verified | fixture-verified | met | test_use_review.py, test_activation.py |
| AC-UI | staging-verified | fixture-verified | met-engineered(D-DISC01B-2) | test_admission_routes.py, candidate-admission.spec.ts; mounted activation refused by platform scope (D-OPS03-10), positive activation at the library's platform caller |
| AC-AUTH | engineered | engineered | met | no second validator/evaluator/registry/codec; F1 refs by exact digest; unknown kinds 503 via ADMIN01 |
| REQ-POL-0007 | engineered, fixture-verified, staging-verified | fixture-verified | met-engineered(D-DISC01B-4) | test_activation.py::test_a_policy_change_requires_review_before_resumed_use |
| REQ-P2-DISC-0004 | per gate | engineered/fixture | met-engineered(D-DISC01B-4) | F1 lifecycle through the registry; readiness seam; no metadata-to-data shortcut |
| Out of scope respected (no source, held data, paid call, other producers' writers, SEM05/PROOF04 passes) | — | — | met | no network, no new writer of F1 records beyond the registry API, no grant |
| Cross-cutting: tenant scope / no disclosure | engineered | fixture-verified | met | test_admission_routes.py (outsider reads, head privacy, 403s), library tenant tests |
| Cross-cutting: no grant/role/policy (F-018) | — | — | met | no SQL, no grant |
| B45 layout: responsibility names, layer table, module map, review checker | — | — | met | `engine.admission`, `engine.workbench.admission`; check_review.py live PASS; architecture.md |
| Operating rules (clock, CI, status, tests, harness, history, deferrals, reporting) | — | — | met | dates from `date -u`; ci pending (coordinator); layers stated; no living-record pins; appended records only |
- make lint: exit 0 (ruff, format, mypy strict, tsc, eslint, prettier, review checker).
- Full `make test` on c158afd69+docs: exit 0 (Python 6060 passed, review checker 356, frontend unit
  227, Chromium 142; 2026-12-22T08:15:08Z-08:52:56Z).
- Full `make test` on the final code 24575eb4: exit 0 (Python 6062 passed, 0 skipped, review
  checker 356, frontend unit 227 pass 0 fail, Chromium 142 passed; 2026-12-22T08:54:20Z-09:43:33Z).
- Browser spec candidate-admission.spec.ts: 3/3 (blocked state; axes parity through triage, use
  review, proposal and a refused activation; stale 412, denied, outcome unknown with lookup).
- No grant, role, policy, network fetch, source, held data or paid call. Docker PostgreSQL
  containers created by the harness only.

## Evidence report

AC1 met (fixture-verified); AC2 met (fixture-verified); AC-UI met-engineered(D-DISC01B-2) at the
fixture layer (mounted activation is refused by platform scope until D-OPS03-10; positive
activation at the library's platform caller); AC-AUTH met (engineered); REQ-POL-0007 and
REQ-P2-DISC-0004 met-engineered(D-DISC01B-4). Deviations and readings: ADR-140 (D-DISC01B-6).
Existing assertions changed: none; shared test support extended (`World(appointments)`, the
fixture provider's admission purpose, `CatalogProvider` subclass `AdmissionProvider`).
ci: pending (coordinator records at push).

## Repair round 1

Branch `disc01b-fix1` from ee7c68b3 (fresh worker; ADR-141). Inputs: the independent review
(CHANGES REQUIRED: MAJOR-1..3, MINOR-1..5, nits) and the adversarial audit (MAJOR-1, MINOR-2..7,
NIT-8). Each finding was verified on a copy of ee7c68b3 before repair. Correction to "Independent
review" item 1 above: "a test for every guard (39/39 mutants killed)" was not true at ee7c68b3; the
reviewer's mutant set left eleven survivors (X1-X7, X11, X13, X14 and others), now pinned.

| Item | Verdict | Evidence |
|---|---|---|
| R1 per-use activation (audit MAJOR-1) | repaired in the sole evaluator (ADR-141 §1); limitation D-DISC01B-9 | tests/engine/use_policy/test_activated_use.py (both backends), tests/engine/admission/test_per_use_activation.py; audit P1, P9 now refused |
| R2 repair-only resumption (review MAJOR-1) | repaired (ADR-141 §2) | test_resumption_repair.py; review P5 `repair_required`; ADR-140 §§6-7 corrected |
| R3 retired candidate (review MAJOR-2) | repaired; suspension kept | test_retired_candidate.py, test_admission_projection.py; review P4 `candidate_retired` |
| R4 every element / whole guards (review MAJOR-3, coordinator mutant) | pinned | test_every_element.py, test_activation_integrity.py; mutants below |
| R5 activation integrity (audit MINOR-2..7) | repaired; governing-set equality argued (ADR-141 §5) | test_activation_integrity.py; audit P2, P3, P5, P6, P10 refused |
| R6 review minors and nits | repaired or recorded (D-DISC01B-10, -11; D-DISC01B-2 note) | test_activation_integrity.py, test_admission_projection.py |

- Fail-before (copy of ee7c68b3 with the new tests and support): 27 of the new tests fail (22
  desk/projection, 5 FUND04 in process); 12 pass, by design: eleven guard pins (the nine
  every-element tests, the unqualified-stage and expired-decision tests: the code was correct,
  the tests kill mutants X1-X7, X11, X14, X15, X17) and the retired candidate's suspension.
- Mutants (isolated `git archive` copies, `PYTHONPATH` = copy, engine.__file__ inside the copy;
  scratch mut2.py, mut2.log, mut2b.log): the reviewer's X1-X7, X9, X11-X17, X19, X20 and 26 new
  ones (N1-N6, N8-N27: evaluator rule, snapshot map, empty projection, epoch CAS, repair, retired,
  purpose class, independence, realm key, lost outcome, hold, placeholder, cap, atomic bind,
  read-only map, propose oracle, projection actions and links) all killed. Equivalent, kept
  (ADR-141 §4): X10 (`sealed`), X18 (decision names the resource).
- Probes re-run on a copy of the tip: audit P1 (S2 deny `lifecycle_not_admitted`), P2
  (`decision_not_relied_on`), P3 (`evaluation_not_admissible`), P5 (`resource_bound_elsewhere`),
  P6 (`source_held`), P9 (`repair_evidence_required`), P10 (`evaluation_stale`); P4 and P8 pass
  as before (P8 is NIT-8, kept), P7 refused as before. Review P1-P3 pass (refusals), P4
  (`candidate_retired`), P5 (`repair_required`).
- Changed existing tests (flagged, intent kept; ADR-141 Consequences):
  test_activation.py::test_a_policy_change_requires_review_before_resumed_use (resumes through a
  repair proposal), the test_activation.py and test_use_review.py fixtures (purpose-class map at
  construction), the route journey's use review (third member `evaluator`), tests/support/admission.py
  (default reviewer `evaluator`, non-zero fixture digests, `qualified_world`, `reasons`).
- Verification on the final code (code at the second repair commit, unchanged by the docs
  commits): `make lint` exit 0; explicit suites tests/engine/admission,
  tests/engine/workbench/admission, tests/engine/source_catalog, tests/engine/use_policy (both
  backends), tests/architecture: 1302 passed; full `make test` exit 0 (Python 6106 passed, review
  checker 356, frontend unit 227 pass 0 fail 0 skipped, Chromium 142 passed incl.
  candidate-admission.spec.ts 3/3; 2026-12-22T10:14Z-10:55:30Z); build-memory validator tree: no
  violations (19 warnings, none naming a file of this round), history `--range ee7c68b3..HEAD`: no
  violations.
- Deferrals: D-DISC01B-9 (one activated use per version), -10 (first-tenant lock-in), -11 (cited
  references unresolved) opened; notes on D-DISC01B-1, -2 (needs D-OPS03-10), -3, -6, D-FUND04-6,
  D-OPS03-10. ADR-141 corrects ADR-140 §§6-7. LEDGER and BUILD_INDEX untouched (coordinator).
- Coordinator mutants on 25cf041f (sharing channels exempt from the per-use rule; `any`→`all` in the repair's old-decision check) survived; pinned by test_activated_use.py::test_a_sharing_use_of_an_active_version_needs_its_own_activation (both backends) and test_resumption_repair.py::test_a_repair_relies_on_no_decision_of_the_paused_activation, each failing under its mutant on a `git archive` copy (engine.__file__ in the copy) and passing on the tip; use_policy + admission + workbench/admission 881 passed; `make lint` exit 0.
- ci: pending (coordinator records at push).
