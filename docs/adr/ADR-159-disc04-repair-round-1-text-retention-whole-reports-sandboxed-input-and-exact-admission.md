# ADR-159: DISC04 repair round 1: text retention, whole reports, sandboxed extractor input and exact admission

- **Status:** Accepted
- **Date:** 2026-12-23
- **Ticket:** DISC04 (127) repair round 1, branch `disc04-fix1` from aa61e6b6
- **Requirement ids:** REQ-P2-DISC-0008, REQ-P2-DISC-0009 (the same layers as ADR-158)
- **Amends:** ADR-158 §§2, 3, 5, 6 and 7, by reference (ADR-158 is pushed and stays as written)
- **Spec:** the ticket and packet of ADR-158; the independent review of 4cbd1d07 (MAJOR-1, MAJOR-2,
  MINOR-1..6, the NITs, 18 surviving mutants); the adversarial audit of 4cbd1d07 (F1-F12); LEDGER
  F-052; ADR-133..135 (F6 withdrawal), ADR-147..149 (the sandbox)

## Context

The review and the audit of 4cbd1d07 found that extracted text was still served after its evidence
was withdrawn, altered or restricted, although ADR-158 §2 said such evidence is `unavailable`
everywhere (review MAJOR-2, audit F1, reachable through the routes). They also found that a
malformed extractor report could be half recorded on a `planned` run, or recorded as documents that
fail the pinned C201 schema (review MAJOR-1, audit F2). The other findings were latent: the
sandboxed parse was only a gate, and the extractor still took the raw bytes in process (F3). A
literal did not have to match its `exact` span (F4). Geometry and time evidence was the report's
own discarded text (F5). An honest run with a real clock was quarantined (F6). The sandbox
bootstrap still let `pwd`/`grp` load through a module factory and read `SITE-PACKAGES` on a
case-insensitive volume (F7). A JSON-pointer parse ran under the registry-wide lock (F8). Library
command keys were not scoped to the tenant (F9). Admission identities were matched by id only, and
admission was not judged at commit or at review (F10, F11). There were also small input-hygiene
gaps (F12).

## Decision

1. **No extracted text outlives its evidence.** `DocumentExtractions` takes a third required
   seam, `ArtifactRetention`. Its `artifact_withdrawal(artifact, tenant_id)` has the signature of
   `engine.provenance.ProvenanceAuthority.artifact_withdrawal` (`CurrentRetention`), so the F6
   authority connects without an adapter. The registry asks it about the evidence object's F6
   artifact, `("unversioned_owned_record", "F2.EvidenceObject", evidence_id)` (`evidence_artifact`),
   as the document's tenant sees it.

   Evidence is *retained* only when all of these hold (`_evidence_bytes`):
   - the evidence object is present;
   - F6 reports no `erased`, `withdrawn` or `superseded_by_correction`;
   - its bytes still hash to the observed digest.

   Every act, read and resolution goes through that one test. `text_access` answers for a run's
   extracted text (segment literals, page labels, the representation):
   - `permitted` only while the evidence is retained, its access is `available`, and the processor
     admission permits now;
   - `unavailable` once the evidence is gone, altered or withheld under F6;
   - `restricted` while access or admission does not permit;
   - 503 when current authority is unknown.

   The workbench serves segments without text, as `unavailable` (`text_unavailable`) or
   `policy_omitted` (`text_withheld`). It serves pages without their printed label. Each is a
   partial page. A withheld segment's `ref` digests the shown projection (subject
   `selected_projection`), so it never vouches for the withheld literal.

   `locators.resolve` answers `unavailable evidence_not_retained` for every selector kind once the
   retained bytes are gone, the text range over the run's representation included. Observing or
   planning F6-withdrawn evidence is refused. No producer records F2 evidence lineage yet, and
   nothing records F6 lineage of extraction outputs (pages, segments, representations), so that
   leg is owed (D-DISC04-8). ADR-158 §2's "unavailable everywhere" holds from this round on.

