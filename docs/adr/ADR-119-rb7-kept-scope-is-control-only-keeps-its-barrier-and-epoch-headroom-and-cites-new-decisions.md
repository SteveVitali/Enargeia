# ADR-119: RB7's kept scope is control-only, keeps its barrier and epoch headroom, and RB7 cites new decisions

- **Status:** Accepted
- **Date:** 2026-12-01
- **Ticket:** OPS01 (118), repair round 5 after the review and audit of ADR-118
- **Requirement ids:** REQ-OPS-0001 (engineered and fixture layers only; staging/live/human unpassed)
- **Amends:** ADR-118 §1 (the rebaseline's semantic barrier; the kept scope must be control-only),
  §4 (citations are bound by currency *and recording time*; the kept scope's own records) and the
  `ControlWorld` support it described. ADR-110 to ADR-118 stay as written.
- **Spec:** G5 §3 (`control_protocol`: T3 sets availability to the intended value and never
  touches the semantic barrier; `request_context.loss_or_expiry`: "RB7 reset/readmission or
  offline applies"), G5-OPS-02 (oracle "No invented control record/history; containing service
  offline; fresh admitted scope only"), the RB7 runbook row ("do not restore old data for service.
  Retire old scope/credentials; establish new source/use and account ownership/provider
  entitlement decisions from current authorized evidence and a new baseline, with explicit
  history/replay loss"), the G5 §3 restore paragraph ("leave lost ranges explicitly unavailable
  and invalidate old cursors/snapshots ... do not reuse the old order scope: retire it, readmit a
  new scope/baseline"), J1 `control_scope` (`policy_epoch bigint`, `knowledge_high_water`,
  `publication_high_water`, `barrier_installed`), G2 `validated_record.validated_at`, J1
  `document.created_at`.

## Context

The independent review and audit of round 4 (34ec0407..cba79fde) found:

- **MAJOR 1.** The kept scope's rebaseline set `barrier_installed` from the operator's
  definition, so RB7 lifted a semantic barrier installed on the controller scope and released a
  scope its barrier contained (contradicting the protocol's own rule that the semantic barrier is
  never touched by control).
- **MAJOR 2.** The rebaseline reset only the `control_scope` row. The kept scope's G2 data
  (commit points, records, heads, staging bundles, publications, outbox rows, read snapshots, and
  its knowledge and publication high-water marks) stayed and were served after RB7, against G5
  ("do not restore old data for service"; G5-OPS-02 "fresh admitted scope only").
- **MINOR 3.** `ScopeDefinition.policy_epoch` had no upper bound while the column is a `bigint`:
  a kept definition at `2**63-1` completed RB7 and every later RB7 then failed untyped
  (`prepare_not_committed`), wedging the deployment.
- **MINOR 4.** RB7 accepted citations of decisions recorded before the loss; G5 asks for *new*
  decisions. The reviewer also noted that ADR-118 §4's "no subject binding" argument did not cover
  the kept scope, which has its own records.
- **NIT 5/6.** Mutant M21 (`kept = request.kept` on a stopped RB7) survived; two comments in
  `protocol.py` were stale.

The coordinator decided MAJOR 2 (G5 allows "RB7 reset/readmission or offline"): RB7 refuses,
fail-closed and typed, while the kept controller scope holds any servable data, and the
deployment then stays offline. No write to another ticket's tables.

## Decision

1. **The rebaseline never lowers a semantic barrier (MAJOR 1).** T1's reset writes
   `barrier_installed = barrier_installed OR <definition>`: an installed barrier stays, and a
   definition may install one; nothing in the control protocol lowers it (its owner's barrier
   operations do). RB7 still completes and reopens the deployment; the kept scope stays unreleased
   while its barrier stands.
2. **A kept (controller) scope must be control-only (MAJOR 2).** `kept_scope_data` reads, from
   the installed catalog, every column of every non-system schema that is named `scope_id` or is
   a foreign key to `g2_contract.control_scope` (today 72 columns across `g2_contract`,
   `j1_contract`, `platform_contract` and `engine_p2`), skips only the named control-plane columns
   (`CONTROL_PLANE_COLUMNS`: the control row, `control_mirror`, `control_intent`, the G4 `job`,
   `lease_scope` and `worker_lease` rows of the controller's root budget, `recovery_floor` and
   `effect_witness_binding`), and reports each column with a row for the scope plus each
   non-initial high-water mark. `require_control_only` refuses `kept_scope_holds_data` (typed 409)
   when anything is held and `kept_scope_unverifiable` (typed 503) when a scope-keyed column cannot
   be read (absence unproven). It runs at the global deny (nothing written), in the kept scope's
   T1 after its row lock, and in the finalize after the scope row locks: a row that lands
   mid-RB7 stops the run with the deployment denied and nothing released. The deployment then
   stays offline, which G5 sanctions; it is restored only once the scope is control-only.
   Because the check is over the catalog, a table added later is checked without a code change.
   *Stated limits.* (a) Rows are read as the controller's connection sees them. Row security
   hides other tenants' rows in the RLS tables among them (`validated_record`, `serving_projection`,
   `read_snapshot`, `cursor_session`, `reference_case`, `preference_tuple`, `engine_p2.query_scope`
   and several `platform_contract` tables). Absence there is proven for records through the
   RLS-free anchors: `validated_record` and `knowledge_closure` need a `commit_point` of the scope
   (FK), and the scope serves only through its `publication` rows and high-water marks, all
   RLS-free. For the other RLS tables the check is what the controller role sees; the operational
   controller role's visibility is owed with its grants (D-AMEND01-2, OPS04) and the control-only
   invariant is owed up front by the route that designates the controller scope (D-OPS01-7,
   dated note). (b) The row locks serialize writers of tables with a foreign key to
   `control_scope` (and those anchored to `commit_point`); a write to a table with only an
   unconstrained `scope_id` column that commits after the finalize's read is ordered after the
   baseline.
   *Rule recorded:* a controller budget scope must be control-only (it holds no tenant-servable
   data) for RB7 to restore service; otherwise RB7 keeps the deployment offline.
3. **Policy epochs keep headroom (MINOR 3).** A definition's epoch is at most
   `POLICY_EPOCH_LIMIT = 2**62` (refused at construction, `policy_epoch_no_headroom`), and a
   kept scope's baseline advances its epoch by at most `POLICY_EPOCH_STEP = 2**32` (refused at the
   deny and again under T1's row lock, same code, typed 409). From any epoch below the limit more
   than `2**30` later RB7s can still advance it, so no RB7 can leave an epoch that wedges every
   later one; the `bigint` column is never overflowed.
4. **Citations are new decisions (MINOR 4).** The records carry comparable recording times: an
   F1/F6 `validated_record.validated_at` and a G3 `j1_contract.document.created_at`, both
   `timestamptz`, as is the recovery fence's own evidence document (`created_at`, recorded with the
   controller's clock). RB7 now requires each citation to be recorded strictly after the fence it
   runs under (`fence_recorded_at`) plus the controller's clock uncertainty, at the deny, every
   admission and rebaseline T1, the ready write and the finalize; an unreadable fence time refuses
   every citation. A decision recorded before the loss is `citation_invalid`.
   *The kept scope's own records (reviewer's point on ADR-118 §4).* No contract binds a cited
   decision to a scope: a decision's `validated_record.scope_id` is the storage scope it was
   accepted in, not its subject, and F1/F6/G3 name no readmission subject. For the kept scope the
   question is now moot: by §2 it holds no records at all (any `validated_record`, which needs a
   `commit_point` of the scope, refuses RB7), so no citation can be one of its own records. The
   binding stays not enforced, as ADR-118 §4 records; D-OPS01-10's staged human decisions and
   D-OPS01-7's preparation route keep it.
