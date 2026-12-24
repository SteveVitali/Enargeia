PR-Identity: SEM01B

# SEM01B — Source meaning profiles and evidence-backed knowledge packages (SEM-C02, SEM-C03)

Implements docs/tickets/132_SEM01B__source-meaning-profiles-and-evidence-backed-knowledge-packages.md
(chain row 132), including the 2026-12-24T12:46:32Z dispatch note. Decision: ADR-178 (source meaning
profiles and evidence-backed knowledge packages) and, for repair round 1, ADR-179 (contrary-first
retrieval, member kinds, evidence classes and references) and, for repair round 2, ADR-180 (indexed
counterexamples, exact use scope refs, precondition use and profile scope).

Requirements:

- **REQ-P2-SEM-0002**: MET-ENGINEERED / fixture-verified. The mounted-panel, staging and live legs are
  D-SEM01B-2.
- **REQ-P2-SEM-0004**: PARTIAL (repair round 1). Met-engineered / fixture-verified for what SEM01B owns:
  knowledge packages, contrary-first bounded retrieval with the unsearched space named, and profiles that
  carry join proposals by exact resolved ref without approving them. The join-contract semantics (operand
  grain, key, authority, time, cardinality, null, ambiguity, aggregation) are D-SEM01B-6; the mounted-panel,
  staging and live legs are D-SEM01B-2.

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC-UI is met-engineered at **direct HTTP only**, across its states and negatives. There is no panel:
  the 6 bytes of bundle budget left cannot hold the measured 206 bytes (D-SEM01B-2, with
  D-ADMIN01A2-2).
- AC-AUTH is engineered: the closure test finds every producer body present.

Synthetic fixture success supplies no source, runtime, human or production evidence.

## What changes

- **`engine.semantic_knowledge`** (layer `-> semantic_intake, review_decisions, ontology, schemas,
  codec`, and after repair round 1 also `admission, use_policy`; in process):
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

## Repair round 1 (ADR-179)

- Retrieval charges every counterexample to `max_entries`/`max_bytes` before any supporting entry. A
  counterexample that cannot fit is named `truncated_contrary`, the trace says `contrary_complete: false`
  (omission `contrary_incomplete`), and the unit never reads a bare "0 contrary". A counterexample declared
  elsewhere stays contrary.
- Each package member takes its one kind; an artifact is declared once; manifest tags are types of the cited
  modules and a definition's own concept; conflicts compare the whole meaning; overlays are scoped
  refinements (`overlay_without_definition`, `overlay_conflict`).
- Retrieval re-checks that every pinned ontology version is served (409) and judges each entry's
  `use_scope_ref` through `engine.use_policy` (`DeskEntryUse`; a non-permitted entry is withheld). Profile
  reads judge the view's use again (403; the list is partial).
- Evidence classes: `documented` needs documentation or a human adjudication, `observed_pattern` publisher
  data; an item never both supports and contradicts.
- A profile's assurance policy (the rubric), proposal refs and workload binding resolve through
  `ProfileReferences`; an approval names every required unresolved claim it leaves.
- A reviewed snapshot never carries over to a rewrite; the review book refuses a second decision on one
  profile version under its lock (`single_decision`).
- Seam bodies with lone surrogates, NULs or non-JSON values, and integers past 2^53-1, are typed refusals;
  concept queries are checked against the module's types and deduplicated.
- Flagged changed assertions (ADR-179 §9): the truncation test now asserts the counterexample is kept; the
  claims test's `observed_pattern` cites publisher data.
- The 16 KiB shared transport limit is recorded, not changed (D-SEM01B-8).

## Repair round 2 (ADR-180)

- Every declared counterexample needs a manifest entry with a concept tag (`counterexample_unindexed`)
  covering the concept of each package definition that cites it (`counterexample_concept_mismatch`). At
  retrieval, a counterexample the re-read manifest no longer indexes for a queried concept is named
  `unindexed_contrary` and the contrary space is incomplete.
- `DeskEntryUse` resolves a manifest entry's `use_scope_ref` exactly (`use_scope_ref(review)`: id, version
  `"1"`, `body_sha256` of the recorded F1 `UseScope`); any other ref is withheld `use_scope_not_exact`.
  Coverage of the entry's artifact, source and act is a reading on D-SEM01B-5.
- The profile precondition read is 403 once the view's use is withdrawn.
- A profile's `scope` lies within its cited view's and its `workload_binding` is the view's
  (`scope_beyond_view`, `workload_binding_differs`); D-SEM01B-7 now owes only the production reference source.
- Flagged changed test inputs (ADR-180 §5); no pinned fixture or digest changed.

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
- Opened in repair round 1: D-SEM01B-6 (join-contract legs of REQ-P2-SEM-0004), D-SEM01B-7 (production
  reference source and scope binding), D-SEM01B-8 (shared 16 KiB body limit, measured 17,727-byte profile
  and 22,112-byte retrieval; owner the shared HTTP command protocol line).
- Repair round 2: no row opened or closed; dated notes on D-SEM01B-4, -5 (readings) and -7 (corrected: the scope
  binding is done here).
- D-DISC01A-3 is PARTIAL: the first kind is registered and consumed; the durable book is still owed.
- Notes on D-SEM01A-1, -5, -8, -9, D-FUND05-5, -7, D-OPS03-10, D-ADMIN01A2-2 and D-ADMIN01B-4.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
