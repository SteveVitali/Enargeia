# ADR-164: DATA02A repair round 1 — exact read scopes, one savepoint and the transaction's own reads

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DATA02A (128), repair round 1, branch `data02a-fix1` from 2909fe1b
- **Requirement ids:** contributor only (as ADR-162); no requirement disposition changes
- **Spec:** D201 §4.5 ("read scopes carry their own current read policy, not fake mutation jobs";
  "Return inconsistent_vector with permitted diagnostics"; "Every ContentManifest effect, across the
  entire sealed partition union, has exactly one allocation"; "inline or sealed allocation partitions
  are fully checked against the complete content union"), D201 `CanonicalChangeEffect`,
  `ChangeAttempt`, `EffectAllocationManifest`, `AllocationPartition`, x-semantic-rules/30; ADR-126 (a
  NUL is 400); amends ADR-162 §§2-10 and ADR-163 §3 by reference (both pushed and immutable)

## Context

The adversarial audit of PR #73 found that an input-vector cut of a scope the change neither owns nor
reads was consumed with no lock, current-control, barrier, tenant or binding check, its frontier merged
into the new member and the receipt, and its requirements (and so another scope's high-water mark)
disclosed in the refusal (F1, high). It also found read bindings judged with no scope and no epoch (F2),
refusals raised after the first write inside the caller's transaction (F3), an allocation check that
depended on the stored manifest's shape (F4), a validator able to rewrite what the transaction then
checked and stored (F5), references resolved in any scope (F6), and six low items (F7-F12). The
independent review found the same minors, NITs 1-5 and ten untested branches. CI failed
`test_nothing_in_production_mounts_or_imports_the_kernel`: TX-A imports the execution kernel and was
not one of the named bridges. DATA02B is building the first subtype validator on this kernel, so the
validator interface must stay as stable as the fixes allow.

## Decision

1. **The input vector names exactly the owning and read scopes** (audit F1). `decode_proposal` refuses
   a vector whose scope set is not `owning ∪ read` (`input_vector_scope`, pointer `/effect/input_vector`),
   before any lock. D201 supports this reading over "treat every extra cut as a read scope": the effect
   fixes its owning and read scopes and its exact input vector together, read scopes are what carry the
   read policy (§4.5), and the vector check requires every required frontier scope to be present, so a
   cut whose frontier needs another scope makes that scope a declared read scope, locked and checked
   like any other. Consequently no cut is consumed, and no frontier merged, from a scope the change was
   not checked to read. The **permitted diagnostics** of `inconsistent_knowledge_vector` are the missing
   or future cuts in the change's own owning and read scopes (each already locked, current and read
   under its own binding before the vector is checked); a requirement in any other scope is named only
   by the pointer `/effect/read_scope_ids`, never by its scope ID or sequence. ADR-163 §3's "never data
   it cannot see" holds after this repair, not before it. The owner names each cut at its own entry,
   `/input/effect/input_vector/<index>/sequence` (a JSON pointer into the submitted array; review
   NIT-4), code `requires:<n>`. A member's frontier still merges its owning scope's previous local
   prefix, as D201 requires; that prefix is history of a scope the change owns and has locked.
2. **Each read scope's own read policy** (audit F2, review MINOR-4). `PolicyBinding` names no scope, so a
   read binding stands for the read scopes whose stored policy epoch equals its
   `current_policy_epoch_at_gate`. A read binding at no read scope's epoch is `policy_epoch_changed`
   (stale); a read scope with no read binding at its epoch is `policy_epoch_changed` naming that scope;
   every read binding is judged by the `UseGate` once for each read scope it stands for, with that
   scope (`scope_id` is never `None` now; the `UseGate` protocol says `str`). Read scopes include owning
   scopes that are also read (the D201 fixture reads A and B with one read binding at epoch 3: it is
   judged for A and for B). A read binding without any read scope is `read_binding_scope` (invalid).
3. **One savepoint** (audit F3, review MINOR-1). After the re-decoding and the dispatch (neither runs a
   statement), `accept_change` runs everything under one savepoint of the caller's transaction
   (`conn.transaction()` inside an open transaction). A refusal (or any exception) at any step, before
   or after the first write, including the validator's own writes, leaves the caller's transaction as
   it was and usable; the "before any write" docstrings now say that. A derived identity already held
   by another row (a unique violation on any write) is the typed `identifier_conflict` (conflict, 409),
   never a raw database error mapped to 503. A new head whose row appeared concurrently is
   `stale_head` (`ON CONFLICT DO NOTHING` and a row count).
4. **The transaction reads the stored allocation itself, whatever its shape** (audit F4, review
   MINOR-2). The allocation reference must be an `EffectAllocationManifest` retained inline (a body held
   only in an object is `allocation_unavailable`, unavailable). An inline manifest must be exactly the
   closed D201 shape (`artifact`, `form`, a non-empty `allocations` of closed `EffectAllocation` rows,
   `complete: true`, its `artifact` the reference itself); a partitioned one exactly its closed shape,
   each partition an exact `AllocationPartition` resolved in a readable scope and retained inline, its
   closed body naming itself, its count and first/last keys equal to the manifest entry's and to its own
   rows, the partitions concatenated in order and `total_count` their length. The resulting list must
   equal the validator's allocation exactly. Any other body is `allocation_manifest`. This is the
   transaction's closed reading of the shape, not a schema-validity claim: the definition is still not
   registered (D-DATA00F1-2), and no second validator is built.
5. **The validator works on its own copies** (audit F5). `PendingChange.proposal` is a fresh decoding of
   the proposal's body and `PendingChange.references` a read-only mapping of deep copies of the resolved
   artifacts; the transaction keeps its own decoding and its own resolved bodies. The validator's result
   must be exactly a `ValidatedChange` whose `allocations` and `head_changes` are tuples of exact
   `Allocation`/`HeadChange` values with `str` members (else `validator_result`). After validation the
   transaction recomputes the proposal's `canonical-change/2` fingerprint (`fingerprint_mismatch` if it
   ever changed) before writing.
