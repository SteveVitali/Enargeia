PR-Identity: DATA02B

# DATA02B — native handle registration and explicit legacy attachment (ARCH-C09 read)

Implements docs/tickets/129_DATA02B__native-handle-registration-and-explicit-legacy-attachment.md
(chain row 129), including the 2026-12-23T23:15:59Z dispatch note. Decisions: ADR-166 (the
`native_handle_registration` subtype and explicit legacy attachment), ADR-167 (the ARCH-C09 read
owner and the source-record drawer), ADR-168 (repair round 1: the kernel's writes phase, one
identity per observation, tenant-bounded attachments; amends ADR-166/167 by reference).

Requirements (contributor only; no additional sole requirement ownership):

- **Original slice DATA02** — contributor: native identity registration before semantic execution;
  the full A-stateful composed acceptance is DATA08's.
- **REQ-P2-ARCH-0001** — consumer only
- **REQ-P2-RES-0001** — consumer only
- **REQ-P2-RES-0005** — consumer only
- **REQ-P2-RES-0010** — consumer only

Acceptance layers: AC1 engineered; AC2 fixture-verified (all twelve listed cases implemented; the
plan, seed and attachment definitions checked by the one validator over an extended registry,
D-DATA02B-2); AC3 staging-verified layer as the mounted fixture run only (direct HTTP and keyboard
headless Chromium against a real PostgreSQL row-security installation with fixture providers;
D-DATA02B-6); AC4 fixture-verified (staging leg D-DATA02B-6); AC5 engineered. Synthetic fixture
success supplies no actual J01, independent truth, cost, public or commercial claim.

## What changes

- `engine/native_handles/` (layer `native_handles -> canonical_commits, schemas, codec`): the
  closed plan decoder and the final `SourceRecordHandleV2`, `NativeHandleAttachment` and C202
  subject binding (`documents`), reads of the sole occurrence registry and accepted V2 batch
  members (`registry`), `NativeRegistrationValidator` installed through the kernel's one
  subtype-validator registry (`validator`), `accept_registration` / `register_native_handles`
  (the kernel's TX-A plus the handle rows at the actual commits in one transaction;
  `registration`) and the tenant's handle views (`reads`).
- `engine/workbench/native_handles/` and `views/native_handles.py`: `e201_native_handle_read`
  (`GET /v1/engine/source-records/{id}`, purpose `native handles`); runtime, dispatch, routes,
  shell purpose attribute; typed 503 in the shipped runtime.
- `frontend/src/knowledge/source-records-panel.tsx`: the knowledge module's source-record drawer (a
  `RecordPanel` configuration); `RecordPanel` omits its command fieldset without commands. Shell
  transfer 153,197 of 153,600 compressed bytes.
- Dependency-rules table, module map, Django-free list and architecture guide gain the layer.
- No pinned SQL, fixture, digest, grant, role or policy changes; no new schema object.

## Repair round 1 (ADR-168)

- `register_native_handles` is the kernel's `commit_change(..., then=)` and `accept_registration`
  its `accept_change(..., then=)` (ADR-165): the copied retry loop is deleted, so retries,
  `serialization_exhausted`, `connection_busy`, `commit_refused` and `CommitOutcomeUnknown` are the
  kernel's (review MAJOR F1, audit F1, K1).
- `install_validator` installs the validator with `exclusive={"native_handle_registration"}` (K2,
  review F5, audit F5); attachments are recorded with `store_artifact`, producer `native handles`,
  `producer_ref` the validator's `VersionRef` (K3, review F4).
- One native identity per accepted observation: `observation_repeated` within a plan,
  `observation_registered` across plans (audit F2).
- A second tenant may attach its own observation to the shared handle; `read_handle` lists only
  the reader's attachments (audit F3, review F3; D-DISC01B-10, D-OPS03-10 cited).
- Only the unique tuple is `tuple_collision`; the id is `handle_id_collision`; held storage ids and
  attachment identities are `handle_storage_held` / `attachment_identity_held` (audit F4, review F7).
- Observations are read only in readable scopes (audit F6); a replay keeps plan order (audit F7,
  review F6); two legacy intake adapters are `legacy_adapter_ambiguous` (audit F9).
