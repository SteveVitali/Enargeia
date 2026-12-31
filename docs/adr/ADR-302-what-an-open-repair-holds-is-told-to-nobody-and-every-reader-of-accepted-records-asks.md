# ADR-302: What an open repair holds is told to nobody, and every reader of accepted records asks

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04B (158)
- **Requirement ids:** REQ-TIME-0003, REQ-P2-RES-0013 (consumer only)
- **Spec:** canonical §13; 09 §7.3; D202 scenario R18; ADR-295, ADR-297, ADR-298 §12

## Context

`ContainmentPlan.blocks` had no caller in `engine/`. A plan said what is blocked and nobody asked it.

## Decision

### 1. The installed plan

`containment_record` makes the plan a sealed `RepairContainment`, which the `RepairPlan` names as its `affected_scope_ref`. It lists what is **clear**: read by the graph, not reached and in no scope that is held whole. Everything
else is held, also what was accepted since. A plan with over 10,000 nodes or 900,000 octets is recorded with nothing clear. That holds more, never less.

### 2. How long it holds

From revision 0, before any barrier, until the run is `completed`, or `cancelled` in favour of a run that holds as much. An interruption lets nothing go. `StoredHolds` reads the records of a tenant's open runs in all its scopes. More
than 32 open runs hold everything. A record that differs from its reference is an error, and then nobody can say what is held.

### 3. Who asks

`UsesNow` (`engine.normalization`) already judges for every reader whether a use stands. It now also asks `ReleaseHolds` whether the thing itself is held. `holds` is a required member, so no reader can be built without saying who
answers. Without an owner, or with one that raises, nothing is told. A held record looks like one whose use has ended: the reader is not told that a repair is the reason. The question is asked again when the answer is released.

| release path | asks |
|---|---|
| accepted questions (`res_c08_*`), with attached support | yes |
| accepted lineage and impact (`res_c10_*`) | yes |
| kept normalization runs | yes; no graph has one, so any open repair that holds anything holds them |
| the commit receipt routes (`engine/workbench/commits/`) | **no**: D-RES04B-1 |
| F6 `ProvenanceAuthority.release` | **no**: it withholds by its own barriers; D-RES04B-1 |
| query results, bundles, publications, exports, delivered copies | not landed; each asks at its landing: D-RES04B-1 |

In the shipped runtime no reader is connected, so no reader holds a `StoredHolds` yet (D-RES04B-2).

### 4. What rests on the impact

No impact is complete today: no consumer domain and no index generation is connected (D-RES04A-1, -3). So:

- `staging → ready` needs it proven when the run names a change of meaning, or when anything is clear. `propagating → completed` needs it then too, and for a repair that says that nothing changes: only its comparison, which comes after `ready`, says so.
  The plan's own `impact_complete` must be true **and** the owner must say so.
- A control-only repair that holds everything needs none. It does not matter then what the graph did not reach.

So today only the last kind can be completed. All nine domains, each answering for its nodes, would let the others: a test shows the same question answered `False` without them and `True` with them.

### 5. Members of the record

| member | judged |
|---|---|
| `trigger`, `containment` | known words that belong together; no trigger is `barrier_first` |
| `base` | one cut a scope; equal to the plan's `base_snapshot`, unless nothing is clear and the graph gave none |
| `roots`, `held`, `clear` | exact nodes; nothing is both held and clear |
| `scopes`, `closed_domains` | names; a node of a held scope is never in `clear`; a closed domain blocks everything in it |
| `impact_complete`, `selective_proof` | truth values; the plan may not claim more |
| `detected_at`, `asserted_effective_at` | kept, and never compared with an event: 09 §7.2 keeps the clocks apart |

The `affected_scope` kinds in the design's fixtures are free words. No body of a repair has a current-use binding: the use of what is told is judged by its reader.

## Consequences

- One open repair without proof of its impact withholds every accepted record of the tenant. That is what 09 asks for an unknown impact, and it is felt at once.
- Each pass of a reader reads up to 32 records.

## Alternatives considered

- **Asking at the routes.** Refused: each new route could forget. The judge of uses is the one place that all readers pass.
- **Listing what is held.** Refused: a record accepted since would be told.

## Revisit trigger

The first consumer domain is connected, or a tenant has more than 32 open repairs.
