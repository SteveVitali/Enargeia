# REPAIR01A — FUND04 hold, entitlement and delegation repairs, and decisive-check tests

- **Sequence:** 117a · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND04, FUND03, FUND02, FUND01.2. Chain position after FUND06: deliverable 13 re-checks the landed FUND04 consumers (ADMIN01A, ADMIN01B, FUND06 and any other landed row).
- **Run:** `implement-spec spec=docs/tickets/117a_REPAIR01A__fund04-hold-entitlement-delegation-repairs-and-decisive-check-tests.md`
- **Gate status:** none for authorized isolated engineered/fixture work. Authority: the operator's repair approval quoted in the manifest `## Plan extensions` entry for this insert, which the coordinator records in `docs/build/LEDGER.md` GATE DECISIONS. The coordinator adds the GATE DECISIONS B-number here as a dated amendment once it is recorded. Notes O1–O4 are readings the coordinator may put to the operator; the contract text is the default. Actual source/runtime/people evidence keeps its scheduled gates (HUMAN-H101/H102).
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200. Plan-method estimate 127,247: above the 115,200 screen and below the strict 128,000 boundary, so it is a recorded exception (see `## Context admission`; profile `docs/build/planning/v09/context-profiles/REPAIR01A.json`). About 900 changed lines, mostly tests. Actual preflight governs, not the changed-line count.

> Run-time insert (decompose-spec mode=extend, scoped), Round 1, 2026-11-17. It repairs the confirmed findings of the E1 evaluation in the landed FUND04 code (unit E1-01, rounds 1 and 2). The E1 records were reverted from `main` by operator B23 and are kept on branch `stevenvitali/enargeia-v09-eval-e1` (commit `090d283`, `docs/build/reports/audits/2026-11-17_E1.*`); this contract restates every finding it repairs. See the manifest `## Plan extensions` and `## Decomposition decisions`. REPAIR01B (113a) repairs FUND02 and DATA00J0; REPAIR01C (113b) repairs DATA00F0.

> Amended 2026-11-17 (coordinator, 2026-11-17T23:58:43Z): the operator's repair approval is recorded as B25 (LEDGER GATE DECISIONS). On operator decision B27, REPAIR01B and REPAIR01C were re-placed ahead of DATA00F1 as rows 113a/113b; this ticket stays at 117a, after FUND06 and before OPS01. It forks from FUND06's branch, and OPS01 forks from it. Its scope and dependencies are unchanged.

## Goal
Make FUND04's landed authority match what its contract, ADRs and run ledger claim before OPS01 mounts the evaluator:
- a source hold cannot be routed around by recording a new resource version;
- an operator can always revoke an entitlement, and a revoked one never permits again;
- a collector cannot widen admission through a delegation;
- every decisive evaluator and registry check named by the audit has a test that fails when the check is removed.

Each confirmed finding of major or worse severity gets a regression test that fails on the pre-repair tree and passes after. Canonical bytes, the F1/F6 packets and `schemas.json` do not change.

