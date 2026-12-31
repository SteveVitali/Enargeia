# ADR-294: An impact is read from the manifests until an index proves its coverage, and is never "none" while anything is unknown

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A
- **Requirement ids:** REQ-P2-RES-0009
- **Spec:** 09 §7.1, §7.3 steps 2, 3 and 5; 08 §6; D202 scenarios R10, R13, R18

## Context

09 §7.1: "Each reverse-index generation records covered parent domains, knowledge cutoff, artifact/index codec, completeness and checksum. Index absence is usable only if
its coverage proves the queried parent range was indexed." `assertion_dependency` is indexed by parent, but no installed table can hold any of the five.
The segment and manifest tables describe stored segments, not rows. Several consumers that 08 §6 names have no landed owner.

## Decision

`engine.causal_lineage` is the one owner of the forward and reverse dependency graph.

### 1. The base

A stated cut is judged first by D201's own `validate_vector`: an incoherent one is refused `inconsistent_knowledge_vector`. Without one every commit so far counts. A scope with
accepted assertions that the cut does not name is `scopes`: not come to, held whole.

### 2. The basis

The rule is the scan of the authoritative groups. Each is read whole by its owner, which compares rows, bodies and manifest. A group that cannot be read leaves its
assertions `unread`, and what rests on them uncertain. The index is used only if a coverage owner proves all of it: codec, completeness, scopes, exact cut, checksum
over the rows, and that every accepted assertion has a row. Nobody keeps a generation (`NO_COVERAGE`), so the shipped code always scans. The record of a generation
is D-RES04A-1. An index that is proved still says nothing of attachments and other children of a manifest: those are then `uncovered`.

### 3. Bounds

10,000 assertions, 500,000 edges, 256 MiB of bodies, 20 seconds, 5,000 groups, 4,096 attachments of one group, 64 rounds over the domains. A bound is checked before a group is read, so none is read in part. Edges
and time are therefore checked between groups: one group may pass them. `Counts` keeps discovered, processed, remaining and unknown
apart. What remains is held by scope, and `stopped` names the bound.

### 4. What makes an answer complete

An impact is `complete` only if nothing is uncertain, no scope is left, no domain is uncovered and no bound was met, and `none` only if it is complete and nothing is affected. The nine
`DOMAINS` are the consumers of 08 §6. None is connected, so **no impact is complete today**. A domain that raises, answers nothing, another type, an edge nobody asked
about or more than the bound has said nothing (D-RES04A-3).

### 5. Where F6 lineage and semantic lineage end

| | F6 (`engine.provenance`) | semantic (`engine.causal_lineage`) |
|---|---|---|
| says | which released output rests on which admitted resource, field policy and decision | which accepted assertion rests on which record, and which on it |
| child | a released output's manifest | an accepted assertion, its attachments, its activation |
| ends at | the admitted roots | the exact F6 manifests that an assertion's use evaluation names (`input_lineage_refs`) |

They meet only there. `TenantSemanticImpact` implements the existing port `SemanticImpact`: F6 gives the manifests it reached, the answer is the accepted assertions
below them, and `complete` is the graph's own. F6 completes no run on an incomplete one. One adapter answers for one tenant. Nothing here reads or writes an F6 record.

### 6. The same-base oracle

`full_impact` goes up from every node and shares no traversal with `impact`. `differences` compares the two by their exact sets of nodes, edges, reasons, scopes, domains and components, never by counts. The two agree on
random graphs with unread nodes, and an index-based answer agrees with a full scan of the manifests.

### 7. Members read

| body | member | where |
|---|---|---|
| `LineageManifest` | edges | every edge counts, also of a child that is no assertion |
| | roots | ADR-293 §4 |
| | ID, version, closure state and digest | the change's own checks (ADR-191 to ADR-194) |
| `ActivationBinding` | program, manifest, compile record, reviews, evaluations, replay impact, promotion, task policy, authority | parents of the activation (`programs.py`) |
| | the rest | the activation's owner: whether it stands is not asked here |
| `DependencyManifest` (C202) | entries, their role and `requires` | parents of the manifest and of each entry |
| `SemanticSupportAttachment` | assertion, observations | parents of the attachment; the rest is ADR-289's |
| `IndexCoverage` | all six | §2 |

## Consequences

- A pass costs a read of every accepted group of the tenant. Within the bounds that is a planning act, not an interactive query at scale.
- A withdrawn field that only selected still reaches the output (R18).

## Alternatives considered

- **Believe the rows because the one act writes them.** Rejected: nothing would show a missing one, and 09 §7.1 asks for proof.
- **Return the reached part when a bound is met.** Rejected: it would read as the impact.
- **A second lineage for released outputs.** Rejected: F6 is the only one.

## Revisit trigger

A stored index generation; the first connected consumer domain; a tenant beyond the bounds.
