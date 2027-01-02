# ADR-358: What a command on a repair tells is true of that command, and every repair that holds something has a way on

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES04E
- **Requirement ids:** REQ-P2-RES-0013, REQ-P2-RES-0014, REQ-P2-RES-0016, REQ-P2-ADMIN-0014
- **Spec:** canonical §8, §13; 09 §7.3; 10 (API); D202 `x_repair_transitions`, `RepairObligation`; D-RES04B-1, -5, -7, -11; D-RES04E-1 to -7

## Context

An independent review and an audit of head 900080a2, and its first hosted CI run. Most findings break one of two rules:

1. **What a command tells is true of that command**, also when it is sent again.
2. **Every repair that holds something can be opened, worked on and led to an end by somebody, and an answer that refuses says what to do.**

**First, what CI seemed to show on PostgreSQL: a second command at a past revision that was not refused. The product takes no such step.** The test called `act_as_job` with a step whose evidence did not name its command, as the owner's does. The writer then saw the same person, the same state and the same evidence at the next revision, answered with the step that stands, and added nothing (`is_replay`, RES04B). Through the routes such a command is refused before the writer, with 412, because its target is another revision. The duty to name the command is now in the text of `act_as_job`, has a mutant, and both cases assert that nothing was added.

This ADR corrects ADR-353 §4, ADR-354 §3, ADR-355 §3, §4, §6, §8 and §9, ADR-356 §2 and §3, and ADR-357 §1 and its table.

## Decision

**1. Sent again.** The job of a command is looked for before its root is judged. Is it there, then the result is the one that its own attempt recorded: the transition, or for a disposition the obligation as the command left it. Before, it was the last transition, which may be somebody else's. `target_ref` and the progress are as they are now. The words of a request hold the digest of the whole plan, so another content under the same name is another command.

**What stays: a root that was used up since.** The shared protocol answers 429 before any handler is asked, so a command whose answer was lost and whose root has nothing left is told 429 although its step stands. Nothing is done twice, and the repair shows the step. B70 lets the jobs owner alone accept a used-up root, and is not extended here by analogy (D-RES04E-7, question 4).

**2. A large repair.**
- Each obligation is in a paged read (`res_c14_1`, `res_c14_4`). D202's record has neither its identifier nor its run, and E201's page has no member for them, so the page says both in `omission_codes`, beside the number of the item.
- A plan is refused before anything holds (`plan_cannot_be_told`, 422) when the plan, its actions once more with 2,048 octets each for what work adds, and the run would not fit in one answer of 1,000,000 octets.
- A run that is there and does not fit is told without its obligations, as `partial`, with its state, links and actions. Does not even the plan fit, then the 503 still says its state, how much is owed and what comes next.
- The evidence of one step has at most 2^18 octets and one action at most 2^19.
- **In the shipped server a request body has at most 16 KiB (F-055)**, so a plan of about thirty obligations cannot be sent at all. That limit is not this ticket's. RES04C's planner has to be able to put a plan in place without sending it through the form (note on D-RES04E-2).

**3. Handing over.**
- Who asked is no evidence of an obligation. The reference `RepairCommand` stands in the evidence of a transition and in the job, and no longer in the evidence of an action. So an assigned obligation does not stop a transfer any more. No stored row has the old form.
- `replacement_unfit` names up to twenty places that the other run lacks: an obligation, a target, a piece of evidence, its barrier. The way to bring evidence over is a disposition of the other run's own obligation.
- An open action keeps room for 16 references and 2^15 octets, so that what settles it always fits (`action_evidence_full`).
- **"Another job" means nothing more now.** D202 has "explicit owned transfer under new corrective job". Each request has a job of its own, so two runs never have the same one. The check stays as a guard of the library. What makes a transfer explicit and owned is that the command names the other run at the revision that was seen, and that this run has all that is owed.

**4. The planner, and the slice B-stateful.** A planner that raises, answers nothing, or gives another type or another record has said nothing: 503 `repair_planner_unavailable`, and nothing stands. This holds for `containment` as well. So a record that nobody knows is 503 now and not 422: this owner cannot tell "not connected" from "not mine".

The slice goes on in memory, by the steps of a worker, to the read that says `completed`. Two things of the fixture cannot be kept, because D202 forbids them (D-RES04E-6):
- its run is `completed` at revision 1, while the table of transitions needs seven for it;
- its pause is accepted. The texts: "pause/resume are J1 job controls orthogonal to semantic phase; show both states" (D202, `x_repair_transitions`); "Pause/resume delegates J1 job control and is displayed alongside the repair phase; it is not an undocumented repair state" (09 §7.3); "Pause is the underlying job state, not an invented repair phase" (canonical §13); "repair with job pause/resume" and "separate job-pause state" (10). **These speak for a pause, and against resume as a step of the repair.** Which job would it be? The job of a command is over when its sender hears of it. So it is the job of a worker that has the lease of the run, or the job that owns the budget root. The kernel has no transition for either (D-OPS02-2), so the pause is refused, and nobody is admitted to one, alone or in bulk. The inspection shows the state of the root's job beside the phase.

