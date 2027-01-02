# ADR-235: PROOF01A repair round 1: identity grain, B201 reuse and the module-family check

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF01A (144), branch `proof01a-fix1` from e65e3c19
- **Requirement ids:** REQ-NYCPERMIT-0001, -0002, -0003, -0006, -0007, -0008; REQ-P2-ONT-0010;
  REQ-P2-NYC-0001 … -0005 (the delivered and owed part of each is the per-ID table in
  `docs/build/runs/PROOF01A.md`, repair round 1)
- **Spec:** the PROOF01A packet (D203 `/x_types`, `/x_predicates`, `/x_module_templates/1`-`2`,
  `/x_profiles/0`-`4`, `/x_land_use`, `/x_evaluation_templates`,
  `/x_normative_execution_companions`; `/profile_cases`); prose §§2-4, 8; C202
  `F3_EntityLinkValue`, `F3_SubjectRef`, `AssertionProposalV2`; the review of PR #89 (CHANGES
  REQUIRED: MAJOR-1/2, MINOR-1..11) and the adversarial audit (F1-F10)
- **Amends:** ADR-234 §2 (authoring), §5 (registration rows), §6 (native types), §7 (identity),
  §8 (admission), §9 (envelope) and §10 (codebook). ADR-234 stays as written; where they differ,
  this ADR wins. Extends ADR-122 (the registry) with one seam (§4).

## Context

The review and the audit found that a wrong identity, a wrong reused type and a wrong clock all
registered: `author_module` copied any caller identity policy, so a source-record type could be
registered at an entity grain, and the fixtures used an invented grain
(`native_record_occurrence`, not a D201 `identity_scope_kind`). `Building` and `Parcel` bound to
any module declaring those names. `temporal_role` was decoded and never used. The ONT-REG routes
never ran the library checks. Admission receipts were bound to nothing, and the source-link
envelope re-implemented closed shapes instead of using the one validator. ADR-234 §5 named the
action word wrongly (`reuse_existing_entity_type`).

## Decision

1. **The identity grain is the row's pinned scope.** A type's bound identity policy must be the
   E201 `IdentityPolicy` whose id is the row's `identity_scope_kind`: `source_occurrence` for
   every NYC source-record row (`identity_grain_differs_from_row`). `registry_problems` requires an
   entity row to be exactly `real_world_candidate` (`entity_scope`), with registration action
   `reuse_existing_B201_type_with_exact_registry_version` (ADR-234 §5 corrected). The fixtures bind
   the D201 scopes. ADR-234 §2's "no identity policy is chosen by the owner" is narrowed: the
   pinned row has chosen the scope; only the policy's exact version and digest are the caller's.
2. **B201 reuse.** `AuthoringBindings.b201` names the exact B201 registry version. Every reused
   entity type binds only to it (`b201_registry_unbound`, `entity_type_not_b201`). A source-record
   type of another NYC module binds only to the module whose template declares it
   (`source_type_module_differs`). Given the registry's resolver, `authored_problems` (and the
   family check, §4) refuses a dependency type whose grain or definition is not the row's
   (`dependency_grain_differs_from_row`, `dependency_definition_differs_from_row`). So a
   `Building` declared as a native record, or with another meaning, is refused even in the named
   module.
3. **Temporal role.** Template placeholders must be the row's own (`time-<temporal_role>`,
   `evidence-<predicate>`, `identity-<type>`; `template_problems` names a swap). A clock is bound
   per role (`AuthoringBindings.clocks`): `clock_unbound`, `clock_bound_without_role` (a `time-`
   placeholder in `policies`), `clock_role_unused:<role>`. An authored version must carry one clock
   per role (`clock_differs_within_role`). Each evidence requirement must be that predicate's own
   (`evidence_requirement_differs`). No pinned role-to-extent table exists, so the extent is the
   caller's declared clock for the role. The registered E201 signature still carries only the
   extent: the role's durable home is D201 `predicate_revision.allowed_temporal_role`
   (D-PROOF01A-6 note).
4. **One shared check on every write path.** `OntologyRegistry.register_family_check(family,
   module_ids, check)` is a seam owned by `engine.ontology`. `create` and `revise` run the check
   after the signature checks pass, so the library and the ONT-REG routes (`ont_reg_4`/`ont_reg_5`
   return 422 with pointers) judge a version alike. The seam registers once, before any version of
   its modules exists. `engine.workload_profiles.register_workload_checks(registry, b201=)`
   registers `workload_module_check`, which runs `template_problems`, `conformance_problems` over
   `template_view(version)`, `inferred_bindings` and the same `authored_problems` path. ONT-REG
   does not depend on NYC. Nothing registers it in the shipped runtime, since `Runtime.ontology` is
   `None` (D-PROOF01A-10).
