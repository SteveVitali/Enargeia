# ADR-324: What a release manifest pins, and who states each part

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-ELE-0008
- **Spec:** canonical v0.9.1 §11.1; 08 §4, §5; D201 `EngineReleaseManifest`, `ReleaseScope`, `KnowledgeVectorValidation`, rules 1, 12, 13, 15, 33; D201-fixtures `schema_examples/13`, `digest_vectors/5`, `digest_vectors/6`; D-DATA02A-6, D-DATA03A-6

## Decision

### 1. One judgement

`candidate_problem` judges a manifest against a generation as it is now: its shape and both digests, the generation, the vector, the proof of the vector, and the components. Validation, TX-P and the fixed synthetic generation (ADR-327) all ask it. Both digests are the codec's (`release-manifest/2`, `release-effect/2`). Neither covers the attempt, so another attempt at the same publication is the same effect.

### 2. A validation is a record, and the only candidate

`arch_c04_4` stores one sealed `GenerationValidation` with the whole D201 manifest that may be published. The last one of a generation counts. It says that the rows held at that moment what the generation recorded. It approves nothing. A generation whose rows do not hold and that was never valid is `failed`.

### 3. The pins of a scope

08 §4: "Generation pins accepted canonical vector, query compiler, ontology/mapping/resolution and every required physical component snapshot/digest".

| member | who states it |
|---|---|
| `native_acceptance_refs`, `mapping_refs` | the accepted bodies by the cut |
| `ontology_refs` | the registry's module of each predicate that is used |
| `policy_epoch_at_build` | the control row of the scope |
| `resolution_ref`, `coverage_ref`, `compiler_ref`, and the uses under which it is served | `PublicationSources`, which a composition supplies |

No owner of a resolution view, of the coverage of a scope or of the registered compiler has landed. Each missing answer is refused by its name (`scope_views_unstated`, `compiler_unstated`, `serve_use_unstated`), and so is one that raises or has another type. **So nothing can be published today outside tests**, whose sources are fixtures (D-DATA03B-1).

The serve uses must name every resource and field policy of every accepted assertion (`use_not_covering`).

### 4. What is refused because nobody can prove it

- **A scope in which nothing was accepted.** D201 rule 1: "zero is known-before-first only with coverage proof". No owner gives one, so a cut without an accepted assertion is `scope_without_assertions`, and a zero is never written.
- **A scope of the tenant before its first commit.** 08 §4 says of the release tables: "All scope rows included, even empty scopes." No record says whose a scope is before its first commit, so such a scope is in no vector and no release names it. A release claims nothing of it (D-DATA03B-1).
- **A vector of several commit groups.** D201 shows what `group_membership_digest` is over for one group, its receipt. For several, nothing states it, and REC.2 decides (D-DATA02A-6): `group_membership_undefined`. A tenant whose scopes had their last commits in different groups can therefore not publish.

- **The `text` component.** 08 §7: "Text search uses a versioned language/parser/configuration and GIN `tsvector` over permitted selected fields". The DDL needs a `language` and a `configuration_ref` for each row of `search_projection`, and nothing in the packet names one. Missing is one registration: the configuration with its version, language, parser and permitted fields, given by the operator. Until then every capability that needs it is refused (`component_unbuilt`), no release requires it, and the index `search` stays listed as disabled (D-DATA03A-1).

### 5. The oracle

| case | result | layer |
|---|---|---|
| `schema_examples/13`, the release of A:2 and B:2 | `manifest_problem` finds nothing; written again from its parts it is the same document | behaviour (`test_manifests.py`) |
| `digest_vectors/5` and `/6` | the two digests, exactly | behaviour |
| each way in which it becomes false: generation, vector, order, a doubled scope, proof, component missing, optional, of another snapshot, digest or schema | refused by its name, also with digests that were computed again | behaviour |
| `current_use_bindings/serve` | asked in every scope at its epoch; denied, unknown, another act, another epoch, none | behaviour (`test_gates.py`) |
| the example's component digests and locators | placeholders of the example | schema only |

## Consequences

- A release whose mapping, resolution or coverage changed is another release, with another digest.
- The registry answers that the rows were made with are pinned by the generation (ADR-321 §2).

## Alternatives considered

- **Fill in "no resolution" ourselves.** The design's example has a `ResolutionView` of its own for that. Writing one would state a fact about identity in the name of an owner that has not landed.

## Revisit trigger

The owner of resolution (RES02A on), a coverage owner, or REC.2's ruling on the group digest.
