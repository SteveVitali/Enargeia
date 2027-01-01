# DATA02E — Typed content and partition inspection service

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-01T03:19Z (dispatch 2027-01-01T03:10:35Z)
Closed: @CLOSED@ (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/159_DATA02E__typed-content-and-partition-inspection-service.md with its dispatch note, plus briefs/data02e.md and
briefs/worker-common.md.
Base: d0ff5a94. Branch: data02e-work in /Users/stevenvitali/Enargeia-wt/data02e (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res04b`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the DATA02E packet; canonical §8, §11.1, §11.3, §16.2; 10_admin_api.md; the D202 fixtures named by the ticket; the E201 shapes of the three routes;
the storage SQL; `canonical_content`, `canonical_commits`, `semantic_acceptance`, `normalization`, `causal_lineage`, `repair_runs` and the newest read owners of the workbench.

## Deferrals read

**Not the whole file**: the rows the dispatch note names, with their later notes (deviation below). Opened D-DATA02E-1 to -6. Closed D-DATA02C-3. D-DATA02A-5 is PARTIAL. Notes on 9 others.

## Requirements

Contributor only. Consumed, not owned: REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010.

## Acceptance criteria

- **AC1 (engineered): met.** One reader over the landed decoders, inspection, group rule, use rule and release holds. No second decoder, validator, digest or writer.
- **AC2 (fixture-verified): met for what is this ticket's.** Cases below.
- **AC3 (staging-verified): met-engineered(D-DATA02E-5, D-DATA02E-6).** Three routes, checked against the E201 and D202 shapes, and one view driven by keyboard in Chromium: nothing connected, a commit that is not there,
  both forms, 201 partitions, pages of bytes, missing and changed content, a use that ended. There is no command here, so there is no precondition to look up and no unknown effect.
- **AC4 (staging-verified): met-engineered(D-DATA02E-5).** Changed digest, changed policy epoch, use, control and repair, in the snapshot and after it; cursors of an old epoch. Fences, roots, cancellation, lost answers and
  idempotency do not apply: these are reads.
- **AC5: met.** Gap table below. Synthetic fixtures only.

| case | what it shows here |
|---|---|
| schema example 10 (inline manifest) | behaviour: served by the commit route and as bytes, equal member by member to the fixture |
| schema examples 15, 16 (partitions), and 11, which pins them | behaviour: each served whole, equal member by member; their pages put together are the exact bytes, and the digest is made again |
| oracle rules: exact sets; unknown is not false; a schema pass is no semantic pass | followed: bodies are compared whole; "nobody can say" is never an absence; `structural` only, no verdict on meaning |
| oracle rules on recomputation, generated IDs and execution clocks | do not apply: nothing is computed or generated |
| that the meaning of these bodies is right | schema only; the act judges it (ADR-285) |

## Plan

1. The library: who may be told, exact bodies. 2. Its SQL and database cases. 3. Three routes. 4. The view and browser specs. 5. Self-review, mutants, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Who may be told; withheld, held, unknown, other tenant, staged | `tests/engine/content_inspection/test_who_may_be_told.py` | yes |
| Exact bodies, damage, missing partitions, oracle cases | `test_exact_bodies.py` | yes |
| One partition against its manifest | `tests/engine/canonical_content/test_single_partitions.py` | yes |
| The same reader over PostgreSQL (10) | `test_stored_content_pg.py` | **no** |
| Three routes against the wires; pages, cursors, refusals | `tests/engine/workbench/content_inspection/` | yes |
| The view by keyboard, axe, 320 px, 200% text | `frontend/tests/browser/accepted-content.spec.ts` | yes |
| The record configuration | `frontend/tests/unit/knowledge/accepted-content.test.ts` | yes |

## Deviations and incidents

- **No PostgreSQL test has run.** Every guarded try was refused with 75 (@PG@).
- **DEFERRALS.md and LEDGER.md were not read in full**, as the task asked: they are too large for one context. The named rows with their notes and the ledger's end were read.
- **The commit route takes a `cursor` that E201 does not list**, because its own answer gives one (ADR-309 §5, D-DATA02E-1).
- **Two landed tables of names changed**: the disabled-kernel test lets `engine.content_inspection` import the name `ASSERTION` from `engine.semantic_acceptance`; the dependency rules have the new layer.
- **`path_name` moved** out of the lineage projection into `engine/workbench/path_names.py`, so that both owners name an artifact in one way.
- **The schema validator cannot follow D202's relative references from E201**, so the route tests check a D202 body from D202's own base.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**: the dispatch forbids the first, and the row needs the PR number.
- **Self-review found and fixed**: a commit with missing partitions checked its whole manifest once for each partition; a refusal about a stored body was told without judging again who may be told; rows that disagree about who
  may be told gave a reason of their own, which says that there is a change; the first and last keys of a partition entry were not compared with what was judged.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

@EVIDENCE@

## Gap table

| gap | disposition |
|---|---|
| Members of the wire | D-DATA02E-1 |
| Readings for the operator | D-DATA02E-2 |
| Other kinds of artifacts, a view in the operations module | D-DATA02E-3 |
| Containment of damaged content | D-DATA02E-4 |
| PostgreSQL evidence | D-DATA02E-5 |
| Connection, staging, index, timing | D-DATA02E-6 |
| The commit receipt routes and open repairs | D-RES04B-1, RES04E (165) |
| The other ARCH-C03 views | D-DATA02A-5 |
| Composed stateful acceptance | DATA07 (184), DATA08 (198) |
| Code map and conventions (B45) | followed: `docs/engineering/architecture.md` has the new package; names by responsibility, one import path for each symbol |
| Operating clauses | dates from `date -u`; harness in the header and trailers; append-only records; layers stated; hosted CI is the coordinator's |
