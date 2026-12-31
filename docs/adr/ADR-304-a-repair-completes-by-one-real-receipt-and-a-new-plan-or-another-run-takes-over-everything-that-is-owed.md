# ADR-304: A repair completes by one real receipt, and a new plan or another run takes over everything that is owed

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04B (158)
- **Requirement ids:** REQ-TIME-0003, REQ-P2-ELE-0005, REQ-P2-ADMIN-0014, REQ-P2-RES-0016 (consumer only)
- **Spec:** 09 §7.3; canonical §12, §13; `x_repair_transitions` guards; D202 scenario R30, schema examples 17, 18, 19, 30, 31, 34

## Decision

### 1. Completion

Every declared action is settled, every layer's owner says so now, the barrier stands, the impact is proven where it matters, and one of these is there:

| kind | receipt | whose word |
|---|---|---|
| `semantic_commit` | the group receipt of the change that the run named when it was ready | the kernel's rows: receipt, members and outboxes compared, each outbox `done` |
| `control_only` | a current control receipt of this effect under this barrier | `ControlReceipts` |
| `no_change` | a comparison of this plan's whole output that found nothing different | `Comparisons` |

**No landed owner makes a control receipt or a comparison receipt.** Both ports are unconnected and refuse. This package makes none itself (D-RES04B-4).

`control_only` settles a policy or a body cause, with a trigger that the evidence told. What a source said, or our own reading, is never settled by control: R30 is a "policy-only repair".

### 2. The change of a semantic repair

At `ready` the run names its change by effect key and fingerprint (`CanonicalChangeReservation`), which are known before acceptance. `require_acceptable` is the guard that RES04C must call in the accepting transaction: it locks the run at
`ready` with exactly that change. Once a named change was accepted, only its recording is left. The run cannot be cancelled, planned again or accepted twice, however it was interrupted.

### 3. A new plan

The next decimal version of the same plan, for the same trigger and cause, under a new effect key that names the one it supersedes. Run, root and every reservation stay. Each action that was owed is still owed. One with more targets or another
scope is open again and keeps its evidence. If the new plan lets anything go that was held, the impact owner must prove it.

This is the repair's half of D-DATA02A-7. A `CanonicalChangeEffect` still cannot name what it supersedes (REC.2).

### 4. Cancellation

`repair_run.job_id` refers to a job with the same root as the run, by a foreign key on both. So a replacement job under another root can never own the old run. The replacement is therefore **another run** under its own job and root.

A run is cancelled freely only when it owes nothing and holds nothing. Otherwise it names a run that is contained, for the same trigger and cause, that holds as much and has every owed action. That run's job may write the cancellation, because
a cancelled root admits no more work. The transition has both: the old run, and the job that wrote it.

**A gap that stays.** A decided run whose job was cancelled can be neither cancelled nor moved, and the storage lets no other root write it. It stays held (D-RES04B-5).

### 5. The corrective reserve

09 §7.3 asks for "actual adopted configuration". The design has none: G4-JOB-21 names the case ("0corrective units") and no number. None is invented here. A repair whose budget is spent is `deferred_budget` with an owner and a next action, and still
holds. The reserve, a deadline and its incident are D-RES04B-6.

### 6. The oracle

| case | layer |
|---|---|
| R30 | behaviour: twelve layers settled, a control receipt, null commit, no group; a step from revision 5 at 6 writes nothing |
| R26 | behaviour of the run and the action; restore and containment by landed owners (ADR-303 §3) |
| examples 17, 18 | behaviour of the same shape: revision 7, processed 12, remaining 0; their published fingerprint recomputed; their own references are placeholders |
| example 19 | behaviour: the stale compare-and-set |
| example 30 | behaviour over the kernel's own two-scope group |
| examples 31, 34 | behaviour of the same shape: `supersedes_effect_key`, attempt 1; their fingerprint recomputed |
| `oracle_rules` | rule 5 (shape is not meaning) and the clock half of rule 4 apply here. Rules 1 to 3 compare recomputed results: RES04C |

### 7. The three owned requirements

| clause | shown by | owed |
|---|---|---|
| REQ-TIME-0003: additions, conversions and disappearances told apart from new events | landed: `causal_lineage/test_causes.py`; here: a harmless addition holds nothing, records `not_required`, completes without a commit | actual feeds: live layer, PROOF04 |
| REQ-TIME-0003: suppress or label backfill under the adopted materiality policy | nothing: no policy is adopted | D-RES04B-7 |
| REQ-TIME-0003: never infer closure from partial or failed acquisition | landed: `causal_lineage/test_causes.py`, `acquisition/test_coverage.py`; here: a plan over a first partial look is `nothing_to_repair` | |
| REQ-P2-ELE-0005: generated against separately authored | here: the hand-written SQL has exactly the words of the D202 schema, and the pair table those of `x_repair_transitions` | generated mappings: D-RES04B-7 |
| REQ-P2-ELE-0005: conformance under ontology evolution | landed for assertions: `ontology/test_compatibility.py`, `test_assertion_conformance.py` | physical mappings under a changed ontology: D-RES04B-7 |
| REQ-P2-ADMIN-0014: revision and retirement apart from immutable facts | landed: `source_catalog/test_immutable_history.py` and the revision tests of each authored kind; here: a new plan is a version, a transition is never changed | |
| REQ-P2-ADMIN-0014: correction, retraction and purge to their owners | here: meaning only by an accepted change, control only by a control receipt, copies only by their layer | the routes: RES04E |
| REQ-P2-ADMIN-0014: safe unavailable history | landed: the readers' "absent" and "unknown"; here: the same for a held record | the mounted journey: RES04E |

They are stamped at the engineered and fixture layers, for the clauses shown.

### 8. What recent reviews found

| finding | here |
|---|---|
| a replay is judged like a first call | ADR-301 §4 |
| a lost COMMIT is an unknown outcome | ADR-301 §4 |
| a read is complete or refused | each column with the body, each transition with its own artifact and digest, a plan with its containment, a history without a gap |
| nothing withheld is told of | ADR-302 §3; a name in use says no more than that |
| an owner that raises, or answers nothing or another type | `ports.answered`: the duty stays open. A deadlock stays itself |
| a fixture can stop every database test | the lifecycle tests ran whole over a scratch stand-in for the SQL. It judged none of the kernel's checks: authority, acceptance and foreign keys were stood in for |
| hostile sizes | ADR-301 §6 |
| every member | the tables of ADR-301 to ADR-303 |
| every guard has a test | `docs/build/reports/RES04B-proof/mutants.py` |

## Consequences

- With the owners that have landed, no real repair can be completed today. Each missing one is a row.

## Alternatives considered

- **Moving the run to the replacement job.** The foreign key forbids it.
- **A receipt by this package for a control-only repair.** Refused: 09 asks for an "actual scoped control/comparison receipt".

## Revisit trigger

An owner of control or comparison receipts lands, or RES04C accepts its first correction.
