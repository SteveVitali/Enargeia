# ADR-290: A question is named by what its assertions state, and an answer says when it is not whole

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01C
- **Requirement ids:** REQ-P2-RES-0012
- **Spec:** canonical §11.3, §12.5; E201 `ReconciliationInspection`, `res_c08_1` to `res_c08_4`

## Context

E201 has four reads of a reconciliation and no text that says what `{id}` names or what its history is. Its document holds
references only. An assertion whose use has ended may not be told of, and it takes its value out of the answer.

## Decision

### 1. What `{id}` names

The question (ADR-288 §1). Its ID is a digest of the tenant and the stored subject, predicate and extent, computed by the database so
that each row can be compared with it. It is an opaque name and no D201 digest. `res_c08_4` finds the question by an assertion ID;
an ID whose versions state two questions is refused (409). Nothing is stored.

### 2. What the history is

Every accepted commit about the question: the assertions, the attachments to them, and closures. The rows keep no actor, so the
entry names the canonical transaction. A judgement of the past is `read(cut=)` in the library; E201 has no parameter for it.

### 3. Who may be told

An assertion is told while the use it was accepted under stands in its scope, by ADR-281's rule. An attachment is told while its
assertion is and every `derive` use its own change was accepted under stands. Everything is judged twice, the second time after the last wait, with each scope observed once in ascending order.
The answer is built after both transactions ended.

| what is missing | what is said |
|---|---|
| every assertion of a question | nothing: 404 as one that never was, and no word in the list. 503 when nobody can judge |
| some assertions that count, over whatever extent | `unavailable`, with `evidence_unavailable`. One word, whether it is withheld, cannot be judged, cannot be read or is beyond 1,000 |
| a closed assertion, or an attachment | the answer stays. Its state is `partial` and its history not whole, with the same word |
| an assertion under another predicate version | nothing |
| another tenant's | nothing |

The dispatch note asks that a withheld record is said of by nothing, and also that the answer becomes `unavailable`. The second
wins here: a conflict must never turn into one supported value because one side is withheld. So a reader can learn that something is missing. Not what, how
many, of whom, or why (D-RES01C-5, for the operator).

### 4. What the closed document can say

| judgement | wire |
|---|---|
| state | `ResourceState.lifecycle`; an item of the list has no state, only its reasons |
| reasons | `unresolved_reasons`: each code and what it means |
| assertions, attachments, cut | their members; `base_vector` names only the scopes of what is told |
| values, supporting and contrary references by value, groups, policy, dissent | no member. The full judgement is in the library's result (D-RES01C-1) |
| `decisions`, `proposed_membership_refs`, `repair_refs` | always empty: identity resolution's and the repair owner's |

A conflict therefore never looks resolved: it has its reasons in every read. An item of the list cannot state its own ID.
The view opens it by its first assertion, and the record it finds names itself.

### 5. Bounds

The list covers the latest 1,000 accepted assertions and says so on every page. One question reads at most 1,000 assertions of its
subject and predicate and 1,000 attachments, one page 5,000 assertions and 4,096 observations, each read once. What was not
come to is unknown, never absent. An ID longer than E201's 256 characters is refused, not cut.

### 6. The questions the reviews of earlier tickets raised

| question | answer |
|---|---|
| Withheld records | §3 |
| Judged twice, after the last wait | §3; `ReleasedReads` holds the two transactions for this owner and for normalization |
| An owner that raises, answers nothing or another type | dependence: not assessed. Policy, use and control: unknown |
| Complete or refused | each group is read whole by `read_accepted`; a group that is not takes its assertions out as missing |
| A database fixture that cannot run | `writer_database`; each later change is staged and judged offline first (`test_later_changes.py`) |
| Hostile sizes | §5 and ADR-288 §3 |
| Every member | ADR-288 §7, ADR-289 §3, §4 above |
| Every guard has a test | `docs/build/reports/RES01C-proof/mutants.py`; the run ledger says what ran |
| Statements to the operator | the view says what `supported` means and that no value is chosen by count or arrival |

## Consequences

- Nothing is connected in the shipped runtime: each route is a typed 503.
- Each query reads the whole of `assertion_version`: the byte-pinned schema has no index for it (D-RES01C-3).
- An assertion whose row was deleted is not missed by a question that finds rows by what they say, unless its group is read.

## Alternatives considered

- **Name a question by its first assertion.** Rejected: the name would change or tell of a withheld one.
- **Leave a withheld assertion out in silence.** Rejected: §3.
- **Put values or groups into `unresolved_reasons`.** Rejected: that is a wire of our own inside a text.

## Revisit trigger

The operator's answer to D-RES01C-5 or to D-RES01E-3; members for a judgement in E201; an index over accepted assertions.
