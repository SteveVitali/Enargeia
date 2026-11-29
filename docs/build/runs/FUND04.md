# Run ledger — FUND04 Exact intended-use authority and policy evaluation

- **Spec:** `docs/tickets/110_FUND04__exact-intended-use-authority-and-policy-evaluation.md`
- **Base:** `stevenvitali/enargeia-v09-fund03` @ `27a8b2972fe31ac2e90bbd440b22c70432b450a2`
- **Branch:** `stevenvitali/enargeia-v09-fund04`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-16T22:49:39Z
- **Closed:** 2026-11-16T23:48:18Z
- **ci:** pass #8@598c859 (check 43981796828) · stack: #8 is the only open stack PR; ancestors #7 #6 #5 #4 #3 are MERGED with check pass (read 2026-11-16T23:47:23Z via ci-boundary.sh --pr 8 --stack; the --ledger form found no PR before the closeout records existed)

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
| AC1 all contributing inputs incl. selection/join/inference; no output whitelist erases restrictions; unknown unrelated dimensions do not block | engineered + fixture | fixture-verified | met |
| AC2 absent authority → F3 PolicyGateFailure, no fabricated binding/payload/count; exact F1 unversioned identity, actual F2 binding | engineered + fixture | fixture-verified | met; composed handlers after OPS01 owed (D-FUND04-4) |
| AC3 versioned delegation/rationale/expiry/history; no auto renewal/deletion; collectors cannot widen | engineered + fixture | fixture-verified | met (in-process store; durable D-FUND04-2) |
| AC4 pre-sharing classification/minimization; U01-U06 and source holds retained; Toronto history not permission | engineered + fixture | fixture-verified | met; staging surfaces D-FUND04-1 |
| AC-DISABLED | fixture | fixture-verified | met: library/test entrypoints only; shipped witness denies all |
| AC-LAYERS | agentic | agentic | met: staging/live/human legs D-FUND04-1, D-FUND04-3; readings D-FUND04-5 |
| Universal phase-gate AC | agentic | agentic | met (this ledger, ADR-009..012, D-FUND04-1..5, BUILD_INDEX, LEDGER) |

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
- Implemented `engine/foundation/fund04/` and `tests/engine/foundation/fund04/`; ADR-009; ADR index regenerated. Self-review before the first commit found and fixed an optional personal field bypassing U06 (contact_ok now uses the full decision check). Commit `149bf66`; first full suite 761 passed.
- Independent review (round 1, 6 major + 10 minor/nit): fixed in `f7bb2db` (ADR-010). Recheck (round 2: 7 and 14 partial, 1 new major, 4 minor/nit): fixed in `390de0d` (ADR-011). Final recheck: all closed, no security regression, 2 nits fixed in `ba72c14` (ADR-012).

## Gap table

Ticket re-read in full at gap closure (implement-spec 4.1).

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| Deliverable 1: sole F1 UseEvaluation evaluator + F6 all-input composition | engineered | fixture-verified | met | `evaluate.evaluate_use`, `rules.py`; no other evaluator in engine (rg) |
| Deliverable 2: DISC01 consumer only, no second evaluator/admission widening | engineered | engineered | met | single `PolicySource`/`gate` API; registry refuses widening writes |
| Deliverable 3: upstream-bounded customer-use entitlement comparison | engineered | fixture-verified | met | `entitlement.entitlement_excess`, `record_entitlement`, `_check_entitlement`; agreement/delivery legs D-FUND04-3 |
| AC1 all inputs, selection/join/inference, no whitelist, unrelated unknown | engineered+fixture | fixture-verified | met | `test_restricted_contributing_input_denies_derived_output`, `test_every_input_is_checked_not_only_value_inputs`, `test_excluded_field_used_for_selection_taints_output`, `test_unrelated_restricted_source_does_not_contaminate`, `test_unknown_unrelated_dimension_does_not_block` |
| AC2 F3 failure, no fabrication/leakage, F1 unversioned id, F2 binding | engineered+fixture | fixture-verified | met | `test_shipped_witness_returns_policy_gate_failure`, `test_unreadable_policy_*`, `test_no_lineage_*`, `test_gate.py` (stale/forged/other-act/expired/registry), `test_exact_unversioned_identity`, `test_storage_seam_pg.py` |
| AC3 delegation/history/expiry/no renewal; collectors cannot widen | engineered+fixture | fixture-verified | met | `test_registry.py` delegation/lifecycle/versioning tests, `test_review_overdue_and_hard_expiry`, `test_delegated_agent_cannot_admit_its_own_proposed_source` |
| AC4 minimization; U01-U06/holds; Toronto not permission | engineered+fixture | fixture-verified | met | field tests in `test_evaluate.py`, `test_unresolved_use_guards_its_acts`, hold tests, `test_f1_packet_vocabularies_are_exact`, `test_historical_toronto_scope_is_not_permission` |
| Negative matrix: actor/resource/field/act/purpose/channel/entitlement/composition/deny-by-default | fixture | fixture-verified | met | `test_each_tuple_dimension_must_match_exactly` (8 params) and the named tests per row of the test matrix |
| Test obligation: F1 §8 full I2 T01-T24; composed handlers after OPS01 | fixture/staging | library-level only | deferred | D-FUND04-4 (OPS01, CAP.2) |
| REQ-POL-0001 staging + live; 0003/0004 staging; 0009 staging + human | staging/live/human | none | met-engineered(D-FUND04-1, D-FUND04-3) | rows name owner/trigger/withheld claim |
| Durable registry / persisted evaluation reference | engineered | fixture (in-process) | deferred | D-FUND04-2 (D-FUND03-4, OPS03) |
| Declared readings not canonical | — | — | deferred (operator) | D-FUND04-5; ADR-009/010/011/012 |
| Out of scope: SEM/DATA/RES, second writer/witness/registry/evaluator, source/customer activation | — | — | met (not done) | library only; no source/customer/provider act |
| Cross-cutting invariants 1, 2, 7, 8 (exact identity/schema; single writer; no authority from code; layers kept) | — | — | met for this scope | J1-pinned schemas; one registry; supplied appointments only; layers stated |
| F-013 new schema objects | — | — | n/a | FUND04 adds no SQL types/domains/tables |
| Universal: green, tests fail if removed, deferrals, ADRs, BUILD_INDEX/LEDGER, operating clauses | agentic | agentic | met | this ledger; each negative changes one baseline fact |