**5. Too many repairs.** More than 32 open runs hold everything of a tenant, because no reader can read them all. A request that would be one more is refused (`too_many_open_repairs`), and it says to end one first. The last place is kept for a repair of the same change as an open one: without it, a tenant whose roots are all over could end none. **Containment depends on it only in part.** F6's barrier is installed without a run, and `ProvenanceAuthority.release` asks the barriers. But the readers of accepted questions, receipts, handles and batches ask only the open runs. For those, a change that gets no run is not withheld.

**6. What is damaged.** A stored run, plan or transition that the schema or a rule refuses is `repair_rows_differ`: it is left out of a list with a reason, and its own read is 503. A damaged obligation is left out of the lists. It makes its own read and the read of its run 503, as nobody can say what is owed. It goes on holding.

**7. Words.** Each refusal that a command can meet has fixed words that say what stands in the way and what to do (`refusals.py`). They hold nothing that a caller or a record said; where something has to be named, `field_errors` has its place. A test takes the codes from the source of the writer, so a new code without words fails. A second person who asks for the same plan is told which run it is. A NUL is 400 wherever it stands. A name of a record that is taken is 409 and not 503, and whose it is is not said. That somebody has the name can be told from it, in another scope too: the key of the table spans the scopes, and a retry that cannot succeed would be the worse answer.

**8. Actions.** The inspection judges the root with the function that admits the command (`root_standing`): over, or with no room for one more job. What this owner always refuses is never shown as available: a pause, the resume of a repair whose change was accepted, a disposition under a root that is over. The hint to name a repair that takes over stands also where nothing is owed and something is held. **A `running` action stays `running`** when it is assigned or waits: the next record of the worker must not be stale.

**9. The commit list.** Nothing is asked where nothing is held. A page looks at 1,000 groups and 20,000 accepted records at most and then ends early, with a cursor that goes on. A group that may be told is always told. Ends the page behind a withheld group, then its cursor is a random name that is kept in the process, for this caller and filter. After a restart, or 1,000 later ones, it is 410 and the list starts again.

**What it still gives away:** a page with fewer items than asked for and a cursor says that much was looked at which was not told, so that something is withheld there, and by the time of it roughly how much. It names no group. The other ways are worse: a refused list hides what may be told, and a search without a bound can be made to cost as much as somebody likes.

**10. More ways to a withheld record are closed.** A native handle is absent when a repair names an observation or a batch of its document. The batches that the semantic intake reads ask too. The ways that stay open are in the note on D-RES04B-1; **the pages of jobs are one**: the result of an attempt names what it made.

**11. What each ending costs.** ADR-357 §1 stands. The forward steps are RES04C's (166), provisional: its contract has recompute, stage, commit and propagate. ADR-355 and ADR-357 named 167, whose contract has none of them.

**12. The tests.** ADR-357 said that every guard has a test that fails without it. That was not shown: nothing had run, and nine of the mutants would have survived by the reviewer's reading. Each has a case now, and the reviewer's ten are in the list. Two guards were taken away because nothing could fail without them: the root in the name of a run (the plan names its root), and the comparison of the tenant at release (the shared check answers before it). The doubles are compared with the types that they stand for.

**13. The rest, in one sentence each.**

| Finding | Answer |
|---|---|
| audit, low 1: the epoch is that of the step, not of the admission | the witness is asked at the step, which is the later and stricter time; landed owners do the same |
| low 4: a lease that a dead worker holds | the scheduler takes it back when it has expired, and the same command works then; the text says so |
| low 7: a person's digest has no key | whoever knows the ID can confirm it, and only who may read repairs sees it; a key would be a secret that nobody here keeps |
| low 8, minor 10: a long run ID | an obligation of a run with more than about 115 characters has no identifier; the page says it, and no route makes such a run |
| low 9: 503 for a present run and 404 for an absent one without the witness | only inside the own tenant, to somebody who may read both |
| low 10: `completed_at` by the service's clock | the landed clock of every command; the transition has the database's |
| low 12: the policy records of the jobs | checked now (`repair_policy_superseded`) |
| low 13: 10,000 names sorted for each page | the bound of every landed list; an index is the storage owner's (D-RES04B-3) |
| low 16: pause and resume are of the job | §4, and the operator (D-RES04E-7) |
| minor 5: dispositions use an obligation up | §3: what settles it always fits |
| minor 6: commands use the root up | one child job and one attempt each; it is asked in D-RES04E-7 |
| minor 9: a second person | §7 |
| minor 11: owners of rows | 166 for the planner and the forward steps, 168 for the views, both provisional |
| minor 14: a filtered history reads all of it | a run has at most 1,000 transitions |
| minor 14: `holds=None` by default in native acceptance | it refuses every read, so that the default is closed |

## Consequences

- A command costs one more read, of its own job.
- An open repair can be taken over although somebody worked on it, and from a root that is over.
- A page of commits can have fewer items than its limit and still go on. A client has to follow the cursor.
- A plan whose containment nobody knows is told as a missing planner.

## Alternatives considered

- *The reference of the command stays in the obligation's evidence, and a transfer leaves the kind out.* Then a rule of the library would know a kind of this owner, and the evidence would hold what is none.
- *An own record for a page of obligations, with their identifiers.* E201's page is closed; a member is REC.2's to add.
- *No limit of open repairs, and a reader that pages them.* Each release would read without a bound.

## Revisit trigger

The operator's answers to D-RES04E-3 or D-RES04E-7, a pause in the kernel (D-OPS02-2), a member for the identifier of an obligation, or F-055.
