# ADR-122: The operational ontology registry: families, signatures, guarded lifecycle and codebook intervals

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** FUND05 (119)
- **Requirement ids:** REQ-P2-ONT-0001, REQ-P2-ONT-0002 (engineered and fixture layers only; the
  staging, runtime, native, autonomy and human layers stay at their gates)
- **Spec:** charter §§3, 3.1-3.3, 4, 4.1, 7 (ONT-C01); E201 `OntologyVersion`, `ReviewInput`,
  `x-semantic-guards`; D201 `Literal`, `Extent`, `TypeRef`, `PredicateRef`, §4.2/§4.6 (codec);
  C202 `AssertionProposalV2`; B201 `/horizons`.

## Context

FUND05 owns the operational ontology and type registry (`ONT-REG`): immutable module, type and
predicate versions under a current guarded lifecycle, with the H1-H8 families explicit and the
D1-D8 applications kept apart (AC1); endpoint, value, grain, cardinality, clock and payload
signatures enforced with no unvalidated extension JSON and no silent type, grain or cast upgrade
(AC2); exact decimals and producer identity preserved with native and logical references distinct
(AC3); and breaking changes declared, with codebook interval changes never remapping prior
meaning (AC4). The packet fixes the wire (E201 `OntologyVersion`) but not the reference
conventions inside it, the lifecycle's guards, the compatibility rule, how a proposal is checked
against a predicate, or where the D1-D8 map comes from. No source or code fixes a persistent store
the registry may write. These are the readings this ticket owns.

## Decision

1. **Families.** `engine.ontology.HORIZONS` is exactly B201 `/horizons` (a test compares the
   pinned document). `APPLICATIONS` maps D1-D7 to the families whose charter §3.2 grounding column
   cites them (H1: D1/D3/D7, H3: D2, H4: D1/D3/D7, H5: D1, H6: D4, H7: D5, H8: D6) and marks D8
   as the one cross-domain record/change service over every family. A module may declare only
   H1-H8 (the E201 enum); an application id is refused. `HELD_HORIZONS` = {H7, H8}: the charter
   says "horizon design now" for both and the ticket keeps the H7/H8 hold, so a module of a held
   family registers and is reviewed (design work) but its activation is refused
   (`horizon_held`). Registration and activation never activate a source, profile, schedule or
   entitlement.
2. **Reference conventions inside an `OntologyVersion`** (all with the E201 contracts URI): a type
   is an `OntologyType` ref whose id is `<module_id>/<type_id>`, unversioned for this version's
   own types and versioned (exact version and digest) for another module's type, whose module
   must be listed in `dependency_refs`; `dependency_refs` and `parent_ref` are exact
   `OntologyVersion` refs; a type's grain is its `IdentityPolicy` ref; a predicate's clock is its
   `TemporalPolicy` ref whose id is one of the D201 `Extent` shapes; a predicate has exactly one of
   an object type (a relation) or a literal type, one of the D201 `Literal` kinds except `entity`;
   the compatibility declaration is `InitialVersion`, `CompatibleAddition` or `BreakingMigration`
   (always exact). The decoder accepts exactly the closed E201 shape (tests derive the member set
   from the pinned definition).
3. **Identity.** A version's identity is the sole codec's `logical-artifact/1` digest of
   `{artifact: {kind, id, version}, schema_uri, document}` over the document as submitted. No
   second hash or serializer.
4. **Lifecycle.** Per realm, tenantless (an ontology module is shared engine meaning; per-tenant
   ontologies would be the excluded "arbitrary customer ontology editor"; the caller's current
   grant still decides every read and act). `create` (first version, no parent, `InitialVersion`)
   → `draft`; `revise` appends a version whose parent is exactly the head (`draft`; the active
   version keeps serving); `review` by a principal who is not the head's author, citing the
   published rubric and the exact computed impact (`approve` → `reviewed`, `reject` and
   `request_changes` → `draft`, `abstain` records only); `activate` the reviewed head (else a
   suspended version: its reactivation) by a principal who is neither its author nor the reviewer
   whose approval is in force (author, evaluator and approver are independent, E201
   `x-semantic-guards`), citing exactly that approval, the impact it approved (a reactivation cites
   the current, unchanged impact under the approval in force), every dependency active, no held
   family and any breaking change declared, superseding the version consumers were last served
   (active or suspended); `suspend` the exact active version and `retire` the module (final), both
   refused while another module's active version depends on it (`dependents_active`). Every
   refusal is made before any change. The impact is a digest-bound `OntologyImpact` ref of the
   candidate's compatibility with the version consumers were last served. Review ids count per
   module. Only an active version types anything (`resolve_type`).
