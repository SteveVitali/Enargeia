# ADR-139: DISC01A repair round 1: tenant-owned catalog records, frozen history and checked review decisions

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01A (122) repair round 1, branch `disc01a-fix1` from 4880c510
- **Requirement ids:** REQ-P2-DISC-0001 (engineered and fixture-verified layers only; the
  staging-verified and later legs stay at their gates, D-DISC01A-2, D-DISC01A-7)
- **Spec:** docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md (AC1-AC3,
  AC-UI); packet `docs/build/planning/v09/packets/DISC01A/` (C201 §4 `SourceGroup`, 06 §UI04);
  E201-capabilities SEM-C02/SEM-C04 (module `meaning`); ADR-124 §6; ADR-133 §5 with D-OPS03-10
- **Amends:** ADR-136 §§4, 5, 6, 8; ADR-137 §§1, 3, 5, 6; ADR-138 §§1-4 as stated below

## Context

The independent review (READY WITH MINORS: 7 minors, 4 nits) and the adversarial audit (MAJOR-1,
4 minors, 3 nits) of abec246d..4880c510 found: any tenant's grant could revise, retire, re-freeze
or resolve another tenant's catalog records and groups, and read their provenance and group ids
(audit MAJOR-1); lifecycle-event basis dicts aliased stored history (both); `producer_id` was one
stable value across every tenant (audit m2); a member resolver ran under the catalog's
non-reentrant lock, so one that reads the catalog back deadlocked (review m3); the review book
recorded whatever ArtifactRefs a target answered, unchecked (review m4); the shared layer neither
told a target the role of a cited item nor limited a reviewer to one decision per candidate
version, and `decisions` was not tenant-filtered (audit m4); the review panel was mounted in the
`evaluation` module and the catalog panel invented the native-identity epoch (review m5, m6);
group members are catalog objects where C201 §4 says member stream versions (review m1); and three
deferral gaps (review m7, audit m3). Each finding was verified before repair: the audit's probes
reproduce on 4880c510, and every repair has a test that fails on a copy of 4880c510 and a removal
mutant that the test kills. ADR-136..138 are pushed, so they are corrected here.

## Decision

