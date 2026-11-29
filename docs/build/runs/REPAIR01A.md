# REPAIR01A — use-policy hold, entitlement and delegation repairs, and decisive-check tests

Spec: docs/tickets/117a_REPAIR01A__fund04-hold-entitlement-delegation-repairs-and-decisive-check-tests.md (incl. the B42/B43 routing note, the 2026-11-26 F-042 codec scope note and the 2026-11-28T20:51:06Z coordinator dispatch note with the CODEORG path translation)
Base: 345fe94f (local tip of stevenvitali/enargeia-v09-repair01a = FUND06 tip + coordinator dispatch records)
Branch: repair01a-work (worktree /Users/stevenvitali/Enargeia-wt/repair01a); coordinator pushes as stevenvitali/enargeia-v09-repair01a; PR #pending → main (FUND06 #60 merged)
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (two sessions: the first worker, interrupted after commit 6e33d6b9; a fresh finishing worker from 2026-11-29T17:48:16Z)
Skills: a135161
Started: 2026-11-28T20:51:48Z (worktree creation, file birth time)
Closed: 2026-11-29T18:53:18Z
ci: pending (coordinator records at push)

## Deferrals read

DEFERRALS.md read in full at entry. Rows routed here and their disposition:
- D-CODEORG03A-1 (F-042, codec pointer index grammar; REPAIR01A dated scope note) → DONE
  (ADR-109).
- D-FUND04-6 → OPEN; the seven readings appended to the row (contract deliverable 12).
- D-FUND04-1/-3/-4, D-REPAIR01A-1 (OPS01), D-REPAIR01A-2 (DISC01A) → unchanged; this ticket does
  not close them (contract Notes). D-FUND04-2 → unchanged, two duties added by note (ADR-108).
- LEDGER F-028 (CodecError on an epoch over 4096 digits) → re-checked, unchanged, routed as new row
  D-REPAIR01A-3 (OPS03). F-030 (lone surrogates in the policy-record validator) → repaired
  (ADR-108 §8). Both OPEN FINDINGS lines are the coordinator's to resolve.
- ADR-023/024/028/086/087 revisit triggers naming REPAIR01A: answered by ADR-108 §8-§9.
- New: D-REPAIR01A-4 (open exceptions bind exact versions; a reading outside the seven, for the
  operator with D-FUND04-6).
No other OPEN row is unblocked by this ticket.

## Requirements

Owned: none. Contributes to REQ-POL-0001/0003/0004/0009 (owner FUND04) at engineered/fixture
layers. Deliverables: (1) hold binds the resource id; (2) `revoke_entitlement`, final revocation;
(3) no decision-recording delegation to a collector or unappointed actor, no delegated collector
decision; (4) each `_check_entitlement` clause decisive; (5) no self-review; (6) entitlement bounded
by mandatory dimensions; (7) exception resolution needs a later covering decision, first version
pending; (8) `t.at == now`; (9) decisive-check tests; (10) mutation record; (11) new test files;
(12) ADR + FUND04 run-ledger note + D-FUND04-6 note; (13) consumer re-check. Scope notes: F-028
re-check, F-030 decision, F-042 pointer grammar (own ADR).

## Acceptance criteria

AC1 hold scope · AC2 revocation · AC3 delegation · AC4 entitlement clauses · AC5 deliverables 5-8
· AC6 mutation record · AC7 fail-before · AC8 consumer re-check · AC9 records / no canonical diff
· AC-DISABLED · AC-LAYERS · universal phase-gate AC. (Layers: engineered and fixture-verified.)

## Plan

Code layout per architecture.md/conventions.md: changes stay in the sole owners
(`engine/use_policy/{registry,registry_records,entitlement,record_schemas}.py`,
`engine/codec/json_pointer.py`); no new module, edge or package; tests named by behaviour
(conventions rule 21) under `tests/engine/use_policy/`, plus consumer tests beside their consumers.
Order: write regression tests → run them on the base (fail-before) → repair → adjust the existing
tests that relied on removed behaviour (ADR-listed) → mutation pass on an isolated copy → review →
full suites.

## Test matrix