## Load (read these — do not re-read others)
Line numbers are as of `main` `c1918b3`; re-confirm at build time, because rows 114–117 land first.
- Authority and findings:
  - the manifest `## Plan extensions` entry for this insert;
  - LEDGER GATE DECISIONS B10 (FUND04's readings are provisional) and B23;
  - DEFERRALS rows D-FUND04-1..6, D-REPAIR01A-1 and D-REPAIR01A-2.

  The contract restates every finding. Only if a scenario is ambiguous, and within the code-read reserve, consult the `E1-01-*` rows of the findings dataset on the E1 branch: `git show 090d283:docs/build/reports/audits/2026-11-17_E1.findings.jsonl | grep '"E1-01-'`, using `severity_adjusted` where it is set.
- Spec: `docs/build/planning/v09/packets/FUND04/prose.md` lines 84–110 (F1 §4 entitlement sentence; §5 lifecycle, agents and holds at line 104, exception authority at line 108) and 185–200 (F6 §2 evaluation order).
- ADRs: the Decision and Consequences sections of ADR-009, ADR-010, ADR-011 and ADR-012.
- Code:
  - `engine/foundation/fund04/registry.py` (full);
  - `evaluate.py` 96–128, 249–380, 452–536 and 590–645;
  - `entitlement.py` (full);
  - `rules.py` 55–137;
  - `catalog.py` 189–250;
  - `records.py` 84–100 (`KnownValue`), 172–260 and 298–373.
- Tests: `tests/engine/foundation/fund04/conftest.py` (full; `World`, `decision_json`, `transition_json`). Read only the first 40 lines of `test_registry.py` and `test_evaluate.py`, for style. New tests go in new files (deliverable 11), so the existing test files are not read in full.
- `docs/build/runs/FUND04.md` lines 1–40, for the dated note.
- Re-read this complete ticket at implement-spec 4.1.

## In scope — deliverables
**Step 0:** re-confirm on the run's base that each finding below still reproduces. A finding that no longer reproduces is recorded in the run ledger with the commit that closed it, and its test is still added. Each regression test for deliverables 1–3 and 5–8 is first run on the pre-repair code, where it must fail, and the run ledger records the test id and that failure. Deliverables 4 and 9 test existing checks; they are shown decisive by AC6's mutation record, not by fail-before. The reproduction scenarios below are the audit's. They are built with the conftest `World` (synthetic actors `assessor`, `operator`, `collector`, `agent`, `reviewer`; resources R1–R3; the clock T0/T1/DAY).

### A. Major findings
1. **Holds bind the resource, not one version** (E1-01-001; claim E1-01-007). `SourceHold.blocks` matches every version of each resource id the hold names (`resource.id`), whether that version is recorded before or after the hold, for the hold's acts (empty means every act). The `SourceHold` record keeps its `resources: frozenset[VersionRef]`; only the matching rule changes. Basis: F1 §5 line 104 ("cannot … waive a hold") and line 108 ("cannot … waive a protected-file hold").
   - Regression test (audit P1): put a protected hold on R1@1. An agent records R1@2; the assessor records a field policy and a decision for R1@2; the operator activates and entitles it. The R1@2 request must deny with `source_hold`, where the pre-repair code permits.
   - Also test: R1@2 recorded before the hold is blocked too; a hold scoped to one act does not block another act; an unprotected hold, once released by the operator, stops blocking every version; a hold on R2 does not block R1.
2. **Entitlement revocation always succeeds and is final** (E1-01-002, E1-01-r2-001). Add `PolicyRegistry.revoke_entitlement(ref, version, *, actor, now)`, mirroring `revoke_delegation`:
   - only an appointed `accountable_operator` may call it;
   - it revokes the current version only, recording a new version that supersedes it with `revoked=True` and every other field equal;
   - it never runs `entitlement_excess`, because a revocation only narrows.
   `record_entitlement` refuses `revoked=True` (`HistoryError` naming `revoke_entitlement`) and refuses any version that supersedes a revoked one: revocation is final for that entitlement id, and a re-grant is a new id that must pass the excess check. Regression tests:
   - (a) audit P2: upstream narrowed (`row_subset_redistribution` withheld in D1@2). Revocation is recorded where the pre-repair code refuses it.
   - (b) audit Q15: upstream superseded by a retired D1@2. Revocation is recorded.
   - (c) audit P2b/Q15b: after (a) or (b), upstream re-expands (D1@3) or a new decision D9 re-admits. The revoked entitlement still yields `no_entitlement`, where the pre-repair code permits.
   - (d) Re-versioning a revoked entitlement is refused, a non-operator revocation is refused, and revoking a non-current version is refused. Each refused write leaves the epoch and history unchanged.
3. **Collectors cannot widen admission through a delegation** (E1-01-r2-009, adjusted to major). Basis: F1 §5 line 104 ("A source assessor agent acting within delegated ordinary research authority is distinct from a collector making a new rights judgment") and FUND04 AC3 ("collectors cannot widen use").
   - `record_delegation` refuses to delegate a role in `DECISION_RECORDING_ROLES` to a delegate holding the `collector` appointment.
   - As defence in depth, `record_decision` refuses a delegated write by an actor holding the `collector` appointment.
   - (O5, operator B30) `record_delegation` also refuses to delegate a role in `DECISION_RECORDING_ROLES` to a delegate that holds no appointment. Regression test (Phase-4 probe): the assessor delegates `source_assessor` to `mallory`, who holds no appointment, and `mallory` records an internal decision. The delegation is refused, and no delegation or decision is recorded. The ADR lists this under reading 3.
   - `discovery_agent` keeps its delegated authority. F1 explicitly allows "a source assessor agent acting within delegated ordinary research authority", and `_no_self_admission` already stops an agent admitting its own proposal. Whether discovery agents should also be barred is operator item O4.
   - Regression test (audit P1, round 2): the assessor delegates `source_assessor` to `collector` for `derive`/`research`, and the collector records an internal-research decision on R1, which `agent` proposed. It is refused and nothing is recorded.
   - Guard against over-narrowing (ADR-012 §2): a non-collector delegate, such as `researcher`, still records internal decisions within its delegation on resources it did not propose. The existing tests that delegate `source_assessor` to `agent` (`test_registry.py` 119–128, 389–399 and 469–475) stay green unchanged. If the operator rules O4 the other way, those three are rewritten: the refusal moves to `record_delegation`, and the lifecycle test uses `researcher`. Each rewrite is listed in the ADR.
4. **The evaluator's entitlement checks are each decisive** (E1-01-r2-002, part of E1-01-004). One test per clause of `_check_entitlement`: tenant, recipients ⊆, act ∈, customer channels ⊆, purpose ∈, resources ⊆, and current (not yet valid, expired, revoked). In each, the entitlement differs from the request in exactly that one respect while the upstream decisions fully support the request, so the entitlement check alone decides `no_entitlement`. A control case with nothing differing permits.

### B. Minor findings owned by FUND04
5. **No self-review** (E1-01-005, first half). `record_decision` refuses a decision whose known `reviewer` equals its `assessor` or the recording actor. Test: audit P3 (the reviewer is the assessor) is refused.
6. **Entitlement validity is bounded by the mandatory dimensions** (E1-01-r2-006). In `entitlement_excess`, a supporting decision supports an entitlement only if every mandatory dimension `_supported` consults has `valid_until()` at or after the entitlement's `valid_until`. Test (audit P2, round 2): a dimension with `review_by` T0+10d and an entitlement to T0+30d is refused as excess; the same entitlement to T0+10d is accepted.
7. **Exception resolution must name a covering decision** (E1-01-r2-007).
   - The first version of an exception must be pending.
   - A version naming `resolution_decision_ref` must name a decision recorded later in the registry's write (epoch) order than the exception's first version, not merely at a later timestamp, whose scope covers the exception's scope: every resource version, with the same act and purpose. The existing test at `test_registry.py` 333–351, which resolves with a D1 recorded at the same T0, must stay green or be adjusted to that order and listed in the ADR.
   - Tests: audit P5 (resolved by naming an unrelated R3 decision) is refused; audit Q17 (a first version recorded as `resolved` by a collector) is refused; resolution by a covering superseding decision is accepted and the open-exception denial lifts.
8. **No backdated transitions** (E1-01-r2-008). `record_transition` requires `t.at == now`, the recording clock the mount supplies. Test: audit P8 (at T0, recorded at T0+30d) is refused, and `at == now` is accepted. A conftest helper that relied on backdating is corrected, and each such change is listed in the ADR.
9. **Decisive-check tests** (E1-01-003, E1-01-004, E1-01-r2-003, E1-01-r2-004, E1-01-r2-005). One test per check:
   - `field_disposition`:
     - `tenant_private_reference` without the same tenant;
     - `tenant_private_reference` on a public channel (`public_release`, `docs_preview`);
     - `first_party_service` outside the notice acts;
     - `excluded_purposes` matched by the scope purpose, and separately by the purpose class.
   - `_check_request`: an input carrying a tenant on a public channel, and an input carrying another tenant (`tenant_scope`).
   - `_check_input`: an unlisted field in a non-value role, such as `selection`, denies (audit M2), while an optional unlisted value-only field is omitted.
   - `lifecycle_admits`: a sharing channel needs `active` even for a non-operational act.
   - `unresolved_use_guarded`: the channel clause (audit M3: `derive` on `docs_preview` with U05 open denies) and the personal clause.
   - Registry `_transition_guards`:
     - an agent promoting its own proposal;
     - qualification with no reviewer, a reviewer who is the actor, and an unappointed reviewer;
     - activation whose decision is expired, superseded, not `effective`, or does not name the resource.
10. **Mutation record.** For every check in items 1–9, the worker applies the audit's neutral mutation one at a time: the clause removed, or its condition replaced by `False`. At least one new test must fail for each. The run ledger lists each check, its mutation and the killing test. An equivalent mutant is named with a one-line reason.
11. **Test files.** New tests go in `tests/engine/foundation/fund04/test_e1_holds_entitlements.py` and `test_e1_decisive_checks.py`; conftest gains helpers only if needed. No existing assertion is weakened.

### C. Records
12. **ADR (next free number), "FUND04 E1 repairs (amends ADR-009..012)".**
    - It states the seven corrected readings, which are the single list that AC9, the manifest entry and the D-FUND04-6 note use:
      1. hold scope covers every version of a named resource id (O2);
      2. entitlement revocation is final, and a non-revoked entitlement revives when upstream again supports it (O1);
      3. no decision-recording delegation to a collector (O4) or to an unappointed actor (O5);
      4. no self-review;
      5. entitlements are bounded by the mandatory dimensions' validity;
      6. exception resolution needs a covering decision later in registry order, and a first version must be pending;
      7. the exact transition clock (O3).
    - It says explicitly that all seven are FUND04 **provisional** readings under operator B10. They are not canonical text, and they join D-FUND04-6 for reassessment.
    - It corrects ADR-009 §4's "a protected hold cannot be released by policy authority", which held per version only, and ADR-012 §2's delegation list.
    - It records the conftest changes from item 8.

    The worker regenerates `docs/adr/README.md` with `build-memory adr-index`. Landed ADRs are not edited.

    Before the ticket closes:
    - Append a dated note to `docs/build/runs/FUND04.md`. It states that E1 contradicted the AC4 "protected holds cannot be released" claim and the universal-AC coverage claim (seven surviving mutants in round 1; E1-01-006, E1-01-007), and that REPAIR01A repaired both.
    - Append a dated note to the D-FUND04-6 row listing the seven readings.

### D. Consumer re-check
13. **Landed consumers.**
    - Record in the run ledger the importers of `engine.foundation.fund04` at the run's base, found with `rg -l "fund04" engine tests` outside `engine/foundation/fund04` and `tests/engine/foundation/fund04`. At `aab665c` these are `tests/engine/semantics/sem00f/test_closure.py` and `tests/engine/data/data00j0/{test_sources,test_consumers}.py`. REPAIR01C's FUND04-versus-F0 differential (`tests/engine/data/data00f0/test_e1_repairs.py`), ADMIN01A, ADMIN01B, FUND06 and any other row landed by dispatch time are added.
    - Run the full repository suite, non-PG and PG. Every consumer passes unchanged.
    - A consumer may be changed only where it relied on a behaviour this ticket removes: a backdated transition, a decision-recording delegation to an agent role, a re-versioned revoked entitlement, or a single-version hold. Each such change is listed in the ADR.
    - Anything needing a wider semantic change is a stop for the coordinator.

## Out of scope
- The gate's recheck of the actual release tenant, recipients and channel against the evaluation (E1-01-005, second half). It is routed to OPS01, the first mounting owner, as D-REPAIR01A-1.
- Holds following a source that is re-identified under a different resource id. Catalog identity is DISC01A's (D-REPAIR01A-2).
- Durable registry (D-FUND04-2, OPS03), composed handlers and authenticated actors (D-FUND04-4, OPS01), and customer-delivery sublegs (D-FUND04-3).
- Any reading not listed in deliverable 12. That includes the act→dimension map, U01–U06 guards, purpose classes and the F3 reason-code set: no reason code is added or renamed.
- Canonical bytes, the F1/F6 packets, `schemas.json`, any other ticket's ADR or contract, LEDGER edits (the coordinator's), REPAIR01B's FUND02/DATA00J0 findings and REPAIR01C's DATA00F0 findings.
- If a repair turns out to need canonical text, stop and route it to the operator. Do not choose a canonical meaning.

