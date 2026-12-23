# DISC01A — catalog identity and frozen source groups

Spec: docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md (incl. the 2026-11-17 D-REPAIR01A-2 amendment and the 2026-12-22T03:34:23Z coordinator dispatch note)
Base: abec246d (OPS03 tip 559859ea + the coordinator's DISC01A dispatch commit)
Branch: disc01a-work (worktree /Users/stevenvitali/Enargeia-wt/disc01a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-ops03 while #65 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: ca89962
Started: 2026-12-22T03:36:03Z (mtime of the worktree environment `make setup` created, .venv/pyvenv.cfg; the run's first recorded action)
Closed: 2026-12-22T05:11:33Z
ci: pending (the coordinator reads CI at push)

## Deferrals read

Read the rows naming DISC01A, the catalog, review decisions and every row the dispatch note names
(the full file is ~270 KB; the context profile counts the relevant rows, 1,835 tokens; the rows
read in full: D-REPAIR01A-2, D-FUND04-2, D-OPS02-1, D-ADMIN01A1-1/-2, D-ADMIN01B-1..5,
D-FUND05-1..7, D-OPS03-1/-9). Partly closed: D-REPAIR01A-2 → PARTIAL (MET-ENGINEERED(D-DISC01A-6)).
Notes appended (DEFERRALS DISC01A section): D-OPS02-1, D-FUND04-2, D-ADMIN01A1-1, D-ADMIN01B-1,
D-ADMIN01B-3, D-ADMIN01A1-2 (status unchanged). New: D-DISC01A-1 (durable catalog store),
-2 (AC-UI staging layer), -3 (durable review book and the first registered kinds), -4 (correcting a
wrong source identity), -5 (abstention value, REC.2), -6 (handoff seams: bind_source, readiness,
stream members, selection expressions), -7 (REQ-P2-DISC-0001 relation/runtime/source/native/human/
autonomy legs), -8 (C201 catalog selections outside the production schema registry).

## Requirements

REQ-P2-DISC-0001: distinct publisher/system/catalog-entry/dataset/distribution/service/group
identities; equal titles/URLs/hashes never collapse; versioned relations with positive and negative
relation fixtures; complete capability inspection/control/history through API/admin. Met here at
the engineered and fixture layers for catalog objects and groups (relations are C201-UI02, owner
DISC05; runtime/source/native/human/autonomy legs stay at their gates: D-DISC01A-7).

## Acceptance criteria

- AC1 distinct identities across equal names, URLs and bytes (fixture-verified)
- AC2 frozen exact group membership; member policy and universe preserved; no union rights (fixture-verified)
- AC3 the sole shared review-decisions handler; typed ReviewInput → SemanticReviewDecision; independent reviewer; current kind/provider/permission checks; unlanded kinds unavailable (fixture-verified)
- AC-UI direct HTTP and mounted workbench through every display state with permission/scope/schema/digest/currentness/head/wrong-kind negatives (staging-verified)
- AC-AUTH every interpreted body in the materialized closure; missing closure blocks dispatch (engineered)
- Universal phase-gate AC (agentic)
- D-REPAIR01A-2 amendment: a protected hold on R1 blocks a catalog-identical R1′ recorded under a new id, through the sole FUND04 registry

## Plan

1. `engine.source_catalog` (layer → codec): C201 vocabulary, closed decoders, identities
   (`logical-artifact/1`), `SourceCatalog` (objects, groups, frozen manifests, source binding).
2. `engine.use_policy`: `record_source_identity` + `PolicySnapshot.same_source` +
   `SourceHold.blocks(..., identities)` (D-REPAIR01A-2), unstored like holds.
3. `engine.review_decisions` (layer → codec): `ReviewTargets`, `ReviewDecisionBook`.
4. Workbench owners `engine.workbench.source_catalog` (13 UI01/UI04 ops) and
   `engine.workbench.review_decisions` (`sem_review_decisions_create`), routes, views, runtime,
   shell purposes; nothing connected in the shipped runtime.
5. Frontend `CatalogPanel` (catalog module) and `ReviewDecisionPanel` (evaluation module); test
   server ops; browser spec; unit guard tests.
6. Layer table, module map, architecture.md; ADR-136/137/138; DEFERRALS; closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/source_catalog/test_catalog_identity.py (equal bytes ×7 kinds, ids not derived, kinds distinct, version identity, server-owned members, producer pseudonym, CAS, retirement, parents/cycles, snapshots); test_catalog_routes.py (equal submissions over HTTP); browser "equal names stay two objects" |
| AC2 | tests/engine/source_catalog/test_source_groups.py; test_catalog_routes.py (groups freeze, partial, dependents, retire, unlanded member kind); browser group test |
| AC3 | tests/engine/review_decisions/test_review_decisions.py (decision schema via the one validator, 12 ordered refusals, frozen record, obligations); test_review_decision_routes.py; browser review test |
| AC-UI | test_catalog_routes.py + test_review_decision_routes.py (503 shipped/unknown, empty, 412 stale, 409 conflict, 400/422 field pointers, 404 absent/wrong kind, 403 permission/purpose, outcome unknown + lookup, replay, pseudonymous history, paging 400/410); frontend/tests/browser/source-catalog.spec.ts (5 tests, axe) |
| AC-AUTH | tests/engine/source_catalog/test_documents.py (members/enums re-derived from the pinned C201 file; every single mutation agrees with the one validator over an extended registry) |
| D-REPAIR01A-2 | tests/engine/use_policy/test_hold_source_identity.py (both backends) |

## Progress

- b53efbee backend (domain, policy identity, owners, routes, tests); 6939ce40 frontend, browser and
  unit tests, test server ops, architecture.md; 03962d7c independent-review repairs.
- Independent review (fresh context, general-purpose subagent, diff abec246d..6939ce40): 0 blockers,
  5 major, 6 minor, 2 nits; all repaired in 03962d7c except the time-of-check note (recorded,
  ADR-138 §5, D-DISC01A-3).

## Self-review

Mechanical: `make lint` exit 0 (ruff, format, mypy strict incl. tests/support and tools, wire
generator check, tsc + ESLint, Prettier, review checker inventory/map/live PASS). Design: the
independent reviewer's findings and their repairs:

1. major: a wrong source binding could let a hold escape (a resource id bound to one source,
   final) → identities join (connected component); a wrong record only over-restricts (ADR-136 §7).
2. major: `record`/`objects`/`groups` returned live mutable state → immutable `RecordState`
   snapshots; stored documents frozen.
3. major: the decision book stored the hashed dict mutably → frozen; read through deep copies.
4. major: D-REPAIR01A-2 marked DONE with no production caller → PARTIAL, MET-ENGINEERED(D-DISC01A-6).
5. major: raw principal id in tenantless records (`producer_id`) → keyed pseudonym.
6. minor: a group accepted as a parent → refused; 7. minor: parent cycles → refused
   (`parent_cycle`); 8. minor: the UI invented a retention ref → the operator must enter it;
   9. minor: obligations lost identity → lossless rendering, recorded not resolved (ADR-138 §3);
   10. minor: time-of-check gap → documented (ADR-138 §5); 11. minor: a revised-away cursor was 400
   → 410 `expired`; 12. nit: truncated grant id → digest id; 13. nit: version diff over a partial
   page → shown only when complete.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| In scope 1: producer types/protocol, semantic validation, sole dependencies reused | engineered | fixture-verified | met | `engine/source_catalog/documents.py` (closed C201 decoders, differential oracle), codec `owner_digest`, shared command protocol, `PolicyRegistry` |
| In scope 2: handlers/operations/editor/inspector/history/error/recovery for the 14 ops | staging-verified | fixture-verified | met-engineered(D-DISC01A-2) | `engine/workbench/source_catalog/`, `engine/workbench/review_decisions/`, `frontend/src/catalog/`, route and browser tests |
| In scope 3: exact schema/URN/version/digest handling; trusted operation/purpose guards; fixtures | engineered | fixture-verified | met | purposes `source catalog`/`semantic review` (403 on another); C201 URIs; `logical-artifact/1`; refusal of inexact/wrong-schema refs |
| In scope 4: compound legs; original gates preserved | engineered | engineered | met-engineered(D-DISC01A-7) | DEFERRALS D-DISC01A-2/-7 |
| AC1 | fixture-verified | fixture-verified | met | test_catalog_identity.py, test_catalog_routes.py, browser |
| AC2 | fixture-verified | fixture-verified | met | test_source_groups.py, test_catalog_routes.py, browser |
| AC3 | fixture-verified | fixture-verified | met | test_review_decisions.py, test_review_decision_routes.py, browser |
| AC-UI | staging-verified | fixture-verified (direct HTTP + headless Chromium, injected providers) | met-engineered(D-DISC01A-2) | route tests; source-catalog.spec.ts |
| AC-AUTH | engineered | engineered | met | test_documents.py; reference-only links (retention, evidence) render identity only; unresolvable members/parents and unlanded kinds refused |
| Universal AC | agentic | agentic | met (CI pending at push) | this ledger, ADR-136..138, DEFERRALS, LEDGER entry; BUILD_INDEX is the coordinator's |
| D-REPAIR01A-2 | fixture-verified | fixture-verified | met-engineered(D-DISC01A-6) | test_hold_source_identity.py |
| interface policy-current | — | — | met (n/a here) | no source data act here; catalog metadata acts pass `current_scope` (policy epoch, permits); per-use F1 evaluation is the admission owner's (D-DISC01A-6) |
| interface job-control | — | — | met (n/a here) | commands are synchronous owner transactions (`job_id: null`); no durable job needed |
| Out of scope (no source/held/paid/accounts/publication; no other producer's writer/job/policy) | — | — | met | no network, no grant, no table write; only the policy registry gained one restrict-only write |
| Layout/naming (B45) | — | — | met | layers `source_catalog`, `review_decisions` in the dependency table, module map and architecture.md; names by responsibility; `make lint` live PASS |
| No grant (F-018) | — | — | met | no grant, role or policy added |

## Evidence log

- `make lint`: exit 0 (2026-12-22, after 6939ce40 and again after 03962d7c).
- Targeted: tests/engine/source_catalog, review_decisions, workbench/source_catalog,
  use_policy/test_hold_source_identity.py, tests/architecture: 460 passed (offline), plus the 11
  PostgreSQL-backend variants of the hold tests in `make test`.
- Browser: frontend/tests/browser/source-catalog.spec.ts 5/5 passed; `--repeat-each=2`: 9/10, one
  timing failure under host load average ~108 (the group detail rendered after the 5 s expect
  timeout; the failure snapshot shows the expected state) — reported, not hidden.
- Frontend unit: 227 passed (adds tests/unit/api/catalog.test.ts).
- Fail-before: the new tests cannot import `engine.source_catalog` on the base (collection error);
  the decisive behavioural evidence is the mutants below.
- Mutants on isolated copies of 03962d7c (`git archive`, PYTHONPATH=<copy>, engine.__file__ inside
  the copy): 19/19 killed (hold ignores source identity; union authority accepted; revision without
  head CAS; unlanded member kind accepted; superseded member reads current; self review allowed;
  changed candidate accepted; identity ignores the record id; duplicate identity pair accepted;
  joining not transitive; producer is the principal; parent cycle accepted; decision not frozen;
  group accepted as parent; create sets any readiness; control target schema unchecked; kind
  permission unchecked; decoder accepts extra members; retirement without basis).
- Full `make test` on 03962d7c (2026-12-22T04:23:20Z to 05:11:04Z, PostgreSQL via the Docker harness, never skipped): exit 0; Python 5937 passed, 0 skipped (37 min); review checker 356 passed; frontend unit 227 passed; headless Chromium 138 passed (9.1 min), including source-catalog.spec.ts 5/5.

## Evidence report

DISC01A delivers catalog identity (AC1), frozen source groups (AC2), the sole shared review-decision
handler (AC3) and their HTTP/workbench surfaces (AC-UI at the fixture layer; staging owed,
D-DISC01A-2), plus holds that follow every recording the catalog identifies as one source
(D-REPAIR01A-2, MET-ENGINEERED until the admission owner binds in production). Layer:
fixture-verified. No grant, source act or human evidence.

## Repair round 1

Branch: disc01a-fix1 (worktree /Users/stevenvitali/Enargeia-wt/disc01a) from 4880c510 (the pushed
tip of stevenvitali/enargeia-v09-disc01a, draft PR #66). Harness: claude-code/claude-opus-5-5/subagent.
Inputs: the independent review (READY WITH MINORS: m1-m7, 4 nits) and the adversarial audit
(MAJOR-1, m1-m4, 3 nits) of abec246d..4880c510; ADR-133 §5 with D-OPS03-10; ADR-136..138;
D-DISC01A-*, D-REPAIR01A-2, D-OPS03-9. Decision record: ADR-139 (corrects ADR-136..138).

| Item | Finding | Verdict | Repair and evidence |
|---|---|---|---|
| R1 | audit MAJOR-1: any tenant changes another tenant's records; provenance and group ids disclosed | confirmed (probe: B's revise and retire 202 on base) | records keep the creating tenant; changes only by it (403 `record_of_another_tenant`; shared 403 `platform_scope_required`; tenantless invocation 403); groups own-tenant only (404 otherwise); other tenants read objects with provenance withheld, actions blocked, no foreign group links. tests/engine/source_catalog/test_tenant_scope.py, tests/engine/workbench/source_catalog/test_catalog_tenant_scope.py |
| R2 | review m2 / audit m1: event basis aliased | confirmed | basis frozen on record; test_immutable_history.py |
| R3 | audit m2: producer links across tenants | confirmed | stored producer scoped to the record's tenant; other readers get a reader-tenant pseudonym (ADR-124 §6 pattern); test_tenant_scope.py, test_catalog_tenant_scope.py |
| R4 | review m3: resolver under the lock deadlocks | confirmed (base: thread still alive after 5 s) | resolvers called outside the lock; resolve re-checks the head; test_member_resolvers.py |
| R5 | review m4: unchecked ArtifactRefs recorded | confirmed (base records NOT-HEX and open members) | exact subject/evidence naming (503 `review_target_invalid`) and the one schema validator before append (503 `decision_schema_invalid`); edge `review_decisions -> schemas`; test_review_target_answers.py |
| R6 | audit m4: no roles, repeated decisions, untenanted reads | confirmed | `evidence(..., role)`; one decision per reviewer and candidate version (409); `decisions(realm, tenant_id)` |
| R7 | review m5, m6: wrong module; invented epoch | confirmed | panel in `meaning`; epoch entered, partial identity disables; browser spec |
| R8 | review m1: object members vs stream versions | recorded | ADR-139 §8; D-DISC01A-9 (DISC03A, DISC01B, DISC03B, REC.2) |
| R9 | review m7, audit m3: deferral gaps | recorded | DEFERRALS section (D-OPS03-9, D-REPAIR01A-2, D-DISC01A-7 annotated) |
| Nits | permission literal; cycles via non-head versions; D-DISC01A-6 owner; route-test location | fixed / recorded | `review_permission()`; `_ancestors` over every version; owner ADMIN02 noted; tests/engine/workbench/review_decisions/. Kept (ADR-139 §9): kind-keyed targets, the E201 read-permission write, `same_source` per-evaluation index |

Changed existing tests (flagged; call sites only, no assertion weakened): test_catalog_identity.py,
test_source_groups.py, test_hold_source_identity.py (`tenant_id=`); test_review_decisions.py
(`decisions(realm, tenant)`); the review-route tests moved to tests/engine/workbench/review_decisions/
(fixture `review_world`, reading both signed-in tenants' decisions); source-catalog.spec.ts drives the
review form at `/workbench/meaning`.

### Repair evidence

- Fail-before (copy of 4880c510 with the new tests and test support): 56 of 60 fail; the 4 passing
  are moved pre-existing route tests. The HTTP tests fail behaviourally (B's revise answered 202,
  B reads A's provenance and groups, one producer for every tenant, the tenantless invocation
  accepted); the library tests fail first on the new `tenant_id=` keyword, so variants without it
  were run too: 5/5 (basis changed by the caller; cycle accepted; deadlock) and 14/14 review tests
  (DID NOT RAISE, roles `?`, repeated decision recorded) fail behaviourally.
- Mutants on `git archive` copies of f4e9f758 (PYTHONDONTWRITEBYTECODE=1, PYTHONPATH=<copy>, run
  inside the copy, engine.__file__ asserted inside it): 22/22 Python removal mutants killed (tenant
  check, platform code, redaction, target head, handler visibility, group and dependents filters,
  tenantless guard, blocked actions, history evidence, basis freeze, producer scope, reader
  pseudonym, resolver under lock, head re-check, subject naming, evidence naming, schema
  validation, roles, dedupe, tenant filter, cycle via earlier versions) and 3/3 frontend mutants
  killed by the Chromium spec (invented epoch, partial identity enabled, panel back in evaluation).
- Audit probes re-run on a copy of f4e9f758 (lib/review probes given the new keyword and a
  well-formed authority): cross-tenant revise/retire now 403/403 with A unchanged; snapshot basis
  assignment raises TypeError; the P@2→X@1 cycle is refused (`parent_cycle`); the repeated approval
  is refused (`decision_already_recorded`); the producer probe still sees one value on two of A's
  records from tenant B (by design: B's own stable reader pseudonym, ADR-139 §3; differs per tenant);
  surrogate 400, big body 400 and superseded-member probes unchanged (controls held).
- `make lint` exit 0 (ruff, format, mypy strict, wire check, tsc/eslint, prettier, review checker
  inventory/map/live PASS).
- Explicit suites: tests/engine/source_catalog, review_decisions, workbench/source_catalog,
  workbench/review_decisions, use_policy (both backends, PostgreSQL via Docker), architecture,
  workbench/commands: 1437 passed. Frontend unit 227 passed. Chromium: source-catalog.spec.ts 6/6;
  command-recovery, ontology-registry and layout-accessibility specs 25/25 (the meaning module now
  also mounts the review panel).
- Full `make test` on f4e9f758 + docs (2026-12-22T06:01:43Z to 06:43:06Z, PostgreSQL via the Docker
  harness, never skipped): exit 0; Python 5987 passed (30 min); review checker 356 passed; frontend
  unit 227 passed; headless Chromium 139 passed (9.9 min).
- Build-memory validator: history `--range 4880c510..HEAD` no violations; tree no violations
  (19 pre-existing reqindex warnings, none naming a file of this round).