| AC / item | tests |
|---|---|
| AC1 (D1) | test_hold_scope.py: after/before hold, act-scoped, released unprotected, other resource, control |
| AC2 (D2) | test_entitlement_authority.py: revocation under narrowed/retired upstream, never permits after re-expansion/re-admission (both versions presented), `record_entitlement(revoked=True)` refused, re-version refused, non-operator/unappointed/unknown/non-current/already-revoked/duplicate-version refusals with epoch+history unchanged, O1 revival |
| AC3 (D3) | test_registry_write_guards.py: collector and unappointed (O5) delegations refused + their decisions refused; researcher and discovery-agent delegates keep internal decisions; narrowing role to a collector allowed; injected collector delegation records no decision |
| AC4 (D4) | test_entitlement_authority.py: one case per clause (tenant, recipients, act, channels, purpose, resources, not yet valid, expired, revoked, unrecorded, none) → exactly `no_entitlement`; control permits |
| AC5 (D5-D8) | test_registry_write_guards.py (self-review ×2, exception first version, resolution: unrecorded/unrelated resource/other purpose/other act/partial scope/earlier decision/retired/superseded/proposed/expired/covering accepted + denial lifts, transition clock and floor); test_entitlement_authority.py (dimension bound) |
| D9 | test_evaluation_decisive_checks.py (field disposition, tenant scope, unlisted selection field, omitted optional field, lifecycle sharing, unresolved channel/personal, M3 through the evaluator); test_registry_write_guards.py (agent self-promotion, qualification reviewer ×5 + dual-role actor, activation ×6) |
| F-030 | test_record_schema_json_text.py; schemas differential expects agreement |
| F-042 | tests/engine/codec/test_json_pointer_indexes.py; tests/engine/schemas/test_ref_array_indexes.py; tests/engine/synthetic/contract_cases/test_case_selector_indexes.py; frozen-oracle differential updated |
| AC6/AC7 | fail-before log; mutation record below |
| AC8 | full `make test` (Python incl. PostgreSQL, frontend unit, headless browser) |

## Progress

- 2026-11-28 (session 1): Step 0 probes reproduced every major finding on base 345fe94f
  (`P1 R1@2 under hold: permit`, `P2 revocation refused: entitlement broader than upstream`,
  `P2b after re-expansion: permit`, `r2-P1 collector decision recorded`, `P3 self-reviewed decision
  recorded`, `P8 backdated transition recorded`; probe /Users/stevenvitali/Enargeia-wt/repair01a-probe/step0.py).
  No finding had been closed by a later commit. Regression tests written, fail-before recorded,
  repairs, ADR-108/109, mutation pass 1, a first independent review (it added the current-effective
  resolution rule and D-REPAIR01A-4), commit 6e33d6b9 at 2026-11-29T17:45:19Z (git committer time).
  Session interrupted before closeout.
- 2026-11-29 (session 2, fresh worker): recovery reads; gap analysis of 6e33d6b9 against the
  contract; mutation survivors analysed (3): two killed by asserting the refusing clause's own
  message, one equivalent (below); fresh independent review of 345fe94f..HEAD (one subagent, fresh
  context): 0 major; its findings fixed in 6c3c29bf (expired resolution decision; decisive
  messages; ADR-108 §5 personal-dimension residual); fail-before and mutation passes re-run on the
  final tests; full verification; closeout.

## Gap table

Contract re-read in full at gap analysis (2026-11-29). Required layer for AC1-AC5/AC8:
engineered and fixture-verified; AC6/AC7/AC9: engineered.

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 / AC1 hold scope | eng+fixture | fixture-verified | met | `registry_records.SourceHold.blocks` (id match); test_hold_scope.py (P1 after/before hold → exactly `source_hold`, act-scoped, released unprotected stops for every version, other resource, control) |
| D2 / AC2 revocation | eng+fixture | fixture-verified | met | `registry.PolicyRegistry.revoke_entitlement`, `record_entitlement` refusals; test_entitlement_authority.py (narrowed/retired upstream, never permits after D1@3 or D9, re-version / non-operator / unappointed / unknown / non-current / re-revoke / duplicate version refused with epoch+history unchanged; O1 revival) |
| D3 / AC3 delegation | eng+fixture | fixture-verified | met | `record_delegation` collector/unappointed bars, `record_decision` delegated-collector bar; test_registry_write_guards.py (P1 r2, mallory O5, researcher and agent keep authority, narrowing role to collector allowed, injected delegation); test_registry.py agent tests unchanged and green |
| D4 / AC4 entitlement clauses | eng+fixture | fixture-verified | met | test_entitlement_authority.py `test_each_entitlement_clause_decides_alone` (8 variants) + revoked/unrecorded/none, control permits; mutants 13-23 killed |
| D5 no self-review | eng+fixture | fixture-verified | met | `record_decision`; reviewer-is-the-assessor (P3) and -recorder |
| D6 dimension bound | eng+fixture | fixture-verified | met | `entitlement._supported`; T0+30d refused, T0+10d accepted (ADR-108 §5 residual: personal dimensions) |
| D7 exception resolution | eng+fixture | fixture-verified | met | `record_exception`, `_resolution_guards`; P5 unrelated R3, Q17 first version resolved, other act/purpose/partial, earlier in epoch order, retired/superseded/proposed/expired, covering accepted + `open_exception` denial lifts; test_registry.py 333-351 unchanged and green (D1 is recorded after the exception there) |
| D8 transition clock | eng+fixture | fixture-verified | met | `record_transition` `t.at != now`; P8 refused, `at == now` accepted, floor kept; World already used the recording clock (no helper change) |
| D9 decisive checks | eng+fixture | fixture-verified | met | test_evaluation_decisive_checks.py and test_registry_write_guards.py, one test per listed check (mutants 36-57, 57 equivalent) |
| D10 / AC6 mutation record | engineered | engineered | met | Evidence log, mutation table: every check killed except one equivalent (schema minItems) |
| D11 test files | engineered | engineered | met-differently (ADR-108 §10) | behaviour-named files (conventions rule 21) instead of `test_e1_*` |
| D12 / AC9 records | engineered | engineered | met | ADR-108 (seven readings, provisional under B10/D-FUND04-6, corrects ADR-009 §4 and ADR-012 §2, test changes listed); FUND04 run-ledger dated note; D-FUND04-6 note; no diff under docs/design/, canonical spec, packets, record_schemas.json |
| D13 / AC8 consumers | fixture | fixture-verified | met | importer list and full suite (Evidence log); no consumer changed |
| F-028 note | engineered | engineered | met | `test_sealing_limits.py` unchanged and green; ADR-108 §9; D-REPAIR01A-3 (OPS03) |
| F-030 note | engineered | engineered | met | `record_schemas._json_text_problem`; test_record_schema_json_text.py; differential expects agreement (ADR-108 §8) |
| F-042 note | engineered | engineered | met | `json_pointer._ARRAY_INDEX` + length rule; codec, registry `$ref` and case-harness tests fail before; mutants 62-63 killed; ADR-109 |
| AC-DISABLED | fixture | fixture-verified | met | no mount/handler/`__main__` added under engine/use_policy (rg); `CONTROL_UNAVAILABLE` gate tests (test_gate.py) green; test_library_entry_points.py green |
| AC-LAYERS | agentic | engineered/fixture | met | D-FUND04-1/-3/-4 stay OPEN; DEFERRALS note says no source, appointment, runtime or human evidence |
| Out of scope | — | — | met | gate signature unchanged (D-REPAIR01A-1), no re-identification (D-REPAIR01A-2), no durable registry, no new reason code, no canonical file |
| Layout (B45) | — | — | met | changes inside the sole owners `engine/use_policy`, `engine/codec`; no new module or edge; check_review.py inventory/map/live PASS; tests/architecture green |
| Universal AC | agentic | — | met | see Evidence report (dates from `date -u`, protected records appended, harness in header) |

