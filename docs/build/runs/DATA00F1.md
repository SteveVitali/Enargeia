# Run ledger — DATA00F1 Exact shared immutable data fixture factory

- **Spec:** `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` (no dated notes) and its packet `docs/build/planning/v09/packets/DATA00F1/`: `companion.json` decoded in full (all 210 dictionary entries used, 39 object templates; `proof.typed_value_equal: true`), `owning-sections.md`, `schema.sql` (empty), `requirements-owner.json` (no roots), `A3-approved-clarification.md`, `A3-fixture-consumption-binding.json`; `closure.json`/`budget.json` as provenance. Header lines "Documentary candidate … No implementation done." are satisfied by the manifest sequence and the build authorization (LEDGER GATE DECISIONS B1).
- **Base:** `stevenvitali/enargeia-v09-data00f0` @ `0cd2d4c5ff8823f17c9595cb4c5c362afda36a9b` (chainTip; PR #14 → main; #3–#13 merged by the operator)
- **Branch:** `stevenvitali/enargeia-v09-data00f1`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T09:04:52Z (first clock read)
- **Closed:** CLOSED_AT
- **ci:** CI_LINE

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). No OPEN row is unblocked by this ticket:

- D-SEM00F-2 (H): its open legs are SEM04E/SEM05 (runtime rejection, integrated journey); unchanged.
- D-DATA00J0-1 (H): journey legs → DATA00J1/J2/J3, PROOF04; unchanged.
- D-DATA00J0-2 (V): verified by DATA00F0; `date -u +%F` at closeout is 2026-11-17, the opening date, so the flip stays owed to the first later-dated boundary (F-005), as the row says.
- The FUND/AMEND/SEM00F runtime and human rows (P) and the later-activation skeletons: not touched by a static fixture library.

**Opened:** D-DATA00F1-1 (H), D-DATA00F1-2 (D), D-DATA00F1-3 (D). **Closed:** none.

## Requirements

None owned (`requirements-owner.json` has no roots; `schema.sql` is empty). Owned duty (ticket Goal, Acceptance, "Approved A3 contribution"; companion `scope`, `currentness`, `old_generation_scope_boundary`; A3 binding):

- R1 produce the complete selected 30-record corpus exactly (source order/types/nulls; source hashes; deep equality with the companion);
- R2 validate actual schema shape through DATA00F0 (`f0_validator`); unavailable imported inputs block conformance; no fabricated bodies, no runtime effects;
- R3 refuse changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope;
- R4 A3: preserve the complete `/records/150` wrapper and whole-body digest; supply exactly the four fixed current fields; every current reference resolves; historical `/body/scope_vector` stays unavailable (no `fixture-content/1` body invented, no A2/B2 substitute); no current approval, gate or authority;
- R5 current semantic validity and runtime transactions remain the named owners (static production only).

## Acceptance criteria

| AC | text (ticket "Acceptance and tests") | required layer |
|---|---|---|
| AC1 | Exact schema/body/ref/hash fixture production and the complete selected 30-record corpus; source order/types/nulls; source hashes/deep equality | fixture |
| AC2 | Validate actual schema shape against DATA00F0; SEM00F keeps the C202 corpus; unavailable imported inputs block full conformance; no fabricated absent bodies or runtime effects | fixture |
| AC3 | Reject changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope; current service checks stay their owners | fixture |
| AC4 | Preserve historical fixture-scope:1 fields, separate corrected A2/B2 fields; no old fixture-content body; complete A3 binding; entire wrapper and whole-body hash; historical missing-body operations unavailable; every current consumed reference resolves | fixture (static); A3 adapter/A4/composed legs are later owners' |
| AC5 | Meaningful tests, ticket/companion reread, self-review/gap repair, actual CI/PR/evidence, protected build-memory append; source/human/public claims stay gated | engineered + process |

## Plan

1. `engine/data/data00f1/sources.py`: four pinned fixture documents by committed-bytes SHA-256; FUND02 exact + stdlib views; per-node value agreement.
2. `selections.py`: the 30 selections in companion order (form, owner, consumers, pinned schema target or a stated no-schema reason), pinned identities.
3. `factory.py`: all-or-nothing production (`produce`, `load_corpus[_bytes]`, realm `synthetic-fixture`), per-form identity rule via FUND02, schema validation via `f0_validator`, ordered oracle `corpus_problems`.
4. `resolver.py`: exact reference resolution in the E201/A3 order, closed reference forms, per-registry verification, transitive closure.
5. `generation.py`: fixed A3 binding; `prepare_generation`, `generation_problems`, `historical_resolution`.
6. Tests mirror under `tests/engine/data/data00f1/`; ADR-022; deferrals; AGENTS note.

## Test matrix

| AC | tests (tests/engine/data/data00f1/) |
|---|---|
| AC1 | test_corpus: decode uses every dictionary entry; corpus == companion in order (owners, consumers); key-order relaxation exactly `/records/153`; every record is the whole original node (wrapper members in order); pins = committed bytes = effective-index `original_sha256`, no selected record under an applied rewrite; identities follow each registry's rule |
| AC2 | test_corpus: every declared target registered at the pinned version/digest and valid; schema bases are the sources' declarations (D202 alias, D201 imports, example metadata); no-schema/unregistered claims true; E201 `schema_ref` = target; test_consumers: imports only owners, registry/validator via DATA00F0 |
| AC3 | test_adverse: changed bytes; body with old digest; changed digest; rehashed body (substitution + schema); realm/rule/schema_ref; registry-addition codec/subject/members/digest; owner-record logical digest; example expectation; missing record; wrong schema version/digest/target/document; unregistered claim; repeated/foreign selection; oracle missing/extra/repeated/reordered/changed body/type/null/order/owner/consumers; swapped records = substitution; view disagreement; identity pins = selections |
| AC4 | test_generation: binding = approved file (both copies); wrapper and digest preserved, historical field and oracle metadata retained; closure covers every reachable reference and re-resolves; operation/binding fixed; C202 fixture realm/authority; historical unavailable (+ fail closed on a claiming source or registry); wrapper digest before mapping; old scope as current; missing/mismatched fields, receipts, natives, unsupported forms; ready metadata no rescue; conflict in closure; changed equality source; consistent drift vs pinned values; immutable input; test_resolver: forms, order, no kind/id substitution, conflicts, every failure listed, per-registry verification |
| AC5 | full `make lint`/`make test`; author mutation probes; independent review |

## Progress

PROGRESS

## Gap table

GAPS

## Evidence log

EVIDENCE

## Evidence report

REPORT