5. **A stopped RB7 keeps no scope (NIT 5).** Unchanged code; the HTTP test of an RB7 stopped
   after an admission now asserts its history action names no rebaselined scope.
6. **Comments (NIT 6).** `prepare()`'s lost-commit path says that a rebaseline T1 set the epoch to
   its definition's (the durable row is read either way), and `write_pending`'s resume path says
   that with `admit` (admission or rebaseline) an unreadable head still issues the same conditional
   write.

## Equivalent mutants (argued)

- **T1's freshness clause.** Each T1 reuses `DeploymentMutation.citation_problems`; recording
  times and the fence's evidence are immutable, so a citation that was new at the deny is new at
  every later check. A mutant that dropped the time clause at T1 only would need the fence's
  `created_at` or a record's `validated_at` to change mid-run.
- **The unreadable-fence branch** (`fenced_at is None` → every citation refused). RB7's deny
  refuses without its recorded fence (`fence_differs`), and a step on an undenied hold fails
  `require_held` before any citation is read; unreachable after the deny while evidence is never
  deleted.

Receipts: `docs/build/reports/OPS01-proof/repair-round-5-mutants.json` (runner
`repair-round-5-mutate.py`).

## Flagged test changes (intent kept)

- Support `ControlWorld.definition`: its default citations are now the world's own fresh
  decisions (`ControlWorld.citations`: a permitting F1 use evaluation and a retaining F6
  disposition in scope s1, recorded one millisecond after the world clock's instant, so after a
  fence taken at that instant), not the module-seeded `CITED` records, which predate every fence
  and are now refused. `CITED` stays for the tests that prove that refusal.