## Evidence log

### Step 0 and fail-before (AC7)

Base copy: `git archive 345fe94f engine tests pyproject.toml` into
/Users/stevenvitali/Enargeia-wt/repair01a-base, the new test files copied over it, run from inside
the copy (`import identity: /Users/stevenvitali/Enargeia-wt/repair01a-base/engine/__init__.py`;
script /Users/stevenvitali/Enargeia-wt/repair01a-failbefore.sh). Final run 2026-11-29 over the final
tests: **65 failed, 86 passed** (log /Users/stevenvitali/Enargeia-wt/repair01a-failbefore-final2.log).
Failing on base: every regression test of D1 (4), D2 (16), D3 (3), D5 (2), D6 (1), D7 (10:
first version pending, unrelated resource, other purpose, other act, partial scope, earlier in
registry order, retired, superseded, proposed, expired), D8 (1), F-030 (6) and F-042 (22,
including the registry `$ref` and case-harness consumer tests). Passing on base, as expected:
the controls (accepted/permitted cases, O1 revival, discovery-agent and researcher delegates,
narrowing delegation), D4 and D9 (existing checks, shown decisive by the mutation record) and the
resolution-by-a-recorded-decision case (the base already checked that).

### Mutation record (AC6, deliverable 10)

Runner /Users/stevenvitali/Enargeia-wt/repair01a-mut-run.py: copies `engine/` and `tests/` of the
worktree to /Users/stevenvitali/Enargeia-wt/repair01a-mut/copy, verifies
`import identity: /Users/stevenvitali/Enargeia-wt/repair01a-mut/copy/engine/__init__.py`, runs the
new test files intact (151 passed), then applies each mutation alone (clause removed or its
condition replaced by `False`, or the old rule restored) and reruns them. Final pass 2026-11-29 at
6c3c29bf: **65/66 killed, 1 equivalent** (results
/Users/stevenvitali/Enargeia-wt/repair01a-mut/results.json, log run-final.log). Pass 1 (session 1,
before the review fixes: 58/62) is kept as results-pass1.json; its survivors were #5 and #49
(refused by a later generic check with the same exception class: now killed by matching the
refusing clause's own message) and #57 (equivalent, below). The independent reviewer separately
applied 21 single-check mutants on its own scratch copy: all killed.

| # | deliverable | check (file) | mutation | result / killing test |
|---|---|---|---|---|
| 1 | 1 | hold binds the resource id (`registry_records.py`) | `named = any(held.id == resource.id for held in self.resources)` → `named = resource in self.resources` | KILLED `use_policy/test_hold_scope.py::test_a_hold_blocks_a_version_recorded_after_it` |
| 2 | 1 | hold acts scope (`registry_records.py`) | `and (not self.acts or act in self.acts)` → `and True` | KILLED `use_policy/test_hold_scope.py::test_an_act_scoped_hold_blocks_only_its_acts[another-act]` |
| 3 | 1 | hold release ends it (`registry_records.py`) | `(self.released_at is None or now < self.released_at)` → `True` | KILLED `use_policy/test_hold_scope.py::test_a_released_unprotected_hold_stops_blocking_every_version` |
| 4 | 2 | revoke: operator authority (`registry.py`) | `self._authority(actor, frozenset({"accountable_operator"}), now, deleg` → `current = self._s.entitlements.get` | KILLED `use_policy/test_entitlement_authority.py::test_revocation_refusals_leave_no_state[not-an-operator]` |
| 5 | 2 | revoke: current version only (`registry.py`) | `if current is None or current.ref != ref: raise HistoryError("revoke t` → `if current is None: raise HistoryError("revoke the` | KILLED `use_policy/test_entitlement_authority.py::test_only_the_current_version_is_revoked` |
| 6 | 2 | revoke: already revoked (`registry.py`) | `if current.revoked: raise` → `if False: raise` | KILLED `use_policy/test_entitlement_authority.py::test_only_the_current_version_is_revoked` |
| 7 | 2 | revoke: new immutable version (`registry.py`) | `self._version(revoked.ref, ref, self._s.current_entitlement, self._s.e` → `(removed)` | KILLED `use_policy/test_entitlement_authority.py::test_a_revocation_version_is_never_recorded_twice` |
| 8 | 2 | record_entitlement refuses revoked=True (`registry.py`) | `if e.revoked: raise` → `if False: raise` | KILLED `use_policy/test_entitlement_authority.py::test_record_entitlement_refuses_a_revoked_version` |
| 9 | 2 | record_entitlement: revocation final (`registry.py`) | `if any(x.revoked for r, x in self._s.entitlements.items() if r.id == e` → `if False:` | KILLED `use_policy/test_entitlement_authority.py::test_a_revoked_entitlement_is_never_re_versioned` |
| 10 | 3 | no decision-role delegation to a collector (`registry.py`) | `if "collector" in held:` → `if False:` | KILLED `use_policy/test_registry_write_guards.py::test_a_decision_role_is_never_delegated_to_a_collector_or_unappointed_actor[collector]` |
| 11 | 3 | no decision-role delegation to an unappointed delegate (`registry.py`) | `if not held:` → `if False:` | KILLED `use_policy/test_registry_write_guards.py::test_a_decision_role_is_never_delegated_to_a_collector_or_unappointed_actor[unappointed]` |
| 12 | 3 | no delegated decision by a collector (`registry.py`) | `if delegated and "collector" in self._appointments.get(actor, frozense` → `if False:` | KILLED `use_policy/test_registry_write_guards.py::test_a_collector_delegation_already_in_state_records_no_decision` |
| 13 | 4 | entitlement: recorded (`evaluation.py`) | `e is None or not e.current(now)` → `False or not e.current(now)` | KILLED `use_policy/test_entitlement_authority.py::test_a_revoked_entitlement_never_permits_again[first-version-narrowed-then-re-expanded]` |
| 14 | 4 | entitlement: current (`evaluation.py`) | `or not e.current(now)` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_a_revoked_entitlement_never_permits_again[revoked-version-narrowed-then-re-expanded]` |
| 15 | 4 | entitlement: tenant (`evaluation.py`) | `or e.tenant_id != request.tenant_id` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[another-tenant]` |
| 16 | 4 | entitlement: recipients subset (`evaluation.py`) | `or not scope.recipients <= e.recipients` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[recipients-not-a-superset]` |
| 17 | 4 | entitlement: act (`evaluation.py`) | `or scope.act not in e.acts` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[act-not-entitled]` |
| 18 | 4 | entitlement: channels subset (`evaluation.py`) | `or not customer <= e.channels` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[channel-not-entitled]` |
| 19 | 4 | entitlement: purpose (`evaluation.py`) | `or scope.purpose not in e.purposes` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[purpose-not-entitled]` |
| 20 | 4 | entitlement: resources subset (`evaluation.py`) | `or not scope.resource_versions <= e.resources` → `or False` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[resource-not-entitled]` |
| 21 | 4 | entitlement current: not revoked (`registry_records.py`) | `return not self.revoked and self.valid_from <= now < self.valid_until` → `return self.valid_from <= now < self.valid_until` | KILLED `use_policy/test_entitlement_authority.py::test_a_revoked_entitlement_never_permits_again[revoked-version-narrowed-then-re-expanded]` |
| 22 | 4 | entitlement current: not yet valid (`registry_records.py`) | `return not self.revoked and self.valid_from <= now < self.valid_until` → `return not self.revoked and now < self.valid_until` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[not-yet-valid]` |
| 23 | 4 | entitlement current: expired (`registry_records.py`) | `return not self.revoked and self.valid_from <= now < self.valid_until` → `return not self.revoked and self.valid_from <= now` | KILLED `use_policy/test_entitlement_authority.py::test_each_entitlement_clause_decides_alone[expired]` |
| 24 | 5 | no self-review (condition) (`registry.py`) | `if reviewer.known and reviewer.value in (decision.assessor, actor):` → `if False:` | KILLED `use_policy/test_registry_write_guards.py::test_a_decision_is_never_reviewed_by_its_assessor_or_recorder[reviewer-is-the-assessor]` |
| 25 | 5 | no self-review: assessor (`registry.py`) | `reviewer.value in (decision.assessor, actor):` → `reviewer.value in (actor,):` | KILLED `use_policy/test_registry_write_guards.py::test_a_decision_is_never_reviewed_by_its_assessor_or_recorder[reviewer-is-the-assessor]` |
| 26 | 5 | no self-review: recorder (`registry.py`) | `reviewer.value in (decision.assessor, actor):` → `reviewer.value in (decision.assessor,):` | KILLED `use_policy/test_registry_write_guards.py::test_a_decision_is_never_reviewed_by_its_assessor_or_recorder[reviewer-is-the-recorder]` |
| 27 | 6 | entitlement bounded by mandatory dimensions (`entitlement.py`) | `and dimension.valid_until() < entitlement.valid_until` → `and False` | KILLED `use_policy/test_entitlement_authority.py::test_an_entitlement_is_bounded_by_its_mandatory_dimensions[outlasts-the-dimension]` |
| 28 | 7 | first exception version pending (`registry.py`) | `if not case.pending: raise` → `if False: raise` | KILLED `use_policy/test_registry_write_guards.py::test_a_first_exception_version_must_be_pending` |
| 29 | 7 | resolution names a recorded decision (`registry.py`) | `if entry is None: raise HistoryError("resolution must name a recorded` → `if False: raise HistoryError("resolution must name` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_recorded_decision` |
| 30 | 7 | resolution recorded after the exception (`registry.py`) | `if self._s.decision_epoch[ref] <= opened:` → `if False:` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_be_recorded_after_the_exception` |
| 31 | 7 | resolution covers every resource version (`registry.py`) | `scope.resource_versions <= covering.resource_versions` → `True` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_covering_decision[unrelated-resource]` |
| 32 | 7 | resolution covers the act (`registry.py`) | `and covering.act == scope.act` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_covering_decision[another-act]` |
| 33 | 7 | resolution covers the purpose (`registry.py`) | `and covering.purpose == scope.purpose` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_covering_decision[another-purpose]` |
| 34 | 8 | transition at the recording clock (`registry.py`) | `if t.at != now or t.at < floor:` → `if t.at > now or t.at < floor:` | KILLED `use_policy/test_registry_write_guards.py::test_a_transition_is_recorded_at_the_recording_clock` |
| 35 | 8 | transition floor (`registry.py`) | `if t.at != now or t.at < floor:` → `if t.at != now:` | KILLED `use_policy/test_registry_write_guards.py::test_a_first_transition_never_predates_its_resource` |
| 36 | 9 | field: tenant-private needs same tenant (`evaluation.py`) | `not same_tenant or scope.channels & _PUBLIC_CHANNELS` → `scope.channels & _PUBLIC_CHANNELS` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_tenant_private_reference_is_shared_only_with_its_tenant_privately[another-tenant]` |
| 37 | 9 | field: tenant-private never public (`evaluation.py`) | `not same_tenant or scope.channels & _PUBLIC_CHANNELS` → `not same_tenant` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_tenant_private_reference_is_shared_only_with_its_tenant_privately[public-release]` |
| 38 | 9 | field: first-party only for notices (`evaluation.py`) | `if policy.data_class == "first_party_service" and scope.act not in _NO` → `if False:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_first_party_service_field_is_shared_only_by_a_notice[serving]` |
| 39 | 9 | field: excluded by scope purpose (`evaluation.py`) | `if {scope.purpose, request.purpose_class} & policy.excluded_purposes:` → `if {request.purpose_class} & policy.excluded_purpo` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_an_excluded_purpose_withholds_by_scope_purpose_or_purpose_class[excluded-scope-purpose]` |
| 40 | 9 | field: excluded by purpose class (`evaluation.py`) | `if {scope.purpose, request.purpose_class} & policy.excluded_purposes:` → `if {scope.purpose} & policy.excluded_purposes:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_an_excluded_purpose_withholds_by_scope_purpose_or_purpose_class[excluded-purpose-class]` |
| 41 | 9 | request: input tenant equals request tenant (`evaluation.py`) | `item.tenant_id != request.tenant_id or scope.channels & _PUBLIC_CHANNE` → `scope.channels & _PUBLIC_CHANNELS` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_tenant_input_stays_in_its_tenant_and_out_of_public_channels[another-tenant]` |
| 42 | 9 | request: tenant input never public (`evaluation.py`) | `item.tenant_id != request.tenant_id or scope.channels & _PUBLIC_CHANNE` → `item.tenant_id != request.tenant_id` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_tenant_input_stays_in_its_tenant_and_out_of_public_channels[a-tenant-input-in-public]` |
| 43 | 9 | input: unlisted non-value field denies (`evaluation.py`) | `if item.value_only and name not in item.required_fields:` → `if name not in item.required_fields:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_an_unlisted_field_in_a_selection_role_denies` |
| 44 | 9 | input: optional unlisted value field omitted (`evaluation.py`) | `if item.value_only and name not in item.required_fields:` → `if False:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_an_optional_unlisted_value_field_is_omitted` |
| 45 | 9 | lifecycle: sharing needs active (`vocabulary.py`) | `if act in OPERATIONAL_ACTS or sharing:` → `if act in OPERATIONAL_ACTS:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_a_sharing_channel_needs_activation_even_for_an_internal_act[sharing-before-activation]` |
| 46 | 9 | unresolved use: channel clause (`scope_rules.py`) | `if act in use.guarded_acts or channels & use.guarded_channels:` → `if act in use.guarded_acts:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_the_unresolved_use_guard_has_a_channel_and_a_personal_clause[U05-guarded-channel]` |
| 47 | 9 | unresolved use: personal clause (`scope_rules.py`) | `if use.guards_personal and personal:` → `if False:` | KILLED `use_policy/test_evaluation_decisive_checks.py::test_the_unresolved_use_guard_has_a_channel_and_a_personal_clause[U06-personal]` |
| 48 | 9 | transition: agent promotes own proposal (`registry.py`) | `and t.actor == proposer` → `and False` | KILLED `use_policy/test_registry_write_guards.py::test_an_agent_cannot_promote_a_source_it_proposed` |
| 49 | 9 | qualification: reviewer present (`registry.py`) | `if reviewer is None or reviewer == t.actor:` → `if reviewer == t.actor:` | KILLED `use_policy/test_registry_write_guards.py::test_qualification_needs_a_distinct_appointed_reviewer[no-reviewer]` |
| 50 | 9 | qualification: reviewer distinct (`registry.py`) | `if reviewer is None or reviewer == t.actor:` → `if reviewer is None:` | KILLED `use_policy/test_registry_write_guards.py::test_qualification_needs_a_distinct_appointed_reviewer[reviewer-is-the-actor]` |
| 51 | 9 | qualification: reviewer appointed (`registry.py`) | `self._authority(reviewer, frozenset({"independent_reviewer"}), now)` → `(removed)` | KILLED `use_policy/test_registry_write_guards.py::test_qualification_needs_a_distinct_appointed_reviewer[unappointed-reviewer]` |
| 52 | 9 | activation: decision recorded (`registry.py`) | `e is not None and e.decision.record_state` → `True and e.decision.record_state` | KILLED `use_policy/test_registry_write_guards.py::test_activation_needs_a_current_effective_decision_naming_the_resource[unrecorded-decision]` |
| 53 | 9 | activation: decision effective (`registry.py`) | `and e.decision.record_state == "effective"` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_activation_needs_a_current_effective_decision_naming_the_resource[not-effective]` |
| 54 | 9 | activation: decision not superseded (`registry.py`) | `and e.decision.ref not in self._s.superseded` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_activation_needs_a_current_effective_decision_naming_the_resource[superseded]` |
| 55 | 9 | activation: decision names the resource (`registry.py`) | `and t.resource_ref in e.decision.scope.resource_versions` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_activation_needs_a_current_effective_decision_naming_the_resource[does-not-name-the-resource]` |
| 56 | 9 | activation: decision unexpired (`registry.py`) | `and now < e.decision.valid_until()` → `and True` | KILLED `use_policy/test_registry_write_guards.py::test_activation_needs_a_current_effective_decision_naming_the_resource[expired]` |
| 57 | 9 | activation: names some decision (`registry.py`) | `if not effective or not all(` → `if not all(` | EQUIVALENT: the F1 `LifecycleTransition` schema has `decision_versions` `minItems: 1`, so `from_json` refuses an empty list (SchemaError) before this guard runs |
| 58 | 7 | resolution names a current effective decision (whole clause) (`registry.py`) | `entry.decision.record_state != "effective" or ref in self._s.supersede` → `False` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_current_effective_decision[retired]` |
| 59 | 7 | resolution decision effective (`registry.py`) | `entry.decision.record_state != "effective" or ref in` → `False or ref in` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_current_effective_decision[retired]` |
| 60 | 7 | resolution decision not superseded (`registry.py`) | `or ref in self._s.superseded` → `(removed)` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_current_effective_decision[superseded]` |
| 61 | 7 | resolution decision unexpired (`registry.py`) | `or not now < entry.decision.valid_until()` → `(removed)` | KILLED `use_policy/test_registry_write_guards.py::test_a_resolution_must_name_a_current_effective_decision[expired]` |
| 62 | F-042 | pointer: ASCII RFC 6901 index grammar (`json_pointer.py`) | `if _ARRAY_INDEX.fullmatch(token) is None:` → `if not token.isdigit() or (token != "0" and token.` | KILLED `codec/test_json_pointer_indexes.py::test_a_malformed_index_is_a_pointer_error[superscript-two]` |
| 63 | F-042 | pointer: long index out of range before int() (`json_pointer.py`) | `if len(token) > len(str(len(node))) or int(token) >= len(node):` → `if int(token) >= len(node):` | KILLED `codec/test_json_pointer_indexes.py::test_a_long_well_formed_index_is_out_of_range[4301]` |
| 64 | F-030 | record validator: JSON text only (`record_schemas.py`) | `if problem is not None: raise SchemaError(definition, *problem)` → `if False: raise SchemaError(definition, *problem)` | KILLED `use_policy/test_record_schema_json_text.py::test_a_string_holding_a_surrogate_is_refused[lone-high-surrogate]` |
| 65 | F-030 | record validator: string surrogates (`record_schemas.py`) | `if _SURROGATE.search(node): return path, "string` → `if False: return path, "string` | KILLED `use_policy/test_record_schema_json_text.py::test_a_string_holding_a_surrogate_is_refused[lone-high-surrogate]` |
| 66 | F-030 | record validator: member-name surrogates (`record_schemas.py`) | `if isinstance(name, str) and _SURROGATE.search(name):` → `if False:` | KILLED `use_policy/test_record_schema_json_text.py::test_a_member_name_holding_a_surrogate_is_refused` |

### Consumer re-check (deliverable 13, AC8)

Importers of `engine.use_policy` outside the package and its tests at base and head
(`rg -l use_policy engine tests frontend tools`): `engine/__init__.py` (docstring only),
`tests/architecture/{test_dependency_rules,test_django_free_imports,test_support_imports}.py`,
`tests/engine/schemas/{support,test_consumers,test_policy_validator_differential,test_ref_memo_equivalence,test_sources}.py`,
`tests/engine/security/test_single_objects.py`, `tests/engine/synthetic/review_journey/test_closure.py`,
`tests/support/use_policy.py`. The dispatch note names ADMIN01A1/A2, ADMIN01B (`engine.workbench`,
`engine.workbench.commands`) and FUND06 (`engine.execution`): none of them imports
`engine.use_policy` (no `PolicyRegistry`, `evaluate_use`, `gate`, `PolicySource` or
`PolicyGateFailure` use outside the package; they consume `engine.control` and `engine.security`).
Their full suites ran in `make test` below. No consumer was changed. F-028:
`tests/engine/use_policy/test_sealing_limits.py` unchanged and green; no REPAIR01A change touches
sealing.

### Verification

Local host load was 30-50 (other sessions) throughout; Docker 29.1.3; free disk ~37 GB.

- `make lint` (clean worktree, final code head 6c3c29bf): exit 0 — ruff, format, mypy (strict
  engine/, tools/, tests/support/), wire projection check, ESLint, Prettier, review checker
  ruff/mypy, `check_review.py inventory`/`map`/`live` PASS (0 problems).
- `make test`, Python leg (`uv run pytest`, PostgreSQL on the pinned postgis/postgis:18-3.6 harness,
  0 skipped), on 6e33d6b9 plus this session's two test tightenings: **3982 passed, 4 failed**; the 4
  are load-sensitive timing bounds unrelated to this diff (`tests/architecture/` and
  `tests/support/codec_guard.py` are unchanged since base):
  `test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast` (2 shapes),
  `::test_a_wide_fold_with_results_stays_fast_and_exact` (1 shape) and
  `test_ref_memo_equivalence.py::test_a_deep_invalid_ir_chain_completes_quickly[128]` (34 min run).
  Standalone reruns: 1 of the 3 codec-guard cases still exceeded its 1.0 s bound at load 31-33
  (a different shape each time; 72/73 passed), the memo test passed; the same budget test also
  fails on the isolated base copy 345fe94f at the same load (2 failed). Hosted CI decides them.
- `make test`, other legs: review checker `test_check_review.py` 356 passed; frontend unit 186
  passed, 0 failed; headless browser (`make test-browser`) 93 passed. (Run separately because the
  Python leg's exit stopped the make chain.)
- Final code head 6c3c29bf (review fixes): the use-policy suite including its PostgreSQL tests and
  every consumer and changed-area suite (`tests/engine/use_policy`, codec pointer tests, policy
  differential, `$ref` index, schemas consumers/sources, `tests/engine/synthetic/contract_cases`,
  review-journey closure, security single objects, architecture dependency/support/Django-free):
  **848 passed**.
- Fail-before (65) and mutation (65/66 + 1 equivalent) as above, both on isolated copies with the
  import identity inside the copy.
- Build-memory validator: tree mode exit 0 (only pre-existing `reqindex` warnings on historical
  tickets, F-040); history `--range 345fe94f..HEAD`: 1 violation, `BUILD_INDEX.md` row PR cell
  `#pending` (BM-INDEX-01), which the coordinator replaces with the real PR number at push.
- `make test-pg-teardown`: not run (no harness or path change).

## Evidence report

**Verdict:** all ACs met at their required layer (engineered and fixture-verified); D11
met-differently (ADR-108 §10). Achieved layer: fixture-verified. No source, appointment, runtime or
human evidence is claimed (D-FUND04-1/-3/-4 stay OPEN).

**Gap analysis (session 2):** the first worker's commit met every deliverable; gaps found and
closed: (1) two single-check mutants survived because a later generic check refused with the same
exception class (non-current revocation, missing qualification reviewer): the tests now match the
refusing clause's own message; (2) the independent review found an expired covering decision could
still resolve an exception: now refused (ADR-108 §6, test `expired`); (3) the dimension bound does
not cover personal dimensions: recorded as a residual reading (ADR-108 §5, D-FUND04-6 note);
(4) the run ledger, PR body and closeout were missing.

**Independent review (session 2):** one fresh-context subagent over 345fe94f..HEAD and the
contract: no major finding in the committed code. Its "blocker" was a transient, uncommitted test
case of this session (an activation naming no decision), already withdrawn because the F1 schema
refuses that input first (mutant 57, equivalent). Minors fixed in 6c3c29bf; nits: expiry (fixed),
the private-state seam in the injected-delegation test (accepted, declared in its docstring).
Session 1 also ran an independent review (it added the current-effective resolution rule and
D-REPAIR01A-4).

**Deviations:** ADR-108 §10 (behaviour-named test files); existing tests changed with intent kept
(ADR-108 "Existing tests changed", ADR-109 §4), flagged to the coordinator. No consumer changed.

**Deferrals:** closed D-CODEORG03A-1; opened D-REPAIR01A-3 (F-028 → OPS03), D-REPAIR01A-4 (exception
version scope, operator); notes on D-FUND04-6 and D-FUND04-2. LEDGER findings F-028, F-030 and F-042
are answered here (ADR-108 §8-§9, ADR-109); closing their OPEN FINDINGS lines is the coordinator's.

**Unverified:** hosted CI (pending at push); the load-sensitive timing bounds above locally.

**CI:** pending (coordinator records at push).

## Repair round (2026-11-29T20:50:02Z, test-only)

Base 33035372 (B59 resume); worktree /Users/stevenvitali/Enargeia-wt/repair01a-fix, branch
repair01a-fix. A second independent review found no major finding but five surviving mutants,
three test gaps; the dispatch names four mutations (two in `registry.py`, two in
`record_schemas.py`), each run below.
`engine/` is unchanged; no ADR (ADR-108/109 stay as pushed); no CURRENT STATE, GATE DECISIONS or
PHASE LOG change.

| Gap | Mutant (on the isolated copy) | New killing test | Mutated | Unmutated |
|---|---|---|---|---|
| 1 | `registry.record_exception`: `exception_opened.setdefault(case.id, epoch)` → `exception_opened[case.id] = epoch` | `test_registry_write_guards.py::test_a_resolution_counts_from_the_original_open_not_a_later_version` (open → decide D1 → `narrowed` → resolve by D1) | 1 failed (KILLED) | passes |
| 2 | `_resolution_guards`: default `self._s.epoch + 1` → `0` | `test_registry_write_guards.py::test_a_first_pending_version_naming_a_resolution_is_refused[open/narrowed]` | 2 failed (KILLED) | passes |
| 3a | `_json_text_problem`: `Mapping \| list \| tuple` → `Mapping \| list` | `test_record_schema_json_text.py::test_a_string_holding_a_surrogate_inside_a_tuple_is_refused` | 1 failed (KILLED) | passes |
| 3b | `_json_text_problem`: `or id(node) in seen` removed | `test_record_schema_json_text.py::test_a_cyclic_or_shared_value_terminates_and_the_schema_decides[cyclic-list-member, cyclic-mapping, shared-dag-member, cyclic-actors-array]` (`tests.support.deadlines.time_limit(5)`; the shared case is a 64-level DAG, 2**64 paths) | 4 failed, 20.5 s: each hit its 5 s limit (KILLED) | passes |

Also added (documents the outcome, kills nothing new): `test_a_surrogate_in_a_shared_container_is_refused`.
Documented outcome pinned: the walk ends, then the schema decides (an unconstrained member is
refused as unexpected; a cycle inside the string array `actors` is refused at `actors/1`).

Receipt: `docs/build/reports/REPAIR01A-proof/repair-round-mutants.json` (runner
`/Users/stevenvitali/Enargeia-wt/repair01a-fix-mut/run.py`, outside the repository). The copy
(`engine/`, `tests/`, `pyproject.toml`, `docs` symlinked) ran from inside itself; import identity
`/Users/stevenvitali/Enargeia-wt/repair01a-fix-mut/copy/engine/__init__.py`. Intact: the 9 new tests
pass and the rest of `tests/engine/use_policy` (offline, new tests deselected) 322 passed. Under
every mutant that existing suite still passes 322/322 (each was a real gap) and the new tests fail;
restored, the 9 pass again.

Nit routed, not changed: `engine.codec.json_pointer.unescape` passes a `~` not followed by `0`/`1`
through as a literal member name (RFC 6901 §3 refuses it); same on base. New row D-REPAIR01A-5
(owner: the codec owner's next ticket touching the pointer, or REC.2).