## Acceptance criteria
- [ ] AC1: Hold scope. A hold on a resource id blocks every recorded version of it, earlier or later, for the hold's acts. The audit P1 scenario denies with `source_hold`, and the deliverable 1 cases hold. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: Revocation. `revoke_entitlement` records under narrowed and retired upstream. A revoked entitlement yields `no_entitlement` after upstream re-expansion or re-admission and cannot be re-versioned. Non-operator, non-current and `record_entitlement(revoked=True)` writes are refused and leave no state. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC3: Delegation. No decision-recording role can be delegated to a collector or to an actor that holds no appointment (O5), and no delegated decision write by a collector is recorded. Other delegates, including `discovery_agent` under the O4 default, keep their ADR-012 §2 internal-decision authority. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC4: Each `_check_entitlement` clause in deliverable 4 is decisive on its own. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC5: Deliverables 5–8 hold: self-review refused, the dimension-bounded entitlement time, exception resolution scope and first-version state, and the exact transition clock. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC6: Every check in deliverables 1–9 has a recorded mutation that at least one new test kills, with equivalents justified. *(deterministic · layer: engineered)*
- [ ] AC7: Every regression test for deliverables 1–3 and 5–8 fails on the pre-repair code, recorded in the run ledger, and passes after. Deliverables 4 and 9 test existing checks; they are shown decisive by AC6's mutation record, not by fail-before. *(deterministic · layer: engineered)*
- [ ] AC8: Consumer re-check. The importer list is recorded and the full suite (non-PG and PG) is green. Any consumer change is limited to deliverable 13's list and appears in the ADR. *(deterministic · layer: fixture-verified)*
- [ ] AC9: Records. The new ADR marks all seven readings in deliverable 12 as provisional under B10 / D-FUND04-6. The FUND04 run-ledger note and the D-FUND04-6 note are appended. `git diff` touches nothing under `docs/design/`, `docs/2_canonical_design_spec_*`, `docs/build/planning/v09/packets/` or `engine/foundation/fund04/schemas.json`. *(deterministic · layer: engineered)*
- [ ] AC-DISABLED: FUND04 stays a disabled library. There is no mount, handler or witness, the shipped `UNAVAILABLE_UNTIL_OPS01` still makes every evaluation a `PolicyGateFailure`, and only isolated test and library entrypoints exist. *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: The repairs are fixture-verified only. D-FUND04-1 (staging/live/human layers) stays OPEN, and no synthetic result is reported as source, runtime or human evidence. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

