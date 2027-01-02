# ADR-333: A semantic digest covers the records in order, and nothing of the file

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA06A
- **Requirement ids:** none of its own (consumer of REQ-P2-RES-0015)
- **Spec:** 08 §4, §4.2 (engine-cjson/1, digest profiles); D201 `x-digest-profiles`; dispatch question 2

## Context

The digest that carries the meaning of a file must not depend on a library's version or a writer's metadata, and no exact value may be lost on the way to it.

## Decision

### 1. What is hashed

`selected-bytes/1` over canonical lines: first the definition of the layout (format, kind, each column with its ID, name and type, key), then one engine-cjson/1 line for each record in its order. None of D201's 14 registered profiles is for a segment; the profile of selected bytes is the one that states its own selection, and this is the statement. Both D201 digests of an assertion (`accepted-assertion-semantic/1`, `accepted-assertion-record/1`) are in its record and are computed again when it is read.

### 2. What agrees, and what does not

| | digest |
|---|---|
| other row groups, compression, writer, file name | the same |
| another digit ("1.10" against "1.1") | another |
| null against a member that is not there, "" against null | another |
| another order; a record twice; one left out | another |
| another Unicode form of a text | another: nothing is normalized |
| another column, ID, type or key of the layout | another |

A body is the exact text that the codec wrote. Decimals, times and geometry are text in it, or exact numbers that the codec writes in base ten. No float is read or written: a value that is not exactly an `int`, `str` or `bytes` is refused.

### 3. Addresses are left out

An index entry says where a record is. Segment ID, row group and row are left out of the digest of an index, since they change with the grouping. They are proved by going there, for every entry, before a set is sealed (ADR-335) and for each record that is told (ADR-338).

### 4. The digest of the octets

It is another one: SHA-256 of the file, in `object_representation.digest` and in the manifest. It decides whether the octets are those that were sealed, before anything reads them.

## Consequences

- Two files of one meaning can be compared without either library.
- The comparison needs every record: there is no digest of a part.

## Revisit trigger

D201 registers a profile for segments.
