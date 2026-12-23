# ADR-162: The single canonical transaction, effect and frontier kernel

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DATA02A (128), branch `data02a-work` from 80fc1357
- **Requirement ids:** contributor only (original slice DATA02; consumer-only phase2 REQ-P2-ARCH-0001,
  REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); engineered and fixture-verified layers; the
  staging, composed, runtime and actual legs stay at their owners (D-DATA02A-1..9)
- **Spec:** docs/tickets/128_DATA02A__single-canonical-transaction-effect-and-frontier-kernel.md (AC1,
  AC2, AC4, AC5; the 2026-12-23T21:10:10Z dispatch note); packet `docs/build/planning/v09/packets/DATA02A/`
  (canonical §§10.2, 10.4, 11.1, 11.4; D201 §§4.5, 4.6, 5; D202 §7.5; D201 `CanonicalChangeProposal`,
  `CanonicalChangeEffect`, `ChangeAttempt`, `ParticipantAttempt`, `ExpectedHead`, `CommitGroupReceipt`,
  `KnowledgeVectorValidation`, `EffectAllocationManifest`, `LineageEdge`, x-semantic-rules 1, 8, 10, 16,
  23, 24, 30, 32, 33, 35, 36; D202 x_required_semantic_checks 21-28; the owned edges); ADR-079, ADR-106,
  ADR-107, ADR-125, ADR-132, ADR-133 §5, ADR-139 §1

## Context

D201 TX-A is the one transaction that accepts a canonical change: every owning scope's commit, change
set, accepted manifest, heads, cumulative dependency frontier and owed outbox, the immutable
`commit_group` with its members, the `operation_effect` reservation and outcome and the
`CommitGroupReceipt`, all in one PostgreSQL transaction, or none. Every table it writes is already
installed by the byte-pinned storage SQL (ADR-079); no writer function, policy or grant exists, and none
may be added silently (dispatch note; F-018, D-OPS02-1). The landed sole owners are the codec (the
`canonical-change/2`, `logical-artifact/1` and `knowledge-vector/1` profiles), the one schema registry and
validator (the D201 definitions are registered; `EffectAllocationManifest` is not, D-DATA00F1-2), the
execution kernel (jobs, fences, cancellation, the original root; its effect guard
`require_effect_authority`), and the current-control witness. Semantic and native bodies belong to the
subtype owners (DATA02B native handles, DATA02C/DATA02D content and semantic acceptance).

## Decision

1. **Package.** `engine.canonical_commits` (layer `canonical_commits -> execution, schemas, control,
   codec`): `refusals` (`CommitRefusal`: a stable code, a disposition invalid/conflict/stale/
   unavailable/absent/forbidden, the pointers and the missing cuts), `proposal`, `frontier`, `subtypes`,
   `artifacts`, `acceptance`, `inspection`. Library only and Django-free; it takes the caller's
   connection and grants nothing.
2. **Decoding before any lock.** `decode_proposal` validates the D201 `CanonicalChangeProposal` with the
   one validator (pinned D201 digest), recomputes `canonical-change/2` with the codec (an effect whose set
   members are not in canonical order is refused, never repaired) and compares the fingerprint, then
   checks exactly one participant per owning scope with distinct jobs in ascending scope order, unique
   expected heads inside the owning/read scopes with `version null <-> revision 0`, a cut of the input
   vector for every owning and read scope, and member identities within `engine_p2.id`. D201 schema
   example 21 (duplicate A, missing B) is refused here.
3. **One subtype-validator dispatch port.** `SubtypeValidators` is immutable; an owner installs one
   `SubtypeValidator` per validator `(kind, id)` (one current revision: a second version, digest or a
   reinstallation is refused). Dispatch is by the effect's exact `validator_version` (kind, id, version,
   digest); none installed is `subtype_unavailable` before any statement (never executed); an installed
   validator not declaring the manifest kind or requested operation is `subtype_unsupported`. A
   validator declares the F1 acts each participant must bind currently. It returns the complete
   allocation union and the head changes; the transaction then checks them itself (decision 7).
4. **Lock order.** Inside the caller's transaction: the owning scopes' control rows `FOR UPDATE` and the
   read-only scopes' `FOR SHARE`, ascending by scope; then, per participant in scope order, the kernel's
   `require_effect_authority` (cancellation, lease, job, root ledger); then the expected heads `FOR
   UPDATE` in key order. Each scope must be available, unbarriered and answered `available` for the
   acting tenant by its current-control witness. `commit_change` runs `accept_change` in its own
   SERIALIZABLE transaction and retries the whole transaction on a serialization failure or deadlock
   under the same immutable proposal (three attempts, then `serialization_exhausted`); a COMMIT that
   does not answer is `CommitOutcomeUnknown`.
