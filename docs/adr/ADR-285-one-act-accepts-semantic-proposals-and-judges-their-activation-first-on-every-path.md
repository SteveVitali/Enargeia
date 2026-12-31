# ADR-285: One act accepts semantic proposals, and judges their activation first on every path

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** DATA02D
- **Requirement ids:** none of its own (contributor to REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010)
- **Spec:** canonical §10.2, §10.4, §11.1, §11.3, §11.4; D201 `AcceptedAssertionEnvelope` and `current_use_bindings`;
  C202 `ActivationBinding` and `AssertionProposalV2`

## Context

The transaction kernel (ADR-162 to ADR-165), the content union (ADR-191 to ADR-194), the eligibility check with its
assertion handler (ADR-265 to ADR-269) and the normalization kernel (ADR-270 to ADR-273) have landed. Nothing joined
them: no owner wrote the accepted assertion rows or their envelopes, compared the stored activation with the eligible
one, or judged a completed effect again before its receipt was returned (D-SEM04E-3).

## Decision

`engine.semantic_acceptance.SemanticAcceptance.commit` is the one act. It is a library: no operation, route, worker,
grant or migration, and nothing in the shipped runtime constructs it.

### 1. The activation is judged first, in the same transaction, on every path

`commit_change` gets one new argument, `first`: a function called in each attempt right after `BEGIN` and before
`accept_change`. The act uses it for `require_current` with the proposal's owning scopes as `scope_ids` and its
read-only scopes as `read_scope_ids`, as the note of 2026-12-30T07:40:19Z on D-SEM04E-3 asks. The check is therefore the
first act that locks, and it takes the rows in the kernel's order. A serialization failure or a deadlock runs the whole
transaction again, `first` included, and an answer of an earlier attempt is dropped.

After the rows are written, or found on a replay, every answer is `confirm`ed in the same transaction. This also covers a
rollback to a savepoint set before the check, which would have released its locks.

### 2. Who names an accepted assertion

No text says how `assertion_id` and `version` are assigned. The caller states one identity for each effect ID, and the act
invents none (D-DATA02D-1). Any stored version of that `assertion_id` refuses the change `identifier_conflict`: a further
version of an assertion replaces it, and that is §4's closure. A replay must state the identities it accepted under, or it
is refused `accepted_rows_differ`. `identifier_conflict` tells a caller that an ID is in use, also by another tenant,
because the table's key has no tenant. It says nothing else.

### 3. The stored activation is the eligible one

The eligibility check judges the C202 body that its owner holds. The act also reads the rows an accepted assertion points
at, and refuses unless they state the same activation. It creates no activation. Another tenant's activation, and one in a
scope the change does not read, are answered as absent.

| member | where it is judged |
|---|---|
| artifact | here: kind, ID, version and digest against the artifact row |
| every member, as one body | here: stored body equal to the eligible body, as canonical JSON |
| program_ref, dependency_manifest_ref | here: kind, ID, version and digest against sidecar and artifact rows, in a scope the change reads |
| effect_key, effect_fingerprint, effective_at, expires_at | here: against the sidecar |
| outbox_ref | here: against the sidecar, an outbox row of the same scope and the caller's tenant |
| writer | here only as part of the equal body. No owner says who may write an activation: SEM04A (168) |
| state, scope, environment, epoch, generation, evidence and authority members | ADR-265 §7 |
| the slot's head | here: the activation is some class's head. No text maps an activation to its `activation_class`, so the class is not checked (D-DATA02D-2) |

`effect_fingerprint` is compared, not computed: no codec profile states its subject (D-DATA02D-2).

### 4. The accepted rows

One row in `assertion_version` holds the exact proposal with `knowledge_commit` null. Identity, scope, commit, digests and
retention are in other columns only. Members of `AssertionProposalV2` are judged as follows.

| member | where |
|---|---|
| effect_id | here: exactly one identity for each; column `proposal_effect_id` |
| operation, replaces, cause | the handler (ADR-265 §7). Here, a proposal with any `replaces` is refused `closure_unowned` |
| subject, object | the handler, and here: registered, of exactly the stated type and scope, accepted by the predicate's domain and range rows |
| predicate, value | the handler, and here: the registered revision and its value kind; the index (§5) |
| polarity, origin, conflict_group, anomaly_codes | carried unchanged; the first three are also index columns |
| valid_extent, inherited_valid_extent | the handler; the index (§5) |
| support, contrary | the handler. Contrary evidence makes `support_state` `unresolved`: nobody has decided it |
| activation_ref | the handler and §3. The activations the change names and those its assertions cite are the same set |
| current_policy_binding, observation_clocks, produced_at, program, rule, mapping, model and join references | the handler |
| extraction_ref, native_preservation_refs, output_grain | carried unchanged (ADR-265 §7) |
| knowledge_commit | null in the body, by the contract's own schema; the actual cut is only in columns and the envelope |

Two kinds of content are refused `unavailable`, because this ticket owns no row for them: a proposal that replaces an
accepted assertion (its closure belongs to RES04C, 166) and any other content category (D-DATA02D-3).

### 5. What the index cannot hold, it says