2. **A report is refused whole, and an execution commits in one step.** Before anything is
   recorded, `_report_problems` checks the report as one closed value:
   - the exact type of every member: language and script; the text in every state; step id,
     operation and page; the reason; observation ids and texts; label; representation; the tuple
     members;
   - C201 `Id` lengths;
   - R3 honesty;
   - that the one codec can encode every value (a lone surrogate is `report_not_encodable`).

   Staging then builds pages, segments, locators, steps, observations and the representation in
   locals (`_Staged`), with the version and its digest. `execute` commits them to the run and the
   locator index only after all of that succeeded. Any fault while staging quarantines the run
   (`report_unrecordable`) with nothing of the report kept, so a retry is `run_not_planned` and can
   never duplicate pages or chain steps.

   The production registry holds no C201 extraction definitions (D-DISC01A-8), so these closed
   checks are the producer's side. The tests check every recorded run, page and segment against
   the pinned C201 definitions with the one validator over an extended registry. That is an
   oracle, never a second production validator. ADR-158 §3's "refused whole" now holds for every
   value.

3. **The sandbox's result is what the extractor uses** (amends ADR-158 §5 and the D-SEC01-2 leg (c)
   note). `ExtractionInput` no longer carries the retained bytes. Instead:
   - A parsing method (`native_text`, `deterministic_layout`) is given the sandbox's strict parse
     (`parsed`).
   - Another method is given the bounded output of the extractor's own renderer
     (`Extractor.renderer`, a `"module:function"` entry point), run by `render_evidence` in the
     same sandbox at the same G3 ceilings (`rendered`).
   - With no renderer, the method gets the strict parse of an admitted format.

   An unadmitted format (XML with a DTD, ZIP, HTML, PDF) therefore never reaches an in-process
   extractor: without a renderer it fails `format_not_admitted` before the extractor is called. A
   renderer that is refused or does not complete fails the run (`render_refused:<outcome>`).

   No admitted renderer exists. The tests' stand-in is
   `tests.support.sandbox_entrypoints:render_document`, and an admitted renderer per format is
   D-DISC04-5 with D-DISC04-3. The hook stays a fixture tripwire, not containment (ADR-149): a
   renderer's isolation is OPS04's (D-SEC01-1).

4. **A literal is its located span** (AC2, EX4; ADR-158 §4's "never stronger than declared" gains
   its literal half). A segment with a literal is refused (`segment_literal_differs`) when its
   selector locates a span that differs (`locators.literal_matches`):
   - a `text_range`: the span after the named normalization, against the literal after the same
     normalization (never a compatibility mapping);
   - a `byte_range`: the span against the literal's UTF-8 bytes;
   - a `json_pointer`: the string named, or the canonical encoding of another value.

   A region locates an image, so it has no comparable span. A segment that reads a critical field
   must be a `document_region` on the field's page, inside the planned region on the original page
   (`geometry.region_within`); otherwise it is refused (`field_segment_outside_planned_region`).
   So `001O` is never recorded as `0010`, whatever the extractor says.

5. **Geometry and time evidence is recorded and resolvable** (amends ADR-158 §3). The observations
   a report cites are stored with the run: `ExtractionView.observations` and
   `DocumentExtractions.observation(realm, run_id, id, tenant_id=)`. Every recorded
   `source_observation` resolves there. An evidence reference of kind `evidence_object` must name
   the evidence itself, and other kinds resolve to nothing.

   Page facts of the same exact bytes hold across runs (`page_contradicts_recorded_bytes`):
   - a page recorded `missing` or `encrypted` is never later reported in another state;
   - a page recorded `present` is never later `missing` or `encrypted`.

   These records still rest on the worker's own word. An observation is what the worker recorded,
   not an independent proof, and the declared page count is the caller's. Worker-event evidence
   from the kernel is D-DISC04-5.

