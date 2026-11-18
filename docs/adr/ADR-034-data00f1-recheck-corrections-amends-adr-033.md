# ADR-034: DATA00F1 recheck corrections (amends ADR-033)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** DATA00F1
- **Requirement ids:** none owned (as ADR-031)
- **Spec:** ticket 114; ADR-031 §5; ADR-032 §1; ADR-033 §1, §2, §3

## Context

A recheck of PR #22 at `c1dc2eb0` returned PASS-WITH-FIXES. All 10 findings of the second audit
(ADR-033) are closed. The recheck raised 2 minor findings and 3 nits. The reviewer's model and
effort are unverified. ADR-033 is immutable, so its corrections are recorded here.

- **Minor 1.** `ReferenceResolver.resolve` read its input more than once. `_parse` parsed a
  `dict(value)` snapshot, but the reported key and the placeholder test came from separate
  `value.get(...)` reads. A `Mapping` that iterates as a genuine C202 `ArtifactRef` while `get()`
  returns `Forged/forged/9/000…` was RESOLVED with the forged key and the genuine body's location.
- **Minor 2 (test gap).** Removing `corpus.resolver`, `record.schema_result` or
  `record.references` from `factory._seal_content` survived the whole suite.
- **Nit 3.** Relaxing member order in A3's committed-node comparison (`a3._committed_wrapper`)
  survived the suite.
- **Nit 4.** AGENTS.md said A3 "never [uses] `corpus.resolver`". In fact A3 takes the C202
  locator from `corpus.resolver.c202_locator`, as ADR-033 §3 states.
- **Nit 5.** D-DATA00F1-1 did not say why ADMIN01B (116) is not the trigger of its coordinator leg.

## Decision

1. **`resolve` reads its reference once.** After the existing non-`Mapping` refusal, `resolve`
   takes one `dict(value)` snapshot. The form, the parsed reference and the reported key all come
   from that snapshot. When the reference parses, the key is the parsed identity
   (`kind, id, version` and the digest, or the C201 digest's `hex`): exactly the identity that is
   looked up and verified. When it does not parse, the key is the snapshot's members as written.
   The placeholder test uses that key. `_parse` now takes the snapshot and makes no copy of its
   own.

   The other option was to require `type(value) is dict` and report anything else as
   UNRESOLVED. It was not chosen. The snapshot closes the forgery without narrowing the accepted
   input, and keying on the parsed identity also covers a varying nested digest object.
2. **The seal is shown to cover the three fields.** No code change. New tests rewrite each field
   in place with `object.__setattr__`, using an equal value that is another object and without
   re-sealing. Each test asserts that `passed` becomes False and that A3 refuses the corpus as
   `corpus`.
3. **A3's member-order comparison is shown to be decisive.** No code change. A new test forces
   `passed` to True and gives A3 a records/150 record with its members reordered, at the top
   level and inside `/body`. Values and node hash stay the same. The test asserts the
   `wrapper ... not the committed node` refusal.
4. **AGENTS.md is corrected.** The DATA00F1 paragraph now says that of `corpus.resolver`, A3
   takes only the C202 locator, and that every answer from it is verified (ADR-033 §3).
5. **D-DATA00F1-1 gets a dated note.** ADMIN01B (116) lists SEM00F, DATA00J0, DATA00F0 and
   DATA00F1 as dependencies, but it reuses only `f0_registry()`/`f0_validator()` and uses no
   reference interface. The trigger stays SEM02A (134).

No honest-path result changed. The corpus has 30 records; of its 193 reference occurrences, 165
resolve and 28 are pinned. The A3 closure has 71 entries (C202 51, correction_registry 11,
registry_additions 9). No fixture, pin, canonical byte, packet, companion, A3 binding or oracle
entry changed.

## Consequences

- A reference whose reads vary is resolved, or reported, under the one identity its snapshot
  parses to. A forged key is never paired with a genuine body.
- The seal's coverage of the resolver, the schema results and the references, and A3's
  member-order check, are now each pinned by a test that kills the corresponding mutant.
- No existing test changed.

## Alternatives considered

- `type(value) is dict` at the top of `resolve`. Rejected as narrower than needed; the snapshot
  closes the forgery for any `Mapping`.
- Keying a parsed reference on the snapshot's raw members. Rejected: a nested digest object
  could still answer `get("hex")` differently from what the parser read.

## Revisit trigger

A consumer that needs `resolve` to accept something other than a JSON-object mapping, a change
to the seal's content or to A3's committed-node comparison, or the revisit triggers of ADR-033.