1. **A record belongs to the tenant that created it (corrects ADR-136 §8, ADR-137 §1; audit
   MAJOR-1).** `SourceCatalog` records keep `tenant_id` (`RecordState.tenant_id`); every write
   takes `tenant_id=` (keyword-only, required: a caller always says whose act it is). A change
   (`revise_object`, `retire_object`, `revise_group`, `resolve_group`, `retire_group`) is accepted
   only when the caller's tenant equals the record's: a tenant caller on a shared (tenantless)
   record is refused `forbidden`/`platform_scope_required`, any other mismatch
   `forbidden`/`record_of_another_tenant`, before any change and before the head or retirement is
   checked (so a forbidden caller learns nothing about the head). `tenant_id=None` is the
   platform scope: the library's process owner may create and change shared records only. This
   follows ADR-133 §5: E201's grant scope always names one tenant and nothing in C201/E201 defines
   who may act for every tenant, so through the routes a shared record is never changed (403) and
   an invocation with no tenant is refused 403 `platform_scope_required` before the catalog is
   reached. D-OPS03-10 now also owes the catalog's platform-scope rule.
   *Visibility.* A catalog object describes a shared institutional source and stays readable by
   every tenant of the realm (I02 distinctness needs one inventory). A source group is a
   tenant's control selection (a purpose over chosen members): it is read only by its own tenant
   (or by every tenant when shared). Another tenant's group is absent: lists omit it, its item and
   history reads are 404, `target_head` has no head for it (precondition 404) and the handler
   refuses it 404 `source_group_absent` behind admission. The brief asked for 403 on groups; 404 is
   stricter and is the ADR-133 §5 rule for a run the caller may not see (it does not confirm that
   the id exists). For catalog objects another tenant gets 403 (the object is visible).
   *Disclosure.* To a reader outside the record's tenant (including every reader of a shared
   record) the document withholds `envelope.input_refs`, `metadata_observation_refs`,
   `authority_scope_claims` and each native identity's `evidence_refs` (empty lists), the state is
   `partial` with the omission `provenance_withheld`, every history entry's `evidence_refs` is
   empty, both change actions are `blocked` with the refusal reason, and dependents name only
   records the reader may read (another tenant's groups are never named). Names, native
   namespace/epoch/literal, parents, readiness and the exact `ref` stay: they are the shared
   description. The withheld document no longer hashes to its `ref` digest; a client never
   recomputes a digest (ADR-137 §3), and the owner's own tenant reads the stored bytes.
2. **History is frozen on record (corrects ADR-136 §5; review m2, audit m1).** `Event.basis` is
   stored through `_freeze` (read-only mappings and tuples at every depth), for retirements and
   member resolutions alike; changing the caller's dicts afterwards changes nothing and a read
   snapshot's basis cannot be assigned to.
3. **The producer is scoped to the record's tenant (corrects ADR-136 §4; audit m2).** The recorded
   `producer_id` is `producer-` + HMAC(catalog key, engine-cjson `[record tenant, realm, actor]`),
   so one principal's records in two tenants never share it. A reader outside the record's tenant
   sees instead a pseudonym under the owner's process-local key scoped to the reader's tenant and
   realm (`PRODUCER_PURPOSE`), as ADR-124 §6 does for history actors: stable for that reader's
   tenant (it may pair it with the history pseudonym it already sees, which ADR-124 allows within
   one tenant) and different in every other tenant. The audit probe that reads the same producer
   on two of A's records from tenant B still passes by design: it is B's own stable pseudonym, not
   a cross-tenant link.
4. **Resolvers never run under the catalog's lock (review m3).** `_external_states` copies the
   registered resolvers under the lock, releases it and then calls each resolver; `create_group`
   and `revise_group` do this before taking the lock; `member_state` takes the lock only for an
   object member. `resolve_group` reads the head's members under the lock, calls the resolvers
   outside it, then takes the lock again and checks the head again: a change in the meantime is
   `target_not_head` (409) and nothing is appended. A resolver's answer is its owner's state as of
   its call; the catalog's lock never covered another owner's state, so nothing is lost. A
   non-string answer reads `absent`.
5. **The review book checks what it records (corrects ADR-138 §3; review m4).** Before appending,
   the book checks that the target's subject `ArtifactRef` names exactly the current candidate
   (kind, id, version, digest) and that each evidence `ArtifactRef` names exactly the cited item;
   otherwise `unavailable`/`review_target_invalid` (503: the kind's owner answered wrongly, the
   reviewer cannot fix it). It then validates the complete decision through the one schema
   validator (`engine.schemas.schema_validator()`, C202 `/$defs/SemanticReviewDecision`, pinned
   URI, version and digest): closed members, the digest pattern, non-empty strings and plain JSON
   are the schema's, so no second validator exists; a failure is `unavailable`/
   `decision_schema_invalid` and nothing is recorded. This adds the edge `review_decisions ->
   schemas` (dependency table, module map, architecture.md); `engine.review_decisions` is
   therefore checkout-only, like its only production caller, the workbench.
6. **Roles, one decision per reviewer and version, tenant reads (corrects ADR-138 §§1, 2; audit
   m4).** `ReviewTarget.evidence(realm, tenant_id, cited, role)` receives the role the item was
   cited in (`EVIDENCE_ROLES`: `rubric`, `readout`, `impact`), so a kind refuses a rubric cited
   as a readout. A reviewer records at most one decision per exact candidate version in a realm
   and tenant: a second is `conflict`/`decision_already_recorded` (409), checked under the book's
   lock. A changed mind needs a new candidate version (the decision binds the exact version it
   reviewed, ADR-138 §5); the shared protocol's idempotency still replays the same command.
   `ReviewDecisionBook.decisions(realm, tenant_id)` returns only that tenant's decisions.
7. **Views (corrects ADR-137 §6, ADR-138 §4; review m5, m6).** `ReviewDecisionPanel` mounts in the
   `meaning` module, where E201 places `sem_review_decisions_create` (SEM-C02, SEM-C04); the
   `evaluation` module no longer builds a command client. The catalog panel asks for the native
   identifier's epoch as the source states it and sends a native identity only when namespace,
   epoch and literal are all entered (a partial identity disables the command).
8. **Group members (records review m1).** Group members are the seven catalog-object kinds, which
   the catalog resolves, rather than the C201 §4 "explicit member stream versions"; streams are
   refused (`member_kind_unavailable`) until DISC03A registers a resolver. This is a deviation from
   C201 §4 that ADR-136 §6 did not call one. The 06 §UI04 preview's per-member admission and cost
   are not shown (only catalog currency). D-DISC01A-9 owes the stream members (DISC03A), the
   per-member admission (DISC01B) and cost (DISC03B) legs, and REC.2's ruling on whether
   object-kind members remain once stream members exist; recorded manifests are never rewritten.
9. **Nits.** The reviewer-grant reference names the command's permission as the capability catalog
   states it (`review_permission()`, no literal). A parent cycle is detected through every
   recorded version of each ancestor, not only heads (the audit's P@2→X@1 case). The review-route
   tests live in `tests/engine/workbench/review_decisions/` (fixture `review_world`). Not changed:
   targets stay keyed by kind (a same-named kind of another schema is a different owner's
   registration and is refused as `candidate_changed`, 409; keying by schema URI needs the E201
   `Ref` schema in every target's answer, deferred to the first real kind, D-DISC01A-3); a "read"
   permission (`c201_ui04_7`) appends a group version, as E201 states; `same_source` rebuilds its
   index per evaluation (in process, D-OPS03-9's durable owner indexes it); the LEDGER DISC01A
   entry is the coordinator's.

## Consequences

A tenant can no longer change or retire records another tenant relies on, and reads no other
tenant's provenance or groups; a shared record cannot be changed through the workbench until the
operator defines a platform scope (D-OPS03-10). In-process consumers can no longer change history.
A stream resolver may read the catalog. Every recorded review decision is a schema-valid C202
document naming exactly what was checked. Changed existing tests (call sites only; no assertion
weakened): the library tests pass `tenant_id=`; the review tests read `decisions(realm, tenant)`;
the review-route tests moved directory and read both signed-in tenants' decisions; the browser
spec drives the review form at `/workbench/meaning`.

## Alternatives considered

- *Refuse every change from a tenant grant (shared records only):* also closes MAJOR-1, but makes
  the catalog unusable through the workbench until a platform scope exists; the creator-tenant rule
  keeps tenants productive and shared records closed.
- *A default `tenant_id=None`:* fewer call-site edits, but an omitted argument would silently act
  platform-wide; refused.
- *Blank `producer_id` for other readers:* the C201 `Id` must be non-empty; a reader-scoped
  pseudonym keeps the document shape.
- *An RLock:* a re-entrant lock would let a resolver read the catalog in the same thread but still
  deadlock a resolver that waits on another thread, and would let a resolver observe a half-made
  change; calling resolvers outside the lock is simpler and safe.
- *Validate in the workbench owner:* keeps the library wheel-owned but leaves in-process callers
  able to record non-conforming decisions; the brief asks for the one validator before recording.

## Revisit trigger

A platform-scope authority (D-OPS03-10), the durable catalog or review stores (D-DISC01A-1, -3),
stream members (D-DISC01A-9), or the first registered review kind.
