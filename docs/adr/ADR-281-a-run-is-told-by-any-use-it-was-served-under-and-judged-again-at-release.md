# ADR-281: A run is told by any use it was served under, and judged again when it is released

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01E (154), repair round 1, branch `res01e-fix1` from 83748522
- **Amends:** ADR-280 §2, §4, §6, §7, "Not delivered here" and Consequences. Where they differ, this one is right.
- **Requirement ids:** none of its own (contributor to REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the independent review (2 major, 11 minor) and the audit (1 high, 4 medium, 9 low) of 83748522. "09" and "10"
  are `09_resolution_maintenance.md` and `10_admin_api.md` in `docs/design/engine-phase2/`.

## Context

A kept run was judged by the wrong authorities when it was read. Every record had to stand, so an ended preview hid a
finished execution. A repeat under a renewed use said `succeeded` and named a result that nobody could open. The policy
epoch, the control and a barrier of the scopes that the run read were not judged at all. The receipt said `succeeded` for a
batch that was partial or blocked.

## Decision

### 1. Who may be told of a run

The rule stands in the code once, at the head of `engine/normalization/kept.py`.

1. **Each record is judged by itself.** An execution that stands is told, whatever became of the preview. An execution that
   does not stand takes the run with it: told by its preview, the run would look like one that was only previewed. A run
   without an execution is told by its preview.
2. **A withheld record is said of by nothing.** Inspection, list and history leave out a withheld preview without a
   sequence gap, code or count. A withheld run gives the 404 of a run that never was.
3. **A record stands when one use under which exactly its effect was served stands now.** That is the request's own use, or
   the use of a later replay. The kernel judges a replay in full before it serves it, and then keeps its use as one more
   authority of that record, in the same transaction. 09 §9 asks for this: "inspect/retry same effect under new authority".
   The result, the request and the first actor never change. A preview's authority vouches for no execution, nor the other
   way round. One record keeps 32 further uses; the next new one is refused (`run_authorities_exhausted`, 409), because its
   caller could not read what the receipt names. An added authority is no history entry: history has one entry per record.
4. **A use stands when it is current as ADR-271 §3 says:** "The one use states one epoch, so every scope of the base must be
   at it, before and after execution and on a replay". `engine/normalization/current_use.py` holds the statement, and the
   kernel and the reader both use it. The reader takes each scope's stored epoch, control and barrier from the landed reader
   of that row (`StoredControls`), which now also reads it without a lock of its own.
   - A moved epoch, a barrier, a refusal or the use's own end: it does not stand.
   - A row, a control, a witness or a gate that does not answer: unknown. A refusal outweighs an unknown.
   - Unknown is 503 for one run, and `unknown` with a code for a list, or for a history beside a standing execution.
5. **It is judged twice.** First in the read-only snapshot in which the records are found, by the stored rows. Then, when the
   answer is complete, in a second transaction: `READ COMMITTED`, so it sees what was committed since, and not read-only,
   because the landed control witness locks the scope's row for share. There the row, the witness, the gate and a fresh clock
   judge every run of the page or document again. After that the caller's grant is checked as before. **The last moment
   judged is that second transaction.** A change committed after it is not seen. The lock ends before the bytes leave,
   so a read never holds up a revocation for longer than its own judgement. The content is that of the first snapshot;
   records are immutable.
6. **Which act judges a read.** The caller's `engine.knowledge.read` grant for this purpose permits the read. The run's own
   `derive` use is a further condition: when it ends, so does what was derived under it. It is no serve permit and none is
   claimed. For this: the request carries only a derive use, and no landed owner gives a serve permit for a proposal.
   Against: 10 §10, "query serving and publication have their own current grants". For the operator (D-RES01E-3).

A read does not judge the activation, the job, the head or an observation's place again. Those say whether an effect may
be made or served as an effect. The kernel judges them on every replay.

### 2. The receipt says what came of the run

`producer_state` is the batch's own status, and progress is its `processed_observations` of the request's `input_count`.
C202 has four states, not `failed`: `success` is `succeeded`, `partial` and `blocked` keep their names, and `quarantined` is
shown as `blocked` by the shared projection. This kernel makes the first three. A run that fails keeps nothing and is a
Problem, not a receipt.

### 3. Refused before anything runs

- A run ID that `GET /normalizations/{id}` cannot serve (`identifier_not_addressable`, 422). The grammar has one owner,
  `is_path_segment` in `engine/security/browser.py`, from which the route table is also compiled. A name that a fixed route
  has at that place, today `preview`, is found in the table itself.
- A NUL in any text of the request (400), not only in its four identifiers.

### 4. The result of a preview that was executed

The two results can differ: each names the use it ran under, and the facts may have moved. A run is told by its execution.
The list's `filter_ref` takes a run ID or the digest of one exact result, as the receipt and the history name it, and gives
exactly that document if its own record stands. The wires stay closed and no parameter or route is new. The panel has a
field for it. "Both records" in ADR-280 now holds in full.

### 5. What a list costs and says

The query and the cursor's signature and policy epoch are checked before the database is opened; the same holds for a
history's query. A list looks at the latest 1,000 kept runs of the tenant and at no other, told or not, and stops at the
first use that stands. It always says so: `omission_codes` has `latest_1000_kept_runs` on every page, also on an empty one,
with `complete_in_frame`. `older_runs_not_listed` is gone: said only when older runs exist, it told of withheld ones. What
remains to infer: a reader who can open a run by its ID and does not find it in the list learns that 1,000 newer ones exist.

### 6. Small faults

- A kept request must have the fingerprint that it states; a `mode` must be an exact text.
- The record's own clock is checked before anything is kept.
- The kernel is told the held job's kind and payload reference, and refuses another kind (`job_of_another_kind`) or prefix.
- The panel of a loaded view has its title, a labelled region and `aria-busy` from the start, and an asset that loads without
  the view is a stated failure. All record views of the shell are now in that asset (2,193 bytes as gzip): the shell is
  at 149,696 of 153,600. `sideEffects` in `frontend/package.json` keeps the unused client out of the asset.

### 7. An unknown outcome on a root that is used up

ADR-280 §6 says that the same request settles a lost answer. That needs a live claim, limits that have not ended and a root
with budget left: the shared protocol answers 429 for an exhausted root before the owner is asked. B70 is not widened. What
settles it then is a **read**. The run is there, or it is absent: absent means not recorded, or no longer to be told, and a
503 means unknown. Whether an operator needs more is D-RES01E-5.

### 8. Corrections to the reasons ADR-280 gave

- **One live claim for a preview and its execution.** One effect key takes one job. A preview and the execution of the same
  request therefore run under the same job, while its claim is held. Once that job has ended, no other can carry the
  execution. Whoever finishes the job must know whether an execution is still to come (D-RES01E-1).
- **The join diagnostics job.** `sem_c04_7` does judge the proposal's current use, and requires an admitted snapshot. ADR-280
  said that there is neither. What holds: this kernel runs joins only inside an activated program, and the diagnostics are
  asked over a contract that is not yet in one. The coordinator gives D-SEM01C-3 and D-SEM01C-4 to RES01D (160), and adds
  the duties and inputs to that contract.
- **The kept preview is settled by the design,** not a question: 09 §9, "NormalizeRequest → immutable
  NormalizeResult/diagnostics".
- **The request form.** The asset removed the byte limit, so that is no longer the reason. The form is not small: about twenty
  nested members and exact references, a computed fingerprint, a claim and a fence. Nothing can fill it yet: no landed owner
  gives the current activation, and none admits or claims such a job (D-RES01E-1). DATA08 (198), which connects both,
  builds it (D-RES01E-4).

## Consequences

- A command that succeeds can be read under the use it ran under, for as long as that use stands.
- When the policy epoch of any base scope moves, its runs are absent until the same effect is served again under a use at the
  new epoch. That needs a held claim. A run whose job has ended cannot be opened again (D-RES01E-3, D-RES01E-1).
- A store must keep authorities and only add to them (`RunRecords.authorize`; D-RES01B-1).
- A read makes at most two passes. The worst list asks the gate for 1,000 runs, each with two records of 33 uses in every
  scope of the base. One standing use ends the search for a record.
- A reader who holds a run ID in their own tenant still learns by `run_id_used` that it names another request.

## Alternatives considered

- **An execution hidden is told by its preview.** It would say that nothing was executed.
- **Keep every replay as a record of its own.** Then one effect would have several results to read.
- **Judge a read by the newest use only.** A replay under a short use would take the run from a reader under the older one.
- **A third read-only snapshot for the second judgement.** The landed witness locks a row, and PostgreSQL refuses that there.
- **Hold the first snapshot's transaction for the second judgement.** It cannot see a later change.
- **Say `older_runs_not_listed` only when it is true.** It is then an oracle for withheld runs.

## Revisit trigger

An operator answer on D-RES01E-3; a serve permit for proposals; a durable run store; or the first owner that ends a
normalization job.