## Evidence log

- `make lint`: ruff check, ruff format --check, mypy --strict on `engine/`: clean (40 source files).
- Offline FUND04 suite: `uv run pytest -q tests/engine/foundation/fund04 -m "not pg"`: 158 passed.
- Full suite `make test` on `149bf66`: 761 passed (PostgreSQL 18.6, postgis/postgis:18-3.6 pinned digest; container removed at session end). Final-head run: see Evidence report.
- Storage seam (PG): J1 `g2_contract`/`j1_contract.schema_catalog` digests equal the vendored source pins; an unversioned F1.UseEvaluation row inserts (rolled back), versioned or id-mismatched rows raise CheckViolation.
- Independent review: Claude Code subagent, Claude Opus 5.5 (`claude-opus-5-5`), effort high, fresh context given the ticket, packet sources and diff only (not the author's conclusions). Round 1 at `149bf66`: 6 major (agent self-admission via delegation; lifecycle never gated; mutable sealed records; caller-supplied gate epoch; personal-field validity; non-mandatory blocked_act ignored), 10 minor/nit. Round 2 at `f7bb2db`: 13/16 fixed, 7 and 14 partial; new N1 major (refused exception write corrupted registry), N2-N5 minor/nit. Round 3 at `390de0d`: all closed, no security regression; nits A/B fixed in `ba72c14`. Residual noted by the reviewer: the gate trusts the `PolicySource` it is given (mount concern, D-FUND04-2/4).
- Not run: staging, live, human, browser or deployed-role checks (no environment; D-FUND04-1).

## Evidence report

Per-AC table above (all fixture-verified, owed layers deferred with named rows). Gap analysis
closed one self-found gap (U06 personal field) and 23 reviewer findings. No canonical byte or SQL
changed; no new dependency; no schema object added (F-013 n/a). Relies on, without deciding:
D-FUND03-4 (no tenantless writer path → in-process registry); not on D-FUND02.1-2, the
transactional rollback reading or the SourceRecordHandleV2 derivation. Final code head `ba72c14`: `make test` 782 passed (PostgreSQL 18.6), `make lint`
clean. CI: recorded in the header after push.

## 2026-11-28T21:24:16Z — dated note (REPAIR01A, ADR-108)

The E1 evaluation (branch `stevenvitali/enargeia-v09-eval-e1`, commit `090d283`) contradicted two
claims of this ledger. (1) AC4's "protected holds cannot be released": a hold bound one resource
version, so recording a new version of the same resource id routed around it (E1-01-001; claim
E1-01-007). (2) The universal-AC coverage claim ("every new behaviour has a test that fails if it
is removed"): seven mutants survived in round 1 (E1-01-006), and the evaluator's entitlement
clauses had no deciding test (E1-01-r2-002). REPAIR01A (117a) repaired both: a hold now binds every
version of each named resource id, and every decisive check the audit named has a test killed by
its single-check mutation (docs/build/runs/REPAIR01A.md#evidence). It also repaired entitlement
revocation, collector delegation, self-review, the dimension bound on entitlements, exception
resolution and the transition clock; all seven readings are provisional under B10 (D-FUND04-6).
The original text above is unchanged.
