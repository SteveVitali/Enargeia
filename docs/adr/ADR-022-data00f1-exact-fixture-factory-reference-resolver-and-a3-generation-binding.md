# ADR-022: DATA00F1 exact fixture factory, reference resolver and the A3 generation binding

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F1
- **Requirement ids:** none owned (fixture producer contribution; `requirements-owner.json` has no roots, `schema.sql` is empty)
- **Spec:** ticket 114 Goal, Acceptance 1–5 and "Approved A3 contribution"; packet `docs/build/planning/v09/packets/DATA00F1/` (`companion.json` 30 selections, `scope`, `currentness`, `old_generation_scope_boundary`; `A3-approved-clarification.md`; `A3-fixture-consumption-binding.json`); manifest "Spec amendments applied" (A3); ADR-007, ADR-016, ADR-017/018, ADR-019/020/021; DEFERRALS D-DATA00F1-1..3

## Context

DATA00F1 must produce the 30 selected fixture records exactly (source order, types, nulls,
hashes), validate their schema shape through DATA00F0, refuse changed bodies/digests, wrong
schemas/versions/refs, missing records, reordered oracles and substituted scope, and, per the
operator-approved A3 binding, preserve the complete E201 `/records/150` generation wrapper and
its whole-body digest, supply exactly its four current fields, resolve every current reference
and keep the historical `/body/scope_vector` closure unavailable. It owns no operation, no
runtime check and no requirement id. The 30 records come from four registries with different
identity rules, and fifteen of them have no registered schema.

## Decision

1. **Library only** (`engine/data/data00f1/`): no database object, grant, route or operation
   (F-013 does not apply). It reuses FUND02 (codec, fixture codec, `logical-artifact/1`,
   `VersionRef`), DATA00F0 (`f0_validator`, `json_instance`, `require_fixture`) and, from
   DATA00J0, only the RFC 6901 helpers (`resolve_pointer`, `value_problems`, `escape`), the C202
   document identity and `SchemaLookupError`. No second registry, validator, codec, digest or
   loader; production code never imports SEM00F (the C202 registry is passed in).
2. **Pinned bytes** (`sources.py`): E201 fixture state, D201 and D202 fixtures and E201 journeys,
   each by the SHA-256 of its committed bytes. For E201 fixture state and D202 fixtures that is
   the `effective-index.json` `original_sha256`, not its `effective_file_sha256` (a documentary
   re-serialization after path rewrites outside `/records`; a test proves no selected record
   lies under a rewritten selector). Both the FUND02 exact view and the stdlib view are kept and
   every selected node must agree value for value.
3. **Forms and identity** (`selections.py`, `factory.py`): each selection's registry fixes its
   identity rule, verified with FUND02 only — E201 wrapper: `body_sha256` over `body` under the
   declared fixture codec (`digest_rule: whole_body`), realm `synthetic_contract_fixture`,
   `schema_ref` equal to the pinned target; D201 registry addition: exact members, declared codec
   `fixture-python-json-ascii/1` over `body`; D201 correction / D202 example owner record:
   `logical-artifact/1` (08_data_platform.md §4.2) plus the pinned example metadata. Every
   record's identity is also pinned (`CORPUS_IDENTITIES`), so a different self-consistent record
   at a selector is a substitution. Records hold their own deep copies; the parsed documents are
   private (read through `corpus.node()` copies and `corpus.resolver()`), so the process-wide
   cached corpus cannot be corrupted through an accessor. Only `load_corpus`/`load_corpus_bytes`
   (hash-checked bytes) yield a `pinned` corpus; the constructor is module-private and the
   internal `_produce` (used by tests on mutated views) yields an unpinned one. Self-digests *inside* E201 bodies (`/artifact/digest`) are
   owner semantics and are not checked: their conventions differ between producers (D-DATA00F1-3).
4. **Schema targets** are pinned by registered URI, version and document digest and resolved only
   through the composed registry (`require`). Bases: the wrapper's own `schema_ref`; a D201 owner
   kind (`CommitGroupReceipt`, `KnowledgeVectorValidation`); D201-fixtures `/imports/1` for the
   D202 `DependencyManifest` of `/correction_registry/8`; for the D202 example, its
   `definition: CommitGroupReceipt`, whose D202 `$defs` entry is exactly
   `{"$ref": "D201-contracts.json#/$defs/CommitGroupReceipt"}` (the alias is not registered;
   validating against its sole target is the same 2020-12 evaluation). Records whose source
   declares no schema (Coverage, ValidationReceipt, Schema, ResolutionView, AssertionVersion,
   the generation wrapper) carry `NO_SOURCE_SCHEMA` and a reason a test proves true. The two
   EffectAllocationManifest records carry `UNREGISTERED`: the D201 definition exists but DATA00F0
   did not register it, and this ticket does not register schemas (that is DATA00F0's, under
   its pinned inventory), so their schema validity is not claimed (D-DATA00F1-2).
