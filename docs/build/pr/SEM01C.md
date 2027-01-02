PR-Identity: SEM01C

# SEM01C — Mapping, join and ontology-extension review (SEM-C04, joins, SEM-C12)

Implements docs/tickets/135_SEM01C__mapping-join-and-ontology-extension-review.md (chain row 135),
including the 2026-12-24T22:17:16Z dispatch note. Decision: ADR-188 (mapping, join and ontology-extension
proposals).

Requirements: REQ-EVENT-0001, REQ-P2-ALE-0001, REQ-P2-SEM-0005 (compound REQ-NORM-0001).

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC-UI is met-engineered at **direct HTTP only**, across its states and negatives. There is no panel: the
  6 bytes of bundle budget left cannot hold the measured 247 bytes (D-SEM01C-5, with D-ADMIN01A2-2 and the
  expression editor D-ADMIN01A2-3).
- AC-AUTH is engineered: the closure test finds all 69 producer bodies present (0 missing); the E201
  `AuthoredDocument` union is a delegated selected closed variant (`OntologyExtensionDraft` only).

No mapping or join is executed. Synthetic fixture success supplies no source, runtime, human or production
evidence.

## What changes

- **`engine.semantic_proposals`** (layer `-> semantic_knowledge, semantic_rules, review_decisions, ontology,
  schemas, codec`; in process, tenant-private):
  - C202 `MappingProposal` versions keep the six relations distinct: a broad or approximate edge never
    emits its narrower target (only a native `preserve_native` value), an unmapped relation has a null
    target and abstains, an extension draft is never a target, evidence lies in the profile's own view.
    Propose is the declared `draft -> proposed` transition of exactly the head; review re-judges everything.
  - C202 `JoinabilityProposal` versions: a proposed join refuses unknown cardinality or time and missing key
    authority; an opportunity keeps its unknowns and is never reviewable.
  - C202 `ApprovedJoinContract` (library only) over the latest independent approval, never wider than its
    proposal; schema admissibility only (`pair_truth_not_reviewed`). `judge_pair` refuses null-key equality,
    first-match ambiguity, fan-out beyond the cardinality, unknown time, another key authority and an
    endpoint type outside the contract; an admissible pair is never established truth.
  - E201 `OntologyExtensionDraft` versions (closed decoder) with their signature checked by the ontology
    owner, a typed expected head, two independent bases for `shared`, and one adjudication in the one review
    book (local, shared candidate, needs evidence, reject, out of horizon). Only `register_candidate`
    (platform scope, no route) hands a shared candidate to the ontology registry, as a draft.
  - Review targets for `MappingProposal` and `JoinabilityProposal` on the shared review handler;
    `ProposalProfileReferences` answers a profile's proposal refs.
- **`engine.semantic_rules`** gains public `decode_c202`, `value_citations`, `value_selectors` and
  `SemanticRules.judge_citations` (its own judge for another owner's citations) and exports `freeze`;
  behaviour unchanged.
- **`engine.workbench.semantic_proposals`**: the sixteen operations (`sem_c04_1`-`7`,
  `e201_semantic_join_proposals_{post,get}`, `e201_semantic_joins_get`, `sem_c12_1`-`6`) over the shared
  protocol (purpose `semantic proposals`).
  - The shipped runtime has no owner connected, so every route is a typed 503.
  - `sem_c04_7` runs its guards and is then 503 `join_diagnostics_unavailable` (no executor).
  - A tenantless grant is 403 `platform_scope_required`; another tenant's record is 404.
  - A stale If-Match is 412; a lost answer is `outcome_unknown`.
- The layer is added to the dependency rules, module map, review checker and architecture guide.

## Evidence

See docs/build/runs/SEM01C.md for the commands, test counts, mutants on an isolated copy, measurements and
the gap table. No grant, role, policy, schema object, pinned SQL or frontend byte is added (F-018, F-054).

## Deferrals

- Opened:
  - D-SEM01C-1: durable store;
  - D-SEM01C-2: production `ProposalReferences` and `EmissionRules` seams, runtime connection;
  - D-SEM01C-3: the join diagnostics executor;
  - D-SEM01C-4: the contract's producer path and the per-pair executor;
  - D-SEM01C-5: panels and the expression editor (247 B measured, 6 B left) and the staging leg;
  - D-SEM01C-6: transport limits (six mapping edges are 16,604 bytes; F-055);
  - D-SEM01C-7: readings to confirm.
- PARTIAL: D-SEM01B-6 (join-contract legs), D-SEM01B-7 (proposal refs).
- Notes: D-DISC01A-3, D-DISC01A-5, D-ADMIN01B-4, D-ADMIN01A2-2, D-ADMIN01A2-3, D-SEM01B-8, D-SEM03A-8,
  D-OPS03-10, D-FUND05-1, D-FUND05-4.

## Repair round 1 (ADR-189)

The independent review (CHANGES REQUIRED) and the adversarial audit (14 findings) found invariants ADR-188 claimed
that did not all hold. Fixed, each with a test that fails on 220e05c1 and a removal mutant on an isolated copy:

- **Emission identity** (MAJOR-1; audit 2, 3, 7, 13): a predicate is its id; a broad or approximate edge never
  emits its target in any version or as a native relation, and emits only a vouched native predicate; one source
  is never both mapped and unmapped or related to one target two ways; unmapped selectors compare structurally.
- **Current use** (MAJOR-2; audit 6): stale rules (`cited_stale`) and superseded profiles (`profile_superseded`)
  are refused at create, review and contract binding; every read re-judges (403 with the reason, 503 unknown) and
  lists omit unservable records (`partial`).
- **Contracts bind what was reviewed** (MINOR-1; audit 1, 8): one contract per approval; sides, key pairs, key
  authority, grains, endpoint types and the valid extent are the reviewed proposal's or its owners' statements;
  join scope within the source views; key-authority evidence supports a key or namespace claim.
- **`judge_pair` fails closed** (MINOR-2; audit 4).
- **Ontology and authorship integrity** (MINOR-3/4; audit 9-12): active registry versions only; no shared
  duplicate of a served type; registration under the extension's author (co-authored drafts refused,
  D-SEM01C-8); profile refs resolve only reviewable or approved proposals.
