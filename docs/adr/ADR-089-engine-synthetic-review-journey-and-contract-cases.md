# ADR-089 — `engine.synthetic`: the review journey and the contract cases

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG10A (115n), B45
- **Requirement ids:** B45; CODEORG10A AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115n_CODEORG10A__engine-synthetic-review-journey-and-contract-cases.md
  (incl. its four dated coordinator notes); ADR-069 §2, §7, §8; ADR-070 §1; ADR-071 §1, §3;
  ADR-072 §1; ADR-088; ADR-016, ADR-019–ADR-021, ADR-026–ADR-030 (their decisions are kept;
  names change as listed here)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The populated C202 review journey lived in `engine/semantics/sem00f` (a package that held only
this fixture) and the C202 contract-case run in the remainder of `engine/data/data00f0`, which
CODEORG09 left as "the case harness". Both are synthetic-fixture code named by ticket (APP-01,
APP-03). The realm literal and the C202 pin were written twice (APP-10), `Problem` and
`SchemaAssignment` named different concepts in different packages (APP-09), owner fields held
ticket IDs as if they were domain data (APP-20), the journey found its document with
`Path(__file__).parents[3]` (APP-05), its inline-binding walk parsed constant pointers with
`str.isdigit` outside the codec (D-CODEORG03A-2), and several guards banned the old names by
substring (APP-TESTS-06). The move must not change any fixture byte, pin, refusal, journey
result, registry resolution or contract-case outcome.

## Decision

1. **Layout.** `engine/synthetic/__init__.py` documents the realm and holds `REALM`
   (`"synthetic-fixture"`), the one owner of the realm value; it imports no subpackage.
   `engine.synthetic.review_journey` (`source`, `records` ← `registry`, `integrity` ← `journey`)
   and `engine.synthetic.contract_cases` (`conformance` ← `adapter`, `assignments`,
   `member_order`). `engine/semantics/` and `engine/data/data00f0/` are deleted; no alias is left
   (ADR-069 §7). `engine/data/` keeps only `data00f1` until CODEORG10B.
