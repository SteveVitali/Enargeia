# ADR-238: Milestone protocols authored behind MP-AUTHOR and the trusted BR-PROOF phase guard

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF03A (145), branch `proof03a-work` from 0f447303 (the PROOF01A tip plus the dispatch note)
- **Requirement ids:** none (contributor only; the ticket owns no requirement id)
- **Spec:** the PROOF03A packet: the effective O207 `MilestoneProtocolV1` with the O208 overlay
  (`business_protocol`) and its closure, O208 `BusinessProtocol`, `x-milestone-study-roles`,
  `x-milestone-storage`, the O207 MP-* and O208 BR-PROOF handler guards, the O208 fixture protocol
  and `phase_cases`, landing-boundary.md; prose 16 §§3-11, 17 §§1-4 and §7
- **Extends:** ADR-225 §1 (the one evaluation design registry), ADR-230 (StudyProtocolV1),
  ADR-104 (the shared command protocol and its BR-PROOF phase selection)

## Context

PROOF03A owns the milestone protocol's authoring, its present-input integrity and the trusted
operation/purpose phase selection, installed before their consumers (SEM03B, EVAL02A). The full
role-chain binding of runs, reads and locks is PROOF03D's; the seven-duty readiness evaluator
PROOF03B's. Until they land, a dependent milestone branch must fail closed while ordinary
operations stay possible. Nothing may be defaulted, and no future complete result may become a
prerequisite of the first lawful evidence. ADMIN01B already selects the BR-PROOF phase from the
operation ID and the owner's stored claim purpose and hands it to handlers (`Invocation.phase`).

## Decision

1. **One registry, one more kind.** `MilestoneProtocolV1` (`MILESTONE_KIND`) is recorded by
   `EvaluationDesigns.author` through `_author_milestone`, with the same `expected_previous`
   compare-and-set, history and tenancy as the other authored kinds. The closed decoder
   `milestone_documents.decode_milestone_protocol` accepts exactly the effective members of the
   protocol and every definition it names. It keeps threshold values exact (`int`/`Decimal`, with
   ADR-232's scale and codec bounds) and asserts `date-time` (the one validator treats `format` as
   annotation only, so the decoder is stricter there, as in ADR-230). The tests check it against
   the one validator over a test-only registry. That registry holds the effective O207 bytes: the
   committed file plus the O208 overlay's O207 edits, checked against the planning index's
   effective SHA-256. The production registry is not extended. In the oracle copy, references to
   the three D202 pass-through definitions (exactly `{"$ref": "D201-contracts.json#/$defs/<name>"}`,
   a file-relative reference that no URN registry resolves) point at their D201 targets. The test
   asserts that equivalence.
2. **Identity.** The ref is the O207 `MilestoneProtocolV1Ref` (`schema_uri` is the O207 URI). Its
   digest is the SHA-256 of the whole body's engine-cjson bytes (`x-milestone-storage.identity`:
   "whole-body engine-cjson excluding no fields"). That differs from `logical-artifact/1`, which
   the E201 kinds use. The server assigns the ID. The fixture's `protocol_ref` digest is a fixture
   design digest and is not reproduced.
3. **MP-AUTHOR (all 422 at the body pointer).**
   - **Body rules** (`milestone_rules.body_problems`):
     - each role binds its own frame (`frame_shared_by_roles`);
     - each threshold binds its duty's own metric policy (`threshold_policy_not_role_policy`);
     - no two thresholds share a duty and metric family (`threshold_duplicated`);
     - no policy entry is used twice (`threshold_entry_reused`);
     - populations are unique (`population_duplicated`);
     - every identity-scope population is declared (`population_not_declared`) and contributing
       (`population_not_contributing`).
   - **Per role** (`x-milestone-study-roles`, business nested):
     - an exact frozen frame (`reference_unresolved`, `frame_not_frozen`);
     - the metric policy and rubric frozen with that frame (`metric_policy_not_frozen_with_frame`,
       `rubric_not_frozen_with_frame`);
     - an exact study protocol over that frame and rubric (`study_frame_differs`,
       `study_rubric_differs`);
     - for business only, the frame's own split and manifest (`split_not_frame_input`,
       `opportunity_manifest_not_frame_input`).
   - **Thresholds** (`threshold_problems`): each equals its indexed frozen entry's unit and
     direction, and a decided value equals the entry's adopted threshold (`threshold_entry_absent`,
     `threshold_unit_differs`, `threshold_direction_differs`, `threshold_value_differs`).
   - **Dependence and origin evidence** must be readable by the author through `EvidenceAccess`
     (`evidence_inaccessible`; 503 `evidence_access_unknown`).
   - **Outside references** are judged by the new optional `CitedReferences` seam: scope sources
     and population, population sources and manifests, budget and task policies, the exposure
     manifest, the J01 oracle, the obligation, dependencies and the business profiles and baseline
     (`reference_unresolved`; 503 `reference_owner_unknown`).
