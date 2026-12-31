# ADR-283: A moved control generation ends replays and no read, and a release judges uses after its last wait

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01E (154), repair round 3, branch `res01e-fix2` from 1e8443ad
- **Amends:** ADR-282 §1, §2, §3, §4, §7 and Consequences. Where they differ, this one is right.
- **Requirement ids:** none of its own (contributor to REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the second re-review, of 1e8443ad (1 major in the records, 6 minor). "07", "09" and "10" are
  `07_semantic_agent_engine.md`, `09_resolution_maintenance.md` and `10_admin_api.md` in `docs/design/engine-phase2/`.

## Context

ADR-282 §7 said that a moved control generation ends a run as a moved policy epoch does. The code never did that for a read.
The other points are one stale clock, one missing test and statements that said too much.

## Decision

### 1. What a moved epoch ends, and what a moved generation ends

| What moves in a scope | Reading the run | Running the same request again |
|---|---|---|
| Policy epoch, any scope of the base | ends | ends |
| Control generation of the job's own scope | **goes on** | ends (`control_generation_changed`) |
| Control generation of a scope that is only read | goes on | not compared by the kernel |

The generation belongs to the activation, and ADR-281 §1 says that a read does not judge the activation again. A read does judge
each scope's epoch, control and barrier. To stop reads, an owner installs the barrier, makes control unavailable or withdraws the use;
moving the generation does not. The code is unchanged and a test pins it.

**Design text looked for.** None asks for the generation at a read. 07 lists "when current permission/epoch/generation changes" among what
must be rejected "under the old approval", and C202 says the same of execution and activation. 10 §3 binds it to a command's
admission. For a read 10 §4 says "rechecks current authority" and names no generation. The operator decides (D-RES01E-3 (5)).

"For good" in ADR-282 §7 rests on the writer that raises an epoch, which only goes up. The database itself has no such guard: a stored
epoch that came back would show the run again.

### 2. The uses are judged after the last wait

`KeptRuns.released` takes the clock and not a moment. Each scope's witness is asked at a moment of its own, because the landed one refuses a
moment that is too far from its own clock. When the last scope has been observed the clock is read once more, and every use is judged
at that moment. A use that ended during a wait is no longer released. What remains: a witness that said yes for the
first scope is not asked again after the last, so its own time limit can pass in between. The scopes' rows are locked by then.

### 3. When a release runs again

ADR-282 §2 said that a deadlock from the witness is run again. That holds for a witness or gate that lets the error through. The landed
witness (`ReleaseGate.available`) answers every error with no. A deadlock inside it therefore leaves its scope unknown, in a
transaction that answers nothing more: 503, or a list that is `unknown`. There is no second try, and the reader may ask
again. That owner is not changed. A new test shows that each try ends the failed transaction before it begins the next.

### 4. One notice for every result found by its digest

ADR-282 §1 said that the words are the same in every case. They were not when a preview and an execution have one digest, which is
usual under one use: the notice then came and went with the execution. Now every page that shows a result found by its digest is
`partial` with `may_be_a_preview_and_says_nothing_of_its_run`, whichever record has it and whatever became of the other.

What the 404 for the run ID tells is unchanged. ADR-282 said that a reader then learns nothing of the execution's result. That is wrong:
the kernel gives one result for one request, so the preview usually differs from the withheld execution only in the use it names. The reader
may see it because the preview's own use stands, not because it says little.

### 5. Uses without an end

ADR-282 §4 said that a full record refuses a new use "until one ends". Uses that have no end fill the places for good.

## Consequences

- A clock that asks the database fails in a transaction that an error has ended. Then a list is 503 too, not `unknown`.
- D-RES01E-3 is restated once more; its last note alone is to be read.

## Alternatives considered

- **Let a read compare the generation.** No text asks for it, no landed owner states the value (D-SEM04E-1), and every read would be
  unknown until one does.
- **Lock each scope's row before the witness is asked.** It would let a deadlock through, but the landed reader of that row is another
  ticket's and the answer is safe as it is.
- **Leave out the notice when an execution stands.** It then tells of the execution.

## Revisit trigger

An operator answer on D-RES01E-3 (5) or (8); an owner of the control generation (D-SEM04E-1); or a witness that lets errors through.
