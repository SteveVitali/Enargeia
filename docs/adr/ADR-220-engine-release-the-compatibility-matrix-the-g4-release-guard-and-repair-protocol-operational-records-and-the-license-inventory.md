# ADR-220: `engine.release`: the compatibility matrix, the G4 release guard and repair protocol, operational records and the license inventory

- **Status:** Proposed
- **Date:** 2026-12-28
- **Ticket:** OPS04 (141), continuation branch `ops04-cont1` from a3cfe6f9
- **Requirement ids:** REQ-JOB-0002, REQ-OPS-0002, REQ-POL-0010 (its non-registry legs); AC1-AC5 at the fixture layer
- **Spec:** ticket 141 AC1-AC5 and AC-LAYERS; G4 `/repair_steps`, `/release_guard`, `/cases` (G4-JOB-01..30) and
  `/design_schema` `$defs` (`RepairProposal`, `ApprovalEvidence`, `ReleaseDecision`, `AgentTask`, `AgentResult`);
  G5 incident states and RB1-RB7; G7 public activation; F-018 (no grant)

## Context

OPS04 must give the build one compatibility matrix (historical pins are candidates, not facts), a
bounded repair and release protocol in which an exact tested artifact is approved independently and
deployed only by digest, operational records that keep their evidence class, and a license inventory
that keeps software, data and fixture rights apart. None of these existed; the G4 contract is not in
the schema registry (a nested `/design_schema` root needs its own ADR to register).

## Decision

1. **One package.** `engine.release` (layer `release -> control, codec`, Django-free, in process)
   holds `evidence`, `compatibility`, `records`, `guard`, `repair`, `operational` and `licenses`. It
   deploys, publishes, merges, grants and contacts nothing.
2. **Evidence classes.** `design`, `fixture`, `staging`, `live`, `human`. A check names the class it
   needs and only that exact class satisfies it (`satisfies`); a design record never passes. The
   package produces only `fixture` observations.
3. **G4 records and the proposal digest.** Closed decoders for the five G4 record types (every
   member, type, enum, the state-dependent `allOf` rules, `AgentResult.accepted_by` null) raise
   `RecordError(pointer, code)`. `proposal_digest` is G4's own serialization (SHA-256 of UTF-8 JSON,
   sorted keys, compact separators, `ensure_ascii=true`, lifecycle state excluded) over the 13
   `proposal_digest_fields`. It is not engine-cjson/1, so it is a reviewed codec-guard ALLOWLIST
   entry (`engine/release/records.py`). The decoders are checked structurally against the pinned
   G4 `$defs` (`tests/engine/release/test_records.py`), not through the registry.
4. **The release guard.** `check_release(decision, phase, now, registries, current)` evaluates
   every `/release_guard` clause and returns all denial reasons: the proposal resolved by ID and its
   digest recomputed; complete impact; the tested artifact is the release artifact; base, source
   contract, test, replay and impact manifests equal; both approvals resolved from the registry (a
   reference alone is nothing), approved, in time, bound to the exact digests and the current control
   reference and epoch, signed by active authenticated signers at their current generation with the
   approval's permission; the semantic signer is the decision's reviewer. Before deploy the decision
   is approved with no deployed digest and the installed artifact is the base; after deploy the
   deployed and installed digests are the tested artifact. Unknown denies (a registry that raises or
   answers out of shape, a witness not exactly `True`). Readings: the permissions are
   `release.review.semantic`, `release.review.policy` and `release.deploy` (G4 names roles, not
   permission strings); self-admission also covers the release owner (G4 names only the signers).
5. **The repair protocol.** `RepairLedger` runs G4's nine steps in order with appointed owners only,
   evidence on every step and a failed step repeatable. A proposal is the engineer's own and resets
   later steps; failing regression results are kept (dropping one is refused); release authorization
   and deploy refuse self-admission, an agent, a missing, spent or foreign decision. After a denied
   post-deploy check the repair records either a rollback (rollback = base = installed) or a
   forward-repair plan; otherwise `recovery_unplanned`. Agent tasks are bounded (`authorize_tool`,
   `check_agent_result`): a result never accepts itself.
6. **The compatibility matrix.** `build_matrix` compares candidates (Python 3.13.18, Django 5.2.19,
   gunicorn 27.0.0, psycopg 3.3.8, an MFA library with no distribution selected, PostgreSQL 18,
   PostGIS 3.6) with the committed lock, the installed distributions, the observed database and
   roles: `verified`, `candidate_only`, `mismatch` or `unknown`, each with a reason. A superuser or
   BYPASSRLS role, or a secret value in configuration, is a mismatch. `require_verified` needs the
   exact evidence class. PostgreSQL is the only canonical plane (`require_canonical_authority`).
   Gunicorn and the MFA library are not in `uv.lock`: they stay `candidate_only` (tested on the real
   checkout).
7. **Operational records.** `OperationalBook` records migration, release, runbook exercise (RB1-RB7),
   canary, restore and incident-review records with class, observer, subject and evidence; `passes`
   counts only the latest observed record of the exact class. Incidents follow G5's transitions and
   resolve only with an observed canary and an incident review of the class. `measured_only` keeps
   synthetic or unknown measurements out.
8. **Licenses and public artifacts.** `LicenseInventory` keeps the three categories apart (a software
   entry carrying data rights, or a data entry carrying a software license, is refused).
   `check_public_artifact` refuses restricted held paths, secret-bearing locators, uninventoried
   files, unknown licenses, unpermitted data or samples, a product not activated (G7), and any
   publication without a current authorization for the exact artifact by someone other than the
   deployer. The shipped `NO_PUBLICATION` answers nothing, so every public artifact is refused.

No existing test assertion changed. Layer and guard tables gained the package (dependency rules,
module map, Django-free imports, codec ALLOWLIST).

## Consequences

The protocol, guard, matrix and records are executable and their decisive guards are pinned by removal
mutants. Every staging, live, human and public leg stays with its owner (D-OPS04-2…D-OPS04-7, -9).

## Alternatives considered

Registering G4 in the schema registry (needs the nested-root ADR and changes the registry digest
set; the closed decoders plus a structural oracle suffice at this layer). Folding the guard into
`engine.execution` (that kernel owns jobs and budgets, not release authority).

## Revisit trigger

A staging environment (H101), a signing and deployed-identity service, real appointments, the G7
activation, or a decision to register G4 in the schema registry.
