# ADR-289: A support attachment repeats an accepted assertion, and the one act writes it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES01C
- **Requirement ids:** REQ-P2-EPI-0002
- **Spec:** canonical §11.3, §12.5; 09 §4.3; D202 `SupportAttachment`, `x_required_semantic_checks/13`; D201 designed fixture 21

## Context

A later observation of the same meaning is support, not a new fact. D202 has a body for it and the storage has two tables. The
act refused the category (D-DATA02D-3), no handler had landed (D-DATA02C-2), and no owner resolved a reference to an observation
(D-DATA02C-5) or to an accepted assertion.

## Decision

### 1. One act

`SemanticAcceptance` stays the only act. It takes `rows`: an owner per content category (`ContentRows`) that names the activations
its items rest on, writes its rows inside the transaction and compares them afterwards. A category without one is still
refused `content_rows_unowned`. `SupportRows` is the first. No other owner or migration is added.

### 2. One rule for a use

`UsesNow` and `last_pass` (`engine.normalization`) are the rule that ADR-281 to ADR-283 made for kept runs, taken out of its reader
without a change, so that both readers share it.

### 3. When an observation supports an assertion

`SupportHandler` refuses unless each of these holds.

| member of the body | judged |
|---|---|
| assertion_ref | exactly one accepted assertion of the tenant, by its record digest, at the base; not a retraction, not closed; its scope is owned by the change |
| observation_refs | plain V2 observations, each cited once and by nobody before for this assertion; attached by the native owner to the assertion's own source record; not corrected; in a readable scope; covered by a `derive` use of the change |
| the meaning | the observation states exactly what the assertion's one observation states, under the same contract. Anything else needs an owner's word (`Restatements`, a port, not connected): `restatement_unknown` |
| dependency_manifest_ref | the change's own |
| produced_at | not in the future |
| knowledge_commit | null, by the schema; the commit is only in the rows |
| artifact | sealed, by the content union |

An attachment to an assertion about an entity is refused `subject_binding_unknown`: no owner binds an observation to an entity
(D-RES01C-4).

### 4. References

`RecordReferences` resolves a reference to an accepted record that is no artifact, only for the kinds its owner names
(`StoredAssertions`: `AssertionVersion`). `SupportReferences` resolves an observation once a registration of the tenant attached it
to a native handle at a commit of the base: the only knowledge sequence anybody records for one. Both seams are optional
arguments of the landed `ContentValidator`.

### 5. What an attachment does

It changes nothing else: not the assertion, its interval, its earlier support or any conclusion. A changed conclusion is a new
version. Support at a cut counts the attachments accepted by that cut (`support_at`). The body, its reference and both tables must
agree member by member, or that attachment is no answer.

## Consequences

- D-DATA02D-3 and D-DATA02C-2 are done for this one category, D-DATA02C-5 for an observation with a registered record.
- Nothing constructs the act in the shipped runtime. The disabled-kernel test now names the exact seven names that
  `engine.reconciliation` takes from the act's package.

## Alternatives considered

- **A writer of its own for attachments.** Rejected: a second canonical writer.
- **Treat an equal value as the same meaning.** Rejected: under another contract or mapping it is not.

## Revisit trigger

An owner of restatements or of entity bindings; another content category (RES01D, RES02A, RES04C).