- **Wrong-kind decision is 422** (MINOR-5; audit 14); the reviewer's M6, M12, M14 are killed.
- Audit 5 (mapping revision window) stays D-SEM03A-8, with a dated note naming `sem_c04_5`.

No existing assertion changed; four test-support changes are listed in ADR-189 §8. Evidence:
docs/build/runs/SEM01C.md, "Repair round 1". Deferrals: opened D-SEM01C-8; notes on D-SEM01C-2, D-SEM01C-7,
D-SEM03A-8, D-FUND05-1, D-SEM01B-6.

## Repair round 2 (ADR-190)

The focused re-review (CHANGES REQUIRED: MAJOR-1, MINOR-1..5) found that head-only profile currentness clashed with
SEM01B's profile lifecycle. Fixed, each with a test that fails on 104d1123 (or, for a guard that already held, a
test that kills its removal mutant):

- **Profile meaning lineage** (MAJOR-1): a cited profile version is current while no later version changes its
  meaning (every member but its identity, review snapshot and listed proposals). SEM01B's same-content reviewed
  snapshot no longer withdraws the proposals over the profile and a proposal over the snapshot is approvable; a
  content change still supersedes (`profile_superseded`) and a `reject` of the lineage withdraws
  (`profile_withdrawn`). A profile may list a servable proposal; `ProposalProfileReferences` resolves only a
  servable reviewable or approved head (503 for unknown control).
- **Commands judge use as reads do** (MINOR-1): the precondition read of every item command and the library acts
  (propose, revise, join diagnostics, extension revise and decide) are 403/503 when the record's reads are.
- **Scoped contradiction** (MINOR-2): edges with disjoint scopes may relate one source differently; overlapping
  scopes are still `relation_contradicted`.
- **One check for read and review** (MINOR-3): mapping and join reads re-run the review's full check.
- **Exact contract sides and selectors** (MINOR-4): sides follow the grain profile or the proposal's order; a key
  selector reads exactly `/fields/<component>`.
- **Survivors killed** (MINOR-5): R2, R3, R17, R19, R22.

No expected value changed; two tests now build "superseded" by a meaning change (ADR-190 §8). Evidence:
docs/build/runs/SEM01C.md, "Repair round 2". Deferrals: notes on D-SEM01C-7, D-SEM01B-7, D-SEM03A-8.

## Repair round 3 (ADR-192)

The narrow re-review (READY WITH MINORS: MINOR-1..3) found that judged commands closed the repair and terminal
paths of a withheld record. Fixed, each with a test that fails on ca436008 (or kills its removal mutant):

- **Withheld records can be repaired and closed** (MINOR-1): a revision of a withheld mapping or extension is
  refused only by its new body's own check; an extension `reject` or `request_changes` is recorded; an approval,
  propose and join diagnostics stay refused (403 with the reason); unknown control is 503 throughout
  (`unless_withheld`). The precondition read serves the head and ETag for `sem_c04_5`, `sem_c12_5`, `sem_c12_6`.
- **Pinned lineage guards** (MINOR-2): an old approval never approves a new meaning (Q5); a join review requires
  its profiles' meaning reviewed (Q7); every `scopes_disjoint` leg (Q8).
- **Contract reads re-judge their seam statements** (MINOR-3): key authority, endpoints and grains through the
  recording's function (403 with the reason, 503 unknown).

Three tests asserting the replaced behaviour were amended (ADR-192 §5). Evidence: docs/build/runs/SEM01C.md,
"Repair round 3". Deferrals: notes on D-SEM01C-7, D-SEM03A-8.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