- Support `seed_control_database`: the writer is also granted `USAGE` and `SELECT` on every
  other installed schema (`platform_contract`, `engine_p2`, `public`), so the control-only check
  can read every scope-keyed column. Fixture grants on a throwaway database, as before
  (D-AMEND01-2). `ops` held no data in the fixture before or after: its only scope-keyed rows are
  the G4 root job's control-plane rows.
- Tests that cited `CITED` decisions or seeded decisions before their world's fence now cite
  fresh ones (listed with their kept intent in the run ledger's round-5 section).
- No fixture digest or pinned value changed.

## Consequences

No scope of a readmitted incarnation is served from pre-loss control state, pre-loss data or a
lifted barrier; a deployment whose controller scope holds data stays offline instead; no RB7
leaves an epoch that wedges later RB7s; and RB7 runs only from decisions recorded after its
fence. Cost: every RB7 reads every installed scope-keyed column three times (about 64 indexed
existence probes each), and the controller role must be able to read them all or RB7 refuses.
Still at their gates: the operational controller role's grants and RLS visibility, and the
preparation route that designates a control-only controller scope (D-OPS01-7), the witness
service and credentials (D-OPS01-4), cross-request resume (D-OPS01-8) and the staged RB7 with the
recovery owner's actual decisions (D-OPS01-10). The shipped runtime connects nothing: every
operations route is still a typed 503.

## Alternatives considered

- **Delete or hide the kept scope's data during RB7:** rejected (writes other tickets' tables;
  G5 forbids inventing or rewriting history; the coordinator chose offline).
- **A hand-written table list:** rejected; the catalog read covers tables added later, and the
  only list is the control-plane exclusions.
- **Refuse every row-security table the controller cannot see fully:** rejected for now; it
  would refuse every RB7 (the controller sees only its own tenant), so the anchors and the owed
  up-front invariant carry it (§2 limits).
- **Only a static epoch bound:** rejected; any static bound alone still wedges once reached. The
  step bound is what keeps headroom.

## Revisit trigger

D-OPS01-7 adds the route that designates the controller scope (enforce control-only there), the
operational controller role gets its grants (decide RLS-complete reads), F1/F6/G3 publish a
subject binding for readmission decisions, or a schema adds a scope-keyed table that is
control-plane state (extend `CONTROL_PLANE_COLUMNS` with an argued row).