- Tests for every rule the review's mutants found unprotected (review F2, F8).

## Kernel (engine.canonical_commits) symbols consumed

`accept_change` and `commit_change` (with `then=`), `SubtypeWrites`, `store_artifact`, `resolve`,
`decode_proposal`, `SubtypeValidators.with_validator` (with `exclusive=`), `CurrentGates`,
`Acceptance` (`receipt`, `members`, `replayed`), `CommitOutcomeUnknown`, `CommitRefusal`,
`Allocation`, `HeadChange`, `PendingChange` (`proposal`, `references[*].body/.ref`, `heads`),
`ValidatedChange`, `ValidatorIdentity`, `allocation_key`, `read_group`; `ChangeProposal`
(`fingerprint`, `effect()`, `participants[*].scope_id/.bindings`, `owning_scopes`,
`read_scopes`). Tests also use `resolve`, `HeadState`, `stored_frontier` and DATA02A's test support.

## Evidence

See docs/build/runs/DATA02B.md (commands, test counts, mutants, gap table).

## Deferrals

D-DATA02B-1 (kernel post-assignment subtype phase), -2 (plan/attachment schemas not registered),
-3 (native batches from DISC03C), -4 (grants, F-018), -5 (readings to confirm), -6 (staging and
composed layers), -7 (dedicated ARCH-C09 panels), -8 (registration through the command protocol),
-9 (artifact-kind ownership in the kernel store, round 1); D-DATA02B-1's kernel half delivered by
ADR-165 (the in-TX-A `apply` phase stays DATA02C's); round-1 notes on D-DATA02B-1/-2..8,
D-DISC01B-10, D-OPS03-10;
notes on D-DATA02A-1/-2/-4/-5, D-ADMIN01A2-2, D-FUND06-4, D-FUND05-1, D-DISC03A-5, D-OPS03-10,
D-AMEND01-2, D-OPS02-1, D-DATA00F1-1..6.

## Coordinator verification

- **Coordinator mutants** (each on a `git archive` copy, `engine.__file__` checked inside it): round 1
  (8a22d744): 7 of 7 killed; the unmutated control passed.
- **Independent review: CHANGES REQUIRED.** MAJOR F1: a copied `commit_change` retry loop that had already
  drifted (a definite COMMIT refusal reported as unknown); minors F2-F9 and 11 surviving mutants.
- **Adversarial audit:** one observation registrable under several identities; another tenant's attachment
  listed with a hint; every unique violation reported as a tuple collision; a second validator could run the
  subtype; replay order.
- **Repair round 1 (ADR-168)** closed them: registration runs through the kernel (`commit_change(then=)`,
  `accept_change(then=)`), the subtype is reserved, attachments go through `store_artifact` with provenance,
  one identity per observation, tenant-bounded reads, typed refusals.
- **Focused re-review: READY WITH MINORS.** Its mutants: 18 of 21 killed (two equivalent; the observation
  row lock is killed only by a two-connection race probe). New minors: M1 the deferred grant list lacks the
  UPDATE privilege the row locks need (note on D-DATA02B-4); M2 no race test and the lock's wording is wrong
  under SERIALIZABLE, M3 `accept_registration` does not refuse a non-SERIALIZABLE caller (new D-DATA02B-10,
  owned by DISC03C, its first composer); N1-N3 (notes on D-DATA02B-5).
- **CI:**
  - 51476322252 on b35b8f64: success.
  - 51509309324 on 676bfba1: failed twice, both on PostgreSQL shared memory late in the suite (`/dev/shm`
    64 MB; 8007-8008 passed, 3-4 setup errors), F-053. ADR-169 gives the CI service and the local harness a
    1 GB `/dev/shm`; no test, setting or selection changed. The run on this head is recorded in the ledger.
- **Ready for the operator** once that run passes. Held for you: D-DATA02B-1..10, D-DATA02A-1/-10 and the
  MINOR-2 liveness reading (before DATA02F/DATA08), the readings D-DATA02B-5 and -9, F-018/D-OPS02-1 (grants)
  and F-051.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
