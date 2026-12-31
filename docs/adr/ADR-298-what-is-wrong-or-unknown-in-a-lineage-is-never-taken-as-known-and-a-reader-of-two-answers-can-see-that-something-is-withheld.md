# ADR-298: What is wrong or unknown in a lineage is never taken as known, and a reader of two answers can see that something is withheld

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A (157), repair round 1, branch `res04a-fix1` from f885c03c
- **Amends:** ADR-293 §1, §4 and its sentence on D-DATA02D-10; ADR-294 §2, §3, §5, §7; ADR-295 §1; ADR-296 §3, §4, §5; ADR-297 §1. Where they differ, this one is right.
- **Requirement ids:** REQ-P2-RES-0009, REQ-EVENT-0002
- **Spec:** the independent review (5 major, 9 minor), the audit (3 high, 12 medium, 11 low) and hosted CI 53018911967 of f885c03c. "09" is `docs/design/engine-phase2/09_resolution_maintenance.md`,
  "08" is `08_data_platform.md` in the same directory, "canonical" is `docs/2_canonical_design_spec_v0.9.1.md`

## Context

The first run took several things as known that nobody had shown: a manifest that says it is incomplete, a parent that nobody read, a root that nobody read, support that no assertion lists, and the first
cause that matched. It also said that no answer varies with what is withheld. Two answers together do.

## Decision

### 1. The lineage manifest of a change

`require_sound` and `require_claims` (`engine.semantic_acceptance`) judge the manifest of every change, with or without assertions. Each of these is refused:

| what the manifest has | code |
|---|---|
| `unknown_influence_reason` is set | `dependency_influence_unknown`: 09 §7.1, it "cannot claim complete lineage" |
| a parent that the body names too, or an accepted assertion, with another digest | `dependency_digest_differs` |
| the body's parent and selector with another role | `dependency_role_differs` |
| the same parent, selector and role with another kind | `dependency_kind_differs` |
| a cycle, also one that closes only through a body or through the two names of a source record handle | `dependency_cycle` |
| an accepted assertion as a parent that is not of this tenant, not in a readable scope, or later than the cut the change was computed at | `dependency_not_accepted` |
| an accepted assertion of another change as a child, with an influence that its stored rows do not have | `dependency_child_differs` |

**How "Exact parent ref/selector/kind/role agrees with the body" (08 §6) is read here.** The two may not contradict each other about one parent and one selector. An edge that names the same parent under another selector
is a further influence, and is kept beside the body's.

**Not compared.** A parent of the same change: its digest covers the commit that is being made, so nobody can state it yet. What the manifest says of artifacts and of records with other owners is taken as stated.

**Cost.** One read of the accepted assertion for each accepted parent.

A row that PostgreSQL cannot keep, one too long for its index among them, is `dependency_row_refused`.

### 2. What is in the graph

- **The base.** Without a cut it is each scope's last commit of any accepted group, not its last assertion. Groups are listed as groups: one that only attaches support, or holds only other content, is read with its manifest.
- **An attachment** rests on its assertion, its observations, its manifest, and all that its uses name. ADR-294 §7 left the last two to ADR-289, which puts no edge anywhere.
- **Every selector** of an edge is an edge.
- **Names.** C202 calls three kinds of records otherwise than D201 and F1 do: `source_resource`, `field_policy` and `use_decision`. They are read as `F1.SourceResource`, `F1.FieldPolicy` and `F1.AdmissionDecision`, so one record is one node. A
  `predicate_revision` and a C202 `ArtifactDescriptor` of the same ID stay two: nothing says that they are one.

### 3. Where the graph ends

`engine/causal_lineage/nodes.py` has a closed table of the kinds that end the graph, each with the owner who says what it rests on, or why nobody has to. A parent of any other kind that nobody read is `parent_not_read`, and what
rests on it is held. A new kind is therefore held until somebody lists it.

### 4. When an impact is complete

Also not while an asked assertion or attachment is unread or unknown (`unread_roots`), nor while anything counted is unknown. The oracle finds this in its own way, so the two can disagree. A cited training set, feature or label set is
now uncertain: 09 §7.1 names them as parents, and nobody states what they are made of (D-RES04A-3).

### 5. Causes

Every cause that the evidence shows is taken first; then one row is chosen.

| shown together | row |
|---|---|
| a declared correction or retraction, and an absence | the declared one: the publisher says why it is gone |
| a first look, and a contradiction | `conflict` |
| any other two | `Unclassified` |
| a contradiction or a first look that nobody excluded | `Unclassified` |
| a word that nobody listed, in any member | `Unclassified` |
| a change of our own reading or of a control, beside an observation | `Unclassified` |

`Unclassified` is held as the worst, and keeps the tenant that alone may be told of it. The tests go through every pair of members.

### 6. How a root is named

It has a version exactly when its kind has one, and no outer space, control character or line end; otherwise 09's question cannot be asked of it and it is refused. `01` is another version than `1`, and so another record.

### 7. Containment of an identity change

Components that rest on the one changed identity are one component: 09 §7.2 moves membership, values, relations and handles together or not at all. Other causes keep their components apart.