None owned. This insert owns no requirement ID and re-binds none.

## Requirement contributions (cite in the PR; not ownership)
- REQ-POL-0001, REQ-POL-0003, REQ-POL-0004 and REQ-POL-0009 (sole owner FUND04; index unchanged), at the engineered and fixture layers. Staging, live and human layers stay with D-FUND04-1 and D-FUND04-3.

## Cross-cutting invariants
- The manifest's complete Cross-cutting invariants apply, especially 1, 2, 7 and 8. One evaluator and one registry: no second policy authority, witness or codec.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Operation ownership
None operational. FUND04 remains the sole library. OPS01 mounts it.

## Notes
These are readings the coordinator may put to the operator before dispatch. The defaults below apply unless the operator rules otherwise, and a contrary ruling becomes a dated amendment to this contract.
- **O1, revival without revocation.** Default: an entitlement that the operator did *not* revoke permits again once upstream again supports it, because it is "necessary, never sufficient" (F1 line 84, ADR-009 §7). Alternative: an entitlement lapses permanently once any of its tuples loses upstream support. That would need a derived lapse record, which ADR-009 §4 ("expiry never … creates a record") does not provide.
- **O2, hold version scope.** Default: all versions of the named id, earlier and later. Alternative: the named version and later versions only.
- **O3, transition clock.** Default: exact equality with the recording clock. Alternative: a declared bounded skew.
- **O4, discovery agents and delegated decisions.** Default: only `collector` is barred from receiving a decision-recording delegation, which is what E1-01-r2-009 found. Alternative: bar `discovery_agent` too. F1 line 104 allows a delegated "source assessor agent", and the existing tests rely on that, so the alternative is a further narrowing that only the operator should choose.