4. **Pending, never defaulted.** A protocol is kept `draft` while any of these hold, and each is
   recorded as the head's `derived.pending` (`<reason>:<pointer>`):
   - a threshold value is null (`threshold_undefined`; never zero, unlimited or the policy's value
     read in);
   - a role study is not `proposed` (`study_<lifecycle>`);
   - an outside reference has no connected owner (`reference_unchecked`).

   Otherwise the protocol is `proposed`. Authoring requires no run, readout, label, proof or lock.
5. **Trusted author phase.** The kind owner records a milestone protocol only when
   `Invocation.phase == "author"`, the phase the shared protocol selects for
   `e201_authoring_create`. Any other phase, or none, is 503 `milestone_phase_untrusted`. It uses
   the evaluation design purpose, as the study protocol does.
6. **Read.** The authoring read of the head names:
   - its pending list;
   - the later duties (`MILESTONE_DUTIES`: each role's run and readout, the descriptive lock and
     complete readiness);
   - each later operation (`sem_c07_4`, `sem_c06_4`, `sem_c07_6`, `sem_c09_5`, `sem_c09_4`,
     `arch_c04_5`) as an `unsupported` action, with its catalog owner and typed reason
     (`milestone_role_chain_unavailable` or `complete_readiness_unavailable`).

   An earlier version reads `superseded`, with no actions.
7. **Present role inputs** (`EvaluationDesigns.milestone_inputs`):
   - Only the stored task kind selects the role. The submitted `milestone_role` must equal it
     (409 `milestone_role_differs`), and a non-milestone task kind is 422
     `milestone_role_unselected`.
   - Only the exact current head is used (404 `milestone_protocol_unresolved`, 409
     `milestone_protocol_superseded`).
   - The role's own pending items and every `reference_unchecked` block it (409
     `milestone_blocked:<reason>`). Another role's pending decision never does.
   - The role study must still be runnable (`runnable_protocol`).
   - It returns `MilestoneRoleInputs`: the exact protocol, study, frame, split, manifest, rubric
     and metric policy, and the role's adopted thresholds.
8. **The BR-PROOF guard** (`engine.workbench.evaluation_design.MilestonePhases.admit`). A
   milestone-bound owner calls it with its stored association. It trusts only `Invocation.phase`,
   checked against the operation's catalog branches (`proof_phases`, now public in
   `engine.workbench.commands` and the same table the registry selects from); otherwise it returns
   503 `milestone_phase_untrusted`.
   - `run` and `descriptive_lock` take the present role inputs and then the role-chain seam
     (`RoleChain`, PROOF03D). While that seam is absent the answer is 503
     `milestone_role_chain_unavailable`.
   - `read` returns the pending inspection and names `role_chain_unavailable`; it never waits.
   - `complete_claim` goes to the readiness seam (`CompleteReadiness`, PROOF03B), 503
     `complete_readiness_unavailable` while it is absent. A claim with no stored protocol is 409
     `complete_readiness_unproven`.
   - `ordinary_constituent`, an operation outside BR-PROOF and a record with no stored protocol
     carry no milestone requirement.
   - A run admission still names the other roles' pending items, so it confers no complete status.
9. **Nothing connected.**
   - The store is the in-process registry (D-EVAL01A-1, D-PROOF03A-5).
   - No consumer calls the guard yet, and no seam is connected (D-PROOF03A-3).
   - No grant ships (F-018).
   - No panel (F-054, D-PROOF03A-1).

## Consequences

The first business evaluation can be admitted on its own role's adopted inputs while other roles
are still undecided. A run cannot rest on an unchecked outside reference. Every dependent
milestone branch fails closed with a typed reason until its owner lands. The pending list is the
head's only: a revision records its own.

## Alternatives considered

- *Logical-artifact/1 digests for the milestone kind*: rejected, because the O208 storage identity
  names the whole-body engine-cjson digest.
- *Comparing a null threshold with its policy entry*: rejected, because a frozen policy never has a
  null gating threshold, so every undecided milestone threshold would be refused instead of saved
  as a draft.
- *Refusing a protocol whose outside references cannot be judged*: rejected, because no such owner
  exists yet and refusing would forbid every protocol. A named pending check keeps it a draft and
  blocks every run.
- *A second phase table in the guard*: rejected in favour of exposing the registry's.

## Revisit trigger

Reopen this decision when any of these happens:
- PROOF03D lands the role chain;
- PROOF03B lands complete readiness;
- the owner of a `CitedReferences` kind is connected;
- the durable D201 registry writer for O207 kinds lands;
- the operator answers D-PROOF03A-4.