5. **Compatibility.** Additions (types, predicates, families) are compatible; a removed type or
   predicate or any changed meaning (definition, grain, parents, endpoints, literal type,
   cardinality, temporal policy, evidence requirement), a removed family or a changed dependency
   set is breaking and needs an exact `BreakingMigration`, checked against the parent at
   registration and against the active version at activation. A consumer declares the exact
   version and predicates it was built against and gets a fit (its version or a compatible bridge)
   or a typed `Incompatibility`. Counts are taken in a `Frame` of exact versions, predicates and
   one grain, so module addition never changes an earlier frame's count (B201 §4.1 row 3).
6. **Conformance.** `check_proposal` checks a C202 `AssertionProposalV2`, parsed by the codec from
   original bytes and first checked by the caller's `structure` function (the C202 schema through
   the one schema validator, so every nested member is closed and typed at any depth), against its
   predicate (`predicate.id` = `<module_id>/<predicate_id>`, `version`
   = module version): `canonical` only for an active version and an exact match of endpoints at
   their grain (`identity_scope`, `output_grain`), literal type (decimal as an exact string; a JSON
   number is `inexact_number`), temporal mode and exact codec refs; `native_evidence` for a
   source-record subject of an entity predicate or an `inherited_native` value (retained, never
   upgraded); `refused` otherwise, with `unvalidated_extension` for any member outside the closed
   proposal. `check_batch` adds `one` cardinality per subject and extraction (different extractions
   may contradict and coexist, charter §3).
7. **Source-profile intervals.** A `ProfileBinding` binds an exact producer profile, resource,
   epoch, field and codebook version to a `concept` predicate of an active version, from
   `valid_from` until the next binding of that resource, epoch and field. Every binding starts no
   earlier than it is recorded and after every earlier start (a historical reading is a
   correction, not an interval change); `interpret` answers from the interval in
   force at the observation time; an unknown code is `unmapped`. The registry produces no profile.
8. **Store.** In-process (`OntologyRegistry`, one lock), like the policy registry and the
   rehearsal book. A restart-safe store behind the same interface is D-FUND05-1. FUND05 writes no
   table and adds no grant.

## Consequences

- The registry is a real, tested authority at the engineered and fixture layers; every unlanded
  operational surface stays denied (nothing is connected in the shipped runtime).
- Consumers (DATA02-06, DISC01, SEM01, RES01) call `check_proposal`, `check_consumer`,
  `frame_count` and `ProfileBindings` instead of re-deriving meaning; they keep their writers.
- The reference conventions, the D1-D7 → H mapping, the compatibility rule, the independence
  rule and the reactivation reading are readings of this ticket, open to REC.2 (D-FUND05-6). A
  `BreakingMigration` declaration is checked for exactness, not for which change it migrates.
- The registry carries each predicate's evidence requirement and compares it for compatibility;
  enforcing it against a proposal's support, and quarantining inference that depends on a changed
  codebook, are their owners' (D-FUND05-7).
- Process-local state is lost on restart (D-FUND05-1).

## Alternatives considered

- *Hand-rolled schema validation of proposals through `schema_validator`*: rejected for the
  library (it would make `engine.ontology` checkout-only); tests use it as an independent oracle.
- *Tenant-scoped modules*: rejected (fragments shared meaning; excluded customer ontology editor).
- *Allowing H7/H8 activation in the synthetic realm*: rejected; the hold is a scheduled gate, not a
  realm property (D-FUND05-4).
- *Retroactive codebook intervals for historical additions*: those are corrections (D202 owner),
  not interval changes.

## Revisit trigger

REC.2 rules on the reference conventions or the D-map; the H7/H8 hold is lifted (D-FUND05-4); the
durable store lands (D-FUND05-1); a consumer needs subtype-free or cross-scheme endpoint rules.