> Amended 2026-11-18 (coordinator, 2026-11-18T00:38:55Z): operator rulings. B29: O1, O2 and O3 keep their defaults. B30: O4 keeps its default (only `collector` is barred; `discovery_agent` keeps F1's delegated assessor authority), and new item O5 bars delegating a decision-recording role to an actor that holds no appointment (deliverable 3). B31: the fit exception below is accepted as one ticket on the Opus 5.5 run; the worker preflights actual sizes and stops for the named split if it does not fit. All readings stay provisional under B10 and join D-FUND04-6.

> Amended 2026-11-18 (coordinator, 2026-11-18T01:57:53Z): REPAIR01B's review found that FUND04 sealing now raises `CodecError` (`reject_numeric_token_limit`) for a policy-source epoch with more than 4096 significant digits (ADR-023 §2, F-028; `tests/engine/foundation/fund04/test_codec_bounds.py`). Deliverable 13's consumer re-check confirms that behaviour on the run's base and records whether any REPAIR01A change touches it; no FUND04 change for it is in scope unless the run finds a reachable crash.

> Amended 2026-11-18 (coordinator, 2026-11-18T07:51:27Z): F-030. REPAIR01C's differential found FUND04's `schemas.validate` accepts lone-surrogate strings that `f0_validator` refuses as non-JSON (ADR-028; `tests/engine/data/data00f0/test_repair01c_second_audit.py::test_fund04_accepts_only_non_json_mutants_f0_refuses`). Deliverable 13 decides it: either FUND04's record validator refuses non-JSON strings (lone surrogates) with its existing error type, with a test, and the REPAIR01C differential is updated to expect agreement; or the ADR records why FUND04 keeps accepting them. No other FUND04 behaviour changes for it.

Further notes:
- D-REPAIR01A-1 and D-REPAIR01A-2 were appended to DEFERRALS when this insert was planned, and dated notes bind OPS01 (118) and DISC01A (122) to them. This ticket does not close them.
- The audit's own probe scripts are not in the repository. The scenarios above restate them in full.

## Final ownership and dispatch record
- Sole operation handlers: none. FUND04 stays the sole evaluator and registry; this ticket changes their behaviour and adds `revoke_entitlement`.
- Context record: `docs/build/planning/v09/context-profiles/REPAIR01A.json` (run-time insert profile). Preflight actual model, harness, memory and code sizes before dispatch.

## Context admission
- Method: the plan's fixed pool, the listed companions, the ticket ×2, work reserves, a 10% companion reread and an 8% unknown-tokenizer margin, as for AMEND01 and SEC01. Profile: `docs/build/planning/v09/context-profiles/REPAIR01A.json`.
- **Deviation:** `tiktoken` was unavailable offline, so tokens are a byte proxy (prose/4.0, code/3.6). The fixed pool is re-measured at current sizes; DEFERRALS alone is about 11,000. The worker re-measures at preflight.
- **Plan-method total 127,247** at insert time: fixed 54,407 + companions 25,634 + ticket ×2 12,092 + work reserves 30,500 (the standard 24,500 plus 6,000 for the regression tests and the mutation pass over about 30 checks) + reread 2,563 + uncertainty 2,051.
  - This is above the 115,200 screen and below the strict 128,000 boundary, so it is not a clean fit. It is recorded as an exception for coordinator acceptance on the B14 Opus 5.5 (1M) assignment. The margin to the strict boundary is under 1,000 tokens, so this is not "well below 128,000" either. The coordinator should either accept it explicitly on B14, as B22 did for ADMIN01A, or take the split below before dispatch.
  - If the exception is not accepted, the split seam is REPAIR01A1 (deliverables 1–4 and their records) | REPAIR01A2 (deliverables 5–11). Make that split by a reviewed scoped extend before dispatch, never by compaction.
- **Empirical calibration:** landed Opus 5.5 runs peaked at about 2–3× their plan figures.

## 2026-11-18T18:10:07Z — ADMIN01A reviewed successor routing (B42/B43)

Deliverable13 rechecks the actual landed ADMIN01A1 and ADMIN01A2 FUND04 importers and full suites. Original O1–O5 rulings, F-028/F-030 and all other dependencies remain unchanged. See manifest Plan extensions and docs/build/planning/v09/admin01a-split/review3.md. Frozen companion packets and original source requirements remain unchanged.

## 2026-11-26T12:09:03Z — coordinator scope note: codec pointer index defects (F-042, D-CODEORG03A-1)

Before dispatch, add to this ticket's correctness scope (reviewed with the ticket's pre-dispatch duties): engine/codec/json_pointer.py array-index parsing must accept only ASCII decimal digits in canonical form, and every malformed index (non-ASCII digits, superscripts, over-long tokens) must raise PointerError. Consumers that catch PointerError (the schemas registry and the case-harness adapter after the CODEORG moves) must no longer see a bare ValueError. Provide fail-before and single-removal tests and a consumer-level test. This is a codec behaviour change, so record it in its own ADR. Harness: claude-code/claude-opus-5-5/coordinator.

