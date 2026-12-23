# ADR-158: Document extraction and evidence locator resolution

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC04 (127), branch `disc04-work` from af1893b6
- **Requirement ids:** REQ-P2-DISC-0008, REQ-P2-DISC-0009 (engineered and fixture-verified
  layers; AC-UI's staging-verified layer is the mounted fixture run only; the runtime, source,
  native, human and autonomy legs stay at their gates, D-DISC04-2, D-DISC04-3)
- **Spec:** docs/tickets/127_DISC04__document-extraction-and-evidence-locator-resolution.md (AC1,
  AC2, AC-UI, AC-AUTH; the 2026-11-17 amendment; the 2026-12-23T19:11:22Z dispatch note); packet
  `docs/build/planning/v09/packets/DISC04/` (06 §§3, 8, R3; 10 §§3-7, 17; C201
  `DocumentObservation`, `PageObservation`, `Segment`, `ExtractionRun`, `ExtractionScore`,
  `SourceLocator`, `Selector`, `Geometry`, `GeometryObservation`, `x_invariants` I12-I14/I20/I30,
  EX4, the R3 correction instances 5-10 and semantic cases 3-4; F1 `UseEvaluation`/`UseScope`;
  F2 semantic invariants and adapter interfaces; E201 C201-UI12, `ExtractionPlanRequest`,
  `ReviewInput`, `x-command-protocols/review`, `x-semantic-guards`); ADR-133 §5, ADR-139 §1,
  ADR-140, ADR-147-149, ADR-151, ADR-152

## Context

C201-UI12 owns seven operations: four reads of a document (`c201_ui12_1`-`4`: the document, its
pages, segments and extraction runs), the locator resolution read (`c201_ui12_7`), the extraction
plan (`c201_ui12_5`) and the extraction review (`c201_ui12_6`). C201 §8 and R3 ask that missing,
encrypted and unknown pages stay explicit, that no bbox, start or finish is ever invented, that
locators bind the exact evidence and extraction version with half-open code-point or byte bounds
and exact transforms back to the original page, and that uncertain task-critical fields abstain or
receive supported review without coercion (EX4: `001O` never becomes `0010`). The landed sole
owners are the acquisition runs' retained evidence (ADR-152), the admission desk's use reviews and
the one evaluator, the parser sandbox (ADR-147-149) and the shared command protocol. No durable
home exists for these records, no admitted document parser beyond strict JSON, and no OCR or model
processor; an OCR result is a fixture input.

## Decision

1. **One library package, `engine.extraction`** (layer `extraction -> acquisition, admission,
   use_policy, parser_sandbox, security, codec`), named by responsibility: `vocabulary`,
   `geometry`, `documents`, `records`, `parsing`, `locators`, `registry`, `page_reading`. In
   process (`DocumentExtractions`, one lock), no database object, no grant (F-018),
   tenant-private (ADR-133 §5, ADR-139 §1: a grant without a tenant is 403
   `platform_scope_required`); the owed durable store is D-DISC04-1.

2. **Evidence is the acquisition owner's, read by exact identity and digest.** The registry reads
   through an `EvidenceSource` (in production `engine.acquisition.AcquisitionRuns`): the tenant's
   evidence object and its retained bytes, whose SHA-256 must equal the evidence document's
   `hash_value` and the document observation's digest at every read. Nothing is fetched, and no
   second evidence store exists: only a run's own extracted text representation is kept here. A
   no-longer-retained or no-longer-identical object is `unavailable` everywhere, never resolved
   against a later capture. The C201 documents are built from recorded state and checked in tests
   against the one validator over the one registry extended with the C201 definitions it does not
   hold (an oracle, never a second production validator; D-DISC01A-8).

3. **Plans append; executions are checked before anything is recorded.** `c201_ui12_5` decodes the
   closed `ExtractionPlanRequest`, refuses a stale document version (409), a representation digest
   other than the evidence's actual one (409), a zero-based, repeated or out-of-count page, and a
   region that is not a page region on a planned page (422), and appends a `planned` C201
   `ExtractionRun` version: not started, no actual times or events, execution disabled. The E201
   method maps to the C201 method one to one (`ocr` → `local_ocr`, `table_parse` →
   `deterministic_layout`, `manual_review` → `human_review`); the extractor reference is the run's
   `engine_ref` and the output schema its `config_ref` (a reading, D-DISC04-4). Execution is a
   library act of the worker (`execute`; no route): the processor admission is judged again, a
   parsing method admits the evidence format first (strict JSON only: a PDF fails
   `format_not_admitted` before the extractor is called), the `Extractor` seam runs outside the
   lock, and its report is refused whole when any claim lacks its evidence (known geometry citing
   no recorded observation, a start or finish without its recorded worker event, a finish before
   its start, a start before the plan or after the report, a page not planned, a segment on an
   unobserved page): the run is then recorded `quarantined` with an unknown start and nothing of
   the report. A raising extractor is `failed` with an unknown start. A report that misses a
   required page is never `completed`. Execution as a kernel job kind is D-DISC04-5.

