# ADR-299: Only the change that accepted an artifact can say what it rests on

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A (157), repair round 2, branch `res04a-fix2` from 599be132
- **Amends:** ADR-298 §1, §3, §5. Where they differ, this one is right.
- **Requirement ids:** REQ-P2-RES-0009, REQ-EVENT-0002
- **Spec:** the re-review of 599be132 (READY WITH MINORS: 2 minor, 3 nits). "09" is `docs/design/engine-phase2/09_resolution_maintenance.md`

## Context

An assertion rested on a label set that nobody had described, and was held for it. A later change stated one edge of that label set. The label set then counted as read, and the hold was gone: the impact said `none`, and nobody had learned what the
label set is made of.

## Decision

### 1. When an artifact counts as read

An artifact is any record that is neither an assertion nor an attachment. One of a kind that `nodes.LEAVES` does not list is read in three cases:

1. The change that accepted it says in its own lineage manifest what it rests on.
2. The closure of an activation has it as an entry (§4).
3. A consumer domain answered with it.

An edge that any other change states about it is still an edge, so an impact goes through it. It does not end the doubt: the artifact stays `parent_not_read`, and what rests on it stays held.

The graph keeps the two facts, who accepted an artifact and whose manifests speak of it. `impact` and its oracle `full_impact` each judge from them in their own way.

**Who this can help today.** Changes accept content manifests, partitions and support attachments, and no other artifact. So a label or training set can be cited, and no change can yet accept and describe one (D-RES04A-3). No kind that is landed or connected
became unread: extraction runs and observations end the graph, attachments are read from their own rows, and activations and their programs by their closure.

### 2. What the act judges of a manifest's children

| child of an edge | judged |
|---|---|
| an assertion of the same change | in full: its body, its other edges, its parents |
| an assertion accepted before | the edge must be one of its stored rows |
| any other record, an accepted attachment among them | the shape of the edge, its role and kind, and its parent if that is an accepted assertion. **Whether the record was accepted before is not asked** |

So two things that 09 §7.1 forbids ("A future artifact cannot be a parent at an earlier commit") are still accepted:

- a later record as the parent of support or of another artifact that was accepted earlier;
- a cycle that closes only through rows that are stored already. The act looks for cycles in the manifest and in the bodies of its own change.

Both only add edges, so an impact holds too much and never too little, and §1 keeps them from making anything count as read. ADR-298 §1 and the docstring of `claims.py` said more than this.

A refusal of every accepted artifact as a child was considered. It would also refuse a manifest that truly repeats what such an artifact rests on, because there are no rows to compare it with.

### 3. A source record handle has one name in the comparison

F3 and D201 name one handle by two kinds. The checks for another role, another kind and another scope now compare it under one name. Each row keeps the kind it was named by.

### 4. A model that a closure lists

An entry of an activation's closure is read with the activation, because C202 calls the closure complete (`closure_complete`). An entry that lists nothing in `requires` is taken to need nothing. So a model that the closure lists without its training set
counts as read, and a change of that training set does not reach it. The docstring of `nodes.py` now says so. Whoever writes the closure must list the training set.

### 5. Causes: two exceptions that ADR-298 §5 left out

The rule that a contradiction or a first look nobody excluded gives `Unclassified` does not hold beside

- **an absence alone:** the row is `limited_absence` or `view_absence`, and nothing is held. The evidence is about a record that was not seen, so nothing in it can contradict what was accepted. A contradiction that is stated beside it is `Unclassified`;
- **a declared correction or retraction:** the row is the declared one, which holds what is affected.

## Consequences

- An owner of labels, features or training sets must accept each one in the change that describes it.
- A manifest that follows another change's artifact is allowed and proves nothing about it.

## Alternatives considered

- **Add the unlisted kinds to the table of leaves.** Rejected: the answer would be `none` for a changed training set.
- **Drop an edge that another change states.** Rejected: it may be true, and an edge too many only holds more.

## Revisit trigger

The first owner that accepts a label, feature or training set; rows for the dependencies of artifacts, which would let the act judge §2 in full.
