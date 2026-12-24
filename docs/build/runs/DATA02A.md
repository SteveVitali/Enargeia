# DATA02A — single canonical transaction, effect and frontier kernel

Spec: docs/tickets/128_DATA02A__single-canonical-transaction-effect-and-frontier-kernel.md (incl. the 2026-12-23T21:10:10Z coordinator dispatch note)
Base: 80fc1357 (DISC04 tip aa61e6b6 + the coordinator's DATA02A dispatch commit)
Branch: data02a-work (worktree /Users/stevenvitali/Enargeia-wt/data02a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-disc04 while #72 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T21:11:28Z (the run's first `date -u`)
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole, every dated note through DISC03B), SETUP.md, worker-context.md, docs/tickets/DEFERRALS.md
(the rule preamble, every section heading, and in full every row and note bearing on this ticket:
D-DATA00F1-1..6, D-FUND06-1..8, D-OPS02-1/-2, D-AMEND01-1..3, D-ADMIN01B-1..5, D-OPS03-10), the LEDGER
head through CURRENT STATE, the open findings named in the dispatch (F-018, F-050, F-051) and the last
PHASE LOG entries, the manifest's global sections (How to build through Out of scope) and row 128, the
ticket in full (initial load and again at gap closure), the four mandatory packet files in full
(companion.json decoded with its own rule: 120 selections, 4 owned edges, every dictionary value;
owning-sections.md; schema.sql; requirements-owner.json), architecture.md and conventions.md (relevant
sections). The companion's selected D201/D202 fixture nodes are byte-equal to the installed files (D202's
installed SHA-256 is 203b05c6…, the companion's 97f273ef… is the effective-index overlay identity).

## Requirements

| id | disposition |
|---|---|
| original slice DATA02 | contributor (TX-A, effects, groups, frontiers; DATA08 owns the composed A-stateful acceptance) |
| REQ-P2-ARCH-0001 | consumer only (owner DATA03B); TX-A and vector validation contribute at the engineered/fixture layers |
| REQ-P2-RES-0001 | consumer only (owner RES01B) |
| REQ-P2-RES-0005 | consumer only (owner RES03) |
| REQ-P2-RES-0010 | consumer only (owner RES04C) |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | engineered | `engine.canonical_commits`: the decoder (one validator, codec fingerprint, exact participant set), the one dispatch port (exact `validator_version`, one current revision per id; none installed: never executed), TX-A over the kernel's `require_effect_authority`, frontiers, exact artifacts; test_proposal_decoding.py (16), test_subtype_dispatch.py (10) |
| AC2 | fixture-verified | the nine cases below; test_knowledge_vectors.py (17), test_atomic_acceptance_pg.py (15), test_effect_identity_pg.py (10), test_transaction_guards_pg.py (26), test_commit_races_pg.py (3), test_commit_inspection_pg.py (5) |
| AC3 | staging-verified layer: mounted fixture run only (D-DATA02A-9) | tests/engine/workbench/commits/test_commit_routes_pg.py (16) against a real PostgreSQL store; frontend/tests/browser/canonical-commits.spec.ts (4, keyboard): blocked without owner, first use with an empty collection, collection precondition, the commit, receipt/history/dependencies, stale-head refusal keeping the draft, lost answer → outcome unknown → lookup unknown; shipped runtime 503 |
| AC4 | fixture-verified (staging leg D-DATA02A-9) | changed digest (effect_conflict before any shortcut), stale head and fence, changed policy epoch/control/barrier, cancellation (before: refused; after: retained), lost COMMIT (`CommitOutcomeUnknown`, reconciled by the same proposal), completed-shortcut negatives (replay refused without current gates, old fence refused) |
| AC5 | engineered | ticket reread at gap closure; source/fixture/runtime/human/public distinctions recorded (ADR-162 Consequences, D-DATA02A-1..9); no J01, truth, cost, public or commercial claim |
| universal | engineered | verification table below; 22 own mutants killed; ADR-162/163; DEFERRALS section; requirement ids in the PR |

### The nine fixture cases

| case | behaviour | layer |
|---|---|---|
| D201 schema_examples/21 (missing-B-participant) | implemented: schema-valid yet refused `participant_set` by the pure decoder before any statement | fixture-verified |
| D201 schema_examples/23 (refenced-same-effect) | implemented: after attempt-1 (registry correction_registry/5) commits and both jobs are re-fenced to 2, the exact instance returns the original G2 receipt with zero writes, every participant and the read binding judged now | fixture-verified |
| D201 x-designed-fixtures/13 (V14) | implemented: old fence rejected; exactly one group under two concurrent submissions (committed DB, SERIALIZABLE retry); cancel-after-accept keeps the fact; a lost COMMIT is outcome unknown and reconciles to the one receipt | fixture-verified (single host; multiprocess crash D-DATA02A-9) |
| D202 scenarios/18 (R19) | implemented: staged head h1 vs current h2 → `stale_head`; then fence 1 vs 2 → `stale_fence`; zero effects and zero outboxes; replan under the current head is the caller's | fixture-verified |
| D202 scenarios/31 (R32) | implemented: one participant per owner, complete allocation, one group receipt equal to the registry's G2 receipt in members/vectors/frontier, the trace's change sets and frontiers; any B failure writes no side | fixture-verified |
| D202 scenarios/32 (R33) | implemented: {A2,B1} with A2→B3 is inconsistent naming (B,3); never advanced | fixture-verified (pure `check_vector`; DB path tested on the D201 trace state) |
| D202 scenarios/33 (R34) | implemented: {A3,B3} with group A3/B4 is torn, naming (B,4) | fixture-verified (pure) |
| D202 scenarios/34 (R35) | implemented as example 23 | fixture-verified |
| D202 scenarios/35 (R36) | conflict leg implemented (same key changed lineage digest: `effect_conflict`, reservation kept); the "records supersedes" leg is schema-only here (no field in `CanonicalChangeEffect`, D-DATA02A-7) | fixture-verified / schema-only |

## Gap table (contract and operating clauses)

| clause | disposition |
|---|---|
| Deliverable 1 (sole TX-A/effect/group/frontier writer; consume prior owners) | `engine.canonical_commits`; codec, one validator, kernel guard, witness reused; no second writer, codec or evaluator |
| Deliverable 2 (protocol and storage adapters; typed unknown/blocked/unavailable) | `CommitRefusal` dispositions; unavailable vs inconsistent vectors; `CommitOutcomeUnknown` |
| Deliverable 3 (API/admin co-delivery) | `engine.workbench.commits`, five routes; commit installed only with a subtype (dispatch note) |
| Deliverable 4 (tests, self-review, gap closure) | as below; reread done |
| Owned edges (ActivationBinding, ContentManifest, ImpactManifest, DependencyManifest) | opaque: resolved by exact identity and digest only; bodies to the subtype validator; generic tests use the explicit trusted handler |
| Dispatch: pinned SQL untouched, no new objects, no grant | none edited or added; tests act as the throwaway installation owner; D-DATA02A-3/-4 |
| Dispatch: names by responsibility, layer table, map, checker | `engine/canonical_commits/`, `engine/workbench/commits/`; dependency-rules test, module map, Django-free list, architecture.md; check_review inventory/map/live PASS |
| Dispatch: tenant scope (ADR-133 §5, ADR-139 §1) | groups visible only when every member job is the tenant's; no-tenant grant 403 |
| Dispatch: bundle | 153,071 of 153,600 compressed; dedicated views D-DATA02A-5 |
| Dispatch: no import of extraction/acquisition/native_contracts/discovery | none (layer table forbids it) |
| Operating rules (clock, CI, status, tests, harness, history, deferrals, reporting) | `date -u` used; ci pending; layers stated; no living-record pins; harness above; append-only records; DEFERRALS appended; no unrun pass claimed |
| Layout preflight (B45) | follows architecture.md/conventions.md; tests mirror code; support in tests/support and the area's support.py; conftests fixtures only |

## Verification

| command | result |
|---|---|
| `make lint` (ruff, format, mypy strict, tsc, eslint, prettier, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux engine tools tests/support` | 0 issues (343 files) |
| `pytest tests/engine/canonical_commits tests/engine/workbench/commits tests/engine/workbench/inventory tests/engine/workbench/commands tests/architecture docs/engineering/review/test_check_review.py tests/engine/workbench/test_workbench_server.py` | 1020 passed |
| `pytest tests/engine/canonical_commits/test_atomic_acceptance_pg.py` (after the read-only scope tests) | 15 passed |
| `pytest tests/engine/workbench -m "not pg"` | 1089 passed |
| frontend unit (`npm run test:unit`) | 244 passed |
| Playwright `canonical-commits.spec.ts` | 4 passed |
| Playwright `layout-accessibility.spec.ts`, `common-inspection.spec.ts` | 22 passed; transfer [1,463, 149,653, 1,955] = 153,071 of 153,600 |
| `check-build-memory.sh .` | exit 0, no violations (19 warnings, all pre-existing reqindex warnings of other tickets) |
| `check-build-memory.sh . --range "$(git merge-base origin/main HEAD)..HEAD"` | exit 1: 6 append-position violations at LEDGER.md 1120-1125, all from ancestor coordinator commits before this run's base (the DISC03B merge-forward into DISC04); none from this branch |
| `check-build-memory.sh . --range "80fc1357..HEAD"` | exit 0, no violations |
| Disk | 22-26 GB free throughout (floor 12) |

## Mutants

Isolated copies (`git archive <tip> | tar -x`), `PYTHONPATH=<copy>`, run inside the copy with
`engine.__file__` checked inside it, copies deleted after. 22 mutants on 94bceab0: 21 killed; M21 (the
read-only scope's barrier check removed) survived because the kernel guard also refuses a barriered owning
scope; read-only scope tests were added and M21 re-run on bdfa10c2: killed. 22/22 killed.
M01 participant set, M02 fingerprint check, M03 frontier requirement, M04 unavailable frontier, M05
dispatch digest, M06 effect conflict, M07 replay without gates, M08 cancellation generation, M09 expected
heads, M10 allocation owners, M11 co-member frontier, M12 root tenant, M13 required acts, M14 read
bindings judged, M15 commit provided without a subtype, M16 cross-tenant visibility, M17 guard root, M18
binding epoch, M19 participant root, M20 inline allocation equality, M21 read scope control, M22 manifest
accepted once.

## Rule slips

- One DEFERRALS section heading was first written with a guessed time (22:25:00Z) and corrected to the
  clock's 22:13:13Z before any commit.
- Two of this run's own new test expectations were corrected after the first run (the replan refusal is
  `manifest_accepted`, checked before the heads; the Operation state of a completed commit is
  `succeeded`, and the owner's `producer_state` was changed from `accepted`, which the shared protocol
  reads as "admitted only", to `succeeded`). No fixture, digest, pinned value or landed test was edited.

## Repair round 1

Spec: the coordinator's repair brief (audit /private/tmp/…/audit-data02a/report.md F1-F12, review
/private/tmp/…/review-data02a/report.md MINOR-1..5, NIT-1..5 and its mutants, the CI failure of
`test_nothing_in_production_mounts_or_imports_the_kernel`). Branch `data02a-fix1` from 2909fe1b (worktree
/Users/stevenvitali/Enargeia-wt/data02a). Decision: ADR-164 (amends ADR-162/163 by reference).
Started: 2026-12-23T23:15:08Z (the round's first `date -u`). Harness: claude-code/claude-opus-5-5/subagent.

Inputs read: AGENTS.md (the engineering notes named in the brief and the DATA02A note), worker-context.md,
DEFERRALS (D-DATA02A-*, DATA02A's section, D-FUND06-4, D-DISC02-8 in full, D-DATA00F1-2), the LEDGER tail,
the ticket, ADR-162/163, this run ledger and the PR body, both reports in full with the audit probes and the
review's `mutants.py`/`mutants.log`, and the packet's owning-sections.md (D201 §4.5 read scopes, permitted
diagnostics, allocation and partitions) and the D201/F2 definitions (`ChangeAttempt`, `PolicyBinding`,
`EffectAllocationManifest`, `AllocationPartition`).

### Findings and repairs

| finding | repair (ADR-164) | test that fails when reverted (mutant) |
|---|---|---|
| CI: TX-A imports the kernel | §8: `engine/canonical_commits/acceptance.py` named as the third kernel bridge by file; `Runtime.commits` asserted `None` (test_disabled_kernel.py) | the CI failure itself (the test without the bridge) |
| audit F1 (high) | §1: decode refuses a vector whose scopes are not exactly owning ∪ read (proposal.py `decode_proposal`); inconsistent-vector cuts only in readable scopes, others as `/effect/read_scope_ids` (acceptance.py `_accept`); owner pointers `/input/effect/input_vector/<i>/sequence` (owner.py `refusal`) | test_proposal_decoding.py::…neither_owns_nor_reads (N01); test_read_scope_boundaries_pg.py::…before_any_lookup[3 cases], …withheld_from_the_diagnostics (N02) |
| audit F2, review MINOR-4 | §2: `_check_read_bindings` (acceptance.py): each read scope's bindings at its epoch, judged with that scope; stray binding stale; binding without read scope refused | …at_no_read_scopes_epoch_is_stale, …stray_read_binding… (N03), …policy_moved_is_stale (N04), test_effect_identity_pg.py example 23 judged list (N05), …without_a_read_scope (N06), …denied_in_one_read_scope |
| audit F3, review MINOR-1 | §3: one savepoint around everything after dispatch (`accept_change` → `_accept_change`); unique violations typed `identifier_conflict`; head insert `ON CONFLICT DO NOTHING` + row count | test_refusal_isolation_pg.py::…after_the_writes_began… (N07), …validators_own_writes…, …identifier_conflict (N08), …new_head_written_meanwhile_is_stale (N28, N29) |
| audit F4, review MINOR-2 | §4: `_stored_allocation`/`_partition` (acceptance.py): closed inline and partitioned shapes, partitions resolved, counts/bounds, object-held `allocation_unavailable` | test_allocation_manifests_pg.py (N09-N13, R02) |
| audit F5 | §5: `_pending` gives the validator its own decoding and deep copies; `_require_result` exact types; fingerprint recomputed | test_refusal_isolation_pg.py::…allocation_copy… (N14), …proposal_copy…, …fingerprint_is_recomputed… (N15), …mutable_containers (N16) |
| audit F6 | §6: `artifacts.resolve(…, scopes=)` (required); TX-A passes the readable scopes; `group_dependencies` scoped | test_read_scope_boundaries_pg.py::…does_not_read_is_unresolved[3], …allocation_in_a_scope… (N17), …dependencies_are_read_only… (N18); test_transaction_guards_pg.py::…does_not_read_is_unresolved |
| audit F7 | §7: `proposal.redecode` | …replaced_proposal_is_refused (N19), …body_changed_after_decoding… |
| audit F8, review MINOR-3 (ids) | §7: escaped components (`_component`, `derived_identifiers`, `ChangeProposal.change_set_id/outbox_id/commit_id`) | test_proposal_decoding.py::…never_collide (N20), …escaped_identities_are_too_long; test_refusal_isolation_pg.py::…member_identities_are_escaped |
| audit F9, review MINOR-3 (oracle) | §7: `_require_group_free` after the gates, tenant-scoped | …answered_only_after_the_current_gates (N21), …another_tenants_group_id_is_never_looked_up (N22) |
| audit F10 | §7: `_judge` maps any other gate exception to `current_use_failed` | …gate_that_fails… (N23); …gate_that_times_out_is_unknown (R09) |
| audit F11 | §7: `nul_character` at decode (400); `_no_nul` in reads (owner.py) | test_proposal_decoding.py::…nul… (N24); route …nul… (N25), …proposal_holding_a_nul_is_400… |
| audit F12, review NIT-3 | recorded: D-DATA02A-10 (operator, with D-DATA02A-1) | none (not changed) |
| review NIT-1 | §7: `_definite` → `commit_refused` | test_commit_races_pg.py::…database_refuses_is_a_definite_refusal (N26) |
| review NIT-2 | recorded: D-DATA02A-11 | none (not changed) |
| review NIT-4 | owner cut pointers (§1); the shipped-runtime test now posts and gets over HTTP and asserts 503 for all five routes | route …points_into_the_input_vector (N27); …shipped_runtime_serves_every_route_as_a_typed_503 |
| review NIT-5 | D-FUND06-4 note with a new single trigger (DATA02C, 136) | records only |
| review MINOR-5 / mutant gaps | tests added for R01, R02, R03, R06, R09, R12, R16, R17, R19, R25 | see the mutant table |

Test corrections (a landed assertion of the old behaviour, corrected because the behaviour was the fault):

- test_effect_identity_pg.py::test_schema_example_23_… asserted the read binding judged with no scope
  (`None`); it now asserts the exact judged list, the read binding once in A and once in B.
- test_transaction_guards_pg.py::test_the_content_manifest_must_be_placed_in_an_owning_scope moved the
  manifest to a scope C the change does not read and expected `manifest_scope`; that resolution is the
  F6 fault (now `reference_unresolved`, kept as the new test
  `test_a_manifest_in_a_scope_the_change_does_not_read_is_unresolved`), and the owning-scope rule is
  now tested with C as a declared read scope.
- Support only (no fixture or pinned value): `TrustedHandler` tolerates a non-inline allocation body
  (its shape supplies the allocation), `single_owner_proposal` reuses an already staged `allocation-A`,
  and `CommitWorld` gains `scope`, `stage_in_object`, `move_artifact`, `root(ledger=)`, `claim(scope=)`;
  `FixtureUse` gains `raising` and `denied_in`; `with_vector` moved into the support module.

### Mutants (round 1)

The review's 25 mutants (adapted to the repaired code where their text moved) plus 29 of this round's own
(each a revert of one repair), on `git archive` copies of 522ba781 and then 44559ee0, `PYTHONPATH=<copy>`,
run inside the copy with `engine.__file__` checked inside it, one pytest at a time, copies deleted after.
Script: /private/tmp/claude-501/s/226171940502/scratchpad/data02a-fix1/mutants.py.

| set | killed | survived |
|---|---|---|
| review R01-R25 | 24 (R01, R02, R03, R06, R09, R12, R16, R17, R19, R25 newly killed) | R07 (equivalent, as the review found: `member_frontier` always includes the cut) |
| round N01-N29 | 29 | none (N03 survived on 522ba781 and was killed by the stray-binding test on 44559ee0; N22 and N28 were rewritten after their first versions were killed only by a SQL or syntax error, and the rewritten versions were killed by their intended tests) |

### Verification (round 1)

| command | result |
|---|---|
| `make lint` (ruff, format, mypy strict, tsc, eslint, prettier, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues (344 files) |
| `pytest tests/engine/canonical_commits tests/engine/workbench/commits tests/engine/execution tests/architecture` (tip 44559ee0) | 804 passed (161 + 26 + 269 + 348) |
| frontend unit (`npm run test:unit`) | 244 passed |
| `make workbench-build`, then Playwright `canonical-commits.spec.ts` + `layout-accessibility.spec.ts` | 17 passed (4 + 13); transfer [1,457-1,462, 149,653, 1,955]: at most 153,070 of 153,600 compressed (no frontend source changed; JS SHA-256 2108456d…) |
| mutants (table above) | review set 24/25 killed (R07 equivalent); round set 29/29 killed |
| `check-build-memory.sh .` (at ef77cdac) | exit 0, no violations (19 warnings, all pre-existing reqindex warnings of other tickets) |
| `check-build-memory.sh . --range "$(git merge-base origin/main HEAD)..HEAD"` (merge base 87ca246e) and `--range 87ca246e..HEAD` (at ef77cdac) | both exit 0, no violations (0 warnings) |
| Disk | 15-22 GB free at each check (floor 12) |

### Deferrals (round 1)

New rows D-DATA02A-10 (participant job binding, with D-DATA02A-1) and D-DATA02A-11 (commit-order paging);
notes on D-DATA02A-1, -2, -5, D-DATA00F1-2, D-FUND06-4 (new trigger DATA02C) and D-DISC02-8 (e) (all
status unchanged). Interface changes for subtype owners: ADR-164 Consequences.

### Rule slips (round 1)

- Several PostgreSQL pytest runs (the first runs of the three new test files, the `-k stray` run) were
  started without a `df -g /` immediately before them; the previous check, minutes earlier, showed 15-22 GB
  free and every later check stayed above 15 GB.
- Two of this round's own mutants (N22, N28) were first written so that they broke the SQL or the Python
  syntax rather than the rule; they were rewritten and re-run, and only the rewritten results are counted.
- No fixture, digest, pinned value, pinned SQL or expected fixture value was edited; the two corrected
  landed assertions are listed above.

## Repair round 2

Spec: the coordinator's repair brief (round-1 re-review /private/tmp/…/rereview-data02a/report.md
MINOR-A/B/C, NIT-1..3 and its probes and mutants; DATA02B review /private/tmp/…/review-data02b/report.md
MAJOR F1, F4, F5 and kernel gaps K1-K3; DATA02B audit /private/tmp/…/audit-data02b/report.md F1, F5).
Branch `data02a-fix2` from 261d249c (worktree /Users/stevenvitali/Enargeia-wt/data02a). Decision: ADR-165
(amends ADR-162/163/164 by reference). Started: 2026-12-24T01:47:18Z (the round's first `date -u`).
Harness: claude-code/claude-opus-5-5/subagent.

Inputs read: AGENTS.md (the DATA02A notes), DEFERRALS (D-DATA02A-*, both DATA02A sections), the LEDGER
tail, ADR-164 in full (ADR-162/163 headers), this run ledger and the PR body, the three reports, the
re-review's probes (Q1-Q5) and `mutants.py`/`mutant-results.json`, DATA02B's
`engine/native_handles/registration.py` read-only (`git show` of the DATA02B branch), and the D201 §4.5
frontier text (08_data_platform.md: "complete cumulative prefix frontier … from the prior local prefix").

### Findings and repairs

| finding | repair (ADR-165) | test that fails when reverted (mutant) |
|---|---|---|
| DATA02B review F1 / K1 (MAJOR), audit F1 | §1: `accept_change(..., then=)` runs `then(conn, acceptance)` inside the kernel's savepoint after the writes or a replay (acceptance.py `accept_change`); `commit_change(..., then=)` passes it on every retry (`commit_change`); `SubtypeWrites` type alias; overloads type the result | test_subtype_writes_pg.py: …at_the_assigned_commits… (N2-01, N2-03), …shares_the_kernels_savepoint (N2-02), …serialization_failure_inside_then_retries… (N2-18), …exhaust_the_retries, …raises_leaves_nothing_behind[2], …runs_again_on_a_replay…, …lost_commit_after_then…, …commit_refused_for_a_row_then_wrote… |
| DATA02B review F5 / K2, audit F5 | §2: `SubtypeValidators.with_validator(..., exclusive=)`, `reserved`, the constructor's consistency check (subtypes.py) | test_subtype_dispatch.py: …refuses_a_second_validator… (N2-05), …cannot_be_reserved (N2-06), …only_operations_it_declares[2] (N2-07), …built_directly… (N2-08) |
| re-review MINOR-A (probe Q1) | §3: `_prior_frontiers` reads each owning scope's prefix (and `_accept` the parents') before the validator and refuses a prefix requiring an unread scope; `_write` uses them and refuses a moved high-water mark | test_read_scope_boundaries_pg.py::…prefix_requiring_a_scope_the_change_does_not_read_is_refused (N2-09), …prefix_requirement_in_a_declared_read_scope_is_kept; test_refusal_isolation_pg.py::…high_water_mark_moved… (N2-10) |
| re-review MINOR-B (probe Q2) | §4: `_judge` passes `copy.deepcopy(dict(binding))` | test_refusal_isolation_pg.py::test_the_use_gate_changes_nothing_the_transaction_stores (N2-11) |
| re-review MINOR-C | §5: tests only | test_allocation_manifests_pg.py: …not_read_is_unavailable (M09), …names_another_artifact (M10), …first_bound_disagrees (M11), …read_only_scope_is_read (M32) |
| re-review NIT-1 (probe Q3) | §6: `_stored_allocation` before `validator.validate` | test_allocation_manifests_pg.py::test_the_stored_allocation_is_read_before_the_validator_runs (N2-12) |
| re-review NIT-2 | §6: `_check_read_bindings` judges before a stale answer (both branches) | test_read_scope_boundaries_pg.py::test_a_denied_read_scope_never_reveals_its_policy_epoch[2] (N2-13, N2-14) |
| re-review NIT-3 (M30) | test only | test_commit_races_pg.py::test_an_operational_commit_error_on_a_live_connection_is_outcome_unknown (M30) |
| re-review NIT-3 (unique violations) | §6: the `identifier_conflict` mapping wraps only `_write` (in `_accept`) | test_refusal_isolation_pg.py::…validators_own_unique_violation… and test_subtype_writes_pg.py::…unique_violation_of_then… (N2-04) |
| re-review NIT-3 (identities) | §6: `MemberIdentities`, `derived_identifiers` the one spelling; the `ChangeProposal` methods read it (proposal.py) | test_proposal_decoding.py::test_the_written_member_identities_are_the_bounded_ones (a refactor: no behaviour to revert; the existing escaped-identity tests pin the values) |
| DATA02B review F4 / K3 | §7: `seal_artifact`/`store_artifact` exported, `producer=` required, `producer_ref` an exact `VersionRef` (artifacts.py) | test_subtype_writes_pg.py::…refuses_an_artifact_without_provenance (N2-15, N2-16), …at_the_assigned_commits… (N2-17: the producer column) |

No landed assertion was changed. Test support: the `committed_world` fixture moved from
test_commit_races_pg.py into tests/engine/canonical_commits/conftest.py (unchanged), shared with the new
test_subtype_writes_pg.py.

### Mutants (round 2)

The re-review's 32 mutants (M03, M04, M05 re-anchored to the moved text) plus 18 of this round's own
(N2-01..18, each a revert of one repair), on `git archive` copies of 1eac69c2, `PYTHONPATH=<copy>`, run
inside the copy with `engine.__file__` checked inside it, one pytest at a time, copies deleted after.
M01-M08 ran against their whole targeted test files; then (for speed) M09-M32 and N2-* against their
named killer tests, with the full suites as the fallback for a survivor. Scripts and logs:
/private/tmp/claude-501/s/226171940502/scratchpad/data02a-fix2/mutants.py, mutants2.py, mutants.log,
mutants2.log.

| set | killed | survived |
|---|---|---|
| re-review M01-M32 | 31 (M09, M10, M11, M30, M32 newly killed) | M06 (the validator given the live reference bodies): survived the full suites (225 passed) and is now equivalent: since NIT-1 every reference body the transaction uses (the stored allocation) is read before the validator runs, and nothing after it reads a body; the deep copies stay as defence |
| round N2-01..18 | 18 | none |

### Verification (round 2)

| command | result |
|---|---|
| `make lint` (ruff, format, mypy strict, tsc, eslint, prettier, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues (344 files) |
| `pytest tests/engine/canonical_commits tests/engine/workbench/commits tests/engine/execution tests/architecture` (at e9bdc72a) | 834 passed (191 + 26 + 269 + 348) |
| mutants (table above) | re-review set 31/32 killed (M06 equivalent); round set 18/18 killed |
| `check-build-memory.sh .` (at 1ab38e76) | exit 0, no violations (19 warnings, all pre-existing reqindex/manifest warnings of other tickets) |
| `check-build-memory.sh . --range 87ca246e..HEAD` (at 1ab38e76) | exit 0, no violations (0 warnings; 25 record dates, 1,099 protected lines judged) |
| frontend | not run: no frontend source changed |
| Disk | 14-20 GB free at each check (floor 12) |

### Deferrals (round 2)

No new rows. Notes (status unchanged): D-DATA02A-1 (a later change owning a scope of an earlier multi-scope
group must read the group's other scopes), D-DATA02A-2 (the gate gets copies and may judge a read binding
for a scope whose epoch it does not carry), D-DATA02A-5 (no frontend change), D-DATA00F1-2 (the
allocation read before the validator), and D-DATA02B-1 (on the DATA02B branch: its kernel half delivered,
for the coordinator to carry). Interface changes for subtype owners: ADR-165 Consequences and the AGENTS
note.

### Rule slips (round 2)

- The first mutant runner ran M01-M08 against whole test files (about five minutes a mutant); I stopped
  it by PID (SIGTERM to the runner, SIGINT to its pytest so the harness removed its container) and ran
  the rest against named killer tests with the full suites as the fallback. M06's full-suite survival is
  from that first runner.
- No fixture, digest, pinned value, pinned SQL or expected fixture value was edited, and no landed
  assertion changed.
