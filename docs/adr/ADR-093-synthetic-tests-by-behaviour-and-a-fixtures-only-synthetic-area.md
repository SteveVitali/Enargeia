# ADR-093 — Synthetic tests by behaviour, a fixtures-only synthetic area and two recorded renames

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG11B (115o), B45
- **Requirement ids:** B45; CODEORG11B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115o_CODEORG11B__synthetic-test-readability.md (incl. its dated coordinator
  notes of 2026-11-26T06:27:26Z, 2026-11-27T04:27:18Z, 2026-11-27T05:08:32Z,
  2026-11-27T05:20:26Z and 2026-11-27T05:52:44Z); ADR-069 §7, §8; ADR-071 §2; ADR-077 and
  ADR-091 (the discipline followed); ADR-089, ADR-090 (the names the tests use); ADR-092 (the
  time limit used); ADR-026–ADR-034 (the invariants, unchanged)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

After CODEORG11A the synthetic-fixture tests were still grouped by review round:
`tests/engine/synthetic/contract_cases/test_e1_repairs.py`, `test_repair01c_recheck.py`,
`test_repair01c_second_audit.py`, `test_repair01c_final_recheck.py` and
`tests/engine/synthetic/corpus/test_review.py`, `test_recheck.py`, `test_second_audit.py`,
`test_adverse.py`. They imported fakes and helpers from each other in a four-level chain and from
their conftests; fixture names (`fixture`, `corpus`, `companion`, `report`, `validator`, `raw`,
`document`, `loaded`) were unqualified; docstrings narrated the review round ("Pre-repair",
"On 1145c35c …", "Finding N"); several parametrized cases had generated ids (`cut0`, `0`,
`_cyclic_list`) (APP-TESTS-01/-02/-04/-05/-14/-15/-18/-19/-20). The coordinator routed four
further items here: the `REALM == REALM` tautology, the `f0_validated` field name, the
`not a sealed f0-validated build` text and the unused contract-case conftest fixtures and
decoder copy with the duplicated `_entry`/`_row`/`_assignment` helpers.

## Decision

1. **Files named by behaviour.** The eight round files are deleted and `corpus/test_a3.py`
   becomes `corpus/test_generation_inputs.py` (it tests `engine.synthetic.corpus.generation_inputs`;
   A3 is a design-contract id, not a file name). Contract cases: `test_conformance.py` (the 83
   cases and each problem code), `test_case_forgery.py` (consistent, subclass, hook and
   between-check forgeries), `test_non_json_rows.py`, `test_member_order.py`,
   `test_pinned_assignments.py`, `test_report_passing.py`, `test_record_reads.py`. Corpus:
   `test_corpus.py`, `test_handles.py`, `test_corpus_seal.py`, `test_generation_inputs.py`,
   `test_c202_resolution.py`, `test_reference_resolution.py`, `test_source_pins.py`,
   `test_record_identity.py`, `test_record_schemas.py`, `test_inventory.py`. Each test function
   moved with its body unchanged (only fixture renames and the support names below), so each
   invariant is in one file. The three module-map `create` rows (`test_case_forgery.py`,
   `test_corpus_seal.py`, `test_generation_inputs.py`) exist.
2. **Names.** Ticket ids leave test names: `…sem00f…` → `…journey…`, `…fund02` → `…the_codec`,
   `…through_f0` → `…through_the_schema_validator`, `test_a3_…` → `test_preparation_…` /
   `test_generation_inputs_…`, `the_a3_closure` → `the_current_closure`. Generated case ids get
   `pytest.param` ids (the short reports, the non-plain row rewrites, the cyclic values, the
   three candidate equalities). Every rename is in
   `docs/build/reports/CODEORG11B-proof/test-id-map.json` (174 renamed, 22 new, 0 lost).
3. **Support, fixtures only.** `tests/engine/synthetic/support.py` holds the fakes, forgeries
   and builders used by more than one file (`FakeFixture`, `FakeRegistry`, `ARTIFACTS`,
   `EXACT_PROBLEM`, `journey_with_records`, the SEAM-PACKET-POS case pins, `AlwaysEqual`,
   `leaves`/`set_leaf`, the corpus companion decoder `decode_corpus_companion`, `plain_source`,
   `Rebuild`, the E201/D201/binding paths, `WRAPPER`/`WRAPPER_INDEX`, `forged_wrapper`,
   `corpus_with_record`, `corpus_problem_codes`, and the review-journey packet decoders);
   helpers used by one file stay private in it. The conftests declare fixtures only, with
   qualified names: `journey_fixture` (one session fixture in `tests/engine/synthetic/conftest.py`
   for all three areas, replacing `fixture`, `c202_fixture` and `loaded`), `composed_validator`,
   `case_report`, `corpus_companion`, `fixture_corpus`, `corpus_source_bytes`,
   `rebuild_corpus`, `altered_binding` (the two identical `altered` fixtures of the A3 and
   second-audit files, now one), `journey_source_bytes`, `journey_document`, `journey_copy`,
   `journey_recipe`, `journey_packet_root`, `journey_interface_audit`. `tests/engine/synthetic/`
   joins `FIXTURES_ONLY_AREAS` in `tests/architecture/test_support_imports.py` with a seeded
   control per sub-area (20 cases); the one seed that named the deleted `test_e1_repairs` names
   `test_case_forgery` instead (same form).