5. **Companion oracle**: `corpus_problems` compares against the decoded companion strictly
   (value, type, key order, array order, null); only `/records/153`, whose companion encoding
   reorders members with equal values, compares by object equality (F-023 pattern).
6. **Resolver** (`resolver.py`): the E201 `/reference_resolution` order — C202 (SEM00F handles),
   then D201 `registry_additions`, then `correction_registry`; E201 records only by whole-body
   hash; native `{contract_owner, id, evidence_locator}` only to exactly one C202 body of that
   owner kind and id; a C202 `ArtifactRef` form (with `schema_version`) resolves only in C202.
   `Resolved.location` names the returned body (`…/body` for additions and E201 records), and a
   reference that fails is reported at every location where it occurs. References are exactly
   the closed forms (D201 `VersionRef`, C202
   `ArtifactRef`, D201 native batch ref); any other object naming an identity with a digest is
   `unsupported`, never skipped. Every candidate is verified under its registry's codec; a
   body that does not bind is a `conflict`; none is `missing`. Closure is transitive through
   D201/E201 bodies; a C202 body's closure is the loaded SEM00F fixture's. D202 scenario
   registry additions and D201 native `validated_record` rows are not searched (nothing in the
   current A3 closure needs them); a reference only they could resolve fails closed.
7. **A3 binding** (`generation.py`): `GENERATION_BINDING` holds the approved values (a test
   compares every one with the binding file). `prepare_generation(corpus, fixture,
   operation="arch_c04_4")` takes no selector, phase or scope and refuses any other operation or a
   differing caller-supplied binding; checks the pinned whole-body digest before mapping; then
   the wrapper fields and digest, the four fields, the full current closure, the three exact
   candidate equalities and the static identity agreements (manifest digest, generation id,
   A:2/B:2 vector, scope-vector projection, ordered receipts, the causal proof's vector and
   artifact), and each component's receipt resolves at one of the binding's receipt bodies whose
   `snapshot_id`, `component_digest` and `vector` equal the component's `snapshot_id`, `digest`
   and the knowledge vector (the receipt `status`, built data and execution stay DATA03B's).
   Unversioned `{id, version}` objects are not fixture identities: they are allowed only under
   `/body/release_candidate/publish_attempt` (the 16 F1 request-scope resource/field-policy,
   decision, lineage and retention versions, i.e. current authority resolved by FUND04/OPS03 and
   checked by A4's TX-P), listed as `GenerationInput.policy_version_refs`, never resolved here;
   anywhere else they refuse preparation. The retained `state_after_validate: ready` and `required_components_complete: true`
   are never consulted. `historical_resolution(..., selector="/body/scope_vector")` always ends in
   `HistoricalUnavailable` for `ContentManifest/fixture-content@1`, and fails closed if any
   source claims that identity. A prepared input is not A3 success and carries no ready
   transition, receipt, publish head, outbox, approval token, public field or selector mechanism;
   DATA03B's adapter validation, A4's TX-P checks and the composed A0→A6 run stay owed
   (D-DATA00F1-1).

## Consequences

- Downstream owners (DATA02A–DATA08, RES01B–RES04E, DATA03B, DATA06D) get exact, immutable copies
  with verified identities and, where declared, a structural schema pass — never eligibility.
- Two records lack a schema claim until the registration gap is decided; thirteen have no schema in
  any source, so their conformance is identity/digest only.
- The resolver is narrower than the full E201 rule; widening it is a later consumer's change.

## Alternatives considered

- Registering EffectAllocationManifest here under a `DATA00F1` registrar: rejected; it would be a
  second registration path outside DATA00F0's reviewed inventory.
- Checking E201 bodies' own `/artifact/digest` under `logical-artifact/1`: rejected; RepairPlan
  `/records/174` uses another convention, and those digests are their owners' semantics.
- Pinning the planning "effective" file hashes: rejected; they are not the committed bytes.
- A first-hit-only resolver without digest verification: rejected; it could return a body that
  merely claims an identity.

## Revisit trigger

An operator/coordinator decision on D-DATA00F1-2 or D-DATA00F1-3; DATA03B consuming
`prepare_generation` (D-DATA00F1-1); any consumer needing D202 scenario-registry or native
`validated_record` resolution; any change to the pinned fixture bytes or the A3 binding.
