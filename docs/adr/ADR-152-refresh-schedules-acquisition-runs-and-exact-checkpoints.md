# ADR-152: Refresh schedules, acquisition runs and exact checkpoints

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC03B (126), branch `disc03b-work` from 6e5f9a94
- **Requirement ids:** REQ-POL-0008, REQ-ACQ-0001, REQ-ACQ-0002, REQ-P2-DISC-0006,
  REQ-P2-DISC-0010 (engineered and fixture-verified layers; the staging-verified leg of AC-UI is
  the mounted fixture run only; the staging, live, source, native, human and autonomy legs stay at
  their gates, D-DISC03B-2, D-DISC03B-3)
- **Spec:** docs/tickets/126_DISC03B__refresh-scheduling-acquisition-runs-and-exact-checkpoints.md
  (AC1, AC2, AC-UI, AC-AUTH; the 2026-11-17 amendment; the 2026-12-23T16:02:26Z dispatch note);
  packet `docs/build/planning/v09/packets/DISC03B/` (06 §§3, 7, 7.1-7.3; 10 §§4-6, 17; C201
  `Checkpoint`, `Frame`, `StreamContract`, `Capability`, `x_invariants`, EX2/EX3/EX5; F2
  `RunPlan`, `PartitionPlan`, `FetchAttempt`, `EvidenceObject`, `TemporalAvailability`, the state
  machines, adapter interfaces, semantic invariants and F1 bridge; E201 C201-UI08/UI09/UI11,
  `ScheduleDraft`, `ControlInput`, `ReplayRequest`, `DispositionRequest`); ADR-125, ADR-128,
  ADR-133 §5, ADR-139 §1, ADR-142, ADR-147-149, ADR-150, ADR-151

## Context

C201-UI08 (refresh schedules), C201-UI09 (runs, partitions, attempts, checkpoints) and C201-UI11
(evidence, availability, replay and retention) own twenty-four operations. C201 §7.2 asks that a
checkpoint bind the plan, representation, epoch, versions, last durable unit, cursor and
counters, that checkpoint advancement and the durable evidence manifest and counters be atomic,
and that a resume verify every binding. §7.3 separates known-stream refresh from discovery,
shares one origin and root budget, and fences every writer. The 2026-11-17 amendment and
D-SEC01-2 leg (b) put every fetch, redirect, read bound and classification through SEC01, with
retry and budget accounting and the `json_page_rows` and retained-byte limits here. ADR-151 §3
makes an `EgressPlan` a snapshot to be asked for again before each fetch. The landed sole owners
are the native-contract registry (qualification and the only `EgressPlan` path), the admission
desk's use reviews over the one evaluator, the one kernel and scheduler, SEC01's guard and the
shared command protocol. No durable home exists for these records, no HTTP framing over the
egress connection, no page parser (DISC04), no native acceptance (DISC03C), no origin budget
authority and no refresh wake-up producer.

## Decision

1. **One library package, `engine.acquisition`** (layer `acquisition -> native_contracts,
   admission, use_policy, egress, execution, control, security, codec`), named by
   responsibility: `vocabulary`, `records` (the seams and the one refusal type), `documents`
   (the F2 and C201 builders), `checkpoints`, `collector`, `schedules`, `runs`, `stepping`. In
   process (`RefreshSchedules`, `AcquisitionRuns`, one lock each), no database object, no grant
   (F-018), tenant-private (ADR-133 §5, ADR-139 §1: a grant without a tenant is 403
   `platform_scope_required`); the owed durable store is D-DISC03B-1.