4. **Duplicates removed** (routing note of 2026-11-27T05:52:44Z). The contract-case conftest's
   unused `companion` and `registry` fixtures, its copy of the shared-fixtures companion decoder
   and `file_bytes` are removed (the schema tests keep their own decoder of that packet, ADR-091
   §3). `case_row`/`case_assignment` (the schema memo tests' and the adapter tests' `_row` /
   `_assignment`) are one copy in `tests/support/contract_cases.py`; `c202_entry` (the adapter
   tests' `_entry`) moves from `tests/engine/schemas/support.py` to `tests/support/schemas.py`;
   both areas import them from there.
5. **Two recorded output changes, no other engine change.**
   - `CaseOutcome.f0_validated` / `CaseReport.f0_validated` are `schema_validated` (routing note
     of 2026-11-27T05:08:32Z), the name of the one validator, consistent with
     `FixtureCorpus.schema_validated` (ADR-090 §5). Meaning and derivation are unchanged
     (identity with `schema_validator()`). Every consumer is updated: the engine module and the
     six assertions of `test_report_passing.py` that read the field (inventory `FIELD_RENAMES`).
     New pin: `test_the_validator_record_is_named_schema_validated` (the field list and the
     property; control `field-rename-reverted`).
   - `prepare_generation_inputs`'s detail for an unsealed corpus without problems,
     `not a sealed f0-validated build`, is `not a sealed schema-validated build` (routing note
     of 2026-11-27T05:20:26Z; it supersedes ADR-090 §4 for this one text). No earlier test
     pinned it; `test_an_unsealed_corpus_without_problems_is_named_not_schema_validated` pins the
     full detail (control `output-text-reverted`). The other output texts ADR-090 §4 lists stay
     byte-equal.
6. **The tautology** (routing note of 2026-11-27T04:27:18Z). `assert REALM == REALM` is
   `assert REALM == "synthetic-fixture"`: the qualification test pins the realm's literal value
   (control `realm-literal-changed`).
7. **Scoped state.** The moved tests change process state only through `monkeypatch` (or
   `monkeypatch.context()`), on the same declared seams as before; the in-place rewrites act on
   fresh corpora built in the test, never on a session fixture. Timing bounds use
   `tests.support.deadlines.time_limit` (ADR-092) and the child-process `output_after_ready`;
   no SIGALRM.
8. **Docstrings.** Module docstrings state the invariants of their file; the narrated
   provenance is replaced by the invariant with the ADR, finding or mutant id last. Exact
   production strings and expected values are unchanged.

## Assertions and patch targets

No assertion is removed or weakened. The source inventory
(`docs/build/reports/CODEORG11B-proof/assertion-inventory.json`) matches 755 of 758 old
conditions verbatim (after the renames above) and maps 3 by hand: the tautology made meaningful,
and two conditions whose duplicate copies became one (`isinstance(row, dict)` in the one
`case_row`; `isinstance(roots, dict)` of the removed unused decoder copy, kept by the two
remaining decoders). Distinct asserted conditions go from 628 to 635. Every `setattr` patch of
the moved tests and of both consolidated conftest fixtures still intercepts
(`docs/build/reports/CODEORG11B-proof/controls.json`, 22 of 22 decisive on an isolated copy):
redirecting the patch to a throwaway object fails each of the 14 tests whose outcome depends on
it; the two whose outcome does not (the read-ahead `Popen` wrapper and the never-called corpus
resolver spy) are shown to intercept by making the patched object fail when reached and by
seeding the guarded violation (preparation reading the corpus's own resolver). The other six
controls revert the two renames, change the realm literal, drop the fixtures-only area and seed
a conftest and a test-module import.

## Consequences

- No test module under `tests/engine/synthetic/` imports another test module or a conftest, and
  the architecture test enforces it there; D-CODEORG02-1's synthetic part is done (CODEORG12B
  closes the row with the general scan).
- A consumer that read `f0_validated` must read `schema_validated`; there is none outside the
  package and its tests (no alias is left, ADR-069 §7).
- `test_generation_inputs.py` is the largest file (about 550 lines): it is one module's tests.

## Alternatives considered

- **Keep `test_a3.py` and add the moved A3 tests to it.** Rejected: the module-map `create` row
  names `test_generation_inputs.py`, and a design-contract id is not a file name (conventions
  rule 2).
- **Keep the round files' tests in their files with new names.** Rejected: the same invariant
  stayed split across rounds (for example the forgery tests in four files).
- **A compatibility property `f0_validated`.** Rejected: no consumer needs it (ADR-069 §7).

## Revisit trigger

CODEORG12B's general import scan subsumes the fixtures-only area entries; a new consumer of the
contract-case outcomes outside the package; any test that must bound work inside one C call
moves to a child process (ADR-091).
