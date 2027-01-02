# ADR-327: The fixed synthetic generation and its one import

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001
- **Spec:** the approved A3 clarification and its binding (`docs/build/planning/v09/packets/DATA03B/`); ADR-070 §1, ADR-071 §1, ADR-090; D-DATA00F1-4

## Context

One production module may import from `engine.synthetic`, for five names. The corpus can also raise `CorpusSourceError`, which is none of them (coordinator note of 2026-11-27).

## Decision

1. `engine/generation_releases/fixed_generation.py` is that module. Its row is in `SYNTHETIC_IMPORT_EXCEPTIONS` and in `import_exceptions` of the module map, with a seeded control for another importer and for a sixth name. The package root does not import it, so nothing else loads the synthetic package.
2. **The allowed names stay five.** `prepare_generation_inputs` itself now turns an unreadable binding into its own `GenerationInputsError` (`binding-altered`), which is one of them.
3. `validate_fixed_generation(corpus, current)` takes the sealed corpus and the generation as its owners state it now. The caller chooses no record, field, scope or phase. All four current fields go through the judgement that a stored generation gets (ADR-324 §1), and then current authority is asked. `state_after_validate` and `required_components_complete` are words of the fixture and are not read.
4. It records nothing and gives no token. The historical scope is always refused, and the current one never stands in for it.

| negative of D-DATA00F1-4 | answer |
|---|---|
| A3-OLD-SCOPE-AS-CURRENT | `historical_scope_unavailable`; the old scope is no candidate |
| A3-VECTOR-GENERATION | `candidate_vector_differs`, `vector_validation_differs`, `candidate_generation_differs` |
| A3-COMPONENT-RECEIPT | `components_incomplete`, `candidate_components_differ`, `components_differ`, `component_receipts_differ` |
| A3-CURRENT-AUTHORITY, A3-A4-CONTROL-DRIFT | whatever the current owner refuses |
| A3-A4-CANDIDATE-DRIFT | `candidate_components_differ`, or the digest that is not its own |

Each ends before anything could be written: the function has no connection.

## Consequences

- No route leads to it. `arch_c04_4` over HTTP validates stored generations; a composition that has the corpus (DATA08, PROOF04) calls this function. The ordered sequence A0 to A6 is theirs.

## Alternatives considered

- **A sixth name.** It would widen an exception that exists to stay closed, for an error whose meaning the fifth already has.

## Revisit trigger

DATA08's composition.