5. **Current gates, every time.** The original root's root job must be the acting tenant's (another
   tenant's root is `budget_root_absent`). Each participant job is read as the tenant's job of exactly its
   scope (a borrowed job of another scope is `participant_job_missing`), under the effect's root and the
   named cancellation scope, and `require_effect_authority` must hold now; the participant's
   cancellation generation must be the current one. Each current-use binding must be at the scope's stored
   policy epoch (`policy_epoch_changed`), cover the subtype's required acts, and be permitted now by the
   `UseGate` seam (the use-policy owner's judgement; `None` unknown, `False` denied); read scopes need a
   read binding and every read binding is judged. With no gate connected every change is refused
   (`current_use_unavailable`); the generic transaction reads no F1 clock itself.
6. **Effect identity.** `(root, canonical_change, effect_key)` is looked up after the locks: another
   fingerprint is `effect_conflict` before any completed shortcut, and a group ID used by another effect is
   `group_conflict`. The same fingerprint already accepted returns the original receipt only after the
   current gates of decision 5, with no write: the old expected heads and input vector are not re-applied
   to a completed effect (D201 example 23, D202 R35). A new key is a new effect, checked in full (a replan
   naming an already accepted manifest is `manifest_accepted`).
7. **Acceptance checks.** The input vector must be coherent (decision 9). The five referenced artifacts
   (content manifest, allocation, impact, lineage, validator) resolve only by exact `(kind, id, version)`
   with the stored digest equal to the reference's; the content manifest must be placed in an owning scope
   and not yet accepted. The validator's allocation must be non-empty, each key the codec's exact
   `[category, identity]` string, unique in ascending byte order, owned by owning scopes, every owning
   scope allocated, and equal to the stored inline allocation manifest (a partitioned one: its total
   count). Every head change must be expected, once, in an owning scope.
8. **Writes, in one transaction.** One `commit_point` per owning scope (its sequence from the scope's
   `knowledge_high_water` row update; `effect_key` the participant key `<group>:<scope>`; acknowledgement
   `unknown` and visibility `unresolved`: an in-transaction time is not a visibility acknowledgement);
   the effect and the attempt as D201 logical artifacts (the body plus `artifact`, digest
   `logical-artifact/1`; ids `effect:<group>` and `attempt:<group>`, version 1, in the first owning scope);
   the `operation_effect` reservation whose subject is the effect artifact; one `pending` `publish` outbox
   per member (`outbox-<group>-<scope>`, deadline the root's approved-limits expiry); the
   `CommitGroupReceipt` (schema-validated, sealed as a logical artifact `receipt:<group>`); the
   `commit_group` and its members; the content manifest's `accepted_artifact` at its scope's new commit;
   one `change_set` per member (`<group>-<scope>`, the D201 trace's identities) holding the whole proposal;
   each member's frontier; the heads (inserted at revision 1, or moved by compare-and-set on the expected
   revision); and the `accepted` outcome naming the receipt.
9. **Frontiers.** A member's frontier is the per-scope maximum of its previous local prefix's frontier,
   every nonzero input cut's frontier (the cuts the change read), every co-group member cut and itself;
   it always requires itself, so an accepted commit has at least one `commit_requirement` row, and a
   commit point with none has no retained frontier: unavailable, never empty. A member after a prefix
   without a frontier is refused (`frontier_unavailable`). `check_vector`/`validate_vector` validate a
   requested vector: canonical order (refused otherwise), known scopes, nonzero cuts that exist (past the
   high-water mark: future, inconsistent; gone or frontier-less: unavailable), zero as the empty prefix,
   and every requirement met; a future dependency (R33) and a torn group (R34, since each member requires
   every co-member) are inconsistent with the missing cut named. Nothing is advanced or filled.
10. **Reads.** `inspection` answers one tenant's groups: a group is visible only when every member job is
    that tenant's (another tenant's, or one spanning tenants, is absent to everyone); its dependencies
    are the edges of its accepted lineage manifest's stored body, or unknown when that body is not
    retained here.
11. **Schema revision.** The transaction requires the D201 contract schema revision row in
    `engine_p2.schema_revision` with the pinned D201 digest and never registers one (no writer exists:
    D-DATA02A-3); tests insert it as the installation would.

## Consequences

- The commit action is usable only when a subtype owner installs its validator, a current-use gate is
  connected and the witness answers; the shipped runtime has none, so every change is refused. Fixture
  tests use an explicit trusted-handler validator and a fixture use gate (the owned edge's promise).
- The kernel admits no child job outside its parent's scope or cancellation scope (ADR-107), so a
  multi-owner group's participants (one job per owning scope under one root, distinct cancellation scopes,
  as the D201 fixtures declare) cannot be produced through the kernel today. The two-scope tests register
  `job-B` through the kernel as a root of scope B and rebind its root as the installation owner; a
  single-owner group runs on kernel-registered jobs only. D-DATA02A-1 holds the decision.
- No grant, role or policy is added (F-018): tests act as the throwaway installation owner.
- The receipt's effect and attempt references are the writer's own logical artifacts; their ids differ
  from the D201 registry's authored `effect-AB`/`attempt-AB`, so the digests differ while the shape,
  members, vectors and frontier equal the registry's G2 receipt.
- KnowledgeVectorValidation records are not built here: `group_membership_digest` has no registered
  subject for a vector spanning other than one group (the fixture uses the single group receipt's digest)
  and release/query own their records (D-DATA02A-6). Canonical replan supersession has no field in
  `CanonicalChangeEffect` (D-DATA02A-7). Staging bundles are their stagers' (D-FUND06-4 note).

## Alternatives considered

- **Admit cross-scope children in the kernel.** Rejected here: it changes ADR-107's tenant and
  cancellation rule, the OPS02 owner's decision, not this ticket's.
- **Reserve the effect in a prior transaction.** Rejected: the storage SQL's own comment requires every
  group, member, commit, effect, head, frontier and outbox write in one transaction; an orphan reservation
  would need its own reconciliation.
- **Judge F1 evaluations generically (result, clocks).** Rejected: the one evaluator owns use judgement;
  a generic clock check would be a second evaluator and could not tell a currently re-evaluated permit.
- **Register the D201 schema revision in TX-A.** Rejected: registering schemas is an installation act.

## Revisit trigger

The operator's decision on D-DATA02A-1 (cross-scope participants), the first subtype owner installing a
validator and a use gate (DATA02B/DATA02C), the F-018 grant decision, or DATA03B's vector-validation
records.