6. **References resolve only in the readable scopes** (audit F6). `artifacts.resolve(conn, ref, *,
   scopes)` takes the scopes it may search (required keyword); TX-A passes the owning and read scopes,
   which it has locked and checked for current control and barriers before any lookup, for every
   reference (content manifest, allocation, its partitions, impact, lineage, validator). An artifact in
   another scope is answered as unresolved, never as existing elsewhere. `group_dependencies` resolves
   the effect only in the group's member scopes and its lineage only in the effect's own owning and read
   scopes.
7. **The low items.**
   - *Forged proposals* (F7): `accept_change` re-decodes the proposal's own body (`proposal.redecode`) and
     refuses it unless the given value equals that decoding (`proposal_shape`); from then on it uses only
     its own decoding, so a `dataclasses.replace` value or a body changed after decoding is never used.
   - *Unambiguous derived identities* (F8, review MINOR-3): each component (group and scope ID) is
     escaped (`%` → `%25`, `-` → `%2D`, `:` → `%3A`) before joining, so `X`+`A-B` and `X-A`+`B` no
     longer collide; an ID without those characters is unchanged (`outbox-G2-A`, `G2:A`, the D201 trace's
     change sets). `identifier_too_long` bounds every escaped member identity (512 octets), and the owner
     still bounds `receipt:<group>` to an E201 `Ref` (256).
   - *Group conflicts* (F9): the group-ID check runs after every current gate and only among the acting
     tenant's groups (by the root job's tenant); another tenant's group is never looked up, so its ID is
     refused only by the write itself as `identifier_conflict`, after every gate. The global ID namespace
     still tells a fully authorized caller that an ID is taken.
   - *Gate failures* (F10): a `UseGate` raising anything other than `TimeoutError`/`ConnectionError`
     (those stay `current_use_unknown`) is `current_use_failed` (unavailable): a typed refusal with
     nothing written, so the command's key is released rather than its outcome marked unknown.
   - *NUL* (F11): a string or member name holding a NUL anywhere in the proposal is `nul_character` with
     its pointers (400 `invalid_request`, as ADR-126); a read's cursor or filter holding one is 400 before
     any database call (a path segment holding one never matches a route: 404).
   - *Definite COMMIT errors* (review NIT-1): a COMMIT error the server answered with a SQLSTATE on a live
     connection that is not an operational error (a deferred constraint) rolled the transaction back:
     `commit_refused` (unavailable; the route's 503 `dependency_unavailable`, key released). Every other
     COMMIT error stays `CommitOutcomeUnknown`.
   - *Participant job binding* (F12, review NIT-3) is not decided here: binding each participant job to
     its planned effect (`EffectAuthority.effect_key`/`logical_fingerprint`) would forbid one job
     committing several changes and couple job planning to commit identities, and D201 is silent; it is
     recorded beside D-DATA02A-1 as D-DATA02A-10 for the same operator decision.
   - *List paging* (review NIT-2) is recorded, not changed (D-DATA02A-11): pages are keyed on
     `accepted_at` (the in-transaction clock), so a reader paging across fresh snapshots can miss a group
     that commits later with an earlier `accepted_at`; no commit-order column is installed.
8. **The canonical transaction is a named kernel bridge** (CI). `tests/engine/execution/
   test_disabled_kernel.py` names `engine/canonical_commits/acceptance.py` by file beside the discovery
   and acquisition bridges (D-DISC02-8 (e)): it reads each participant job and the root ledger and runs
   `require_effect_authority` inside its own transaction, and registers, claims or schedules nothing; no
   other module of the package may import the kernel, and `Runtime.commits` is `None`. The rest of the
   test is unchanged.

## Consequences

- Interface changes a subtype owner (DATA02B first) sees: the `SubtypeValidator.validate(conn, change)`
  signature is unchanged; `change.proposal` is now the validator's own decoding and
  `change.references` read-only deep copies, every one stored in an owning or read scope; the result is
  checked for exact types; the allocation is compared with the stored manifest whatever its form, so a
  validator need not (and cannot) vouch for it; a partitioned allocation is now accepted when its
  partitions are staged inline as `AllocationPartition` artifacts in a readable scope. A proposal's
  input vector must name exactly its owning and read scopes, its referenced artifacts must be staged in
  those scopes, read bindings must be at their read scopes' epochs, and its text must hold no NUL.
  `accept_change`/`commit_change` keep their signatures; `accept_change` now runs under a savepoint and
  returns new refusal codes (`read_binding_scope`, `current_use_failed`, `identifier_conflict`,
  `allocation_unavailable`, `nul_character`, `commit_refused`). `artifacts.resolve` requires
  `scopes=`. `ChangeProposal` gains `readable_scopes`, `change_set_id`, `outbox_id` and `commit_id`;
  member identities of IDs holding `%`, `-` or `:` change (escaped).
- A refusal never leaves partial rows for a library caller that commits after catching it.
- One more schema validation per acceptance (the re-decoding) and one per validator call (its copy).
- Two observable test changes are corrections, listed in the run ledger: example 23's read binding is
  judged in scopes A and B (no longer with no scope), and a content manifest in a scope the change does
  not read is `reference_unresolved` (no longer `manifest_scope`).

## Alternatives considered

- **Treat every extra vector cut as a read scope.** Rejected: it would infer a read authority the effect
  never declared and could not carry a read binding for; the vector and the declared scopes would no
  longer describe the same read.
- **Refuse every non-inline allocation, including a partitioned one.** Rejected: D201 requires sealed
  partitions to be "fully checked"; resolving and comparing them is that check.
- **A private seal on `ChangeProposal`** (as `Qualification`). Rejected for the re-decoding, which needs no
  construction permit, also catches a body changed in place after decoding, and leaves the transaction
  with an object nobody else holds.
- **Move every late refusal before the first write.** Rejected as the only fix: the validator may write,
  and a unique violation is only known at the write; the savepoint covers both.

## Revisit trigger

The operator's decisions on D-DATA02A-1/-10 (participants), the registration of D201
`EffectAllocationManifest`/`AllocationPartition` in the schema registry (D-DATA00F1-2: the closed reading
becomes a validation), a commit-order column for paging (D-DATA02A-11), or a D201 revision that lets a
read binding name its scope.
