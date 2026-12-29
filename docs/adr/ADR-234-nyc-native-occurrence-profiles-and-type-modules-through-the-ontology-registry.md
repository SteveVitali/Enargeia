# ADR-234: NYC native occurrence profiles and type modules contributed through the ontology registry

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF01A (144), branch `proof01a-work` from 174b4b8e
- **Requirement ids:** REQ-NYCPERMIT-0001, -0002, -0003, -0006, -0007, -0008; REQ-P2-ONT-0010;
  REQ-P2-NYC-0001 … -0005 (each the engineered profile contribution only)
- **Spec:** the PROOF01A packet (`normative.json` roots: `D203-contracts.json` `/x_profiles/0`-`4`,
  `/x_types`, `/x_predicates`, `/x_module_templates/1`-`2`, `/x_land_use`, `/x_evaluation_templates`,
  `/x_normative_execution_companions`; E201 `OntologyVersion`; `D203-fixtures.json`
  `/schema_instances/11`-`12` and `/profile_cases`); prose §§1-3, 8
  (`15_nyc_workload_places.md`); ADR-122 (the ontology registry)
- **Extends:** ADR-122 §2 (the registry's reference conventions) and §3 (literal types)

## Context

PROOF01A contributes the NYC native occurrence profiles, their type modules and the admission
boundary of the first workload. It is a contribution through existing owners: the profiles stay
templates (D203 §2: "templates are not actual profiles"), registration admits nothing, and
population, history, correction and composed runs are PROOF01B and PROOF04. Reading the pinned
members against the landed registry showed five conflicts:

1. The D203 module templates cite synthetic `KnowledgeDefinition` refs for identity, temporal and
   evidence policies and the compatibility plan. `OntologyRegistry.create` refuses them as they
   stand (`policy_ref_kind`, 83 problems): the registry's conventions (ADR-122 §2) need owner refs.
2. Two template predicates declare `literal_type` `geometry` and `native`; FUND05's
   `LITERAL_TYPES` held neither, though both are D201 `predicate_revision` storage value kinds and
   D203 §3 says "Predicate literal kinds are already supported".
3. The H3 template's `permit_references_footprint` targets the H2 type `NYCFootprintRecord` with
   empty `dependency_refs`; the H2 template uses `Building` and `Parcel`, which it does not declare.
4. FUND05's `check_proposal` refuses a value on a relation predicate, so it cannot judge the D203
   `SourceRecordHandle` envelope (a source link carried as an inherited native value).
5. The PLUTO LandUse lookup relation `equivalent_in_scope` is not a FUND05 `MAPPING_RELATIONS` member.

## Decision

1. **One library owner, no writer.** `engine.workload_profiles` (layer `workload_profiles ->
   ontology, codec, checkout`) reads exactly the owned members of the pinned `D203-contracts.json`
   (SHA-256 `88039bdd…`) through the codec's pinned loader and pointer, decodes every member closed
   (an unknown member, a missing one, an empty string or a number is refused), and checks the plans,
   the rows and the templates against each other (`Workload.problems()`; the pinned contract has
   none). It writes nothing: types and predicates are registered by `OntologyRegistry`, the sole
   writer, through its unchanged create path and ONT-REG routes.
2. **Authoring binds every synthetic reference; nothing is defaulted.** `author_module(template,
   AuthoringBindings(policies, dependencies))` replaces each synthetic policy and plan ref by the
   exact owner ref the caller supplies, and each non-own type by a versioned ref into the
   dependency module the caller names (which it adds to `dependency_refs`). An unbound ref is
   `synthetic_ref_unbound`; an unbound type `type_unbound`. No temporal policy, identity policy,
   evidence requirement, plan or dependency is chosen by the owner. The tests bind fixture refs
   (the `unknown` clock among them) only because a test must bind something; no owner chose them.
   `authored_problems` checks an authored version against its template.
3. **Template conformance is by exact row.** A template type must be a registered source-record
   row of the module's horizon with the row's exact definition; an entity type is never redeclared
   (`entity_type_redeclared`); each predicate's definition, subject, object, cardinality and
   literal type must equal its row, and every row of the module's own types must be present.
4. **Literal types `geometry` and `native` register** (`engine.ontology.LITERAL_TYPES`). The
   conformance check is unchanged: a canonical literal never has either kind
   (`literal_type_mismatch`), and an inherited native value stays native evidence.
5. **Registration rows are judged by class and the closed D201 domains**, never by spelling:
   source-record types are `source_record` / `source_occurrence` / `add_source_record_type`,
   entity types `entity` / `real_world_candidate` / `reuse_existing_entity_type`; a source-record
   target is a `source_link`, an entity target an `object`; a multi-type target, a cross-type
   identity and a literal with a target are refused; a `unit_rule` of `none` is never summable.
6. **Native type readings.** A profile field's native type allows these value kinds of its
   predicate: `string` → identifier, text, native or concept; `date_literal` → temporal;
   `integer_literal` → decimal; `geometry` → geometry. A field names a registered literal predicate
   or is a binding slot (`#binding:`) or unmapped; a required field is never unmapped; every bound
   field of one plan names one source-record type of the plan's family.
7. **Occurrence identity.** With no qualification a row is `observation_local` (continuity
   `unknown`, no recurrent counts, no refresh deduplication). Only a `qualified_key` with exactly the
   plan's key components and at least one exact versioned evidence ref is source-scoped; a content
   hash, latest timestamp, row order or post-hoc composite is refused by name; a plan whose key needs
   the row discriminator needs a bound source selector for it.
8. **The admission boundary.** `admission_outcome(owners, realm, tenant_id, profile_ref, now)` asks
   the `AdmissionOwners` seam for one exact receipt per guard in D203 order: current authority,
   metadata match, required bindings verified, key contract verified, reviewed, program evaluated.
   The first missing receipt is `blocked:<guard>` (the eight pinned `profile_cases` pass, including
   authority winning over metadata); all receipts give `eligible_for_owner_activation`, never an
   activation. A boolean or unversioned receipt is refused; no connected owners is the typed
   `unavailable:admission_owners_not_connected`; a failing owner leaves the outcome unknown (its
   error propagates). The later guards (coverage, closure, replay, impact) are owed (D-PROOF01A-3).
9. **The source-link envelope check is separate** from `check_proposal` (§Context 4):
   `source_link_problems` requires the exact envelope (`inherited_native` → `EntityLinkValue`,
   target kind `source_record`, `target_type` `SourceRecordHandle`, null object, the relation scope)
   and judges the subject and target by the actual registered type and version of the trusted
   handle (`HandleTypes` seam, answered by the native handle owner's `source_subject`), never by a
   new name in the inherited enum. No production seam is connected (D-PROOF01A-3).
10. **The LandUse codebook is kept as written.** Codes `01`-`11` read only as their source concept;
    an unlisted code is `unrecognized_code` and unmapped; the five native unknown states are kept;
    there is no broader building, tenant or unit use mapping. The relation `equivalent_in_scope` is
    not translated into `ProfileBindings` (D-PROOF01A-4).
11. **ONT-REG projection repair.** `module_state` shadowed its `served` predicate with the serving
    version, so any module head with a dependency raised `TypeError` on `ont_reg_2` (500). The
    serving version is now `serving`; a head whose dependency is not active reads `partial` with
    `dependency_not_active`. No existing assertion changed.

## Consequences

- H3 is created and read back through the ONT-REG create route; the authored H2 body is 16,340
  bytes before the context and gets the shared transport's HTML 400 (F-055, D-SEM01B-8), so H2 is
  proved through the library and H3 over HTTP. No panel (F-054): the mounted and staging legs are
  D-PROOF01A-1; the frontend version editor still lists FUND05's six literal types.
- Actual profiles, stream contracts and native schemas need admitted source metadata: nothing is
  recorded in `engine.native_contracts`, `engine.source_catalog` or `engine.semantic_knowledge`
  (D-PROOF01A-2). Authored modules are in process only (D-PROOF01A-6, with D-FUND05-1).
- Readings §§2, 4, 6-10 are provisional owner readings (D-PROOF01A-5).

## Alternatives considered

- Registering the templates verbatim by relaxing the registry's reference conventions: rejected;
  it would weaken FUND05's checks and register synthetic policy refs as if owners had chosen them.
- Extending `check_proposal` for the envelope: rejected; FUND05's relation rule is right for
  canonical relations, and the envelope is a native value whose target the handle owner vouches.
- Defaulting the temporal role to `unknown`: rejected (nothing defaulted); the caller binds it.

## Revisit trigger

An operator reading of D-PROOF01A-5; a durable ontology store (D-FUND05-1); a connected admission
or handle owner (PROOF01B, PROOF04); a change of the pinned D203 bytes; or a transport limit change
(F-055).
