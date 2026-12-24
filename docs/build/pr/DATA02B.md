PR-Identity: DATA02B

# DATA02B — native handle registration and explicit legacy attachment (ARCH-C09 read)

Implements docs/tickets/129_DATA02B__native-handle-registration-and-explicit-legacy-attachment.md
(chain row 129), including the 2026-12-23T23:15:59Z dispatch note. Decisions: ADR-166 (the
`native_handle_registration` subtype and explicit legacy attachment), ADR-167 (the ARCH-C09 read
owner and the source-record drawer).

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

## Kernel (engine.canonical_commits) symbols consumed

`accept_change`, `decode_proposal`, `SubtypeValidators.with_validator`, `CurrentGates`,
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
composed layers), -7 (dedicated ARCH-C09 panels), -8 (registration through the command protocol);
notes on D-DATA02A-1/-2/-4/-5, D-ADMIN01A2-2, D-FUND06-4, D-FUND05-1, D-DISC03A-5, D-OPS03-10,
D-AMEND01-2, D-OPS02-1, D-DATA00F1-1..6.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
