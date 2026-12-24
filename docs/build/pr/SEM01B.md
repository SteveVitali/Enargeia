PR-Identity: SEM01B

# SEM01B — Source meaning profiles and evidence-backed knowledge packages (SEM-C02, SEM-C03)

Implements docs/tickets/132_SEM01B__source-meaning-profiles-and-evidence-backed-knowledge-packages.md
(chain row 132), including the 2026-12-24T12:46:32Z dispatch note. Decision: ADR-178 (source meaning
profiles and evidence-backed knowledge packages).

Requirements:

- **REQ-P2-SEM-0002**: MET-ENGINEERED / fixture-verified. The mounted-panel, staging and live legs are
  D-SEM01B-2.
- **REQ-P2-SEM-0004**: MET-ENGINEERED / fixture-verified. The mounted-panel, staging and live legs are
  D-SEM01B-2.

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC-UI is met-engineered at **direct HTTP only**, across its states and negatives. There is no panel:
  the 6 bytes of bundle budget left cannot hold the measured 206 bytes (D-SEM01B-2, with
  D-ADMIN01A2-2).
- AC-AUTH is engineered: the closure test finds every producer body present.

Synthetic fixture success supplies no source, runtime, human or production evidence.

## What changes

- **`engine.semantic_knowledge`** (layer `-> semantic_intake, review_decisions, ontology, schemas,
  codec`; in process):
  - `SourceProfiles` records C202 `SemanticMappingProfile` versions. Unresolved, hypothesis and
    contradicted claims are kept. A hypothesis is never documentation, and a contradiction needs
    contrary evidence. Every cited item must be in the cited evidence view, which is read only through
    SEM01A's `EvidenceViews` (`IntakeEvidence`, current use re-judged). `active` is never authored.
  - `ProfileReviewTarget` is the first production review kind, on the one shared review handler. An
    approval needs a proposed head and a validated, current view.
  - `KnowledgePackages` records C202 `DomainKnowledgePackage` versions:
    - ontology refs must resolve at their exact version and be served;
    - artifacts resolve at their exact version and digest;
    - E201 definitions and manifests go through closed decoders;
    - conflicting definitions are refused, and overlays must be scoped;
    - retirement needs a disposition basis.
  - Retrieval takes typed concepts only. It returns hits in C202 precedence, keeps counterexamples
    (contrary), and gives every hit `instruction_authority: false`. Its trace names the unsearched
    space (no embedding is ever run), concepts with no candidate, and truncation.
- **`engine.workbench.semantic_knowledge`**: the 14 SEM-C02/C03 operations over the shared protocol.
  - The shipped runtime has no owner connected, so every route is a typed 503.
  - A tenantless grant is 403 `platform_scope_required`.
  - A stale If-Match is 412.
  - A profile's history includes its review decisions.
- The layer is added to the dependency rules, module map, review checker and architecture guide.

## Evidence

See docs/build/runs/SEM01B.md for the commands, test counts, mutants on an isolated copy and the gap
table. No grant, role, policy, schema object, pinned SQL or frontend byte is added (F-018, F-054).

## Deferrals

- Opened:
  - D-SEM01B-1: durable store;
  - D-SEM01B-2: panels and bundle, measured need 206 B;
  - D-SEM01B-3: trace read route;
  - D-SEM01B-4: production artifact source and runtime connection;
  - D-SEM01B-5: readings to confirm.
- D-DISC01A-3 is PARTIAL: the first kind is registered and consumed; the durable book is still owed.
- Notes on D-SEM01A-1, -5, -8, -9, D-FUND05-5, -7, D-OPS03-10, D-ADMIN01A2-2 and D-ADMIN01B-4.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
