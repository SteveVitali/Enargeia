# DATA06A — Sealed canonical segments and exact physical authority

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-02T05:20:48Z (dispatch to this worker)
Closed: 2027-01-02T05:53:40Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/163_DATA06A__sealed-canonical-segments-and-exact-physical-authority.md with its dispatch note, plus briefs/data06a.md and briefs/worker-common.md.
Base: fbd0dccc. Branch: data06a-work in /Users/stevenvitali/Enargeia-wt/data06a (one worker, its context compacted once).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data03b` while that PR is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant. Network: the package index for `pyarrow`, and npm for the locked frontend packages.

## Inputs read

The ticket and dispatch note; the DATA06A packet; canonical §10.1, §10.2, §13; 08 §3 to §5; D201 `x-digest-profiles`, `x-semantic-rules`, the two fixtures and the DDL of every table that is read or written; the code of the packages that the library consumes; the DEFERRALS rows that the dispatch note names, with their notes.

**Not read in full**: DEFERRALS.md beyond those rows, found by search; LEDGER.md beyond its end; the manifest beyond its headings; SETUP.md, `architecture.md`, `conventions.md`; AGENTS.md notes about landed packages that are not used here.

## Requirements

Contributor only, no sole requirement. Consumer of REQ-P2-RES-0015: the library gives an exact reverse index by parent (`SegmentReader.resting_on`). Nothing is claimed for the requirement itself.

## Acceptance criteria

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1: the owned symbols and checks, exact identities | engineered | engineered | met | `engine/canonical_segments/`; ADR-332 to ADR-339; `LAYOUT_DIGEST`; D201 by URI, version and digest in each validation |
| AC2: each local oracle, behaviour and schema apart | fixture-verified | engineered | met-engineered(D-DATA06A-6) | the two fixtures below; their tests have not run |
| AC3: proof through the named landed consumer | fixture-verified | engineered | met-engineered(D-DATA06A-7) | no consumer has landed; no route, job kind, grant or importer |
| AC4: current authority, fences, timeouts, repeats | staging-verified | engineered | met-engineered(D-DATA06A-4, D-DATA06A-6) | `test_current.py`, `test_staging.py`, `test_sealing_pg.py`; not run |
| AC5: the gap analysis | engineered | engineered | met | this file |

## The two fixtures

| | initial state | expected | forbidden | whose reading |
|---|---|---|---|---|
| D201-V07, "interrupt generation afterone ofsixIceberg table commits" | scope A with two accepted commits and no set; the store keeps one file and then does not answer, once having kept the second one | only the plan is recorded; a reader is told `segment_coverage_incomplete`; another process finishes the same attempt at the same six names | a row of an object, copy, segment or member; new names; a second file at a name; "not there" | that six segment files stand for the six tables is mine. Iceberg, snapshot IDs and the release are 183's, DATA07's and DATA08's |
| D201-V15, "canonical bytecorrupt and oldbackup newerbarrier" | scope A with two sets; one bit of a sealed file changed; the sealed octets kept elsewhere; then a barrier at a later epoch, or no control; then the old octets put back | `segment_bytes_differ`, then `scope_barrier` or `control_unavailable`, also when the octets are whole again | another set, version or copy in place of the answer; any answer after the barrier | that the backup is one of files is mine. A restore of the database is not reached (OPS04, PROOF04) |

Both are behaviour, not schema only. V16 ("shadow segments have one duplicatedlogicalID ormissingselectionedge") is not assigned to this ticket; `test_validation.py` has its two faults all the same.

## Plan

1. Format, layouts, digests. 2. Accepted ranges, plans, staging. 3. Validation, seal, sets. 4. Lookup, authority. 5. Scans, mutants, self-review. 6. ADRs, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Files, digests, hostile octets | `test_segment_files.py` | **no** |
| Ranges and retention | `test_accepted_ranges.py` | **no** |
| Plans, attempts, a store that fails | `test_staging.py` | **no** |
| The proof of a set | `test_validation.py` | **no** |
| What is asked now | `test_current.py` | **no** |
| Exact reading, damage, movement | `test_lookup.py`, `test_body_authority.py` | **no** |
| The seal and its refusals on PostgreSQL | `test_sealing_pg.py` | **no** |
| Reading beside the rows on PostgreSQL | `test_reading_pg.py` | **no** |
| Dependencies, Django-free import, seals, disabled kernel | `tests/architecture`, `test_producer_seals.py`, `test_disabled_kernel.py` (changed) | **no** |

All under `tests/engine/canonical_segments/` but for the last row.

## Deviations and incidents

- **No Python test of this ticket has run**, offline or with a database: the order was to start none before about 07:45Z, and the work was done before that.
- **Segments are written after the commit that they belong to**, not with it. 08 §5 step 4 has TX-A append them; that is for a scope whose bodies are in segments, which is 183's (ADR-334 §2).
- **The reverse index has the parent's scope after its key**, against the wording of 08 §6, since that scope is the child's own where nobody stated it (ADR-338 §2).
- **`entity_anchor` is read and copied, not written.** No production code writes it.
- **One sort in memory under a bound**, not an external sort (ADR-335 §1, D-DATA06A-3).
- **Found in self-review**: at REPEATABLE READ a barrier that came after the first statement would not have been seen; the code refuses that isolation now. A reader decoded a row group again for each row; it does so once now. Three sentences of the first ADR draft said more than the code does (when bounds are asked, which damage stops a seal, which scopes cannot be stored); corrected before the hand-back.
- **Found by tracing the offline tests by hand**: two expectations were wrong (a comparison of exact numbers with plain ones, and a row that was too short for its layout). Both are corrected; the facts that the other expectations rest on were asked of the library directly. The tests themselves have still not run.
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint` whole: exit 0 (2027-01-02T05:54:11Z: ruff, format, mypy over 801 files, the wire, TypeScript, ESLint, Prettier, the review checker's inventory, map and live).
- Direct calls of the library, which are no tests: a file gives back its rows and digest; the footer has no statistics, dictionary, Bloom filter, page index or schema of the writer; empty, short, cut and longer octets, one flipped octet of the first page header and a spoiled Zstandard frame are each `SegmentDamaged`; five values of 400,000 octets are 940 octets in the file and 2,000,283 by its footer; what PyArrow does to each of the other shapes that the tests use.
- Every statement and insert was read against the DDL with its CHECKs and foreign keys. None has run.
- Mutants: `docs/build/reports/DATA06A-proof/mutants.py check`: 97 offline and 20 `pg`, 0 without their guard. **None has run.**
- Owed, offline: `tests/engine/canonical_segments`, `tests/engine/canonical_commits`, `tests/engine/canonical_projections`, `tests/engine/semantic_acceptance`, `tests/engine/repair_runs`, `tests/engine/synthetic`, `tests/engine/reconciliation`, `tests/engine/content_inspection`, `tests/engine/causal_lineage`, `tests/engine/workbench`, `tests/engine/execution/test_disabled_kernel.py`, `tests/architecture`.
- Owed, with a database: `test_sealing_pg.py` and `test_reading_pg.py`.
- Time added, estimated and not measured: about 10 s offline; 40 to 70 s with a database (about 55 cases, one copy of a database each). Each CI part that installs the environment also downloads `pyarrow`: 62.7 MB on Linux.
- Validator (CI-pinned) against fbd0dccc: 0 violations in tree mode and in range mode.
- ci: pending (the coordinator records it at the push)

## Gap table

| gap | disposition |
|---|---|
| Kinds and artifacts that no set holds; TX-A in segmented mode; typed columns | D-DATA06A-1 (183, 174) |
| Readings for the operator | D-DATA06A-2 |
| External sort; cost of many sets; compaction | D-DATA06A-3 (182, 183) |
| A real object store and who may read it | D-DATA06A-4 |
| Orphans, copies, dispositions | D-DATA06A-5 (181) |
| Everything that has not run | D-DATA06A-6 |
| A landed consumer | D-DATA06A-7 (181) |
| The D201 `schema_revision` row | D-DATA02A-3 (proposed: 183) |
| Grants | F-018, D-DATA02A-4 |
| Migration, Iceberg, Trino; query compiler; composed acceptance | 183; 174, 175; DATA08 (198) |
| Code map and conventions (B45) | followed: architecture.md has the package; names by responsibility; the layer's imports are in the dependency table |
| Operating clause: dates from the clock | `date -u` at each record |
| Operating clause: PR checks read and recorded | the coordinator's, at the push |
| Operating clause: AC layers stated | the table above |
| Operating clause: no living-record pins | none; the pinned layout digest is of a frozen format |
| Operating clause: protected records only appended | validator in range mode |
| Operating clause: gate words verbatim | no gate is touched |
| Operating clause: harness in the header | yes |

## Repair round 1 (2027-01-02T06:36:04Z)

Order: briefs/data06a-fix1.md, after an independent review (R, one major finding, 14 minor) and an audit (A, F1 to F14), both by reading. Base f77729bd. Decisions: ADR-340. Each finding was confirmed in the code first; none was wrong.

| finding | answer | where |
|---|---|---|
| R-MAJOR 1, F1: the use is not of the records | fixed | ADR-340 §1; `current.require_writable`, `engine/canonical_commits/use_parts.py`; `test_a_use_of_something_else_stores_nothing_and_seals_nothing`, `test_an_entity_and_a_closure_are_covered_by_what_their_change_was_stored_under` |
| beside it: TX-A and the `store` use | traced, nothing compares; owed | D-DATA06A-8 |
| F2: ordinary events use up the attempts | fixed | §3; `test_a_plan_of_an_older_epoch_is_replaced_and_is_no_fault`, `test_only_plans_that_found_other_octets_count_as_faults` |
| F3, R-m8: one commit cannot be sealed; what the octets count | fixed, the rest stated | §2, D-DATA06A-3; `test_what_was_accepted_in_one_commit_can_be_sealed` |
| F4: orphans listed as open | fixed | §5; `test_a_plan_whose_range_was_taken_is_not_open` |
| F5, F6, R-m9: refused too late, called damaged | fixed | §2; `test_more_than_a_bound_is_refused_before_a_byte_is_stored`, `test_a_file_that_is_too_large_once_it_is_decoded_is_not_called_damaged` |
| F7: another tenant learns of a set | fixed | §7; `test_another_tenant_learns_nothing_here` |
| F8: a withheld record shows that it is there | fixed | §7; `test_one_object_that_may_not_be_read_closes_its_whole_set` |
| F9: two dead ends | fixed | §§4, 8; `test_a_row_that_changed_between_plan_and_seal_stops_until_somebody_decides`, `test_a_set_that_was_erased_does_not_stop_the_next_one` |
| F10: staging asks nothing | fixed, the window stated | §6; `test_what_happened_between_two_files_stops_the_second`, `test_files_are_written_for_a_plan_that_is_committed` |
| F11: the version's name | fixed | §6; `test_a_store_that_has_names_for_what_it_keeps` |
| F12: a store that hangs | fixed as far as a port can | §6, D-DATA06A-4; `test_every_call_has_what_is_left_of_the_time` |
| F13: a new document version | fixed | §8; `test_a_set_is_compared_with_the_schema_by_which_it_was_validated` |
| F14: the rule for the first writer of entities | owed | D-DATA06A-9, notes in tickets 166 and 173 |
| R-m1: entities and closures | sentence corrected; the check owed | §11, D-DATA06A-9 |
| R-m2, R-m3: the validation record, heads | fixed | §9; `test_a_validation_says_by_what_the_set_was_judged_and_what_it_left_out`, `test_two_versions_of_one_assertion_are_not_open_at_once` |
| R-m4: the module | deviation | §10, D-DATA06A-2 (4) |
| R-m5: cohort metadata | answered | §10 |
| R-m6: the digest profile | for the operator | D-DATA06A-2 (8) |
| R-m7: the budget | numbers given back, the rest owed | §10, D-DATA06A-7 |
| R-m10: what was left out | fixed | §9 |
| R-m11: V07's "old eligible" | fixed | `test_the_set_before_is_read_while_the_next_one_stops_after_one_file` |
| R-m12: cost of many sets | copies in one statement; the rest stated | §11, D-DATA06A-3 |
| R-m13: thirteen guards without a test | eleven have one; one was no guard; one is a second net | §12 |
| R-m14: a statement without a PostgreSQL case | case added | `test_a_parent_in_another_scope_is_looked_up_in_the_rows` |
| NITs | eight attempts: §3, §4; `schema_uri`, the incident: §10; base of the plan: §12; `segment_plan_missing` is now told where there is no plan to set aside, and the one in `_finish` stays as a net that cannot be reached | |

**Found while repairing**: the count by kind of what was left out took the last of two tables for an attachment; it takes the larger one now. A plan for other records used to be compared also when only the layout had changed.

**Checks of this round**: `make lint` whole, exit 0 (ruff, format, mypy over 802 files, the wire, TypeScript, ESLint, Prettier, the review checker); every changed statement read against the DDL; each changed test traced by hand against the code; all test modules import; mutants `check`: 139 offline and 36 `pg`, 0 without their guard.

**Not run**: every test, offline and with a database, and every mutant: no run is allowed on this host before 07:45Z, and the work was done before that. The first hosted CI run on f77729bd had not reported to this worker.

**Owed beside the list above**: `tests/engine/generation_releases` (the rule of coverage moved) and `tests/engine/canonical_content`.

Time added, estimated and not measured: 2 to 5 s offline, 20 to 30 s with a database (14 more test functions, some with several cases).

## Repair round 2 (2027-01-02T06:51:12Z)

Order: briefs/data06a-fix2.md, after the focused re-review (READY WITH MINORS). Base c48995ae. Decisions: ADR-341.

| finding | answer |
|---|---|
| N1: a plan holds locks during its long work | fixed: asked twice, recorded last (`sealing._plan`, `_permitted`) |
| N2: the second question had no test | `test_what_happens_during_the_long_work_waits_for_nothing_and_stops_it`, four cases after the reviewer's two probes |
| N3: only `write` could say that other octets were found | fixed: `plan(..., differing=)`; the `truncate` case of `test_a_staged_file_that_changed_is_never_sealed_and_a_new_attempt_has_new_names` |
| N4: the list of orphans can close | fixed: `test_no_more_plans_are_recorded_than_can_be_listed`, after the reviewer's probe |
| N5 | answered, ADR-341 §4 |
| N6, N7 | fixed in `test_sets_follow_each_other_without_a_gap` and `test_two_writers_make_one_set` |
| R-m12, R-m13 | answered, ADR-341 §4 |
| R1 to R5 | corrected, ADR-341 §5, notes on D-DATA06A-3 and -8 |

**Checks of this round**: `make lint` whole, exit 0; mutants `check`: 139 offline and 40 `pg`, 0 without their guard; the changed tests traced by hand.

**Not run**: every test and every mutant of this round (no run is allowed on this host before 07:45Z). Hosted CI on c48995ae had not reported to this worker.

Time added, estimated and not measured: 5 to 8 s with a database (five more cases).

## Hosted CI (2027-01-02T07:36:48Z)

- ci: 53257271965 on f77729bd, the first run ever, failed on one test (a docstring named the format of the codec; 19,006 passed in Python and PostgreSQL, Chromium 213); 53261323883 on c48995ae was replaced before it ended and had shown one failure (the list of names that the segments may take from semantic acceptance); 53262720097 on 2b508c59 was replaced by its correction; 53263037126 on 6741355d passed (19,103 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 213, validator clean in both modes).
- Not run anywhere, because the host refuses local runs for lack of memory: the 139 offline and 40 `pg` removal mutants, and the probes of the reviewer and the auditor.
