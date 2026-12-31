# ADR-286: A permit counts only inside its window and for its retention policy, and an accepted group is read whole or not at all

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** DATA02D (155), repair round 1, branch `data02d-fix1` from 168ac210
- **Amends:** ADR-285 §1 to §9. Where they differ, this one is right.
- **Requirement ids:** none of its own (contributor to REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010)
- **Spec:** the independent review (2 major, 11 minor, 3 nit) and the adversarial audit (5 medium, 12 low) of e7029d51. "07", "08" and
  "09" are `07_semantic_agent_engine.md`, `08_canonical_data_pipeline.md` and `09_resolution_maintenance.md` in
  `docs/design/engine-phase2/`; "canonical" is `docs/2_canonical_design_spec_v0.9.1.md`.

## Context

Four database tests could not pass on correct code. The use gate permitted an evaluation past its own end, and nothing judged the
retention policy that content is stored under. A later reader could lose an assertion without being told. ADR-285 also stated
several things that are not so.

## Decision

### 1. The recorded evaluation (corrects ADR-285 §7)

- It counts from the moment it was made until just before its own `valid_until`. ADR-285 said that the evaluator itself refuses an
  expired use. It evaluates the request anew, and another decision may still permit it: that is another permit, not the one quoted. With the landed evaluator the comparison of the next
  point catches each such end as well. The window is judged by itself and does not depend on that.
- "At one authority and one epoch the same request has the same answer" was false: decisions also begin and end by time. The gate
  now compares every member of the new evaluation with the recorded one, and each projected and omitted field. Left out are only
  `id`, `evaluated_at`, `valid_until` and `allowed_projection_ref`, which name or time one evaluation. A changed decision set, notice,
  lineage or projection is refused. No row is needed for them.
- **Still not seen:** a kept request that differs in a fact the evaluation does not state, such as a field's dependency role, and
  whose answer is the same. Only the owner that records the request can vouch for it (D-DATA02D-5).

### 2. Retention

F1's `AdmissionDecision.retention_policy_ref` and `FieldPolicy.retention_ref` are required strings; the F2 binding's `retention_ref` has
an ID and a version. The gate reads the F1 string as the policy's ID. No text says so in words, and another reading would refuse
more, not less. For every act it requires that:

- the governing decisions and the scope's field policies name exactly one retention policy, the binding's; otherwise the use is denied;
- they are read at the epoch of the new evaluation; if the policy moved in between, the answer is unknown;
- the recorded use states the same exact version, if it states one. For a `store` use it must: with no version the answer is unknown.

F1 is thus the producer of the ID. **Nobody produces the version today** (D-DATA02D-5), so `ReviewedUses` cannot admit a `store` use.
This is the counterpart of `retention_allowed` in `engine.use_policy.gate`, whose caller has to supply that answer.

### 3. What a refusal says after a lost answer (corrects ADR-285 §9 and the act's docstring)

A `CommitRefusal` wrote nothing itself. After a `CommitOutcomeUnknown`, the same request settles the first sending only if it is
answered. If the check refuses it, the effect was never looked up. That refusal keeps its code and disposition and says so in
its detail (`NOT_LOOKED_UP`). `read_accepted` with the change's group settles it: the group was accepted or it does not exist.

### 4. A read is whole or it is refused (extends ADR-285 §6)

`read_accepted` reads the change that each scope of the group kept, decodes it, reads its content and requires:

| what | refusal, all `unavailable` |
|---|---|
| every scope of the group kept the same change, of this group | `accepted_change_missing`, `accepted_change_differs` |
| the content is stored and can be read | the content owner's own code, such as `content_unavailable` |
| one row for each proposed assertion, no other, in its owner's commit, with the proposed body | `accepted_rows_differ` |
| each index column that repeats the body, with its status, states and extent | `accepted_index_differs` |
| the retention artifact's digest computed again from its body, where the profile and the body are stored | `retention_artifact_differs` |

An index that says less than it could (`native_only` for a value it might hold) is true and passes. One that says more, or something
else, does not. `read_accepted_assertion` reads one row, so it says nothing about the rest of its group.

If a retention artifact's body and digest are both replaced, nothing stored shows it, because the accepted `record_digest` is not
stored (D-DATA02D-9).

The stored activation's schema URI and version must be those of C202 (`activation_schema_differs`; adds a row to ADR-285 §3).

### 5. Fractions, and what the index holds (corrects ADR-285 §4 and §5)

