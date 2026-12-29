PR-Identity: PROOF01A

# PROOF01A — NYC native occurrence profiles, type modules and admission boundaries

This PR implements docs/tickets/144_PROOF01A__nyc-native-occurrence-profiles-type-modules-and-admission-boundaries.md
(chain row 144), including the 2026-12-29T07:44:37Z dispatch note. The decision is ADR-234.

## Requirements

REQ-NYCPERMIT-0001, REQ-NYCPERMIT-0002, REQ-NYCPERMIT-0003, REQ-NYCPERMIT-0006, REQ-NYCPERMIT-0007,
REQ-NYCPERMIT-0008, REQ-P2-ONT-0010, REQ-P2-NYC-0001, REQ-P2-NYC-0002, REQ-P2-NYC-0003, REQ-P2-NYC-0004,
REQ-P2-NYC-0005 (each at the engineered profile contribution).

## Acceptance layers

- **AC1 engineered** at the library and direct HTTP; no panel (F-054): D-PROOF01A-1.
- **AC2 fixture-verified.** The eight pinned profile cases, the plan/row/identity/envelope/template/codebook
  positives and negatives; 10/10 removal mutants killed.
- **AC3** is met-engineered(D-PROOF01A-1). **AC4** is met-engineered(D-PROOF01A-2).

Registration never admits a source. Nothing is defaulted: every synthetic policy, plan and type reference of a
template is bound by its caller, and an unqualified row is observation-local. No runtime grant ships (F-018).

## What changes

- New library `engine/workload_profiles/` (layer `workload_profiles -> ontology, codec, checkout`): the pinned
  D203 members, registration rows, profile plans and occurrence identity, the admission guard order over owner
  receipts, the `SourceRecordHandle` envelope check, template conformance and authoring, the LandUse codebook.
- `engine.ontology.LITERAL_TYPES` gains `geometry` and `native` (never canonical literals).
- ONT-REG: the module state of a head with dependencies no longer raises (shadowed predicate).
- Guard tables, module map, architecture, AGENTS note, ADR-234, D-PROOF01A-1…6, notes on D-FUND05-1/6/7 and
  D-SEM01B-8.

## Verification

make lint 0; offline new suites 145 passed; neighbours workbench 1512, ontology and semantic/policy/execution
1122, architecture 355 passed; no PostgreSQL test added or run. CI: pending (coordinator records at push).

## Repair round 1 (ADR-235)

Fixes review MAJOR-1/2, MINOR-1..11 and audit F1-F10 (F11, a NUL accepted by ONT-REG create in the FUND05
registry, predates this change and is reported, not fixed). Identity policies are the row's pinned scope
(`source_occurrence`; entities `real_world_candidate`); entity reuse only to the named exact B201 version, its types
checked for the row's grain and definition; per-role clocks and row placeholders; a module-family check seam in
`engine.ontology` runs the same NYC check on create and revise, so ONT-REG returns 422; admission receipts bound to
guard, realm, tenant and profile, with `unchecked_steps`; the source-link envelope validated by the one schema
validator with predicate, closed members and tenant checks; bound key qualifications; candidate-status codebook
readings. AC1 is corrected to met-engineered(D-PROOF01A-1). New rows D-PROOF01A-7..10; notes on -1, -3, -5, -6.

### Requirement IDs: delivered and owed (repair round 1)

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

Changed existing assertions (intent kept): the unbound-ref count (clocks and B201 now have their own codes); four
envelope cases now report `schema:<keyword>`; identity fixtures carry the evidence mapping, profile, resource
and epoch; fixture grains are the D201 scopes and temporal bindings moved to `clocks`.

## Repair round 2 (ADR-236)

Fixes the focused re-review's MINOR-2..4 and its three nits. A guard receipt of the `SemanticMappingProfile`
kind (any version, any id) is refused; no per-guard receipt kind is pinned, so owners stay trusted on other kinds
(D-PROOF01A-3 note). A key qualification's resource must be the cited F1 `SourceResource` (pinned equal to the
admission desk's constants) and its epoch non-blank. `profile_problems` takes the pinned plan as `template=` and
refuses two fields on one single-valued predicate and a required predicate left without a required field. The
other `AssertionProposalV2` members of a source-link proposal go through `schema_validator()`. Nits N3/N4 are
dated notes on D-PROOF01A-10. MINOR-1 (audit F11, the FUND05 registry's, pre-existing) is routed to the
coordinator. Changed test inputs (intent kept): the identity tests' `resource_ref`, and `_codes` passes the
template.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