### 8. The F6 port

`SemanticImpact.affected` gets the tenant of the question. One adapter answers for one tenant; for another tenant, or for nobody in particular, it answers nothing and says incomplete. F6's report has no name for an attachment or for a
consumer domain's record. When one must be held, the report is incomplete. (ADR-294 §5 did not say so, and the first run called such a report complete.)

### 9. Bounds

One time bound covers the scan, the activations and all rounds of the consumer domains, and is met before each call: an answer is late by one call at the most. The bound on octets covers bindings, manifests and support, and the
database adds them up, so nothing of a group that is too large is sent.

### 10. What a reader is told

- **A cut is found by its receipt.** The kernel names a receipt `receipt:<group>`. The first run took the receipt's ID for the group's and refused every right cut. The store now looks the group up by its receipt, and nothing takes the name apart.
- **Limits.** Nodes, edges and depth are counted over the told records, once, in the last judgement, in both directions. Beyond them is 422, never a first part. E201 caps `max_depth` at 3, so a lineage that is deeper cannot be told whole:
  a reader narrows it by role, or asks from a record further up.
- **A record reached only through withheld ones** counts and is shown as one edge from the root, like a direct dependent.
- **Two answers together show that something is withheld.** A supports a withheld B, and B supports C. The impact of A names C, and the lineage of C does not name A. So a reader who may ask both knows that something lies between. ADR-296 §3
  ("none varies with what is withheld") and its §5 are wrong in this. One answer alone does not show it.

| the design | asks for |
|---|---|
| 09 §7.1 | "It never returns 'zero impacted.'": C must be named |
| canonical §8 | "restricted results must not leak existence/count through history, aggregates, degree or cache" |

  The behaviour stays: leaving C out would hide an impact that is true. The other ways are to name A in C's lineage, or to say at C that something is withheld. Each tells of B in a single answer. The operator decides (D-RES04A-4).
- **Roots** may also be records that the artifact's document names. A cut whose use nobody can judge is 503.

### 11. A kept receipt

It is judged for the artifact it is about and for every record it names, by their uses. The shared command protocol still prints the references of a receipt that is `restricted` or `unavailable`, on lookup, status and replay. ADR-280 to ADR-283
decide the word for RES01E's receipts and leave the references as they are, so the gap is not new. E201 would allow an empty list of references. But every owner's receipt is this one, its ETag covers the list, and what a withheld receipt
may still show is a rule for the protocol, not for one owner. It is left and has a row, D-RES04A-7.

### 12. Barriers, R18 and R26

- **`arch_c16_4` on a scope with no semantic barrier** is answered like any other: 202, the whole scope, `partial`. It says what a containment of the scope would hold. That nobody can say what is owed is in the document.
- **R18** is shown in the plan only: `ContainmentPlan.blocks` blocks the output. No release path asks a plan yet (D-RES04A-6, RES04B).
- **R26.** The oracle's delete of a backup was tried and failed, so it expects `failed`. Here nobody has tried one: the obligation is `unavailable`. `failed` would claim an attempt. Whoever runs the layer records it (RES04B).

### 13. Members that ADR-294 §7 left out

| body | member | where |
|---|---|---|
| `DependencyManifest` (D202) | `edges`, `roots` | §1, §2; ADR-293 §4 |
| | `complete` | the content validator refuses anything but `true`, `dependency_incomplete` |
| | `unknown_influence_reason` | §1: refused |
| | `reverse_index_generation_ref` | nothing reads it: no generation can be kept (D-RES04A-1), and the graph believes only a proof (ADR-294 §2) |
| | `covered_snapshot` | nothing reads it: the graph's cut is the stored frontier of the group (D-RES04A-1) |
| | an edge's parent digest | §1 where somebody can compare it, else as stated |
| `SupportAttachment` (D202) | `assertion_ref`, `observation_refs`, `dependency_manifest_ref` | parents of the attachment |
| | `produced_at`, `knowledge_commit` | no influence: when it was made, and the cut from which it counts (ADR-289) |

## Consequences

- A producer must give a manifest whose digests agree with its bodies. The test world's did not and was corrected.
- Fewer impacts are complete, and more is held.
- D-DATA02D-10 is PARTIAL. ADR-293 says that it closes; that is wrong.
- `parent_scope` is the assertion's own scope where nobody states one. The installed reverse index begins with that column, so whoever builds a generation must know it (D-RES04A-1).

- `engine.causal_lineage` takes six more names of `engine.semantic_acceptance`, all of them values or readers. The guard of ADR-285 lists them; the act is not among them.

## Alternatives considered

- **Read the unlisted parents as leaves and say so.** Rejected: the answer would be `none` for a changed training set.
- **Refuse a further selector of the body's parent.** Rejected: the manifest then could not state an influence that a body has no member for.
- **Parse the group out of a receipt's name.** Rejected: the kernel owns the form.
- **Change the shared protocol here.** Rejected: §11.

## Revisit trigger

A stored index generation; an owner of features, labels or training sets; the operator's answer on D-RES04A-4 (2); a protocol change under D-RES04A-7.
