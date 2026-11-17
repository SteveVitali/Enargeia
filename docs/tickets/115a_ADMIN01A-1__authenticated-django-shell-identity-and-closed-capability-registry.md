# ADMIN01A-1 — Authenticated Django shell, identity binding and closed capability registry

> Split half 1 of ADMIN01A (row 115), authored 2026-11-17 under the operator ruling "Okay we can split at the seam." and the root's pre-identified seam (2026-11-17T17:52:29Z root note: "split at the seam ADMIN01A shell/identity | common component library"). The ADMIN01A packet and the row-115 contract, including its appended root integration notes, remain the normative source for both halves; this file is the executing contract for the shell/identity/registry half only. No implementation or runtime proof has been performed.

- **Sequence:** 115a · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01 (ADMIN01A's final dependency set per the B22 root note, inherited unchanged)
- **Run:** `implement-spec spec=docs/tickets/115a_ADMIN01A-1__authenticated-django-shell-identity-and-closed-capability-registry.md`
- **Gate status:** engineered work only; actual source/human/runtime/claim gates remain separately owed
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200; plan-method estimate ≈123,900 (48.4% of 256k): above the 115,200 screen, at the strict 128,000 boundary — see `## Context admission`. The parent ticket measured ~190k tokens of mandatory reads alone at preflight on this harness, so this half runs only under an explicit recorded over-ceiling acceptance (as B14 did for the parent) or on a ≥1M-context harness. Final context profile `docs/build/planning/v09/context-profiles/ADMIN01A-1.json` and actual preflight govern, not changed-line count.

> Run-time split (decompose-spec mode=extend, scoped), Round 1, 2026-11-17. Sibling half: `115b_ADMIN01A-2__node-react-toolchain-and-accessible-common-component-library.md` (row 115b), which forks from this ticket's landed branch and consumes its mounted registry/API. See the manifest `## Plan extensions` and the `docs/build/runs/ADMIN01A.md` "Split contracts authored" appendix.

## Goal
Deliver the server half of the engineering/admin workbench: one same-origin Django bootstrap shell bound to FUND03's in-process identity authority, plus the exact closed capability registry that mounts all 478 declared engine operation routes and answers every not-yet-supported operation with a typed `dependency_unavailable`/503 Problem. The registry retains every declared capability — including entries whose owners have not landed — so the capability denominator never shrinks. It does NOT complete any of the 478 operations; producer handlers remain their sole owners. The React tree and common component library are ADMIN01A-2 (115b).

## Load (read these — do not re-read others)

- Complete final mandatory input files: `docs/build/planning/v09/packets/ADMIN01A/normative.json`, `docs/build/planning/v09/packets/ADMIN01A/prose.md`, `docs/build/planning/v09/packets/ADMIN01A/requirements.json`, `docs/build/planning/v09/packets/ADMIN01A/requirements-owner.json`. Read all normative values in full. Also follow the current common read contract in docs/build/planning/v09/worker-context.md; audit metadata never substitutes for a normative body.
- Read in full the parent contract `docs/tickets/115_ADMIN01A__authenticated-shell-capability-registration-and-accessible-common-inspection.md`, including both appended root integration notes; where this contract and that file differ, this contract governs the 115a half and that file remains the normative source both halves cite.
- `normative.json` is lossless factoring. Every root and every node is normative and must be read; `$packet_value` and `$packet_object` are documentary indirection only; every dictionary base and explicit override is required reading. `provenance.json` is non-normative mechanical reconstruction metadata, not omitted implementation instructions.
- **Normative roots this half owns for implementation** (all 11 roots still read in full; these are the ones it must emit): root 0 `/$defs/Operation` (status schema), root 1 `/$defs/Problem` (`type: urn:enargeia:engine:error`, 14 closed codes, status 400–599), root 2 `/$defs/Ref` union, root 3 `/$defs/ActionAvailability` (`state` ∈ available/disabled/blocked/unsupported; `precondition_operation_id` may only be `e201_precondition_read` or null), root 4 `/authorization_negative_cases` (3 oracles: author-cannot-lock, evaluator-self-review, revoked-suspend), root 5 `/capability_discovery_examples` (ARCH-C19 `e201_result_read`, ARCH-C20 `e201_delivery_read`, `state: available`), root 6 `/$defs/Progress`, roots 7–8 `/$defs/VersionedRef`/`UnversionedRef`, roots 9–10 the two full capability descriptors `ARCH-C01` and `E201-OPS` (operations arrays carry method/route/permission/effect_owner).
- **Pinned sources (committed bytes, verified by the stopped worker 2026-11-17):** `docs/design/engine-phase2/E201-contracts.json` SHA-256 `2ec338fc…`, `E201-capabilities.json` SHA-256 `e905a747…`, `E201-journeys.json` SHA-256 `e17fa9eb…`. Pin committed bytes (`source_sha256`), not `effective_sha256`. `E201-capabilities.json` carries 84 capability entries, 478 unique operation ids, 478 unique (method, route) pairs (284 GET, 194 POST), six module values (`catalog`, `meaning`, `knowledge`, `evaluation`, `operations`, `access`) plus 14 module-`None` producer rows (ONT-*/EVAL-* `integrates` rows); `fixed_denominator_rule` and `pruned_operations` (9) are top-level and must be honored.
- `docs/tickets/00_MANIFEST.md` Cross-cutting invariants and Operating rules, current `docs/tickets/DEFERRALS.md`, current run ledger and applicable AGENTS hierarchy.
- Code reads (proposed anchors; re-confirm at build time): `engine/foundation/fund03/browser.py`, `identity.py`, `catalog.py`, `authorization.py`, `context.py`, `__init__.py` and the fund03 test conftest; `engine/foundation/fund02` canonical codec/`cjson.py` (never a second codec, digest or loader); `engine/foundation/amend01` interface surface (`require_amended_installation` — see Notes: this half writes no shared rows per B22); `engine/data/data00f0`/`data00j0` interface surfaces (registry/validator reuse); `engine/foundation/fund04/__init__.py`; `pyproject.toml`, `Makefile`, `ci.yml`.
- Re-read this complete ticket at implement-spec 4.1 (gap closure).

## In scope — deliverables

New package `engine/admin/admin01a/` and its tests (proposed anchors; re-confirm at build time). Library, Django mount and test entrypoints only; no React/Node work (115b), no producer handlers.

1. **Packet loader:** loads `normative.json` from SHA-256-pinned bytes (`b037b965c946f4a1c7c2fcb110d253b697da4604f81fd49e69fe9e9752d58359`), decoding `$packet_value`/`$packet_object` per the packet `decode_rule`; the decode convention is shared with the test decoder, never a second rule.
2. **Closed capability registry** over pinned `E201-capabilities.json` committed bytes: all 84 entries retained (not-yet-supported entries kept with blocked/unsupported disposition and their named owner), 478 operation registrations honoring `fixed_denominator_rule` and `pruned_operations` (9). Every operation whose owner has not landed is registered unavailable with a typed reason naming its owner, per the 2026-11-17T17:52:29Z root corrections: ADMIN01B (durable command receipts, operation status and lookup, command dispatch), FUND06/OPS02 (jobs and budgets), FUND05 (ontology registry), OPS03 (retention and lineage). Current control stays fail-closed (`UNAVAILABLE_UNTIL_OPS01`); positive composed proof belongs to OPS01. Before OPS01 and FUND06/OPS02 land, every mounted mutation returns a typed 503/blocked Problem; **never emit a placeholder `budget_root_id`**.
3. **Typed contract models and `problems.py`:** `Operation` (status), `Progress`, `Ref` union (`VersionedRef`|`UnversionedRef`), `ActionAvailability`, and the E201 `Problem` emitter validated against the packet `Problem` schema (closed 14-code enum, status 400–599, `type` const). These are the types 115b's generated fetch adapter consumes.
4. **Django project/settings:** `DJANGO_SECURITY_SETTINGS` with `settings_problems` empty (ADR-008 precedent); `DATABASES={}` — this half persists nothing and writes no shared rows (B22: no writer grants, no `require_amended_installation` duty unless a database consumer appears); cache-backed sessions; single-process only because the identity store is in-process.
5. **RouteTable + `BrowserSecurityMiddleware`** mounted with its `RouteTable` and `DJANGO_SECURITY_SETTINGS`: shell HTML_GETs (`/workbench`, the six module routes, `/verify`, `/recover`), preauthentication FORM_POSTs (signup/verify/login/reauthenticate/logout/recovery-request/recovery-complete), SAFE_JSON `/v1/workbench/bootstrap` plus capability reads, and all 478 engine operation routes mounted with `operation_id=None` dispatching to the typed `dependency_unavailable`/503 Problem path. Under D-FUND03-3, mount no compromise/MFA recovery and no privileged operator or deployer control.
6. **Identity mount (B22):** the Django session bound to FUND03's in-process `IdentityAuthority` — `cycle_key`/`rotate_token` on login, re-authentication and logout; `resolve()` route-to-view binding checks; logout is `IdentityAuthority.logout` plus `session.flush()`; signup and recovery `Delivery` goes to a fixture `MailSink` (no outbound mail); principals seeded only through `IdentityAuthority` flows; real wall clock. Grows D-FUND03-2 to PARTIAL with evidence (the durable store leg stays in its own window, ADMIN02).
7. **Shell HTML rendering:** the authenticated HTML shell renders only the current authenticated principal, navigation fallback, the masked CSRF meta token and session status — server rendering of the shell, never React SSR or a private ORM path for domain data (REQ-P2-ADMIN-0004 boundary). Same-origin static-asset serving under `/workbench` with path-traversal refusal; before 115b lands, the shell and navigation fallback mount with an honest empty asset manifest and no fabricated bundle.
8. **Deferral and annotation duties:** annotate D-FUND03-1 (mounted shell leg; the row stays OPEN for the HUMAN-H101 runtime verifier — browser-probe legs are shared with 115b); keep D-FUND02-1 OPEN (FUND05 owns the mounted ONT-REG leg); append the OPS01/FUND06/OPS02→PROOF04 D-row covering positive current-authority paths run only against test-injected providers and recorded `met-engineered`.
9. **ADRs** for every owned decision and deviation (e.g. the static-asset mount approach if it deviates, the single-process identity binding).

## Out of scope
- The Node/TypeScript/React toolchain, fetch client and common component library (115b). Command admission, recovery and the closed-kind dispatcher; the command/Problem adapter extension of the fetch client (ADMIN01B). Any producer operation handler, durable receipt, job, budget, ontology or retention implementation (their sole owners). Writer grants and any shared-row write (B22). No source acquisition, human study, paid call, deployment, public/commercial claim or implementation permission is granted by this planning artifact.

## Acceptance criteria
- [ ] ADMIN01A-1-AC1: Deliver the exact owned typed interface: the closed registry retains all 84 capability entries and all 478 (method, route) operation routes with `fixed_denominator_rule` and `pruned_operations` honored; every not-yet-supported entry returns a typed `dependency_unavailable`/503 or blocked Problem naming its owner and never a placeholder `budget_root_id`; the shell renders authentication/bootstrap only with no private ORM/domain path; sole-writer behavior recorded as none. *(deterministic · layer: engineered)*
- [ ] ADMIN01A-1-AC2: Run the complete selected positive/adverse semantic oracles through implemented entrypoints: the three `authorization_negative_cases` produce the expected typed 403 Problem through mounted routes; the `capability_discovery_examples` (ARCH-C19 `e201_result_read`, ARCH-C20 `e201_delivery_read`) resolve `state: available`; every mounted mutation and unsupported op returns its typed Problem; tests fail when a decisive guard/behavior is removed. Static schema acceptance alone is insufficient. *(deterministic · layer: fixture-verified)*
- [ ] ADMIN01A-1-AC3: Mounted API parity on same principal/scope/version, real service transactions and current-control adverse paths in an authorized isolated environment; positive current-authority paths run only against test-injected providers and are recorded `met-engineered(D-id)` with the OPS01/FUND06/OPS02→PROOF04 row. *(deterministic · layer: staging-verified — gated legs stay owed)*
- [ ] Actual independent-human/keyboard/assistive tasks, admitted-source and complete-readiness proof remain their named HUMAN/GATE/DEFERRALS legs; record `met-engineered(D-id)` when only that layer was reached. *(deterministic · layer: engineered)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a DEFERRALS.md row with its compensating control; ADRs written for every deviation and owned decision; BUILD_INDEX.md row and LEDGER.md advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Tests to write and run
- cross-tenant/history/count/current-revocation/CSRF/no-store/session-loss DOM bypass; login/re-authenticate/logout key-rotation and `resolve()` route-binding negatives; recovery flows against the fixture `MailSink` only.
- Registry conservation: 84 entries / 478 operation ids / 478 unique (method, route) pairs (284 GET, 194 POST) / 6 modules + 14 module-`None` producer rows; `fixed_denominator_rule`; `pruned_operations` (9); unavailable-state owner naming per the root corrections.
- `Problem`-schema conformance on every emitted error; `Operation`/`Progress`/`Ref`/`ActionAvailability` exact typed behavior and negative cases.
- The three `authorization_negative_cases` as mounted oracles; `capability_discovery_examples` positive controls.
- Static-asset path-traversal refusal; single-process identity wiring; shell compressed-byte budget (inherited 153,600-byte design target) measured on the mounted runtime — the measurement leg is gated, the serving path is engineered now.
- Integration: mounted local inspect/control/error/recovery paths with actual HEAD freshness checked; gated live/human criteria stay open, never fabricated.

## Requirement IDs to satisfy and stamp in the PR

Sole-stamped by this half:

REQ-P2-EPI-0001
REQ-P2-ADMIN-0002
REQ-P2-ONT-0008

Shared-stamped (the same id is claimed by both halves, each PR stamping its named leg; the id is not MET until both halves land and its original layers are reached — the manifest `## Requirement-ID → ticket index` dated 2026-11-17 paragraph records this rule):

- REQ-UX-0501 — this half's leg: shell compressed-byte serving budget and same-origin asset delivery.
- REQ-P2-EPI-0005 — this half's leg: every declared route, disabled control and incomplete binding explicit in the mounted registry.
- REQ-P2-ELE-0007 — this half's leg: capability coverage from declared operation to shared API, authorization and acceptance test, including absence/failure states.
- REQ-P2-ADMIN-0001 — this half's leg: the operation-level HTTP binding; no privileged CLI-only/backend-only path.
- REQ-P2-ADMIN-0004 — this half's leg: the Django shell renders authentication/bootstrap only.
- REQ-P2-ADMIN-0020 — this half's leg: mounted successful and adverse API paths (browser-side legs in 115b; actual task/a11y evidence stays gated).
- REQ-P2-ADMIN-0021 — this half's leg: land the authenticated shared shell and the resource/action registry early.

All are `admin_now_customer_later`/proposed-unratified P2 duties; this half contributes at engineered/fixture layer and HUMAN/GATE legs stay owed.

## Cross-cutting invariants
- Cited from `docs/tickets/00_MANIFEST.md § Cross-cutting invariants`; preserve the exact adopted v0.9 authority and O207→O208 effective composition, all original meanings, current per-act authority, single writers and full opportunity/accounting denominators. In particular 4 (every backend capability keeps usable shared HTTP/admin paths with honest disabled states — the registry denominator never shrinks) and 8 (engineered/fixture success is not staging, live or human evidence).

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Notes
- The ADMIN01A packet (`docs/build/planning/v09/packets/ADMIN01A/`) remains the single normative source for both halves; neither half restates the design (cite, don't copy). The two appended root integration notes on row 115 govern this half except where this contract narrows scope to the seam; the frontend-toolchain bullets in the second root note are 115b's duty, the identity-mount and blocked-mutation bullets are this half's.
- The stopped worker's decoded extraction (`docs/build/runs/ADMIN01A.md`) is reuse-grade evidence: normative root order, pinned source hashes and the 84/478/478 counts were verified against committed bytes 2026-11-17; re-verify the pins at build time rather than trusting the ledger.
- Inherited duties carried from the parent's root notes: D-FUND03-1 annotation (mounted shell leg), D-FUND03-2 → PARTIAL (session/route-binding leg only), D-FUND03-3 constraint (no compromise/MFA recovery, no privileged operator/deployer mount), D-FUND02-1 stays OPEN, the OPS01/FUND06/OPS02→PROOF04 D-row for `met-engineered` current-authority legs. The kind-P HUMAN-H105 row for mounted journeys and accessibility evidence is appended by 115b (it completes the mounted surface); this half records its shell-journey legs for that row.
- The one same-origin fetch client is 115b's; ADMIN01B extends it into the command/Problem adapter. There is one client — this half defines only the server contract it consumes.
- The worker's independent review must cover the dated root notes and corrections on the parent contract (they were not re-reviewed after writing; DEVIN_HANDOFF open duty).
- **Pre-identified further split:** none planned — the shell/identity | component-library seam is already the weakest coupling. If preflight shows this half still does not fit, STOP and escalate to the coordinator for a reviewed scoped extend (candidate seam: registry/types | Django mount/identity), never compact.

## Final ownership and dispatch record

- Sole operation handlers: none; prerequisite or integrated verification contribution. Shared capability aliases consume their current sole owner; every opaque edge retains exact identity, scope, security, currentness, head, root, failure and negative tests in the metadata contract.
- Family labels denote complete families. Dependencies and the operation-owner index identify earlier implementers; later family members remain unavailable.
- Final full-run context record: docs/build/planning/v09/context-profiles/ADMIN01A-1.json. Before authorized dispatch, preflight actual model/harness/memory/code sizes; no fit or price guarantee.

## Context admission
- Method and measurement deviation are as in the plan (`docs/build/planning/v09/CONTEXT.md`), with byte-proxy tokens (prose bytes/4.0, code/JSON bytes/3.6); the worker re-measures at preflight.
- **Plan-method total ≈123,900** at split time: fixed ≈30,500 + dependency/requirement rows ≈325 + packet companions ≈26,000 + ticket ×2 ≈5,600 + work reserves ≈28,500 (code reads 8,000 incl. the FUND03 suite; implementation/reasoning 5,000; tool output 3,000; tests 4,000; self-review 3,000; gap repairs 3,000; PR/CI/closeout 2,500) + companion reread ≈2,600 + tokenizer margin ≈5,000 + parent-contract read ≈2,000.
- Calibration: the parent ADMIN01A measured ~190k tokens at preflight on devin-cli/swe-2-high with zero implementation spent; its 92,318 plan estimate under-counted ~2×. This half drops the toolchain/component reads but keeps the FUND03/Django/identity reads that dominated the parent's peak — expect actual ≈170–230k. That is above the 128,000 strict half-window: dispatch requires the same explicit recorded exception as B14 or a ≥1M harness; preflight first, escalate rather than compact.

## Contract-review clarification — 2026-11-17 (split review, devin-cli)

(1) `route_aliases` (17 spellings in `E201-capabilities.json`) mount to the same operation dispatch as their canonical routes — same closed-registry verification, no second behavior. (2) AC2's `capability_discovery_examples` (`e201_result_read`, `e201_delivery_read`) resolve `state: available` only against **test-injected supported providers**; on the real mounted registry AC1's fail-closed rule governs (owner-named unavailable). (3) An unavailable-state `reason` names the owning ticket id, and the producer id where that differs from the ticket (e.g. `e201_ops_*` → ADMIN01B, `e201_access_*`/`e201_filters_*`/`e201_bulk_*` → ADMIN02).
