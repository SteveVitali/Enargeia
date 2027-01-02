# ADR-332: Segment files are Parquet, and everything that they mean is this code's

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** canonical v0.9.1 §10.2; 08 §4; D201 DDL `canonical_segment`; dispatch question 1

## Context

08 §4 asks for "immutable Parquet plus exact schema/field-ID map, row count, logical-key directory, semantic digest and role-qualified lineage segments". No Parquet library was locked.

## Decision

### 1. The library: PyArrow 27.0.0, pinned exactly

| | `pyarrow` 27.0.0 | why not the others |
|---|---|---|
| licence | Apache-2.0 | `duckdb` 2.0.1 (MIT) is a query engine, and which one is used is a later ticket's choice; `fastparquet` needs pandas, numpy, cramjam and fsspec |
| needs | nothing else | |
| Python 3.13 | wheels for manylinux x86-64 and macOS arm64 | |
| size | 62.7 MB to download on Linux, 38.8 MB on this Mac; 130 MB installed there | |
| explicit field IDs, no statistics, exact types | yes | |

Each CI part that installs the locked environment downloads it once.

It is loaded by the first file that is written or read, not by importing `engine.canonical_segments`: 0.4 s warm and 3.2 s cold here. It loads no Django, pandas or numpy. One module, `files.py`, uses it. It has no type hints, so mypy ignores its imports and every value that leaves `files.py` is checked by type.

### 2. Whose guarantee is what

| | |
|---|---|
| the library | that the octets are Parquet; that a value it reads back is the one it was given; an error for octets that it cannot decode |
| this code | the columns, field IDs, types, order, absence of nulls; exact Python types on the way in; what a file is refused for; the digests; the bounds |

A file is never adapted: other names, IDs, types, an optional column, another order, one column more, another compression than Zstandard or none is `segment_bytes_differ`.

### 3. The layouts

`canonical-segments/1` has six kinds of file, always all six. An empty one says "none".

| kind | key, in strictly ascending order | holds |
|---|---|---|
| `entities` | entity ID | the anchor: type and version, identity scope, evidence basis |
| `assertions` | ID, version | the names by which one is found, both digests, and the exact `AcceptedAssertionEnvelope` |
| `closures` | ID, version | from when to when, cause, decision |
| `lineage` | child, parent, role, selector | each dependency with its kind and the parent's scope as stored |
| `key_index` | record kind, ID, version | ADR-338 |
| `reverse_index` | parent, scope, role, selector, child | ADR-338 |

A field ID belongs to its column for ever. Any change of a layout is a new format; the digest of all layouts is pinned by a test and named by every plan, validation and manifest.

No column is ever null. What a body leaves out or has as null stays as it is in the body.

### 4. What no set holds

`relations`, `native` and `coverage` are kinds of the DDL that this ticket writes no file of. A relation is an accepted assertion and is in that file. Native observations, and support, membership, repair and coverage records stay in their registries. The package names them with the reason (`UNHELD`). **So a set is not everything that a scope has accepted**, and a migration that makes segments the authority has to cover the rest first (D-DATA06A-1).

`entity_anchor` rows are read and copied. This ticket does not write them, and no landed production code does.

There are no typed value columns. Those of 08 §7.2 ("typed columns: entity/type IDs; …") are for queries, and are the query owners' (D-DATA06A-1).

### 5. Sizes

A row group has 1,000 rows. The design's 128 to 512 MiB and 64 to 128 MiB are its "experiment parameters"; nothing is measured here.

## Consequences

- CI and every environment are 130 MB larger.
- The same rows give the same octets with one version of the library. Another version may write other octets, and ADR-336 says what happens then.

## Revisit trigger

A version of PyArrow is changed; a query engine is chosen (174, 183); a kind of record is added.
