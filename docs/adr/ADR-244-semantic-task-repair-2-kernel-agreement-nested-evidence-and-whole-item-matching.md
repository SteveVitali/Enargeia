# ADR-244: Semantic task repair 2: kernel agreement, nested evidence and whole-item matching

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** SEM03B (146) repair round 2, branch `sem03b-fix2` from 1a57b42e
- **Requirement ids:** REQ-P2-SEM-0007 (in part, rest owed); contributes to REQ-JOB-0002 (OPS04's)
- **Spec:** 07 §6.1 ("Schema-valid output still requires evidence and semantic checks"; "a matching
  string or existing ID is insufficient"), §6.2 (one lifecycle), §6.3; C202 `EvidenceRef`,
  `MeaningClaim`, `MappingEdge`, `Scope`, SEM-C13; G4 §3 (claims, heartbeat, finish, reclaim,
  cancellation); O207 `DraftProductionV1`
- **Amends:** ADR-243 §§2, 3 and its Consequences (where they differ, this record wins)

## Context

The focused re-review of repair round 1 (CHANGES REQUIRED: 2 MAJOR, 5 MINOR) found:

- **MAJOR-A.** The task store recorded `succeeded`, a `proposed` result and a trusted draft before
  the worker's `finish`, and the handler never renewed its claim. An attempt longer than the 60 s
  lease was refused at `finish` and reclaimed as `reconciliation_hold`, and a cancel of the root's
  cancellation scope went unseen, while the store kept the trusted draft (probes L1, L2).
- **MAJOR-B.** The `support` and `contrary` lists inside a profile's `claims[]` and a mapping's
  `edges[]` were never resolved, kept the method's `evidence_class`, and a claim's own `scope` was
  not judged. The default fixture's mapping edge cited `permit-codebook-capture`, which no packet
  holds (probes R1-R3).
- **Minors.** An exception in the run-time recheck left the task `running` (R10); a lost
  admission's reconciling `sem_c13_5` was advertised as blocked; evidence was matched per
  component, not as one packet item (R4); the PostgreSQL fixture's `normalize` root jobs were
  claimed and quarantined by `SemanticTaskHandler`; a pricing seam that raises was held as unknown
  without that being recorded.

## Decision

1. **The task store follows the kernel job (MAJOR-A).**
   - `SemanticTaskHandler.run` passes the worker's own `heartbeat` (OPS02 `JobWorker`; never a
     second lease path) to `run_attempt`, wrapped so a kernel refusal (`ExecutionRefusal`) is the
     owner's `LeaseLost(code)`. The broker renews before every tool call, every model call and the
     output, before it judges the task's cancel generation and the deadline.
   - A refused heartbeat (`lease_expired`, a reclaimed claim's `stale_fence`, a cancelled root
     scope) stops the attempt at once: `outcome_unknown` `lease_lost:<code>` (a heartbeat that
     raises anything else is `lease_unknown:<type>`). Nothing more is dispatched. The handler
     raises, the worker records `handoff_unknown`, and the kernel holds the job; the store holds
     the task (`reconciliation_hold`, no result, no draft).
   - A known report is **staged** (attempt state `staged`; the task stays `running`). Its
     `TaskResult`, records and `DraftProductionV1` are recorded only when the kernel's `finish`
     has committed the job: `TaskJobs.job_state` (`KernelTasks.job_state`, a read-only
     `read_job`) is `succeeded`. The store asks at its next read or control of the task
     (`_settle`). While the job is `waiting`/`ready`/`running`/`cancel_requested`, or the kernel
     cannot answer, the attempt stays staged. Any other kernel state records no result and no
     draft: the attempt is `unknown` (held at its whole reservation) and the task takes the
     kernel's state (`cancelled`, `dead_letter`) or `reconciliation_hold` for any other
     (`quarantined`, `suspended`), with the event `kernel_not_committed:<state>`.
   - A store cancel accepted while an attempt is staged still ends `cancelled` with no outputs.
   - PostgreSQL pins (lease 1 s, short real waits: the kernel takes no clock, its lease runs on the
     database's time, so nothing waits 60 s): an attempt three times its lease heartbeats and
     succeeds; a step past the lease is held by both (L1); a root cancel mid-attempt is seen at the
     next step, with the next read never served, and held by both (L2); a root cancel after the
     attempt but before `finish` records nothing.
2. **Every EvidenceRef of a draft is resolved (MAJOR-B).** Besides the envelope's support and
   contrary and each join's `namespace_evidence`, the broker resolves each profile claim's and each
   mapping edge's `support` (role support) and `contrary` (role contrary) with `resolve_evidence`,
   derives their class, drops what does not resolve and names it in `unresolveds`
   (`evidence_unverified:/profile_outputs/0/claims/0/support/0:<reason>`); any such entry keeps the
   result `needs_evidence` and clears its outputs. A claim's or edge's own `scope` must lie within
   the task's (`scope_within`: the same task kind, relation and consequence class and population;
   each list a subset of the task's, so an empty task list admits only an empty one), else
   `failed_contract` `scope_not_task:<pointer>`. The draft-level checks (scope, packet, review)
   run first. The fixtures cite only packet evidence: `mapping_draft(scope, evidence)` puts each
   edge in the scope with that support, and `profile_draft(world)` does the same for each claim.
3. **The run-time recheck cannot wedge the task (minor 1).** Any exception in the recheck other
   than a `TaskRefusal` is recorded as a known no-effect `failed_transient`
   (`recheck_error:<type>`): nothing was dispatched. Retry and cancel then follow G4
   (`retry_wait` → a new attempt, or `cancelled`). The attempt's context is built inside the
   broker's exception guard too.
4. **A lost admission offers its reconcile (minor 2).** `TaskState.admission_unknown` is true when
   the task is held only because its last admission answer was lost; the projection then shows
   `sem_c13_5` available. Any other unknown outcome keeps it blocked `outcome_unknown`.
5. **One packet evidence item as a whole (minor 3).** `packet_evidence(packet, role)` lists the
   items a cited `EvidenceRef` may be: each capture of `catalog_refs`/`extraction_refs` whose
   digest is SHA-256, cited as a C202 ref with the packet's schema version
   (`envelope.schema_version`), its class, the **one** representation that reads it (`schema_ref`
   for a capture of the schema, `projection_ref` for every other) and the locators of the role
   (`locator_ids` and the C201 evidence lists' locators except the opposed list: a packet
   `contrary` item is never support, a packet `support` item never contrary).
   `resolve_evidence(item, packet, receipt_ref, role)` keeps an item only when it matches one of
   them in capture, representation and locator, and its `current_use_ref` equals the receipt's ref
   in every member (schema version included). New reasons: `representation_not_the_captures`,
   `locator_not_support`, `locator_not_contrary`. The packet binds no locator to a capture, so the
   locator is bound to the role, not to the capture (D-SEM03B-7 note).
6. **The PostgreSQL fixture's roots stay healthy (minor 4).** The test worker installs the handler
   through `PayloadHandlers({PAYLOAD_PREFIX: SemanticTaskHandler})`, so only attempt jobs reach
   it, and the fixture root is an `accept` job, which no worker there claims: it stays `ready`
   (asserted) instead of being claimed and `quarantined`.
7. **A pricing seam that raises (minor 5; amends ADR-243 §3).** A `max_charge` that raises before
   anything is sent is held as `outcome_unknown` with the whole reservation (it is caught as a
   broker error). That is conservative and intended: the seam's failure does not prove that
   nothing was priced or sent, and a known no-effect is only ever the seam's own answer
   (`price_unknown`, a `GatewayFailure` with `sent=False`).

## Changed existing assertions (intent kept)

- `test_a_profile_citing_the_packet_is_produced` builds its profile with `profile_draft(world)`
  (the journey profile's claims cited evidence no packet holds and another scope; the intent, a
  profile citing the packet is produced, is unchanged).
- `test_the_production_trace_is_the_servers` uses `mapping_draft(world.scope, world.evidence())`.
- The default `envelope(world)` mapping's edges are in the task's scope and cite the world's packet
  evidence (R1).
- The fake `_Reports.run_attempt` in `test_unknown_charges.py` accepts the new `heartbeat` keyword.
- `test_attempt_jobs_pg.py`: the root is an `accept` job and the worker installs the handler by
  payload prefix; each test's assertions are unchanged.
- `FixtureJobs` answers `job_state` (`kernel_state`, default `succeeded`): offline, a staged
  attempt is recorded at the next read as before.

## Consequences

- ADR-243's Consequences sentence "Support counts only when it is the packet's own evidence" held
  only for top-level evidence and join namespace evidence; with §§2 and 5 it now holds for every
  `EvidenceRef` a draft can carry, each matched as one packet item for its role.
- The store never shows a trusted draft for an attempt the kernel has not committed. A reader may
  see `running` with no result between the attempt's end and the worker's `finish`.
- `SemanticTasks` API: `run_attempt(..., heartbeat=)`; `TaskJobs.job_state`; `LeaseLost`,
  `packet_evidence`, `scope_within`, `TaskState.admission_unknown`; attempt state `staged`;
  `resolve_evidence` takes a `role`.

## Alternatives considered

- **Recording provisionally and withdrawing on a refused finish:** rejected. A recorded trusted
  draft would be readable, and could be relied on, in between.
- **Heartbeating from a background thread:** rejected. It would keep a stalled attempt's claim
  alive; renewing between steps is the kernel's contract (`JobHandler`).
- **Treating a lost lease as a known no-effect:** rejected. Paid calls may already have been
  sent; the kernel holds the job, so the store must too.

## Revisit trigger

- A durable task store (D-SEM03B-1) records results inside the kernel's effect transaction
  (`require_effect_authority`), so staging is no longer needed.
- Versioned C201 packet evidence that binds locators to captures (D-SEM03B-7).
