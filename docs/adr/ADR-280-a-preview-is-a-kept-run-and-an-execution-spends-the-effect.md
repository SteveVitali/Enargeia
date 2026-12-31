# ADR-280: A preview is a kept run, an execution spends the effect, and a reader is told only what stands now

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01E
- **Requirement ids:** none of its own (contributor to REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** canonical §8, §11.3, §12.1, §12.2; E201 RES-C01 and SEM-C05; D202 `NormalizeRequest`, `NormalizeResult`

## Context

Five operations go over the one kernel of ADR-270 to ADR-273: list, inspect, history, preview and execute. The packet
gives preview and execute the same request and the same result. It says of every command only that it appends "an
immutable proposal" or executes "an owner-declared transition". It does not say what either leaves behind, which runs a
reader may see, or what a normalization job's payload is (D-RES01B-8). No table for a run exists (D-RES01B-1).

## Decision

1. **What each command leaves behind.** Both run the kernel once, with the same checks and the same claimed job, in one
   transaction of their own. Neither accepts, commits or replaces anything canonical: the result is proposals.
   - A **preview** keeps one immutable preview record. It does not spend the run effect, and no execution is ever
     answered from it.
   - An **execution** records the run effect of its effect key, once.
   Each has its own namespace of effect keys in the store. A repeat is the kernel's own replay, judged again in full.
2. **What a normalization is.** It is its `run_id`. In one tenant a run ID names one request, by its
   `normalize-effect/1` fingerprint; another request under it is 409 `run_id_used`. A result has no version in D202, so
   its reference uses the record's name as version (`preview`, `execution`) and the digest of the exact result. A run is
   shown by its execution once it has one. History has one entry per record.
3. **The payload of a job (D-RES01B-8).** `payload_ref` is `normalization:<fingerprint>` and `payload_digest` is the
   fingerprint, computed and never read from the request. `JobHeld` carries the digest, and the kernel refuses
   `job_of_another_payload`. The fingerprint covers the limits with their `binding_ref`, so whoever admits the job admits
   exactly those limits. That does not say who set them (D-RES01B-5 stays open). The job kind is `normalize`, the G4 kind
   of that name; whether other work should share it is D-SEM03B-5 and D-EVAL02A-2, for the operator.
   One earlier assertion changed: `test_disabled_kernel.py` pins the names this package takes from the execution kernel,
   and now lists the value types `JobPlan` and `Limits`. Its intent stands: nothing here registers, claims or ends a job.
   None of the five operations admits, claims or finishes a job. The caller brings a claim (D-RES01E-1).
4. **What a reader may see.** Every read asks the current-use gate again, for every record of the run, in every scope
   that the run read.
   - All stand: the run is told, with the kernel's own result, unchanged.
   - One is refused, or has ended by its own clock: the run is absent. That is the 404 of a run that never was, in a
     list nothing, no count and no omission code.
   - One cannot be judged: inspection and history are 503. A list says `current_use_unknown` and `unknown`, without an
     ID or a number, and it never looks empty.
   Beside the document the state names only the kinds of limitation that the document itself states. No count or ID is
   added to what the kernel's result says (ADR-272 §7).
5. **Refusals.** Each kind has one status: absent 404, conflict and stale 409, exhausted 429, forbidden 403, invalid 422,
   unavailable 503. `request_malformed` is 400, and a changed policy epoch or control generation is 412. A refusal names
   the deepest part of the pointer that is in the submitted request, and drops what an owner appended to a reason after
   a colon: either could name a record that the caller did not.
6. **The transaction.** One fresh connection, `READ COMMITTED`: the kernel judges again at its end and must see what
   others committed. The first lock is the kernel's. A serialization failure or a deadlock runs the whole transaction
   again, three times at most. A commit that the server refused recorded nothing. A commit whose answer was lost is
   `outcome_unknown`. The same request then settles it: the kernel serves the recorded run, or runs it.
7. **The browser.** `RecordPanel` shows both views. Their configuration, with that of the semantic packets, is an asset
   of its own (`record-views.js`, 0.6 KB), loaded when the module is open. The panel says when it is loading and when
   it could not be loaded. The dispatch note says that recent panels load on selection. None did: this is the first
   dynamic import. The repeated panel conditions of the shell became one table, in the same order. The shell is now
   153,507 of 153,600 bytes with this panel. A page that calls itself partial or unknown is no longer called empty, in
   every record panel.

### The review lessons, one by one

| Lesson | Answer |
|---|---|
| Rights when bytes are released | The grant is judged before the read and again when the body is complete; a moved epoch is 412 and releases nothing. The use of each run is judged when it is read, not when it was listed. A replay by a fresh key is judged in full by the kernel. A replay by the same key is judged by the shared protocol; its receipt names the caller's own run and carries no result |
| Another tenant's record | Reads, the job's scope and the connection all take the tenant from the grant. The answer is the one of a record that does not exist |
| Two callers at once | The second waits for the first one's scope lock and is served the recorded run. A moved head, a cancelled or reclaimed job and a job of another payload are 409. No lock of this process is held while the database is waited for (D-SEM04E-7): the store has none |
| Unknown is unknown | §4. A store, clock or gate that does not answer is 503, never empty |
| Every guard has a test | One removal mutant per guard; the run ledger lists them |
| No tenant word leaks | No URL, title or log names a tenant. The panel sends what the operator entered and the shared command context |

### Not delivered here, and why

- **The join diagnostics job, `sem_c04_7` (D-SEM01C-3).** This kernel executes joins only inside an activated program.
  The diagnostics are asked over a draft contract, which has no activation, so there is no authority to run under and no
  admitted snapshot to read. Running it here would be a second executor. RES01D (160) owns the relation plans and the
  whole `ApprovedJoinContract`; it is the natural owner. The coordinator confirms.
- **The HTTP producer of a join contract (D-SEM01C-4).** None of the five operations writes one. Same owner.
- **D-SEM04E-3.** A replay here is judged again by the eligibility owner, because the kernel asks it before it serves a
  recorded run. The canonical commit's receipt stays with DATA02D.
- **D-RES01B-9 (5).** No operation creates a review task, so the two review limits have nothing to limit. The first
  owner that creates one from a run must enforce them.
- **D-RES01B-1, -2, -6, -12 and D-RES01A-3.** The store is a port, extended by what the reads need (`RunRecords`). A
  restart loses every run, because no store is connected. The facts stay ports. Nothing is mounted in the shipped
  runtime and no grant is added (F-018). An edge condition over both records of a join still fails closed.

## Consequences

- An operator can preview a request, execute it, and see both records of one run.
- A preview needs the same claimed job as an execution. A preview without a job would need another authority.
- A result whose permitted use has ended by its own clock can no longer be read, also by whoever ran it.
- A caller who guesses a run ID in their own tenant learns by `run_id_used` that it names another request.
- Until a store, the facts and a claimant are connected, every route answers 503.

## Alternatives considered

- **A preview that keeps nothing.** Then its 202 receipt would name a result nobody can open, and a lost answer could
  not be settled. The packet speaks of an immutable proposal.
- **A preview that spends the effect.** Then a preview could make the execution impossible or stand in for it.
- **Naming withheld runs by a count.** Canonical §8 lets a reader know nothing of what they may not see.
- **`SERIALIZABLE`.** The kernel's second judgement would then read the first snapshot and see no change.
- **A second asset per panel.** One file for all small views costs one request and leaves room for the next owner.

## Revisit trigger

A durable run store (DATA08 with the storage owner), an amended G4 job-kind list, an operator ruling that a run stays
readable after its use has ended, or the first owner that creates review tasks from a run.