## 2026-11-28T20:51:06Z — coordinator dispatch note (after FUND06)

PR-Identity: REPAIR01A

Branch stevenvitali/enargeia-v09-repair01a forks from the FUND06 tip (PR #60, ddca6ba0). Its PR targets that branch while #60 is open, else main. The header's `base_branch: current checkout` is historical. Read this contract's FUND04 paths through the dated CODEORG08 note in AGENTS.md: `engine/foundation/fund04` is now `engine/use_policy` (`evaluation`, `gate`, `registry`, `records`, `vocabulary` (was catalog), `scope_rules` (was rules), `entitlement`, `record_schemas` (was schemas)); tests are in `tests/engine/use_policy/` (fixture `policy_world`, builders in `tests/support/use_policy.py`). The codec is `engine.codec` (json_pointer for the F-042 scope note). Deliverable 13's landed FUND04 consumers now include ADMIN01A1, ADMIN01A2, ADMIN01B (engine.workbench, engine.workbench.commands) and FUND06 (engine.execution); find every importer of engine.use_policy and recheck their full suites. Follow docs/engineering/architecture.md and conventions.md. Preflight (coordinator, B43): the plan-method estimate of 127,247 is a recorded exception in `## Context admission`, admitted for one fresh Claude Code (claude-opus-5-5) worker, which stops before its context fills and never compacts. Host: Docker is responsive again (F-045 resolved), so the PostgreSQL tests run locally. Harness: claude-code/claude-opus-5-5/coordinator.

