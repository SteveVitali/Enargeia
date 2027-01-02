# ADR-339: What reviews of recent tickets found, and how the segment library answers

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** dispatch note of DATA06A; ADR-330, ADR-331

## Context

The dispatch note asks that an ADR names the answer to each.

## Decision

| finding | answer here |
|---|---|
| The design may have a field or profile for it | The 14 digest profiles of D201 were read: none is for segments (ADR-333 §1). `digest_subject` uses the DDL's own `canonical_segment` and `index_segment`; `validation_receipt_id`, `validator_digest` and `index_manifest_digest` are ADR-335 §2. D201 registers no kind for a plan, validation or manifest of segments, so three are reserved |
| Newer truth is never overwritten | Nothing is replaced: octets, plans, members and manifests are only added. The one question is what an old octet or an older range could bring back: a barrier is judged now (ADR-338 §4), and a range that is taken is refused |
| A landed rule is reused | Accepted rows by `read_accepted`, retention by `stated_retention`, circles by `has_cycle`, record kinds by `as_stored`, edges and coverage by the lineage owner's types, seals and records by the kernel's and the projections' functions, the job by `require_effect_authority` |
| The schema validator refuses one container in two places | One document is validated, the caller's use. Plans and manifests are no D201 schema and are only sealed by the codec |
| A recorded thing is judged by its own cut | A parent in another scope is judged by the cut of the commit that rests on it, not by now; a closure after the asked cut is not told |
| An owner that raises, or answers something else | Witness, use and store: only a plain `True`, or the one type, counts |
| Hostile sizes | Before a body is read (rows), before octets are fetched (recorded length, plus one octet), and before a row is decoded (columns, rows, groups, the decoded size that the footer states: 256 MiB). A page that lies about its size can only be in octets that have the sealed SHA-256 |
| One order of locks; the clock after a wait | ADR-335 §5 |
| Doubles hide the database | Each statement has a PostgreSQL case; each change of a row in a test asserts that it changed one |
| A root of its own | Each database test registers a job for each scope with a ledger of its own, opened then |
| Whole-tree scans | dependency table, module map, Django-free list, seal writers, disabled kernel (two name lists) |
| Each guard has a mutant | `docs/build/reports/DATA06A-proof/mutants.py`; what has run is in the run ledger |
| Records quote the design | quotations are from 08 and D201 at the places named |

AC3 asks for proof "through its named landed consumer". There is no landed consumer. The library is not imported by production code, and a test says so. DATA06B (181), 182 and 183 are the named ones.

## Consequences

- None beyond the ADRs before.

## Revisit trigger

A review finds one of these again.
