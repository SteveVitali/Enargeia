# ADR-282: A preview is found by its exact result, and a release takes the scopes in one order

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01E (154), repair round 2, branch `res01e-fix2` from 5cc16cd4
- **Amends:** ADR-281 §1 (2, 3, 5), §4, §5 and Consequences; ADR-280 where it repeats them. Where they differ, this one is right.
- **Requirement ids:** none of its own (contributor to REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the re-review of 5cc16cd4 (2 major, 7 minor). "09" and "10" are `09_resolution_maintenance.md` and
  `10_admin_api.md` in `docs/design/engine-phase2/`.

## Context

A preview may run while the execution of its run may no longer be told. The command then said `succeeded` and named a result
that nobody could open. A list page judged its runs one after the other and so locked their scopes' rows in the order of the
runs, against the one order that every owner keeps. Two such transactions can deadlock.

## Decision

### 1. An exact result is told by its own record

- **By its run ID** a run is told as ADR-281 §1 says. An execution that does not stand takes the run with it.
- **By the digest of one result** (`filter_ref` of the list) exactly the records with that result are judged, each by itself. A
  preview that stands is therefore given even when the execution beside it does not stand or cannot be judged.
- **That page says what it is.** When an exact preview is shown, the page is `partial` with the code
  `preview_says_nothing_of_an_execution`. The words are the same whether there is no execution, one that stands, or one that is
  withheld, so they tell of none. The document itself is the D202 result and has no member for this.
- **What can still be inferred.** Someone who holds a preview's digest, finds the preview by it and gets 404 for the run ID
  learns that there is an execution that they may no longer read. They learn nothing of its result, time, actor or use. This
  follows from the two rules together, and only hiding the preview would end it.
- **How far it reaches.** The list covers the latest 1,000 kept runs. A replay of an older preview succeeds and is not found
  by its digest. By its run ID the first rule decides.

### 2. A release takes the scopes in one order

Before any run is judged, the second transaction observes every scope of everything found, once each, in ascending order. Each run
is then judged by those observations, and the witness is asked once per scope. A deadlock or a serialization failure, from
the witness or from the gate, is no "unknown": the whole second judgement runs again, three times at most, then 503.

### 3. The answer is built when nothing is locked

The second transaction ends, and its connection is closed, before a page, document or history is built and serialized.
What remains:

- **A read waits behind a writer** of a scope's control row for at most five seconds for each scope (`lock_timeout`). Then
  that scope is unknown: 503 for one run, `unknown` for a list.
- **Readers can hold up a writer.** A share lock does not queue behind a waiting `FOR UPDATE`. Reads that overlap without a
  gap can keep a control writer waiting until its own timeout. No test shows this; it is how PostgreSQL grants row locks. Each
  read holds the lock for its judgement only, which for a full list is up to 1,000 runs.
- **Between two runs of one page.** Each use is judged once. A use that is withdrawn after its run was judged, while the next
  run is being judged, is still released. The scopes' epoch, control and barrier cannot change then, because their rows are locked.
- **Privilege.** `SELECT … FOR SHARE` needs the UPDATE privilege on at least one column of `g2_contract.control_scope` besides
  SELECT. A role that serves only reads needs it too. It is noted for the grant decision F-018 (D-RES01E-2); none is made here.

### 4. A use that has ended takes no place

One record keeps up to 32 later uses whose own end has not come. An ended use stays with the record, does not count and is never put to
the gate. A record can thus be served again as time passes. **One end remains:** 32 later uses without an end, or with a far one, fill
the places even when their owner has withdrawn them all. The next new use is then refused (`run_authorities_exhausted`, 409)
until one ends. Asking the gate about each would free those places, at the price of up to 32 questions inside the
transaction that writes. The number of ended uses a record keeps has no bound; each one needed a served command with a held claim.

### 5. A history that changed starts again

A history's cursor is now signed like a list's and bound to the caller, the run, the filter, the policy epoch and the entries
themselves. When an entry may no longer be told, or may be told again, between two pages, the cursor is refused (410, start
again). The answer says only that the set changed. Such a cursor ends with the server process, as a list's does.

### 6. The panel asks when the operator submits

The filter is a form with a button. Typing sends nothing. The panel states what the list was asked for.

### 7. Correction: a moved policy epoch ends a run for good

ADR-281 said that a run is absent "until the same effect is served again under a use at the new epoch". That is not possible.
The activation states its own `policy_epoch` and `control_generation`, and both must equal those of the scopes. A renewed
use alone is therefore `stale` (`policy_epoch_changed`). A renewed activation has another reference, which belongs to the
effect: 09 §7.5 leaves only the policy binding, the control generation and the inference time out of it. The kernel
answers that request with a conflict. Policy epochs only rise. So after such a move the run cannot be read or served again. The same
facts need a new run with a new effect key. The same holds when the control generation moves.

### 8. Other statements corrected

- ADR-281, "A command that succeeds can be read under the use it ran under": true from this round on, with the limit of 1,000 runs (§1).
- ADR-281 §4, "gives exactly that document if its own record stands": the list also asked for a standing run. Now it holds.
- The name of the test for a command served again promised more than it checked. It is renamed.

## Consequences

- `KeptRuns.read` takes the asked name (`only`); `Told.exact` says that a digest was asked for. `Told.named` is gone.
- Whoever shows an exact result must say when it is a preview.
- `history_parameters` in `engine/workbench/resources.py` had no caller left and is gone.
- A page over many scopes asks the witness once for each, so its cost follows the scopes and not the runs.

## Alternatives considered

- **Refuse a preview beside an execution that does not stand.** The refusal would tell of the withheld execution to everyone
  who may run a preview, and would stop a harmless act.
- **Tell the run by its preview.** The run would look like one that was only previewed (ADR-281).
- **Lock each run's scopes in order, run by run.** Each run is then in order and the page is not.
- **Count no withdrawn use.** See §4.
- **Keep the history's positions and mark the gap.** The gap tells of a withheld record.

## Revisit trigger

An operator answer on D-RES01E-3; the grant decision F-018; a durable run store; or a serve permit for proposals.
