# ADR-318: A generation pins the components of one vector, and stays building

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §10.2, §11.1 steps 5 and 6; 08 §5, §7.2; D201 `Component`, `x-semantic-rules` 12 and 13, `schema_examples/13`; E201 `IndexInspection`; 09 §7.1

## Decision

### 1. What is required

D201 rule 12: the required set is the "registered query-capability dependency set, not merely whatever components builder supplied". A builder names query capabilities, and the registered set says which components they need (`CAPABILITIES` in `engine/canonical_projections/kinds.py`). `row-query/1` needs the four of `schema_examples/13`: `canonical_manifest`, `key_index`, `lineage_index`, `pg_serving`. Whoever builds is never asked what they brought. A capability that needs a component nobody can build is refused, `component_unbuilt`. The packet has no such register; its seven names are this ticket's.

### 2. What `snapshot_id` and `digest` pin

Index rows are one per assertion version, not one per generation, and a rebuild may write them again in place.

- `snapshot_id` is `<kind>:<vector digest>:<projection version>`: which accepted assertions, under which rules.
- `digest` is over one canonical line for each row at that vector: the accepted version with its closure **by the cut**; each key; the receipt that each index row names; the edges, by the checksum that proves a reverse index (`edges_checksum`).

So:

| later event | the earlier generation |
|---|---|
| another commit, or a closure after the cut | unchanged: both are outside the cut |
| a rebuild under the same version | unchanged: the same body gives the same row and receipt |
| a row that was damaged | `compare` names the component; a rebuild writes the row again and finds the same generation |
| a rebuild under a **later** projection version | its manifest stays as it is, and its rows are gone. `compare` says so. No generation may be served while its rows are written under another version: that is for the release owner (D-DATA03A-2) |

Each component's row, its record in the manifest and its receipt are compared whenever a generation is read. One that disagrees is refused, `generation_records_differ`.

### 3. Who writes what

This ticket writes `generation` with the state `building`, `generation_component`, and the sealed manifest and receipts. DATA03B (162) has three functions for its own: `build`, `compare`, `read_generation`. It alone moves a generation to `validated`, `published` or `abandoned`, and a release head. Nothing here does.

The ID of a generation is a digest of the work: tenant, vector, projection version, compiler, components. The same work finds the same generation, whoever asks. It is compared and returned; a result that would differ is refused, `generation_differs`.

In the act or after it: the act writes `assertion_index`, `source_link_index` and the value rows in the transaction that accepts. §11.1 step 5: "At-least-once projection work creates/resumes the same generation from the accepted vector"; the rebuild is that. A projection that fails does nothing to an accepted assertion: the build is undone whole.

### 4. The two vocabularies

| E201 `IndexInspection.kind` | D201 component | |
|---|---|---|
| `key` | `key_index` | built |
| `lineage` | `lineage_index` | built |
| `source_link` | `pg_serving` | built; the link table is part of the serving rows and has no component kind |
| `search` | `text` | `disabled`: no text configuration is registered; nobody is to build it yet |
| `spatial` | `spatial` | `disabled`: no registered transform; nobody yet |
| `vector` | `vector` | `disabled`: no embedding model; nobody yet |
| none | `canonical_manifest` | built; no index |
| none | `parquet_analytics` | not built: the sealed segments (163) |
| none | `iceberg_table` | not built: the growth migration (DATA06C) |

No ticket of the chain builds the three that say "nobody yet" (D-DATA03A-1).

| E201 state | when | generation state |
|---|---|---|
| `disabled` | nobody can build the component | none |
| `staging` | an operation of the tenant is open | any |
| `failed` | the last operation that ended failed, and no generation was built since | any |
| `stale` | no generation, or the newest is behind the last commit or the projection version | `building` |
| `valid` | the newest generation holds the last commits | `building` |

`validated`, `published` and `abandoned` have no counterpart. `valid` says that the components were compared with every accepted body. It says nothing of a release, and every answer repeats that.

### 5. The reverse index (D-RES04A-1)

`GenerationCoverage` gives `engine.causal_lineage` the newest generation's lineage component as its coverage record: the scopes, the cut, the codec and the checksum. The graph proves it against the edges it reads and falls back to the manifests when it does not hold.

## Consequences

- A rebuild reads each commit group whole, as an impact does.
- The component records are true of rows, not of files: `safe_locator_ref` is a table name of `engine_p2`.

## Alternatives considered

- **Copy the rows for each generation.** The byte-pinned tables have no generation in their key.
- **A digest over the receipts alone.** It would not show a missing assertion version or closure.
- **Mark a generation `validated` here.** §11.1 step 6 leaves it to the publisher.

## Revisit trigger

A second projection version; the first segment or Parquet component.