`assertion_index` gets a value only if it holds it exactly: text, boolean, a decimal with its registered unit or currency, a
registered concept, a registered entity. Everything else is `native_only`, or `unavailable` where the source's own cell is, with
a reason and no value: native cells and quantities, geometry, temporal literals, an unregistered unit or concept, a decimal of
more than 1,000 characters, and a known valid extent, since no rule reads its literal (D-RES01B-4). A native cell keeps its
state: null, omitted and empty stay different (D-DATA02D-4).

### 6. The envelope is read, never remembered

`read_accepted` and `read_accepted_assertion` build each envelope from the stored rows. The act returns the same reading,
compared with the exact content of the change.

| member | source |
|---|---|
| assertion_id, version, proposal | `assertion_version` |
| knowledge_commit | the row's scope and `known_from`, a member of the commit group |
| acceptance_group_id | the commit group, read for the caller's tenant |
| retention_ref | ID and version: the owning scope's `store` binding. Digest: the registered `retention_policy` artifact. F1 states no digest, so an unregistered policy is refused `retention_unregistered` |
| semantic_digest | `accepted-assertion-semantic/1`, computed again and equal to the stored one |
| record_digest | `accepted-assertion-record/1`, computed |

Both digests come from `engine.codec`. The index's copies must equal the version row. The whole must satisfy the D201 schema.
D201's examples 10 and 11 are rebuilt exactly. The composed trace is DATA02F's.

### 7. The real current-use gate

`PolicyUseGate` evaluates the exact recorded request again with `evaluate_use`, at the act, and permits only if:
the binding quotes the recorded evaluation exactly; that evaluation is sealed, a permit, of the stated act, and was made for
exactly the request kept with it; and the new one is a permit of the same authority at the same epoch as the recorded one and the binding. A use it does not
find, another tenant's, an unsealed one, or policy or control that cannot answer is unknown. Unknown refuses.

An F1 binding does not state the native fields, lineage and purpose class of the request, and `evaluate_use` needs all three. The
gate therefore reads the request where it was evaluated (`RecordedUses`). The admission desk keeps it, so `ReviewedUses`
answers for its reviews. For a derive or store use of a semantic writer, no landed owner records the request (D-DATA02D-5).

The evaluator itself refuses an expired use. The permitted set of values (`allowed_projection_ref`) and the notices are not compared one by one: at one authority and one epoch
the same request has the same answer. What a projection means for the content is not judged (D-RES01B-9 (4)).

### 8. What landed owners can answer the handler

| question | today |
|---|---|
| a source record exists at the base | `StoredHandles`, over `read_handle`: verified, and created no later than the base |
| an entity, observation or batch reference | unresolved: no writer of entities; no knowledge sequence is stored for the others |
| predicate signature | `OntologySignatures`, over `check_proposal`. An unregistered predicate is unknown |
| capture clock, and whether a bound use covers the evidence | `StoredEvidence`, over the accepted observation and `normalization.covers` |
| a replaced assertion | `StoredEvidence`: by its exact record digest, at the base, and whether it is closed |
| the scope an assertion falls in; an exact evidence locator | unknown: no landed record states it |

Narrow additions to landed owners: `commit_change(first=)`; `native_acceptance.read_observation`; exports of
`canonical_content.resolver` and `normalization.covers`; `ContentHandler`'s two members are read-only in its protocol.

### 9. The questions the reviews of earlier tickets raised

| question | answer |
|---|---|
| A refusal records nothing | Everything is in one transaction that a refusal rolls back. Tests compare the counts of all rows |
| A lost answer | `CommitOutcomeUnknown`; the same request then replays, judged again |
| Two callers at once | One effect key: one accepts and one replays. One head: the second is `stale_head`. One identity: `identifier_conflict`. No registry lock is held by the act while a control row is awaited |
| Another tenant's record | Absent, with the same answer; §2 states the one exception |
| Every member | The tables of §3, §4 and §6 |
| An owner that raises or answers another type | The eligibility check and the kernel's gate make it unavailable. The gate returns unknown unless it holds a recorded use of the exact type |
| Hostile sizes | Identities are bounded by the content limits and by the ID column; the content by its own limits before it is read; a decimal before it is converted |
| Every guard has a test | The run ledger lists the removal mutants and what has not run |

## Consequences

- No accepted assertion exists in a runtime until the owners of D-SEM04E-1, D-DATA02A-1, -3, -4 and D-DATA02D-1 to -5 land.
- Whoever accepts semantic content calls this act. A caller of `commit_change` with a content validator alone would write a
  group without assertion rows.
- A receipt is refused once its activation is not eligible, although the change stands. Reads are not affected.

## Alternatives considered

- **Derive the assertion's ID from the proposal.** Rejected: no text states a rule, and D201's own examples use given names.
- **A check by the caller in a transaction before `commit_change`.** Rejected: its locks end with that transaction.
- **Store a known extent as unknown.** Rejected: it would state something the source does not.
- **Rebuild a use request from the F1 binding.** Rejected: three of its facts would be invented.

## Revisit trigger

RES04C (166) or SEM04A (168) landing; a text that states who names an assertion; an owner that records semantic uses.