2. **Documents are the contracts' own.** Every recorded `RunPlan`, `PartitionPlan`,
   `FetchAttempt`, `EvidenceObject`, `TemporalAvailability` and `Checkpoint` is built from
   recorded state and validates against its pinned definition; the tests check it with the one
   validator over the one registry extended with the definitions the registry does not hold (an
   oracle, never a second production validator). Unknown counts are `null` with their owned
   `Unknown`, never zero; the frame's denominator stays unknown. A cursor or validator never
   appears: a checkpoint names a cursor by its digest (`cursor:<sha256>`) and a validator by the
   attempt that observed it. The field-per-record ceiling no owner admits yet is `null` with an
   `Unknown` that blocks parsing (the parser's act), not this fetch.

3. **Refresh is separate from discovery.** A `ScheduleDraft` names the exact current version of
   a live stream of the tenant; revisions are compare-and-set at the head; pause and resume are
   owner-declared transitions. A due slot's identity is `(schedule, version, stream, tenant,
   slot)` and triggers at most one run. `coalesce_missed` (the contract's const `true`) is the
   adopted rule: earlier pending slots are recorded `coalesced` into the latest, slots passed
   while paused are recorded `missed` on resume, nothing is observed for either. A refused slot
   stays pending. Run-now is a slot named by its command, outside the cadence. A refresh plans
   only the stream's admitted route templates: it discovers and admits nothing.

4. **A run plans one exact qualified stream version.** The capability is the first of
   `bulk, snapshot, keyset_paging, opaque_paging, offset_paging, delta, updated_at` the stream
   qualifies now; each admitted template is one required partition: an `offset` parameter pages
   by rows consumed, a `cursor` template pages from the parameterless template of the same path,
   a parameterless template is one page, or byte-range windows when `range_resume` is qualified
   too (then the consistency is `immutable_object`; a snapshot capability is
   `source_snapshot_proven`; otherwise `mutable_sweep`). The plan embeds the use review's exact
   F1 evaluation judged now (`PolicyBinding`) and its digest is the codec's `logical-artifact/1`.

5. **Every request goes through the egress guard (D-SEC01-2 (b)).** `Collector.fetch` asks
   `NativeContracts.egress_plan` afresh at the run's exact stream version (never cached), builds
   the request from a plan template, takes one request token from the one shared origin budget
   authority (`OriginBudget` seam: none, or none left, sends nothing), resolves and pins, opens
   the connection, calls `limit_next_read` with the time left before the response head and
   before every body chunk, reads with `read_bounded` and classifies with `classify_response`; a
   3xx goes to `RedirectChain` (a qualified plan admits no hop, so it is refused). The HTTP
   framing over the connection is the `Exchange` seam (fixtures only; D-DISC03B-4). Retries are
   the partition's (`retry_attempts` of the plan); a `Retry-After` is charged and returned, never
   slept here. Rows above `json_page_rows` quarantine the page with safe counts; retained bytes
   above the plan's bound stop the partition `partial`; neither truncates. A refusal of current
   authority suspends the run (no other route, host, credential or browser).

6. **Atomic, fenced commits (AC2).** A step reads outside the lock and commits each read under
   it: attempt, evidence object (bytes stored once per digest, each fetch its own observation),
   counters, partition state and checkpoint together, after the boundary seam's
   `inside_commit`. A commit refuses a holder behind the run's fence (EX5) and a moved
   cancellation generation (cancel wins before commit). The kernel bridge admits each attempt as
   a child job of the run's budget root (one `child_jobs` unit; a discovery campaign and a
   schedule naming one root draw from one ledger), every run of a stream shares one lease key,
   and the job's worst case is frozen at admission. `engine.scheduling.PayloadHandlers` composes
   one kind's owners by exact payload prefix, so one worker runs discovery iterations and runs
   (D-DISC02-3 (a)); an unclaimed payload is a known no-effect.

7. **Resume and retry (AC1).** A resume verifies every checkpoint binding before any request
   (plan digest, source epoch as `rebaseline_required`, connector, parser, projection, budget
   root, cancellation generation, cursor digest, then the stream version) and the first response
   against the kept representation (strong validator, content coding, media type, echoed
   cursor). A byte-range window must be exactly the `206` asked for; any other 2xx is
   `range_not_honoured` and is never read on, so a `200` body is never concatenated (EX3). A
   resumed mutable sweep widens its interval and claims nothing it did before. A retry reopens
   failed partitions whose stop a retry may answer, from their last checkpoint, under the same
   effect identity; a quarantine is final; an attempt held with an unknown outcome blocks both.

8. **Coverage (REQ-P2-DISC-0010).** A run supports `not_observed_in_declared_view_only` only when
   every required partition validated in an immutable or snapshot-proven frame; a complete
   mutable sweep supports only `not_seen_during_sweep`; a partial run supports no absence; the
   denominator stays unknown. A required partition that fails keeps its place, and the run is
   `partial` or `failed`, never `staged`. Staging into a native head is DISC03C's acceptance.

9. **Evidence, replay and retention.** Evidence reads show the F2 document (never raw bytes:
   that needs its own read act). Replay plans and retention actions are immutable proposals over
   the tenant's exact evidence; a proposal over unretained evidence is recorded `unavailable`;
   modes whose owner is absent (`recomputed_history`, `as_delivered_comparison`) are a typed 503;
   nothing is fetched, reconstructed or deleted here (D-DISC03B-5).

10. **The workbench owner** `engine.workbench.acquisition` installs ten handlers with
    `with_handler` under the purpose `source acquisition`; the reads go through the shared
    current-scope check. Pause (`c201_ui08_6`) and cancel (`c201_ui09_8`) accept the record's own
    exhausted root (they stop spending), reading ADR-128 §1 for acquisition as ADR-143 §7 did for
    discovery; every other command keeps the 429. `Runtime.acquisition` is `None` in the shipped
    runtime (typed 503). The panel is one compact catalog-module view over the same handlers:
    each record's whole document, state, omissions, actions and history, and every command as
    its closed E201 body (inputs prefilled from the exact head); it fits the transfer budget
    (152,401 of 153,600 compressed bytes), and the dedicated per-kind forms are D-DISC03B-6.

## Consequences

- AC1 and AC2 are fixture-verified (library tests, the PostgreSQL kernel bridge test); AC-UI is
  verified over direct HTTP and the mounted workbench with fixture providers (staging layer
  D-DISC03B-2); AC-AUTH is engineered (the documents validate against the pinned definitions,
  the members and enums equal the contracts).
- E201 `Wire_c201_ui08_1` items are `ScheduleDraft` documents, which carry no identity: a client
  finds a schedule by the receipt's target or a run's `schedule` link (D-DISC03B-7).
- The page reader is a seam (`PageReader`); the parser owner (DISC04) supplies the sandboxed one.

## Alternatives considered

- **Lazy-loaded panel chunks** (D-ADMIN01A2-2): not needed for this panel, which fits; the
  load-on-selection work stays with its row.
- **Acceptance into an accepted batch here**: DISC03C owns native acceptance and the V2 handoff;
  a run ends `staged` and nothing advances a head.
- **A second retry or rate guard in the collector**: refused; the plan's retries and the shared
  origin authority are the only ones, and hidden library retries do not exist.

## Revisit trigger

The durable store lands (D-DISC03B-1), the HTTP framing and egress runtime are qualified (H101,
OPS04), DISC04's page reader or DISC03C's acceptance land, or an origin budget authority is
connected.
