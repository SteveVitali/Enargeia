# PROOF01A — NYC native occurrence profiles, type modules and admission boundaries

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin per briefs/durable-tools, ADR-173)
Started: 2026-12-29T07:50:00Z (approximate: after the 07:44:37Z dispatch; the first clock read was lost to a context compaction)
Closed: 2026-12-29T08:17:11Z

## Spec / Base / Branch / Config

Spec: docs/tickets/144_PROOF01A__nyc-native-occurrence-profiles-type-modules-and-admission-boundaries.md (incl.
the 2026-12-29T07:44:37Z coordinator dispatch note) and briefs/proof01a.md.
Base: 174b4b8e (the coordinator's PROOF01A dispatch on the EVAL01B tip).
Branch: proof01a-work (worktree /Users/stevenvitali/Enargeia-wt/proof01a); PR: opened by the coordinator.
Config: full implement-spec, autonomous, without push or PR. Live stage offline-only; production mutations none.
No model is called; no network, source contact, NYC data, held data or admission.

## Inputs read

AGENTS.md (through the EVAL01B repair round 1 note), SETUP.md, worker-context.md, the MANIFEST rules and row
144, the ticket contract and its dispatch note, the complete PROOF01A packet (normative.json decoded by its own
rule: every root equals its committed source at its selector; prose.md, requirements.json,
requirements-owner.json, landing-boundary.md), the FUND05 owner (`engine.ontology`: registry, signatures,
conformance, profiles, ADR-122), the native handle owner's `source_subject`, the D201 registry tables and the
ONT-REG route owner and tests.

## Deferrals read

No row names PROOF01A or PROOF01 (searched). Read in full D-FUND05-1, -5, -6, -7 and D-SEM01B-8, and the
SEM01C/SEM02B rows on the dispatch note's owners by search. Rule slip, recorded: the DEFERRALS file was read by
header and search, not line by line.

## Requirements

REQ-NYCPERMIT-0001, -0002, -0003, -0006, -0007, -0008, REQ-P2-ONT-0010, REQ-P2-NYC-0001 … -0005: each at its
engineered profile contribution (registration and refusal), never population, query, history or admission.

## Acceptance criteria

- AC1 (engineered): MET at the library and direct HTTP. Typed interface `engine.workload_profiles`; the sole
  writer stays `OntologyRegistry` (create through its unchanged path and the ONT-REG route). Current authority:
  the admission boundary asks owner receipts in D203 order and its disabled state is the typed
  `unavailable:admission_owners_not_connected`. Co-delivered UI: not mounted (F-054), so D-PROOF01A-1.
- AC2 (fixture-verified): MET. The eight pinned `profile_cases` pass through `admission_outcome`; plan, row,
  identity, envelope, template and codebook positives and negatives through the implemented entrypoints; H2 and
  H3 registered as drafts with their dependency closure; 10/10 removal mutants killed.
- AC3 (staging-verified): NOT MET, so met-engineered(D-PROOF01A-1).
- AC4 (human, keyboard, assistive, admitted sources): open, so met-engineered(D-PROOF01A-2).
- AC5 (universal gate): see the gap table.

## Plan

New library `engine/workload_profiles/` (vocabulary, source, registry_rows, profiles, admission, source_links,
modules, codebook); two literal types in `engine.ontology`; the guard tables; tests by behaviour; ADR-234.

## Test matrix

| behaviour | test |
|---|---|
| pinned bytes, packet equality, fresh copies, number refusal, other checkout | tests/engine/workload_profiles/test_pinned_contract.py |
| registration by class and closed domains (20 refusals, shapes, no summing) | test_registry_rows.py |
| plans keep native meaning; field/type/native-type refusals; occurrence identity | test_profile_plans.py |
| guard order over owner receipts; the eight `profile_cases`; unavailable; inexact | test_admission_boundary.py |
| `SourceRecordHandle` envelope and handle types | test_source_record_links.py |
| template conformance, authoring, H2/H3 registration, literal types never canonical | test_type_modules.py |
| LandUse codes, unknown states, no broader use | test_land_use_codebook.py |
| H3 over the ONT-REG routes; template and stale dependency refused (422) | tests/engine/workbench/ontology_registry/test_nyc_type_modules.py |

## Progress

- 2026-12-29T08:00Z (approx.): code and tests committed at 85634e34 (coherent point).
- Then the mutants, ADR-234, DEFERRALS, AGENTS and architecture notes and this closeout.

## Evidence log

- `make setup` exit 0; `engine.__file__` = the worktree.
- `make lint` exit 0 (ruff, format, mypy, wire check, tsc/eslint/prettier, review checker inventory/map/live PASS).
- Offline `-m "not pg"` (one process; `pgrep -f pytest` before each run): new suites 145 passed
  (tests/engine/workload_profiles 142, the HTTP file 3); tests/engine/workbench 1512 passed, 426 deselected;
  tests/engine/{ontology,semantic_proposals,semantic_knowledge,use_policy,execution,scheduling} 1122 passed,
  545 deselected; tests/architecture 355 passed.
- No PostgreSQL test was added or run (in-process registry, D-PROOF01A-6), so no guarded run was needed.
- Fail-before: the new tests on 174b4b8e fail at collection (`engine.workload_profiles` absent); the two
  changes to existing code are shown by their mutants (literal types: H2 registration errors; shadowed `served`:
  the HTTP read raised `TypeError`).
- Removal mutants (a `git archive` copy of 85634e34 under the session scratchpad, `.venv` symlinked,
  `engine.__file__` asserted inside the copy, one pytest at a time, each copy removed after): **10/10 killed**:
  served shadow (1 failed), literal types (1 failed, 5 errors), guard order (8), exact receipt (2), refused
  identity bases (4), native-type value kind (3), cross-type identity (1), envelope target type (2), lookup
  agreement (1), entity type redeclared (1).

## Fixes and changes outside the new modules

`engine/ontology/{vocabulary,__init__}.py` (`LITERAL_TYPES` + `geometry`, `native`; exports `E201_CONTRACTS`,
`TYPE_KIND`), `engine/workbench/ontology_registry/projection.py` (the shadowed `served` predicate, ADR-234 §11),
`tests/architecture/test_dependency_rules.py`, `docs/engineering/review/module-map.json` and
`docs/engineering/architecture.md` (the new layer). No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Mounted panel (F-054) and AC3 staging; editor literal types | D-PROOF01A-1 |
| Actual profiles, stream contracts, native schemas, catalog and meaning profiles; human legs | D-PROOF01A-2 |
| Production admission and handle seams; coverage/closure/replay/impact guards | D-PROOF01A-3 |
| LandUse relation vocabulary and profile bindings | D-PROOF01A-4 (PROOF01C) |
| Owner readings | D-PROOF01A-5 (ADR-234) |
| Durable registry rows | D-PROOF01A-6 (with D-FUND05-1) |
| H2 body over HTTP (16,340 bytes input) | D-SEM01B-8 (note) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 144 | added once the PR exists (BM-INDEX-01) |
| LEDGER CURRENT STATE | not edited (task instruction); PHASE LOG entry only |

## Evidence report

The pinned D203 contract decodes closed and agrees with itself; the templates register only after every
synthetic reference is bound by its caller, and registration stays a draft that admits and activates nothing.
Synthetic fixture success supplies no source, runtime, human or production evidence.

## Repair round 1 (2026-12-29T09:43:20Z, ADR-235)

Harness: claude-code/claude-opus-5-5/subagent. Branch `proof01a-fix1` from e65e3c19; no push, no PR.
Inputs read: AGENTS.md, the briefs (worker-common, proof01a, proof01a-fix1), the ticket contract and its dispatch
note, ADR-234, this run ledger, the review (CHANGES REQUIRED: MAJOR-1/2, MINOR-1..11) and the audit (F1-F10) with
their probes. DEFERRALS.md was read in full, all 1789 lines, sequentially; this replaces the first run's
search-only read (review MINOR-11).

**Note 2026-12-29T09:43:20Z (review MINOR-9):** AC1 above reads "MET". It is corrected to
**met-engineered(D-PROOF01A-1)**: the co-delivered task-specific UI is not mounted, and the profile-plan,
identity, admission and codebook surfaces have no HTTP read route (named in D-PROOF01A-1).

### Fixes

| finding | fix (ADR-235) |
|---|---|
| review MAJOR-1, audit F1 | identity policy id = the row's scope (`identity_grain_differs_from_row`); fixtures bind `source_occurrence` (§1) |
| audit F2 | entity reuse only to the named B201 version (`b201`), whose types must have the row's grain and definition (§2) |
| audit F3 | `OntologyRegistry.register_family_check` seam; `register_workload_checks` puts the same check on create/revise, so ONT-REG returns 422 (§4) |
| audit F4, review MINOR-2 | placeholders checked by row; role-keyed clocks; one clock per role in an authored version (§3) |
| audit F5/F10, review MINOR-7 | `AdmissionReceipt` bound to guard/realm/tenant/profile; distinct, not the profile; `unchecked_steps` (§6) |
| audit F6, review MINOR-1 | subject/link validated by `schema_validator()` (C202); predicate compared; closed members; tenant-scoped handles (§7) |
| review MINOR-3 | template test moves a predicate to another subject type (M16 killed) |
| review MINOR-4 | `string` → no `concept`; LandUse→`nyc:land_use_category` refused (§9) |
| review MINOR-5, audit F8 | readings carry candidate status, namespace, dictionary version; text-only decode; closed relation; contract ref kept (§9) |
| review MINOR-6, audit F7 | discriminator kept, a plain column, not a refused basis or key component; evidence per pinned key test; qualification bound to profile, resource, epoch (§8) |
| audit F9, review MINOR-10 | entity rows exactly `real_world_candidate`; action word corrected (§1) |
| review MINOR-8 | `/x_evaluation_templates`, `/x_normative_execution_companions` routed (D-PROOF01A-9) |
| review MAJOR-2 | the per-ID table below; owed parts in D-PROOF01A-7/-8/-9 and the notes |
| audit F11 (NUL, pre-existing) | not changed: the registry is the FUND05 owner's; reported to the coordinator |

### Requirement IDs: delivered and owed

| ID | delivered here (engineered/fixture) | owed (row) |
|---|---|---|
| REQ-NYCPERMIT-0001 | profile registration admits nothing; guard order over bound owner receipts; `unavailable` without owners | actual admission and receipts (D-PROOF01A-2/-3); human layer (D-PROOF01A-7) |
| REQ-NYCPERMIT-0002 | the five pinned plans decoded closed; versioned drafts; revisions judged by the same check | coverage versioning and staged migration (D-PROOF01A-7) |
| REQ-NYCPERMIT-0003 | NOW/BIS kept as separate plans with grain/key as written; observation-local identity unless qualified; `source_occurrence` grain | parser qualification on admitted data (D-PROOF01A-2) |
| REQ-NYCPERMIT-0006 | `summable` false under `unit_rule=none` | estimate/fee fields, uncertainty, never-sum on data (D-PROOF01A-7) |
| REQ-NYCPERMIT-0007 | statuses/types kept native (no concept without lookup); "not project or completed work" definition enforced; LandUse namespace kept | source-native counterexamples (D-PROOF01A-2); human layer (D-PROOF01A-7) |
| REQ-NYCPERMIT-0008 | each predicate's clock is the caller's clock for its row role; swaps refused | four clocks, semantic-change and live-cycle tests (D-PROOF01A-7); role storage (D-PROOF01A-6) |
| REQ-P2-ONT-0010 | nothing selects launch scope (fixtures are synthetic) | the selection statement (D-PROOF01A-8 (b)) |
| REQ-P2-NYC-0001 | H2/H3 modules and plans typed and registered as drafts | H1/H4 workflows (D-PROOF01A-8 (a), PROOF02); actual workload (D-PROOF01A-2) |
| REQ-P2-NYC-0002 | closed plans; observation-local identity; bound qualification; admission refusals | admitted profiles (D-PROOF01A-2); coverage/closure/replay (D-PROOF01A-3) |
| REQ-P2-NYC-0003 | source records at `source_occurrence`, Building/Parcel only from B201 at `real_world_candidate`; envelope asserts no identity; base/unit/billing refs kept | sentinel/placeholder cases and NumBldgs lineage on data (D-PROOF01A-2; PROOF01B/01C) |
| REQ-P2-NYC-0004 | LandUse codes, unknown states, candidate status on every reading; no broader use | versioned directional mapping (D-PROOF01A-4, PROOF01C) |
| REQ-P2-NYC-0005 | registration only through `OntologyRegistry`, family check on both write paths; envelope via the one validator; exact closure | D201 rows (D-PROOF01A-6); staging parity (D-PROOF01A-1); runtime connection (D-PROOF01A-10) |

### Evidence

- Offline (one pytest at a time, `pgrep -f pytest` checked first): workload_profiles, workbench/ontology_registry,
  ontology and architecture: see the PHASE LOG entry for counts. No PostgreSQL test was added or run.
- Fail-before (a `git archive` copy of e65e3c19 under the session scratchpad, `.venv` symlinked, `engine.__file__`
  asserted inside the copy): the new test files fail to import there (new API). Twelve old-API regressions, one
  per fix, written in the copy only, all fail: grain, fixture scope, B201, HTTP 422, swapped clock, one receipt,
  unchecked steps, envelope, LandUse concept, namespace, row-order discriminator, entity scope. The copy was
  removed afterwards.
- Mutants (a `git archive` copy of the repair head; one pytest at a time; the copy was removed afterwards):
  - the reviewer's 27: 26 killed, and M24 survives as an equivalent;
  - the first run's 10: 10 killed;
  - 40 removal mutants, one per repair: 40 killed. F2-depdef first survived; a test was added for it.
  - Total: 76 of 77 counted. Four of the first run's ten are the reviewer's M1, M26, M27 and M28, so there
    were 73 distinct runs and 72 were killed.
- Gap: audit F11 (NUL accepted by ONT-REG create) predates this change and lies in the FUND05 registry. It is
  not fixed here and is reported to the coordinator.

## Repair round 2 (2026-12-29T10:48:13Z, ADR-236)

Harness: claude-code/claude-opus-5-5/subagent. Branch `proof01a-fix2` from 0a3d4e0d; no push, no PR.
Inputs read: AGENTS.md, the briefs (worker-common, proof01a, proof01a-fix2), ADR-234, ADR-235, this run ledger's
repair-round-1 section and the focused re-review (READY WITH MINORS: MINOR-1..4 and three nits) with its mutant
scripts. DEFERRALS.md: the PROOF01A sections, the EVAL01B notes merged in at 0a3d4e0d and D-FUND05-1/-2 (a
targeted read; round 1 recorded the full one).

### Fixes

| finding | fix (ADR-236) |
|---|---|
| re-review MINOR-1, audit F11 (NUL in an ONT-REG create definition; FUND05, pre-existing) | not changed here: routed to the coordinator |
| re-review MINOR-2 (receipt kind) | a receipt of the `SemanticMappingProfile` kind is `receipt_is_a_profile`; no per-guard kind is pinned, so the trust in owners on other kinds is a D-PROOF01A-3 note (§1) |
| re-review MINOR-3 (key qualification) | `resource_ref` must be the cited F1 `SourceResource` (`qualification_resource_kind`), pinned equal to the admission desk's constants; whitespace epoch `qualification_epoch_blank`; D-PROOF01A-5 (d) note (§2) |
| re-review MINOR-4 (`profile_problems`) | `template=` the pinned plan; `predicate_bound_twice`, `required_predicate_unbound:<predicate>`, `template_profile_differs`; Q2 reports both (§3) |
| nit: other `AssertionProposalV2` members by name only | validated by `schema_validator()` against C202 `AssertionProposalV2`; issues inside those members reported (§4) |
| nits N3, N4 (type names outside the family; first registrant of module ids) | dated notes on D-PROOF01A-10 (§5) |

### Evidence

- Offline, one pytest at a time (`pgrep -f pytest` checked before each run; I waited while another session's
  pytest ran): workload_profiles + ontology + workbench/ontology_registry 415 passed; architecture 355 passed; the
  review checker's tests 356 passed. `make lint` exit 0 (inventory, map and live PASS). No PostgreSQL test was
  added or run.
- Fail-before: a `git archive` copy of 0a3d4e0d under the session scratchpad (`.venv` symlinked,
  `engine.__file__` inside the copy), given the three new test files plus a shim of only the new names (the two
  constants and an ignored `template=` keyword, no check): 16 of 16 new regressions fail; 212 pass. One earlier
  attempt failed at collection only (the names were missing). The copy was removed.
- Mutants on a `git archive` copy of 93a51df7 (`PYTHONDONTWRITEBYTECODE=1`, `engine.__file__` inside the
  copy, removed afterwards): 7 of 7 removal mutants killed (profile-kind receipt, resource kind, blank epoch,
  bound twice, required predicate, template id, other members); the re-reviewer's script rerun: 21 of 21 (R1-R21)
  and 5 of 5 adapted (M5a, M9a, M10a, M12a, M29a) killed. In all, 33 of 33.
- Changed test inputs (intent kept): the identity tests' `resource_ref` is the cited F1 form; `_codes` passes
  the template. No pinned fixture, digest or oracle changed.
