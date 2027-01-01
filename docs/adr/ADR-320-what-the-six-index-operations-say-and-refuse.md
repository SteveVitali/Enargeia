# ADR-320: What the six index operations say and refuse

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §8, §11.3; `docs/design/engine-phase2/10_admin_api.md`; E201 `arch_c10_1` to `arch_c10_5`, `arch_c04_7`, `ControlInput`; ADR-104, ADR-126, ADR-318, ADR-319

## Decision

### 1. The operations

| operation | says |
|---|---|
| `arch_c10_1` list | all six kinds, always, each with its state. Why three of them cannot be built, and who is to, is an omission code |
| `arch_c10_2` inspect | the generation, its vector, the component's receipt, the last successful validation of it, the last rebuild, and the two commands with why one is blocked |
| `arch_c10_3` history | the tenant's latest 200 index operations, two entries each: asked, and what became of it. Each built index shows them all, since one operation builds all components |
| `arch_c10_4`, `arch_c10_5` | 202: the operation was recorded, with its job. Never that it was done |
| `arch_c04_7` components | the D201 records of a generation, with every kind that is missing and why |

### 2. Nothing is told of the assertions

These answers judge no use, so a withheld assertion changes none of them; and no answer has a count of bodies, held or not. `test_no_answer_tells_how_many_assertions_an_index_holds_or_misses` puts two answers side by side. Every answer says two constant things: that a valid index is no published release, and that how far it covers the accepted assertions is not told.

What a holder of `engine.operations.read` does learn is for the operator to confirm (D-DATA03A-3): the vector shows which scopes have commits and how many, and a component's digest is over withheld assertions too. It names none, and cannot be computed without all of them.

Another tenant's generation and one that never was are one 404. Each read is one `REPEATABLE READ, READ ONLY` snapshot; the grant is judged again before the answer is released. Records that disagree are 503, never half told.

### 3. The target of a command

The target is `Ref(E201, "Index", <id>, <generation ID>, <its digest>)`, without version and digest before the first generation. The expected version is that generation. The precondition's tag is over the target and the tenant's last operation, and not over the vector: a commit elsewhere refuses no command. `checkpoint_ref` must be null and `basis_refs` empty (422), since nothing here would use them.

| case | answer |
|---|---|
| the index has another generation or operation now | 412 |
| another operation is open | 409, `index_operation_open` |
| nothing was accepted yet; nothing to validate | 422 |
| an index that nobody can build | 503, with the reason and the owner |
| the same key again; with one member changed | the same receipt; 409 |
| the COMMIT did not answer | 503 `outcome_unknown`, and again for the same key; the history shows what was recorded |
| a changed policy epoch | 412, nothing recorded |
| an exhausted, absent or unknown budget root | 429, 422, 503 |
| a cancelled job | through the jobs' own operations; the index is then as it was |
| nothing connected | 503 |

The budget root of the command's Guard pays.

### 4. The view

The operations module gets a view in the asset that is loaded on demand (`frontend/src/operations/index-records.ts`): no new component, all by keyboard. A generation's components are opened from the index that names it.

## Consequences

- Nothing is connected in the shipped runtime: each route is a typed 503.
- A history beyond 200 operations says `partial`. No route reads further back.

## Alternatives considered

- **Tell the coverage counts to operators.** E201 `IndexInspection` has no member for them, and §8: "restricted results must not leak existence/count through history, aggregates, degree or cache".
- **Leave the three unbuilt kinds out.** An absent kind would read as not needed.

## Revisit trigger

The operator's answer to D-DATA03A-3; a member of `IndexInspection` for coverage.
