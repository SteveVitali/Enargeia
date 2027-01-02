# ADR-357: What a mounted repair can reach today, and how this ticket answers the findings of earlier reviews

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016, REQ-P2-ADMIN-0014
- **Spec:** canonical §13; 09 §7.3; D202 `x_repair_transitions`; D-RES04B-1, -2, -4, -5, -7, -9, -10, -11

## Context

The dispatch note asks which ends a mounted repair can reach with real owners, and how each finding of the recent reviews is answered here.

## Decision

**1. What a person can reach.** Asked for, contained, interrupted and resumed, cancelled, planned again, and each obligation assigned, waiting, escalated or failed. The steps between `contained` and `completed` are a worker's (166, 167), and no command stands for one.

**2. Which ends there are.**

| End | With real owners today | Who is owed |
|---|---|---|
| cancelled, nothing owed or taken over | yes, once something makes a plan | the planner, RES04C (D-RES04B-9) |
| completed by an accepted change | no | RES04C, and the owners of the layers (D-RES04B-12, D-OPS03-3) |
| completed by control alone | no: nobody makes a control receipt for one repair | D-RES04B-4 |
| no change | no: nobody compares | RES04C (D-RES04B-4) |
| a restoration in which nothing else changes | no: it names no barrier, and the design names no receipt | REC.2 (D-RES04B-10) |

The tests reach the end by control with fixture owners only. No route takes or makes a receipt that an owner did not confirm.

**3. What is not solved and says so.** A repair that has its receipt and whose own job was cancelled (D-RES04B-5), and one whose impact grew (D-RES04B-11), stay open and hold. The workbench shows their actions as blocked, with the reason. No operation here accepts an exhausted root.

**4. The findings.**

| Finding | Answer |
|---|---|
| The design may have a field, a profile or an owner | D202 has no identifier of an obligation, no kind for a command and no profile for either. The codec's digest and the landed `path_name` are used (ADR-355 §9); the receipt kinds are RES04B's |
| A landed rule is reused | the writer's refusals are mapped, not repeated. The owner adds only what is about the words of a command: its target, exact references, a member, a due time |
| The schema validator | no new record is made. A test oracle extends the one registry |
| A recorded thing is judged by its own cut | a plan keeps its base; its impact is read by the landed port. Nothing is judged here |
| An owner that raises or answers something else | `HeldRecords` takes only `True` and `False`. A planner's plan is checked whole by the writer. The layers' answers are the writer's to judge |
| What may not be told answers as what never was | ADR-356; another tenant's repair and one that is absent are the same 404, and a cursor is bound to its caller |
| Hostile sizes | 10,000 names, 200 rows, pages under 1 MiB, an inspection that does not fit is 503 and names the paged reads, 1,000 groups looked at |
| One order of locks | ADR-353 §9 |
| Doubles hide what a database does | the writer's cases of `test_acting.py` and one whole journey run on both; the three readers have a case on PostgreSQL. The rows in memory say at their head what they do not judge |
| A case that registers a job pays from its own root | each world of these cases has an installation or a transaction of its own |
| A tenantless grant | asked of the owner directly |
| `null` versions in a form | a form takes the reference that the record states; what is unknown is an empty text, which the server refuses, and never `null` |
| Whole-tree scans | the dependency table, the Django-free list and the disabled-kernel test name the new modules |
| Helper texts that are tuples | the real decoders are called, through the real routes |
| A short number in a whole answer | none is looked for |
| SQL aliases | each statement was put together on paper against the DDL |
| The last transaction asks everything | there is one transaction |
| No dead end | §3; each refusal has a code, and the blocked action says why. **Nobody reminds of a due time**: D-RES04E-4 |
| Negative cases are written | older revision, used admission, unknown COMMIT with and without the step, a root that is over, lost control, another tenant; a root that was cancelled and a job that does not end well in `test_acting.py`. **A stale fence or lost lease cannot happen to a command**: its job is claimed and finished in one transaction that nobody else sees. They are RES04B's cases, for a worker |
| Every guard has a test that fails without it | `docs/build/reports/RES04E-proof/mutants.py`; not run |

## Consequences

- In a real installation a repair can be read and controlled once DATA08 composes it, and is first asked for when RES04C has a planner.

## Alternatives considered

- *A command for each forward step.* A person would then say that something was staged or propagated, which only the work itself can show.

## Revisit trigger

RES04C, a maker of control receipts, or the operator's answer to D-RES04B-5.