- **No body with a fraction can be accepted, and a landed owner refuses it first.** Staging seals the content as plain JSON with
  `engine.codec`, which takes no binary float (`reject_binary_float`). The exact number that the codec does take is not plain JSON to
  the one schema validator. So coordinates such as `[-79.38, 43.65]` and a native `12.5` never reach this act; `semantic_digest` would
  refuse them too (`assertion_not_exact`). ADR-285 §5 promised them an exact body. Whole coordinates work. D-DATA02D-7.
- Identifier literals are `native_only` too, although `identifier_value` exists.
- Negative zero is `native_only`: `numeric` has no negative zero.
- A native value is not compared with the predicate's value kind. No contract relates a source's own kind to it, and the pinned
  journey needs the difference. ADR-285 §4 claimed the comparison for every value; it holds for literals, geometry and objects.
- A literal of kind `entity` is always refused `value_kind_differs`: no predicate value kind names it.
- An extent that the index does not hold has a true reason: a bound is known, or the extent is stated in a way the index has no columns for.

### 6. What three columns hold (adds to ADR-285 §4)

| column | value |
|---|---|
| `projection_receipt_ref` | `unissued:assertion-index/1`: no receipt was issued. ADR-285 stored the commit's receipt there. Canonical §10.2: "Projection receipts state which operators preserve full body meaning", and the commit receipt states none (D-DATA02D-8) |
| `lineage_ref`, `validator_digest` | the change's lineage manifest and the digest of the change validator |
| `temporal_role` | the registered predicate's |

`assertion_dependency` is not written. 08 §4.3 lists it under "Canonical writer TX-A", but its table is in RES04A's packet and not in this
ticket's (D-DATA02D-10).

### 7. The act and its first step

- `commit_change` refuses a `first` that ended its transaction (`transaction_left`), by comparing the transaction's start and isolation
  before and after. What such a function committed itself stands. A changed tenant setting or a write to the kernel's own rows is not
  detected, and the docstring says so.
- Repeated references to one activation are judged once.
- The handler must be `AssertionEligibility` itself; a subclass is refused.
- An observation cited with a version or digest is unknown: `StoredEvidence` has nothing stored to compare them with.
- A replay under other identities is `accepted_identities_differ` (a conflict), no longer `accepted_rows_differ`.

### 8. Who names an accepted assertion (corrects ADR-285 §2)

There is a text. 08 §4: "IDs are opaque random identifiers minted once within the staged effect, never reused or derived from
names/addresses/tenant payloads". It speaks of all durable objects, and the same section says that assertions keep exact IDs and
versions, so it covers them. Hence the stager mints the ID, once, at random. This act takes it from its caller and derives nothing; a
test pins that. In the D203 journey a correction keeps its ID and moves to version `2`. No text states the version rule in words.

A stated ID that another tenant holds is refused `identifier_conflict`. So a tenant who guesses an ID learns that it is in use, and one who
takes an ID first blocks it for others. Random IDs make both impractical, but nothing here can tell a random ID. This must be
settled before any tenant can call the act (D-DATA02D-1).

### 9. Evidence (corrects ADR-285 §9)

"Every guard has a test" was false. Reads, rows and the act's own guards now have offline tests over scripted rows. They show what is
asked and decided, not that PostgreSQL agrees. The proposal of every database test is decoded, assembled and judged offline
(`test_change_cases.py`), so an ill-formed case fails before it reaches a server. The run ledger lists the mutants, by where they ran.

## Consequences

- A `store` use needs a recorded retention version, so no semantic change passes the gate in production until D-DATA02D-5 is closed.
- Reading a group costs one more read of its content, within the same limits. Content that is no longer kept makes the group unreadable
  through `read_accepted`; `read_accepted_assertion` still answers.
- An index row changed by hand makes its assertion unreadable instead of wrong.

## Alternatives considered

- **Look the effect up before the check.** Rejected: D-SEM04E-3 asks for the check first, and the lookup would lock before it.
- **Give a refusal after a lost answer another code.** Rejected: callers handle the check's codes, and the reason is the same.
- **Take the retention version from the binding.** Rejected: the binding is what is being judged.
- **Compute the lost retention evidence from the group's commit.** Rejected: no stored row keeps that digest.

## Revisit trigger

RES04C (166), DATA03A (161), RES04A (157) or SEM04A (168) landing; staging that keeps exact numbers.
