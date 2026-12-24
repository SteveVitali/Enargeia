# ADR-185: Typed rules, transforms and pinned operator registry

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM02A (134), branch `sem02a-work` from the dispatch commit 79a431a1 (SEM03A tip 2c71b95d)
- **Requirement ids:** none (the packet's `requirements.json` is empty). The ACs are AC1, AC2 and AC3
  (fixture-verified), AC-UI (met at direct HTTP only; the mounted panels are D-SEM02A-3) and AC-AUTH.
- **Inputs:** the SEM02A contract and its dispatch note (2026-12-24T17:28:20Z) and the packet's owner sections
  (07 §3, R1.1, R1.2; 10_admin_api §4-6 and §17; 09 §4.1 and §4.2). From C202: `SemanticRule`, `TransformRule`
  with `Parameter_*`, `OperatorRegistryVersion`, `IRExpression`, `ConditionExpression`, `EmissionRule`,
  `NativeSubjectBinding` and `x_digest_contract`. From E201: the six `e201_semantic_*` operation rows.
  ADR-178 §2 (the closed-decoder oracle), ADR-182/183 (the in-process owner shape, exact decimals) and
  ADR-133 §5 (tenant scope).

## Context

SEM02A owns the immutable authoring and exact binding of typed semantic rules, transform rules and
operator registry versions (tag SEM-C05). It owns three create routes (POST on the collection) and three
item reads. There is no list, history or revision route. Compiling a `SemanticProgram`, binding it to a
registry snapshot, activating it and executing it belong to SEM02B. D202 owns the normative behaviour of
each operator.

No operator, rule or transform is executed anywhere. In the production schema registry, C202
`SemanticRule` and `OperatorRegistryVersion` are selections and `TransformRule` and its four `Parameter_*`
definitions are not. The packet's materialized closure is complete: 75 definitions are reached and none
is missing. The shell bundle has 6 compressed bytes left (F-054), and the transport refuses request
bodies over 16 KiB (F-055).

## Decision

1. **One library, `engine.semantic_rules`** (layer `semantic_rules -> schemas, codec`), in process and
   private to each tenant (D-SEM02A-1 owes the durable store).
   - `SemanticRules` records each body as one immutable version. The identity is opaque and comes from
     the command, never from the content (`scoped_id`). `seal` writes the C202 `ArtifactRef` (version `1`,
     the C202 schema version) and its `logical-artifact/1` digest through the codec. The digest covers the
     whole record with only `/artifact/digest` removed, and the client's `artifact` is replaced.
   - Two commands with equal bytes make two records.
   - A changed rule is a new record, never a revision of an old one. C202 says: "a codebook or rule update
     under the same ref is not a cache refresh".
   - A record can cite only records that already exist, by digest, so a cycle cannot be formed.
   - Every write takes a tenant. A tenantless grant is refused at the owner with 403
     `platform_scope_required` (D-OPS03-10).
   - No second codec, validator, registry or loader is added.
2. **Decoding and closure (AC-AUTH, AC3).**
   - `SemanticRule` and `OperatorRegistryVersion` are checked by the one `schema_validator()`. That
     validator also checks every `IRExpression` and `ConditionExpression` a rule holds.
   - `TransformRule` is checked by a closed decoder of exactly its pinned members, variants and
     constraints, including the `Parameter_*` definitions. The tests check it against
     `schema_registry().extend("SEMANTIC-RULES-TEST-ORACLE", ...)`; the production registry is not
     extended. The decoder is deliberately stricter in one respect: an integer member must be a JSON
     integer. JSON Schema 2020-12 counts `1.0` as an integer, but this decoder refuses it, so a float
     never reaches the codec.
   - The materialized closure is pinned by `test_materialized_closure.py`: 75 definitions, each equal to
     its packet selection, with the source SHA-256 values unchanged. Its roots are:
     - from C202: the three kinds, `IRExpression`, `ConditionExpression`, `EmissionRule` (its operator
       names), `NativeSubjectBinding` (the handle typing) and `AssertionProposalV2` (the emission ABI
       that must stay unchanged);
     - from E201: the six wire bodies, `Operation`, `Problem` and `ResourceState`.
   - Every other cited artifact is compared by exact identity through the `PinnedArtifacts` seam and is
     never read. This covers operator contracts and implementations, input and output schemas, geometry
     pipelines, conversion evidence, key namespaces and epochs, and model programs, task policies and
     result schemas.
   - AC3 runs the one validator over the journey's eight rules and its operator registry. The
     contract-case run passes, and its qualification claims no eligibility.
3. **Operator registry versions (AC1).**
   - The operator vocabulary is closed: the 14 `IRExpression` operators, the 7 `ConditionExpression`
     operators and the 2 `EmissionRule` operators, 23 in all. This is the 09 §4.2 table plus "Pure
     read/condition/emission operations remain registry-bound too" (07 R1.2).
   - The schema types `op` only as a string, so this owner refuses any other name (`operator_unknown`).
     That covers SQL, Python, shell, fetch and "latest".
   - Each operator is listed once per version.
   - `model_extract` and `model_classify` are never `deterministic`, and every other operator always is.
     C202 says: "SemanticProgram.deterministic is true iff no stochastic/model-dependent node exists".
   - `network_allowed: false`, `native_preservation_required: true` and the `D202.ValueResult` ABI are
     schema constants.
   - The contract and the implementation must be **reviewed** pinned artifacts. 10_admin_api says: "references
     reviewed implementation/contract artifacts; it does not execute uploaded code".
   - The input and output schemas must be pinned (either recorded or reviewed).
   - A record of this owner is never an operator artifact.
4. **Readings for the operator** (no number is named in the contracts; D-SEM02A-4).
   - A condition expression is bounded at depth 32 and at 1024 nodes. C202 says: "All recursive IR
     evaluation is depth/node/record bounded". The validator separately refuses nesting deeper than 128.
   - Each date format states a finest precision (`FORMAT_PRECISION`). A grammar may not declare a
     precision no format of it reaches. An `instant` needs an offset format, or a local-time format with
     a documented zone. 09 §4.2 says: "never invented UTC midnight".
5. **Transforms (AC1).**
   - The parameter variant is the operator's own (`CONFIG_OF`). The schema's `oneOf` does not tie the two
     together.
   - `operator_contract_ref` must be exactly the `contract_ref` of an entry with the same operator in a
     recorded registry version of the same tenant. That entry pins the implementation and the schemas.
     Another tenant's registry, another version and another operator's contract are all refused
     (`operator_contract_unregistered`).
   - A lookup maps each native code once, and its target is null exactly when the relation is
     `no_supported_mapping`.
   - A decimal grammar groups exactly when it names a group separator, that separator differs from the
     decimal separator, and its scale is at most its precision.
   - A date grammar lists each format once and names a zone and a tz database version exactly when the
     basis is `documented`.
   - A unit conversion has a non-zero factor and has an error bound exactly when it may round.
   - A key names each selector once.
6. **Rules (AC1, AC2).**
   - Each reference in a condition is typed by its slot:
     - a `normalize_text` or `normalize_geometry` node's `transform_rule_ref` names a recorded transform
       of that operator;
     - a `case` node's `condition_rule_ref` names a recorded condition rule;
     - a `parse_decimal` or `parse_date` grammar, a `convert_unit` conversion and a `lookup_codebook`
       codebook either name a recorded transform of that operator, which must agree with the node's
       precision, zone basis, invalid behaviour or units, or name a pinned artifact;
     - model and key references are pinned artifacts.
   - The trusted handle `$source_record` may be compared, preserved or tested for presence. It may never
     feed, at any depth, an operator that derives a value: a parse, conversion, lookup, normalization,
     key or model operator (`source_handle_derived`). C202 `NativeSubjectBinding` says: "model/rule
     cannot invent an entity or derive identity".
   - The selectors of a `valid_extent` rule follow its mode. An `unknown` extent claims no known kind or
     endpoint (F3: "no proposal invents known intervals").
   - A multiplicity rule has a measure rule exactly when it aggregates a declared measure, and it lists
     each witness once.
   - Binding a rule's operators to a registry snapshot is part of compiling the program (SEM02B).
7. **No latest fallback, and currentness.**
   - References resolve only by kind, ID, version and digest, plus the schema version when the reference
     carries one. A D202 `VersionRef` carries none.
   - A reference to one of this owner's kinds must name a recorded version of the same tenant.
   - A newer version, another digest, another schema version, another kind or another tenant's record
     never resolves.
   - A read judges the cited pinned artifacts again, and any cited record that is itself stale. What no
     longer holds is named as an omission (`<code>:<pointer>`, `cited_stale:<id>`), and the state's
     availability is `partial`.
   - Unknown authority is `partial` with `current_authority_unknown` on a read, and 503 on a create.
     It is never `available`.
   - The record itself never changes.
8. **Exact meaning (AC2).**
   - The HTTP form returns exactly the stored body. That covers F3 extents and their unknowns, the
     handle typing, the registry's ABI and owners, and the shapes of `ArtifactRef` and `VersionRef`.
   - A non-integer literal is stored and hashed as its exact decimal (never `repr(float)`). It is served
     as the float equal to it, or refused 503 `exact_number_unservable` (ADR-183 §9). That shared
     function is now `engine.workbench.resources.servable`; SEM03A's private copy was removed, and its
     behaviour is unchanged.
   - A NUL character or a lone surrogate in any text is refused.
   - No F1 use evaluation is made: authoring a rule is no act on a source.
9. **Owner and routes.**
   - The owner is `engine.workbench.semantic_rules`, under the purpose `semantic rules`.
   - The three creates are catalog mutations with the `collection_admission` precondition, installed
     with `with_handler`. They are **not** authoring kinds: `x-authoring-closure` names none of them. The
     dispatch note's "authoring kinds" wording is read as this (D-ADMIN01B-4 note).
   - The library's refusals map to 404, 409, 403, 422, 412 and 503.
   - A record's state offers no action and no link, because there is no route for either.
   - `Runtime.semantic_rules` is `None` in the shipped runtime, so every route is a typed 503.
   - No grant is added (F-018).
   - No panel is mounted (§10).
10. **Panels deferred (AC-UI).**
    - The SEM-C05 panels and the typed expression editor (D-ADMIN01A2-3) need a new mounted module, and
      the shell bundle has 6 compressed bytes left (F-054).
    - They are D-SEM02A-3, unblocked by D-ADMIN01A2-2 (code splitting). AC-UI is met at direct HTTP only.
11. **Transport limit (F-055).**
    - These fit under 16 KiB: a registry with the journey's 5 operators and the 7 transform operators
      (about 11 KB), every transform (at most 1.4 KB) and every journey rule (at most 1.4 KB).
    - These do not, and are refused with a 400 before any handler runs:
      - a registry binding all 23 operators: 20,137 bytes (each entry is about 863 bytes, so about 18
        entries fit);
      - a codebook of 200 entries: 17,094 bytes;
      - a condition near its node bound: 38,964 bytes.
    - D-SEM02A-5 records this; the transport is not changed.

## Consequences

- AC1, AC2 and AC3 are fixture-verified at the library and direct-HTTP layers. AC-UI is met at direct
  HTTP only (D-SEM02A-3). Compilation, activation, execution and integrated conformance (SEM02B, SEM05,
  PROOF04) are not claimed.
- Owed (§4, §11): D-SEM02A-1 (the durable store), D-SEM02A-2 (production seams), D-SEM02A-3 (panels and
  the expression editor), D-SEM02A-4 (the readings) and D-SEM02A-5 (the transport limit).
- No assertion of an earlier ticket was changed. SEM03A's `_servable` moved without any change in
  behaviour; its tests are unchanged and still pass.

## Revisit trigger

The durable store (D-SEM02A-1), the production `PinnedArtifacts` seam and runtime connection (D-SEM02A-2),
the panels and expression editor once load-on-selection chunks exist (D-SEM02A-3, D-ADMIN01A2-2,
D-ADMIN01A2-3), the operator's answer on the readings (D-SEM02A-4), a transport change for large bodies or
decimals (D-SEM02A-5, D-SEM01B-8), the registration of `TransformRule` in the production schema registry,
or SEM02B's compiler binding registry snapshots.