4. **Locators resolve against the exact retained representation** (`locators.resolve`): absent
   evidence is `unavailable`, unreadable evidence `restricted`; a hash subject must equal the
   representation's actual digest (`original_bytes`: the evidence bytes; `extraction`: the run's
   text); byte and text ranges are half-open (`0 <= start <= end <= bound`), text counted in
   Unicode code points after the named normalization (`unicode-none`, `unicode-nfc`,
   `unicode-nfd`; a compatibility mapping is not admitted); a JSON pointer resolves only in
   evidence parsed in the sandbox; a region needs the page's known geometry, the same frame, an
   ordered box inside the original page and a transform exactly equal (exact rationals) to the
   page's own after the inverse of the run's preprocessing chain, in the PDF/SVG matrix convention
   `[a, b, c, d, e, f]` (a reading, D-DISC04-4); a page without known geometry gets a truthful
   `document_page_unlocated` locator that is never `exact`; row, XML, CSV and HTML selectors have
   no admitted parser and are `unavailable`. The answer is never stronger than the producer
   declared.

5. **Every parse goes through the sandbox (D-SEC01-2 leg (c)).** `parsing.parse_evidence_json` is
   the only parse: `admit_format`, then `run_sandboxed(STRICT_JSON)` at the G3 parser ceilings,
   then `bounded_json` over the child's bounded canonical output; no archive is inspected and no
   fixture activation is named. `JsonPageReader` is acquisition's `PageReader` over a declared page
   shape: a page whose top-level members leave the selected projection, a content-coded body, a
   non-array rows member or a non-string cursor is refused (the acquisition run quarantines the
   page). The SEC01 focused check's two host-data findings are closed in the bootstrap: the base
   interpreter's `site-packages` is neither readable nor loadable (except an allowed package
   itself), and `pwd`/`grp` reach their `ImportError` (`UNAVAILABLE_IMPORTS`; `shutil` tolerates
   it). The hook stays a fixture tripwire, not containment (ADR-149); no isolation is claimed.

6. **Processor admission is judged at every act.** A plan cites exactly one F1 `UseEvaluation` in
   the guard's `authority_refs` (the use review of the `extract` act; 422
   `processor_admission_missing` otherwise); the registry requires it to be the tenant's, of the
   `extract` act, to name the extractor as a processor and to cover every resource the evidence
   was acquired under, and evaluates it again with the one evaluator at planning, at execution and
   at every segment read: a segment read whose admission no longer permits serves the segment
   without its text (`policy_omitted`, `text_withheld`, a partial page); unknown authority is 503.
   The workbench client's shared `prepare` gains an optional `authority` argument for this.

7. **Critical fields abstain; reviews never change literals (REQ-P2-DISC-0009).** The plan's
   region selectors are its critical fields. A field is `usable` only when every segment read for
   it is `present` with a usable recognition score calibrated for its stratum and a usable field
   validation; otherwise it `abstain`s with its reasons. `c201_ui12_6` records an independent
   `ReviewInput` decision on the exact current executed version (E201
   `x-command-protocols/review`): refused for a changed artifact (409), a planned run, self
   review by the planner or executor (403), unavailable evidence, a missing or placeholder rubric,
   an approval without a readout (422) and a second decision of one reviewer on one version. An
   approval marks an abstaining field `reviewed`, a rejection `rejected`, a change request
   `changes_requested`; an abstention decides nothing. The literal stays exactly as extracted. The
   extraction review is C201's own record (its result is a `StatusDocument`, and E201 `abstain` is
   representable here), not a C202 `SemanticReviewDecision`: the shared semantic review route
   stays DISC01A's and is not a second handler of it.

8. **The workbench owner** `engine.workbench.extraction` installs the two handlers with
   `with_handler` under the purpose `document extraction`; the five reads go through the shared
   current-scope check; record identifiers use only route-safe characters (`-`). The extractions
   list serves every version of each run (planned, then executed): the immutable history of UI12,
   which has no history route of its own. `Runtime.extraction` is `None` in the shipped runtime
   (typed 503). The panel is a configuration of the catalog module's record view, which the
   acquisition panel now shares (`record-panel.tsx`): the mounted transfer is 152,912 of 153,600
   compressed bytes; the dedicated page, field-overlay and review forms are D-DISC04-6.

## Consequences

- AC1 and AC2 are fixture-verified (library tests over evidence a real acquisition run retained);
  AC-UI is verified over direct HTTP and the mounted workbench with fixture providers (staging
  layer D-DISC04-2); AC-AUTH is engineered (the documents validate against the pinned C201
  definitions, the R3 correction instances keep their verdicts and the registry's rules refuse
  exactly the negatives).
- The workbench client cannot send fractional region geometry (D-DISC02-5): API clients can; the
  mounted plan selects no region.
- D-DISC03B-8's page-reader leg and D-SEC01-2 leg (c) are met at the fixture layer.

## Alternatives considered

- **Lazy-loaded panel chunks** (D-ADMIN01A2-2): not needed; sharing the record view kept the panel
  inside the budget.
- **Recording extraction reviews in the C202 review-decision book**: refused; C202 has no
  abstention (D-DISC01A-5) and its handler is the semantic review's.
- **Resolving the processor admission server-side by search**: refused; the operator cites the
  exact use review and the server judges that one.

## Revisit trigger

A durable store lands (D-DISC04-1), a document format beyond strict JSON or an OCR/model processor
is admitted, execution becomes a kernel job kind (D-DISC04-5), or the dedicated forms land with
load-on-selection chunks.
