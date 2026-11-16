# Run ledger — FUND04 Exact intended-use authority and policy evaluation

- **Spec:** `docs/tickets/110_FUND04__exact-intended-use-authority-and-policy-evaluation.md`
- **Base:** `stevenvitali/enargeia-v09-fund03` @ `27a8b2972fe31ac2e90bbd440b22c70432b450a2`
- **Branch:** `stevenvitali/enargeia-v09-fund04`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-16T22:49:39Z
- **Closed:** (pending)
- **ci:** (pending)

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01).
- Later-activation and commercial skeleton rows (D-LIVE/READ/PUB/GROW/RUNTIME/MARKET) are not
  unblocked by this ticket.
- D-FUND01.1-1, D-FUND01.2-1, D-FUND02.1-1 (kind P, HUMAN-H101) stay OPEN: H101 is PENDING.
- D-FUND02.1-2 (`check_page_tokens`) is not relied on: FUND04 writes no `page_result`.
- D-FUND02-1/2 untouched: FUND04 computes no D201/D202 digest (it reuses FUND02's `NativeRef`
  and `JsonNumber` only).
- D-FUND03-1/3 untouched. D-FUND03-2 names "typed F1.UseEvaluation/F6.RetentionDisposition refs
  (FUND04/OPS03)": FUND04 now produces the typed, schema-valid, unversioned F1.UseEvaluation, but
  persistence still needs D-FUND03-4 and OPS03, so D-FUND03-2 stays OPEN (dependency recorded in
  D-FUND04-2).
- D-FUND03-4 (shared-writer/RLS gap) is relied on, not pre-decided: policy records are
  tenantless, so the registry stays in-process (D-FUND04-2). The storage-seam test writes a
  tenant-scoped row only, inside a rolled-back transaction.
- D-FUND01.1-2: verified but OPEN (F-005); `date -u +%F` checked at closeout.

## Requirements

Sole owner of REQ-POL-0001, REQ-POL-0003, REQ-POL-0004, REQ-POL-0009 (`requirements-owner.json`:
B1 original definitions; original layers 0001 engineered/fixture/staging/live, 0003 and 0004
engineered/fixture/staging, 0009 engineered/fixture/staging/human-completed with the
CUSTOMER-CLAIM-DELIVERY deferred sublegs; "all legs unperformed" before this run). Mandatory
inputs read in full: packet `contracts.json` (27 roots decoded: F1 type system, semantic
invariants, resources, field groups, unresolved uses U01-U06, use decisions M01-M16, requirement
refinements; F6 design schema, operation bridge, semantic invariants, upstream selectors,
acceptance; F2 PolicyBinding/F1UseEvaluation/F1UseScope/F1VersionRef/F1KnownValue; the four
requirement contracts), `prose.md` (F1 §§2-8, F6 §§2-6) and `requirements-owner.json`. The F3
`PolicyGateFailure` definition (named by the F6 bridge as exact) was read from
`docs/design/F3_artifacts/P01_contract.json` (J1-catalog-pinned) as an exact schema import.

Deliverables: (1) sole F1 actor/resource/field/act/purpose/channel UseEvaluation evaluator and
F6 all-input composition; (2) DISC01 is a consumer only; (3) upstream-bounded customer-use
entitlement comparison now, actual customer agreement/delivery/correction legs conditional.

## Acceptance criteria

| AC | required layer | achieved layer | status |
|---|---|---|---|
| AC1 all contributing inputs incl. selection/join/inference; no output whitelist erases restrictions; unknown unrelated dimensions do not block | engineered + fixture | fixture-verified | (gap table) |
| AC2 absent authority → F3 PolicyGateFailure, no fabricated binding/payload/count; exact F1 unversioned identity, actual F2 binding | engineered + fixture | fixture-verified | (gap table) |
| AC3 versioned delegation/rationale/expiry/history; no auto renewal/deletion; collectors cannot widen | engineered + fixture | fixture-verified | (gap table) |
| AC4 pre-sharing classification/minimization; U01-U06 and source holds retained; Toronto history not permission | engineered + fixture | fixture-verified | (gap table) |
| AC-DISABLED | fixture | fixture-verified | (gap table) |
| AC-LAYERS | agentic | agentic | (gap table) |
| Universal phase-gate AC | agentic | agentic | (gap table) |

