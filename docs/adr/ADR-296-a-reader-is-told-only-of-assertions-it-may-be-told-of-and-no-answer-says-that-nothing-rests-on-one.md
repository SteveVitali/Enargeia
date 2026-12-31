# ADR-296: A reader is told only of assertions it may be told of, and no answer says that nothing rests on one

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A
- **Requirement ids:** REQ-P2-RES-0009, REQ-EVENT-0002
- **Spec:** 09 §7.1, §9 (RES-C10); 10 (`docs/design/engine-phase2/10_admin_api.md`); canonical §8, §13; E201 `res_c10_1` to `res_c10_5`

## Context

A lineage names records that its reader may not see. Canonical §8 wants both: "every partial/budget-truncated/unavailable result exposes its limitation", and "restricted results must not leak
existence/count through history, aggregates, degree or cache". E201's documents have no member for a parent's role, a coverage or the parts of an impact.

## Decision

### 1. What an artifact is here

One accepted assertion version. `{id}` in `/artifacts/{id}` is one path segment, base64url of the canonical JSON `["AssertionVersion", id, version]`: an ID without its version would name a
history. Only that exact spelling is read. A name whose identifier would exceed 256 characters is 503 `identifier_too_long`, never cut. Other kinds of records are listed by their own owners (D-RES04A-2).

### 2. Who may be told

As for the reconciliations (ADR-290 §1): an assertion is told of while the use it was accepted under is current, judged once in the snapshot and once more after everything is read, when the read
transaction has ended. The scopes are observed once each, in ascending order. A withheld one, another tenant's and one that never was are the same 404.

- **Up.** What its body names is told with the body. An assertion that only the manifest names is told if it may itself be told. Any other record that only the manifest names is never told:
  no rule says who may know of it. Every document says so, in constant words, whether or not one exists.
- **Down.** The whole graph is read, withheld records included, because a told assertion that rests on the artifact *through* a withheld one must be named. It is shown as if it rested on the
  artifact directly.

### 3. Constant words

Every document is `partial` and every receipt is `partial` with no total and the same words, whatever it holds. So no answer is ever "none", and none varies with what is
withheld. The tests compare whole replies with and without the withheld record. This holds below two bounds: a list reads the latest 1,000 rows, and a graph reads what ADR-294 §3 allows. Withheld
rows use them up. Above the second bound the words stay the same, but a told assertion can be left out (D-RES04A-4).

A document names the first 200 records it rests on, and says that bound on every page.

### 4. The questions

`res_c10_4` (impact) and `res_c10_5` (lineage) are POST. The dispatch note calls them read-only, but E201 states `read_only_post: false`, `202 Operation`, `If-Match` and an idempotency key. They are mounted as E201 states them, through the shared
command protocol. They change no record: their effect is the receipt.

| `GraphInput` member | here |
|---|---|
| `roots` | the artifact itself, and records its document names, each by the exact reference; else 422 |
| `cut_ref` | the receipt of a told assertion's group: the answer is what was known then. The latest listed one asks about now |
| `direction` | impact: `outbound` or both ways; `inbound` alone is 422 |
| `edge_kinds` | dependency roles, for a lineage; an impact is never narrowed, 422: what is left out rests on it too |
| `max_depth`, `max_nodes`, `max_edges` | an answer beyond them is 422 `answer_exceeds_stated_limits`, never its first part |

An assertion that must be held and cannot be read is named without a digest. The receipt names what was reached, not the roles or edges (D-RES04A-2). A kept receipt is judged again
before it is shown.

### 5. The answers recent reviews asked for

| point | here |
|---|---|
| withheld is told of by at most one word | §3: by none |
| nothing asked of another owner is made from rows that may be withheld | the cut comes from the caller's receipt. Without one the base is every scope's last commit, and only library callers take that path |
| judged twice, answered when nothing is locked | §2 |
| an owner that raises, or answers nothing or another type | a use that cannot be judged is unknown: 503, or `current_use_unknown` in a list |
| a read is complete or refused | groups are read whole (ADR-293 §5); a list says `artifact_unknown` for a row it cannot read |
| hostile sizes | bounds before the read; no recursion; an answer's depth is measured once a record |

## Consequences

- A reader cannot tell from these routes that an impact is complete. A planner uses the library's `Impact`, which says what is missing.
- A told assertion at depth 1 may in fact be further away.

## Alternatives considered

- **Say `evidence_unavailable` where something is withheld**, as ADR-291 does for a judgement. Rejected here: a lineage would then say which assertion has a hidden parent.
- **Cut an answer at the limit.** Rejected: 09 §7.3 forbids a first-N impact.
- **Mount the questions as reads.** Rejected: the contract states otherwise.

## Revisit trigger

An E201 member for roles, coverage or parts; a rule for who may know of a record that only a manifest names.