6. **Times are judged against the clock at recording.** `execute(..., clock=)` reads the recording
   instant after the extractor returns (`None`: the call's `now`). A reported time later than that
   instant is still `time_in_future`. A deadline passed by then fails the run (`deadline_passed`).
   The executed version and its event are recorded at that instant.

7. **Admission is judged exactly, at every act** (amends ADR-158 §§6, 7):
   - A processor admission names an exact extractor version. The F1 `processors` value is
     `processor_value(id, version, digest)`, `"<id>@<version>#<digest>"`, so an admission naming
     only the id, or another version or digest, admits nothing (a reading, D-DISC04-4).
   - `execute` refuses an extractor whose `identity` is not the plan's `engine_ref`
     (`extractor_not_planned`).
   - The cited F1 `UseEvaluation` is unversioned, so a versioned citation is 422
     `processor_admission_not_exact`.
   - The admission is judged again when the run is recorded. A refusal records the run
     `restricted` (`admission_withdrawn:<code>`) with nothing of the report; unknown authority
     raises and leaves the run planned.
   - It is judged again at review (403 `use_<result>`). Only `permit` admits: `needs_review` does
     not.
   - A review decides a field only if the field was read, so approving a failed run marks no
     never-extracted field `reviewed`.

   The run-level reading of a review is stated in D-DISC04-4: the latest non-abstaining decision
   of any independent reviewer on the current version decides every abstaining field that was
   read.

8. **Command keys are the tenant's own.** The library's idempotency keys are
   `(realm, tenant, "<act>:<command id>")`. Another tenant reusing an id never receives this
   tenant's record.

9. **No sandboxed parse runs under the registry lock.** `resolve` reads the registry under the lock
   and resolves outside it: the evidence is re-read and a JSON pointer parsed in the sandbox there.
   `execute` parses once, outside the lock, for all of a report's pointers (re-validated under the
   lock by re-reading the bytes), and resolves under the lock against that one parse. One tenant's
   slow parse no longer blocks every tenant's reads.

10. **The bootstrap's host-data refusals are closed** (amends ADR-158 §5). The module factories
    (`create_builtin`, `create_dynamic`, `init_frozen`, `get_frozen_object`) refuse
    `UNAVAILABLE_IMPORTS` themselves (`factory_allowed`). The meta path still answers
    `import pwd` with `ModuleNotFoundError`, which `shutil` tolerates. So
    `BuiltinImporter.find_spec` then `module_from_spec` is refused too.

    Installed-tree paths are compared case-folded (`fold`, `str.casefold` captured in `main`). So
    `SITE-PACKAGES` is refused on a case-insensitive volume, and a case-sensitive volume only
    refuses more. The extension factory's installed-tree check now has its own test.

    These are fixture-tripwire claims only, not containment (ADR-149). `FIXTURE_BYPASSES` is
    unchanged: these routes are closed, not bypasses.

11. **Small inputs.**
    - A NUL in any text of a plan or review input is 400 `nul_character` at its pointer (ADR-151).
    - A region selector that is not a closed C201 `Selector` is 400 `selector`.
    - `max_pages` outside 1..1000 is 400.
    - `JsonPageReader` reads absent and present members apart. An absent more flag says nothing;
      a present `null` one is `more_not_boolean`; a cursor is a string, or `null` or absent for
      none.
    - The panel's identifier is one path segment (`record-panel.tsx`, the coordinator's merge;
      `refresh-acquisition.spec.ts` "one path segment").

## Consequences

- AC1, AC2 and AC-UI keep ADR-158's layers. This round adds tests for the review's and the
  coordinator's surviving mutants (F-052) and for each repair. Every recorded run, page and
  segment validates against the pinned C201 definitions in the tests.
- `DocumentExtractions(evidence, desk, retention)`: every caller passes the retention seam (the
  tests' `FixtureRetention`). `Extractor` gains `identity` and `renderer`. `ExtractionInput` loses
  `body` and gains `parsed` and `rendered`.
- Extraction tests spawn one renderer child per execution, which takes about twice as long.
- Four tests asserted the old behaviour and were corrected, each listed in the run ledger.

## Alternatives considered

- **Refusing every non-JSON format for OCR outright, with no renderer:** honest but it leaves OCR of
  a scan impossible even in fixtures. The renderer keeps the bytes in the sandbox and is
  documented as the only route.
- **Validating with the schema validator in production over an extended registry:** refused. It
  would be a second registry and validator (AGENTS: never a second validator), and the
  definitions are not registered (D-DISC01A-8).
- **Withholding text only by policy, keeping it while bytes are gone:** refused (packet 10 §CRUD: a
  now-unavailable object displays its availability, not reconstructed content).

## Revisit trigger

An F2 evidence lineage producer lands (D-DISC04-8), an admitted renderer or processor lands
(D-DISC04-3, D-DISC04-5), or the durable store lands (D-DISC04-1).