5. **Authoring refusals.** `author_module` reports these codes on top of ADR-234 §2's (§§1-3).
   The existing test that counted unbound refs now counts `synthetic_ref_unbound` 3 + n + 1 and
   `clock_unbound` n, and the entity refs are `b201_registry_unbound`. Its intent is unchanged.
6. **Admission receipts.** Owners answer an `AdmissionReceipt(guard, realm, tenant_id,
   profile_ref, receipt_ref)`. Each one must name its guard, scope and profile. Its ref must be
   exact, not the profile itself, and not another guard's receipt (`receipt_guard_differs`,
   `receipt_scope_differs`, `receipt_profile_differs`, `receipt_is_the_profile`,
   `receipt_reused`). The profile must be an exact `SemanticMappingProfile` (`profile_ref_kind`, a
   reading), and realm and tenant must be named (`scope_missing`).
   `AdmissionOutcome.unchecked_steps` names the D203 activation steps no guard asks:
   - population and temporal coverage;
   - the complete dependency closure;
   - evaluation, replay, impact and the final current-authority re-check.

   The eight `profile_cases` still pass.
7. **The envelope.** The subject (C202 `F3_SubjectRef`) and the link (`F3_EntityLinkValue`) are
   validated by `engine.schemas.schema_validator()`, giving `schema:<keyword>` at the instance
   path. The layer is now `workload_profiles -> ontology, schemas, codec, checkout`. The proposal
   holds only `AssertionProposalV2` members and needs `predicate`, `subject`, `value` and
   `object`. It must name exactly the expected `predicate_ref` (`predicate_differs`), and both
   handles must be of the caller's tenant (`ResolvedHandle`, `handle_tenant_differs`). Four
   existing case codes become the validator's: `schema:enum` for a new type name, and
   `schema:const`, `schema:additionalProperties` and `schema:required` for link shape faults.
8. **Occurrence identity.** A `KeyQualification` is bound to an exact `SemanticMappingProfile` of
   the plan's id, an exact resource ref and an epoch. It cites an exact ref for each pinned
   candidate-key test (`KEY_TESTS`: null, collision, multiplicity, reuse). Its row discriminator is
   one plain column: never a refused basis, an expression or a key component. `OccurrenceIdentity`
   keeps the selector, profile, resource and epoch. Whether the column is one the admitted native
   schema declares, and the evidence artifacts' kinds, are their producers' to say (no admitted
   schema or pinned evidence kind exists: D-PROOF01A-5 note).
9. **Native types and the codebook.** `string` no longer binds `concept`: a native code reaches a
   concept only through its codebook lookup (the LandUse attack is refused). Every `CodeReading`
   carries the status `candidate_requires_source_verification`, the source namespace and the
   dictionary version. The decoder reads every member as text (never `"None"`), closes the relation
   word to `equivalent_in_scope` and retains `operator_contract_ref`.
10. **Packet roots with no consumer here.** `/x_evaluation_templates` (frames, rubrics, truth
    labels, actual gate, extension obligation) and `/x_normative_execution_companions` (the D203
    execution journey and population contract/fixtures) are routed to their owners, not
    implemented (D-PROOF01A-9).

## Consequences

- Every regression fails on e65e3c19. Mutants: the reviewer's 27 (26 killed; M24 equivalent), the
  first run's 10 (all killed), and 40 removal mutants, one per repair (all killed).
- Callers of `author_module`, `KeyQualification`, `AdmissionOwners` and `source_link_problems` use
  the new shapes, and the test support follows them. No pinned fixture, digest or expected oracle
  value changed.
- Readings §§1, 3, 6, 8 and 9 join D-PROOF01A-5.

## Alternatives considered

- Hard-coding a B201 module id: rejected. No B201 registry version is pinned, so the caller names
  it and the check proves its content.
- Running the NYC check inside the ONT-REG owner: rejected. It would make the workbench depend on
  NYC, and library callers would bypass it.
- A role-to-extent table: rejected. None is pinned, so it would be invented.

## Revisit trigger

A pinned B201 registry version or role-to-extent table; a durable ontology store (D-FUND05-1); a
connected admission or handle owner; or an operator reading of D-PROOF01A-5.