## Plan

1. `schemas.json` + `schemas.py`: exact F1/F2/F3/F6 selector extraction (J1-catalog-pinned) and a closed validator.
2. `catalog.py`: exact enums from the schemas; declared readings (act→dimensions, U-guards, purpose classes, roles/transitions, reasons).
3. `records.py`: typed F1 views with the semantic invariants.
4. `registry.py`: append-only versioned registry (resources, lifecycle, field policies, decisions, exceptions, holds, delegations, entitlements), epoch, snapshot.
5. `rules.py` / `entitlement.py`: exact scope matching, mandatory dimensions, upstream-bounded entitlement comparison.
6. `evaluate.py`: `evaluate_use`, `gate`, `release_policy`, identities.

## Test matrix

| boundary | positive control | negatives (tests) |
|---|---|---|
| schema exactness | vendored == re-extracted; pins == J1 catalogs (SQL and live PG) | unsupported keyword, closed objects, integer/bool/number exactness, date-time, oneOf/const (`test_schemas.py`) |
| actor/act/purpose/channel/recipient/jurisdiction/nexus/processor | baseline permit | each changed alone → `no_matching_decision`; unknown KnownValue → `material_unknown` (`test_evaluate.py`) |
| resource | baseline | outside decision, unknown, quarantined, hold (and release), unrelated hold not contaminating |
| field / minimization | identity field included | unlisted optional omitted / required denies; excluded never shared; excluded used for selection taints; personal omitted without contact (and with U06) / required denies; internal-only field; excluded purpose; stale field-policy binding |
| dimensions | conditional satisfied | withheld/unknown/not_applicable mandatory; unrelated unknown does not block; condition unsatisfied/unknown/unevidenced; blocked_act; derivative mandatory for non-value roles; expiry |
| purpose class | own restricted decision | class mismatch; restricted needs contact dimension; prohibited use |
| entitlement | current entitlement | missing/other tenant/expired; never sufficient; registry refuses broader-than-upstream (act, channel, time, recipients, actor) |
| composition/order | independent rebuild permits | restricted join input denies; every role checked; conflicts → needs_review; deny dominates; incomplete lineage; open exception never grants; superseded version |
| deny-by-default / absent authority | — | empty registry; shipped witness, unreadable policy, no lineage → PolicyGateFailure; reason codes safe |
| gate | current permit binds/executes | stale epoch, restriction after evaluation, unknown epoch, missing/forged, other act, expired, real deny non-executable, retention, unknown stage (`test_gate.py`) |
| authority / lifecycle / delegation / history | full lifecycle | no appointment, wrong roles, illegal/skip/backdated/state mismatch, reviewer independence, activation decision, agent self-promotion, quarantine/resume/suspend/retire, delegation refusals, bounded/expired/revoked delegation, immutability/supersession/prospective decisions, invariants, protected hold, exception lifecycle, snapshot isolation (`test_registry.py`) |
| storage seam (PG 18.6) | unversioned F1.UseEvaluation row | versioned or id-mismatched row → CheckViolation (`test_storage_seam_pg.py`) |

## Progress

- 2026-11-16T22:49:39Z: read AGENTS, SETUP, worker-context (+ ACTIVE_WORK/EXECUTION_PROTOCOL selected sections), full DEFERRALS, manifest global rules and own rows, ledger head, ticket, packet (all three files decoded in full), F3 PolicyGateFailure schema, skill; FUND02/FUND03 modules reused (`JsonNumber`, `NativeRef`, `CurrentControl`/`UNAVAILABLE_UNTIL_OPS01`, `ReleaseRequest`).
- Implemented `engine/foundation/fund04/` and `tests/engine/foundation/fund04/`; ADR-009; ADR index regenerated.

## Gap table

(after independent review)

## Evidence log

(pending)

## Evidence report

(pending)
