# ADR-360: The limits on open repairs and on the size of a plan are asked of people only

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016, REQ-P2-ADMIN-0014
- **Spec:** canonical §8, §13; 09 §7.3; D202 `RepairPlan`, `RepairObligation`; F6 (barriers); D-RES04E-2, D-RES04E-7, D-ADMIN01B-2

## Context

The re-review of head 56f9d6c5 found that ADR-358 refused too much. Its two limits stood in the writer, `RepairRuns.request` and `advance`, so they also refused a worker. Before, one open repair more than the readers read made them withhold everything of the tenant. After it, the worker's repair was refused, and its change was withheld by no reader of accepted questions, receipts, handles and batches. So a safe end had become an open one.

This ADR corrects ADR-358 §1 (the time of a disposition), §2 (who is refused for a plan), §3 (an action that is too full already), §5 (who is refused for the number) and §9 (places of a list).

## Decision

**1. Who is refused.** `RepairRuns.request` and `advance` refuse nobody for the number of open repairs or for the size of a plan, and their text says so. Whoever acts for a person asks `require_within_limits` after the step, in the same transaction, so a refusal leaves nothing. The workbench owner does this for a request and for a new plan.

| | a person's command | a worker's repair |
|---|---|---|
| one more than 32 open (the last place for a repair of the same change) | 409 `too_many_open_repairs` | recorded. **Everything of the tenant is withheld** until there are 32 or fewer |
| a plan that one answer cannot hold | 422 `plan_cannot_be_told` | recorded. It gives its state, its links and its next action, and its obligations by pages |
| a planned action without room for what settles it | 422 `action_evidence_full` | recorded, and worked on as in §3 |

Above the limit people can still go on with the repairs that are there and end them: resume, cancel, hand over, dispose, and a new plan, which adds no repair. What a person cannot do is ask for the repair that takes over when workers have 32 or more open already: then a worker has to. Nor can a person replan with a plan that is too large. What is counted are the other open repairs of the tenant, and the count comes last, so who asks for a repair that is there is still told which it is.

**2. Sent again.** The time of a disposition (`next_due_at_past`) and the policy records of the workbench (`repair_policy_superseded`) are judged of a command that is new only. What stands before the look-up now is the shape of what was sent, which neither time nor state can change, and the shared protocol with its 429 (ADR-358 §1). The policy records are asked before the job is registered (`first` of `act_as_job`), as the jobs owner does it. So they are locked first, and two commands that cite the same records cannot deadlock over them.

**3. What is there is not bounded.** The room of an open action is asked of what is added. An action that had none already, because it was stored before the rule or planned so by a worker, is told and worked on as before, up to the 1,024 references of the record. Before this, a stored plan with such an action could not even be read.

**4. Which command left an obligation as it is.** Only the job says it. The obligation does not name the command, since who asked is no evidence of it (ADR-358 §3), and a disposition makes no transition. A reader goes from the receipt's `job_id` to `arch_c11_9`, the attempts of the job: the result of its one attempt is what the command left. The other way, from the obligation to the command, there is no link. The disposition itself says who has the obligation and what comes next.

**5. Places of a list.** Each caller (principal, tenant and realm) has 50 places of their own in the commit list, and the process remembers 1,000 callers. The caller who made none for the longest time is forgotten first, so nobody takes another's place by reading much. A place of another caller is told like one that is not remembered: 410, and the list starts again. Before, it was 400, which said that the place exists. **The places are in the process.** With several server processes a list goes on only at the one that gave the cursor, and is 410 at the others: they need one store for the places. That is owed with the durable command ledger (D-ADMIN01B-2).

**6. Nits, in one sentence each.** "What settles it always fits" (ADR-358 §3) means up to 16 new references and 2^15 octets in the step that settles. Evidence that a repair lacks is brought over by dispositions of at most about 60 references each (16 KiB of a request, F-055), and each costs the other root one job.

**7. The double of the kernel.** It answered `register_job` with the state `queued`, which the kernel has not. The kernel gives `ready` for a new job without dependencies, and the present state of one that is there. `act_as_job` reads only whether the job was created, so no test rested on the wrong word. Two cases also ended a root's job as `failed`, which is no state either: a job that failed for good is `dead_letter`.

**8. How a code is worded.** Repair round 1 showed every code with ": " in it as it is, so that the identifier of a listed obligation keeps its underscores. The component serves every record view, so "pass near is unavailable: no_rule_…" lost its words in the resolution view. Now only the code by which a page names its item, `item <number>: <identifier>`, is left as it is (`frontend/src/catalog/omission.ts`, with a unit test). No other text changed in round 1: besides imports and what `leads` is given, that line was all that changed in the component. The notice of a page that is not whole still writes that identifier with spaces, as it did before; the button opens by the exact one.

**9. A plan that is too long to be sent.** The transport refuses a body of more than 16 KiB before this owner is asked, by Django's HTML page with status 400 (F-055, D-SEM01B-8). Nothing stands. The client cannot read that page as an answer, so the person is told that the outcome is unknown and is offered the lookup, which is not wrong and is no help. So `plan_cannot_be_told` is met by a person today only where the planner gives the plan by its name, in a replan. The typed 413 is the shared protocol's to make.

## Consequences

- A worker's repair always holds what it names. The price is that a tenant with more than 32 open repairs reads nothing until some have ended.
- RES04C's worker needs no exception. If it acts for a person, it asks `require_within_limits` itself.
- A client meets 410 and not 400 with another caller's cursor.

## Alternatives considered

- *A member "who asks" of `Request`.* The writer would judge by a word of its caller, and the default would be wrong for one of the two.
- *Ask before the step.* Then a person who asks for a repair that is there would be told that there are too many, and not which one it is.
- *Refuse the worker, and let it install F6's barrier only.* The readers of questions, receipts, handles and batches do not ask the barriers.

## Revisit trigger

Readers that page the open repairs, the operator's answer to D-RES04E-7 (7), a durable command ledger (D-ADMIN01B-2), or F-055.