2. **Names.** `load_fixture`/`load_fixture_bytes` → `load_journey`/`load_journey_bytes`;
   `run_c202_adapter` → `check_contract_cases`; `C202_ASSIGNMENTS` → `CASE_ASSIGNMENTS`;
   `C202_MEMBER_ORDER` → `CASE_MEMBER_ORDER`; `AdapterReport`/`AdapterRefusal` →
   `CaseReport`/`CaseRefusal`; the case `Problem` → `CaseProblem`, the journey's `Problem` →
   `IntegrityProblem`; the journey's `SchemaAssignment` → `ArtifactSchemaAssignment`; the journey's
   `PointerError` subclass → `JourneyPointerError` (still a subclass of the codec's). Each package
   root declares `__all__` and no longer lists its own modules (FOUNDATION-SRC-21): the former
   `data00f0` package names `adapter`, `assignments`, `member_order` (now the submodules
   `conformance`, `assignments`, `member_order` of `contract_cases`) and the journey names
   `journey`, `registry`, `source` (now `integrity`, `records`, `source`) are reached as
   submodules, not package names. This drops
   three `test_public_names_exist` parametrizations (`[adapter]`, `[assignments]`,
   `[member_order]`); they tested the double export this finding removes.
3. **Pins owned once.** The journey's `C202_SOURCE` takes its path, SHA-256 and `$id` from
   `engine.schemas.C202` (synthetic → schemas is allowed); its value is unchanged. The contract
   cases' `SYNTHETIC_REALM` and the journey's `REALM` are both `engine.synthetic.REALM`.
4. **Provenance as data.** `SCHEMA_VALIDATION_OWNER`/`SEMANTIC_BODY_OWNERS` and the assignment
   fields `schema_validation_owner`/`semantic_body_owner` become `SCHEMA_VALIDATION_PROVENANCE`/
   `SEMANTIC_BODY_PROVENANCE` and `schema_validation_provenance`/`semantic_body_provenance`;
   `FIXTURE_BODY_OWNER` becomes `FIXTURE_BODY_PROVENANCE`. The values (`"DATA00F0"`, `"SEM00F"`,
   …) are unchanged: they are the planning packets' owner records, compared with those packets by
   the tests.
5. **Checkout.** `read_source` reads under `engine.checkout.repository_root()` unless a root is
   given; a missing checkout is a `source-path` refusal, as an unreadable file was. The support
   mode stays checkout-only. `engine/checkout.py`'s "the one way" sentence is scoped: the corpus
   (CODEORG10B) and the workbench (CODEORG12A) still count parents until their moves.
6. **The inline-binding walk (D-CODEORG03A-2).** The four constant binding locations become key
   paths and the proposal/sidecar locations are built as key tuples, walked with the journey's own
   `at` (which reports the first missing node). No pointer string is parsed outside the codec;
   the reported pointer is built with the codec's `escape`. Problem codes, paths and details are
   identical (differential, and a test over escaped tokens). `_locate` stays as ADR-016 recorded
   (object members only, tokens unescaped by the codec).
7. **Anti-forgery scaffolding unchanged (APP-25).** `conformance.py` is moved unchanged apart
   from names; its docstring now states the invariant first (a report passes only for exactly
   the 83 pinned cases, taken unchanged from the committed bytes, validated by the one
   validator; no caller value vouches for itself) with the ADR ids last.
8. **Output text kept.** Problem details that name `SEM00F` ("SEM00F schema assignments are not
   exactly the pinned artifacts", "no SEM00F artifact record at this body pointer", "SEM00F
   record schema assignment differs") and the `require_passed` message are outputs of the case
   run; they are kept byte for byte so no outcome changes. Only comments and docstrings drop
   ticket IDs.
9. **Guards retargeted, not vacuous (ADR-072 §1).** The data00f1 ownership guard forbids
   `review_journey.__name__` and resolves `from engine.synthetic import <subpackage>`; the schemas
   no-fixture guard is an AST scan for any import of `engine.synthetic` (named through
   `review_journey.__name__`) over the package walked recursively; the schemas E1 guard
   (`review_journey_import_violations`) covers every former form against the journey's own name;
   the journey's realm closure guard and the contract cases' "never imports the journey" guard
   are AST scans. Each derives its target from a module object, asserts it inspected a
   non-empty set, has seeded controls, and has a test that fails on a target no module has. The
   shared scan is `tests/support/imports.py` (`reaching`), its second and later consumers being
   these guards.
10. **Dependency rules.** `KNOWN_EDGES` is empty (the three re-export edges were the last); the
    re-export special case (`SYNTHETIC_REEXPORT_*`, `reexport_reach`) is removed because no
    known edge may reach the synthetic layer at all, and its four seeded controls are retargeted
    at the same import forms through the real `engine.synthetic` packages. The pending
    removed-edges assertion (CODEORG04 routing note) becomes `removed_edge_recurrences`: no live
    import re-creates any removed edge of the plan, with a seeded control per removed edge and
    form. The pinned-name controls seed their own forbidden edge. `SYNTHETIC_IMPORT_EXCEPTIONS`
    stays empty.
11. **Child processes** build their imports from module objects (`__name__`, `__module__`).

## Consequences

- One import path per symbol; one realm value; one C202 pin. `engine.synthetic` has no
  production importer; the exception table is empty until DATA03B.
- Consumers (tests, the probe script) use the new names; historical records keep the old ones.
- The case-run problem texts still say `SEM00F`; renaming them is a behaviour change for a later
  ticket that owns that output.

## Alternatives

- Keep `REALM` in `review_journey` and import it in `contract_cases`: rejected, the contract cases
  would import the loader package they are designed never to import.
- Parse the binding pointers with `engine.codec.resolve_pointer`: rejected, its error names the
  whole pointer, while the journey reports the first missing node (a changed problem path on a
  mutated journey).
- Leave the re-export rule with empty tables: rejected, its controls could no longer be seeded.

## Revisit trigger

CODEORG10B moves the corpus (its `REALM`, `Problem`, `SchemaAssignment` and `FixtureSourceError`
names, and the remaining checkout adopter); a ticket that owns the case-run output may rename the
`SEM00F` problem texts.
