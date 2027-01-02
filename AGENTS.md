# Enargeia research and canonical specification program

> Current phase (2026-11-16T17:05:12Z): **v0.9.1 build AUTHORIZED and IN_PROGRESS.** Build checkout and read boundary: docs/build/planning/v09/SETUP.md; live state: docs/build/LEDGER.md; chain: docs/tickets/00_MANIFEST.md. Research, design and decomposition stay DONE. Code and isolated testing only; no source/held/external/paid/deploy/publish/merge action is authorized.


Canonical repository: `/Users/stevenvitali/Enargeia`.

Repository discovery (2026-11-17T22:41:57Z, operator decision): the scan and read-boundary rules are lifted.
Ordinary engineering reads (`git status`, `rg`, `ls`, `find`, tests, validators, history checks, CI)
are allowed in this checkout, including the original `/Users/stevenvitali/Enargeia`. The held-data rule
itself stays: never read, use, copy, commit or delete the contents of the held C11 and D2-P31 files
(gitignored under `docs/research/C11_artifacts/**/private/` and `docs/research/D2_artifacts/private/`).
Never add them to git. Start recovery from the files below.

For a fresh session or interruption recovery, read
[docs/planning/RESUME.md](docs/planning/RESUME.md), then follow its current-state recovery sequence.
Do not resume a historical digest, worker cursor or batch merely because an older prompt names it.
Use that history only for the specific unfinished claim that current state identifies.

Authority: [the ledger](docs/research-ledger.md) owns live status;
[units.json](docs/planning/units.json) owns substantive contracts;
[DECISIONS.md](docs/planning/DECISIONS.md) owns founder rulings;
[EXECUTION_PROTOCOL.md](docs/planning/EXECUTION_PROTOCOL.md) owns current procedure.
The protocol's bounded work,
independent review, effort limits, consolidation and periodic self-review survive session changes.
One coordinator owns shared state. Preserve existing unit rows and requirement reservations.

[PRE_FIX_CONSOLIDATION.md](docs/planning/PRE_FIX_CONSOLIDATION.md) and
[D1a_current_record.md](docs/research/D1a_current_record.md) are navigation and qualified
disposition records, not substitutes for primary evidence or proof of complete archive review.
Their open RC-1–4 duties must survive recovery and be resolved at their stated reliance gates.
Do not silently discard material legacy findings or restart recursive process certification.

Retain exact source restrictions, held files, deferred access and founder gates.
No decompose-spec execution, build tickets or implementation in this program.
O5 exact-version ratification and explicitly accepted O6 handoff remain mandatory.

## Authorized decomposition phase

Recorded 2026-11-12T01:46:46Z. The user separately authorized `decompose-spec` using the frozen
`docs/decomposition-prompt.md`, including tickets and build-memory planning artifacts.
This supersedes only the earlier decomposition/ticket ban for this phase. Research remains
DONE at checkpoint `a0256760`; Q3/Q4/Q5 and accepted O6 are not reopened.
Current decomposition navigation is `docs/build/planning/2026-11-12_decomposition-handoff.md`
and `docs/tickets/00_MANIFEST.md`; build state is `docs/build/LEDGER.md`.
Stop at the decomposition handoff. Implementation, `orchestrate-build`, deployment,
publication, spending, messages, held data/metadata and source-permission renewal remain
unexecuted and unauthorized by this phase. All original source restrictions and gates remain.

## Build memory

This repo uses committed build memory (agent-skills `build-memory` v2). If you are running a
build ticket, read these first:

- **`docs/tickets/DEFERRALS.md` — read it first, every run.** It is the append-only ledger of
  owed work. If your ticket (or a landed prerequisite) unblocks an `OPEN` row, closing it is
  part of your run. Never delete a row; a deferral not in the file did not happen. *(Critical
  Gotcha: skipping this is how obligations silently vanish between sessions.)*
- **`docs/tickets/00_MANIFEST.md`** — the ticket chain: the authoritative order, the four
  build rules, the requirement-ID index. A human can drive the chain from it alone.
- **`docs/build/LEDGER.md`** — the machine state (`nextTicket`, `chainTip`, gate decisions).
  `orchestrate-build` and `drive-build.sh` parse it.
- **`docs/build/`** — the record of what happened: `runs/<ID>.md` (per-ticket run ledgers),
  `pr/<ID>.md` (PR bodies), `BUILD_INDEX.md` (one row per landed ticket), `readouts/` (gates).
- **`docs/adr/`** — decision records; `README.md` is generated (`build-memory adr-index`) —
  never hand-edit it.

Rules that hold across the build: contracts and history are **append-only** (amend by adding a
dated note or a new ADR, never by rewriting a landed file); PRs **stack** (each ticket forks
from the previous ticket's branch); a **gate is a pause, not a block**; **secrets never** enter
any ledger (record `provided: yes/no`); every date comes from `date -u`. Validators, scanners and history checks may run directly in this repository; the isolated read-boundary requirement was lifted by the operator (see the top of this file). Do not weaken checks or claim unrun passes.

## 2026-11-12T03:52:15Z — active scope/design correction

The user authorized correction to a general commercial-event platform bootstrapped with jurisdictions, rejecting Toronto reference maintenance as the project objective. This supersedes conflicting historical Toronto-only/no-reopening instructions for this bounded repair only. See the latest scope-correction entry in `docs/planning/DECISIONS.md` (repository-relative) and latest `docs/build/planning/2026-11-12_decomposition-handoff.md`. Root owns shared state; `/root/scope_repair_author` and `/root/scope_repair_review` are fresh Astra High bounded roles. No implementation or source/external act. Historical research remains complete; no accepted source study is reopened. Current34-ticket plan remains withheld from execution pending corrected design/decomposition.

## 2026-11-12T04:48:46Z — platform design repair complete; exact ratification pending

The corrected general commercial-event platform design is installed as `docs/2_canonical_design_spec_v0.4_draft.md` with exact packet `docs/design/platform_v0_4/packet-index.json`, SHA256 `3fbef6278a8b5fcc323bcb44a324ad5cb095c426b7a2b9a3d8c01ba511f09c98`. Current handoff/review/readiness: `docs/design/platform_v0_4/handoff.md` and `packet-review.md`. One grouped independent review and affected corrections closed R1–R6; qualified static/reference/conservation checks pass. No active author/reviewer duty remains. Do not repeat accepted upstream research or the completed scope/typed review.

**Next:** obtain exact founder ratification of this concrete packet as required by meta-plan§10/O5; no answer is recorded yet. After ratification, finish accepted successor handoff and the already requested corrected decomposition with complete-run256k sizing. The old34 engineering/59-row plan is withheld, not executable or a target count. Original research remains DONE at a0256760; original canonical/O3/98 normative pins and appendices are preserved. Historical Q5/O6 do not approve the changed packet. Build remains NOT_STARTED; no implementation/orchestrate-build or source/external/held action is authorized. Actual standards-engine/SQL/runtime/source/human/public/commercial proof remains at the proper gates. First real production source and paid buyer/job/offer/loss policy remain later dependent choices, not another generic design permission.

## 2026-11-12T06:52:13Z — current autonomous canonical resynthesis

The user explicitly authorized planning and execution through the complete revised final canonical design and implementation specification at the depth of the supplied comparator projects. **Current task is active; do not stop at the old v0.4 ratification cursor.** Recover [the single completion plan](docs/planning/resynthesis/PLAN.md) (repository-relative path); it owns current deliverables, completion tests, worker ownership and progress. Root coordinates bounded fresh Astra High authors/reviewer. No research restart, decomposition, implementation or source/external/held action is authorized by this phase. The concrete final reviewed spec is presented before exact ratification is requested.

## 2026-11-12T08:20:21Z — comprehensive canonical specification complete

The latest autonomous resynthesis task is complete. Current proposed canonical source is
`docs/2_canonical_design_spec_v0.5_draft.md`, SHA256
`68169e73abd47900c9c959d68fb55a87bed9a1807e831ba1b3a688f5352f8b0e`.
Final packet index `docs/design/platform_v0_5/packet-index.json` SHA256
`72ac6b395a77ec262cdbbc580ecd0b368f6470352f13fe5d83b289205a80383f`.
Read `docs/design/platform_v0_5/handoff.md`, `review.md` in that same directory,
and the completed `docs/planning/resynthesis/PLAN.md` for exact assurance/recovery.
One integrated independent review and affected rechecks closed all nine findings and
the two narrow discovery residuals.15 qualified static checks pass. Actual standards-engine,
SQL/browser/runtime/source/human/public/commercial layers remain unperformed at their named gates.

The general product design is complete for exact founder review; no ratification answer is recorded.
Do not repeat the accepted research, synthesis or unchanged review. The old34-ticket/59-row chain
remains withheld; build is NOT_STARTED. This phase ends at the completed design handoff.
No decomposition/implementation/orchestrate-build, source/held access, permission renewal,
external messaging, deployment, publication or spending was performed or newly authorized.
The exact safe review copy is open in Zed at `/tmp/Enargeia-decomposition-review-12j1k1x1`.
No author/reviewer work remains active. Original82 accepted/C16 excluded and historical Q3/Q4/Q5/O6
remain preserved; their ratification does not approve changed bytes.

## 2026-11-12T16:29:32Z — current interactive specification review

The user authorized the proposed next-step sequence, starting with an interactive review and informed final revisions before continuing. Recover `docs/planning/INTERACTIVE_SPEC_REVIEW.md` (repository-relative): it owns the current questions, answers/affected-section map and downstream sequence. IR-001=C (equal workspace/API priority) and IR-002=A (automatic monitoring, in-app updates, opt-in email digest) are decided. IR-003=A (unified product/tailored views) and IR-004=B with an explicit evidence/quality condition are also decided. IR-005 now requires a critical explanation of customer workflows and queue centrality; no relevance default is adopted. IR-006 has a working structured-first/conversational-later preference. Recover the walkthrough’s current cursor and revision queue. Preserve reviewed v0.5 as baseline and reuse unchanged research/review. The sequence includes corrected decomposition and later implementation after this review/adoption; older blanket implementation prohibitions do not override this later prospective instruction. Actual source/held/external-action and human gates still apply. Do not execute the old34-ticket chain or advance past the current interactive step without the user’s decisions.


## 2026-11-12T21:20:12Z — engine/knowledge product and complete administrative workbench

The latest founder statement explicitly centers the reusable discovery, semantic interpretation, canonicalization/entity-resolution and continuous ingestion/refresh engine, whose canonical linked knowledge/data product supports later customer applications. First web application: a complete engineering/admin workbench over a shared general HTTP API, exposing every supported backend capability and its state/history/evidence/controls. Preserve exact intent in `docs/planning/ENGINE_VISION_2026-11-12.md`; current finite work and subsequent research/design roadmap are `docs/planning/ENGINE_REDESIGN.md`. The customer-queue interview is superseded as the next task. Earlier business-workspace/API priority is resequenced; downstream monitoring/relevance/customer UX preferences remain recorded but do not constrain the first engine milestone.

Targeted new primary documentary/technical research is explicitly requested for unresolved engine architecture, ontology, AI workflows, platform selection and economics. Reuse accepted source/industry research; do not restart the historical82-unit program. This does not authorize source-dataset acquisition, held data/metadata, permission renewal, accounts/payments/messages/publication/deployment or implementation at this interactive step. Keep C16 excluded from its original round and full source/OBS/RC/CAP/GATE/REC/DOC duties.

Root owns canonical/shared state. Fresh bounded Astra High analyses: `/root/engine_semantic_gap` (exact current-spec/strategy gap analysis) and `/root/engine_data_architecture` (initial primary technical evidence); one fresh independent interpretation reviewer follows integration. Preserve reviewed v0.5 canonical/packet bytes and their scope-specific assurance; they are not adoption/readiness for this clarified objective. Current deliverable is rigorous intent review, gap map, initial evidence and dependency-ordered remaining design plan, then interactive ontology/operating-constraint decisions. No stack, ontology scope, first geography or browser-model performance is silently selected. Old34-ticket chain stays withheld.


### 2026-11-12T21:27:42Z — initial engine interpretation reviewed; interactive decisions pending

The bounded initial assessment is complete: `docs/planning/ENGINE_ASSESSMENT.md`; full preserved founder statement: `docs/planning/ENGINE_VISION_2026-11-12.md`; remaining concrete D1–D7 program and pending ER-01/ER-02: `docs/planning/ENGINE_REDESIGN.md`. Both bounded analysts and the fresh independent interpretation reviewer are finished. One grouped roadmap clarification was applied. Current cursor is the two actual founder questions about ontology horizon and production-autonomy policy; no answers are inferred. Future deep design/successor work remains active, not completed. Resume from actual replies and this plan, not the obsolete customer-queue interview or old ticket chain. Reviewed v0.5 canonical/packet hashes are unchanged.


## 2026-11-12T21:48:34Z — authorized phase2 research/design operationalization

Founder answered ER-01/ER-02 and directed proceeding with the second-phase meta-plan, adding careful Aletheia, Episteme/Episteme-r2 and Eleutheria probes and inter-project redundancy/reuse assessment. Current authority is `docs/planning/engine-phase2/META_PLAN.md`, with scoped `research-ledger.md`, `units.json`, `execution.json` and `OUTLINE_TRACE.md` in that directory. Recover this phase2 ledger, not the historical root DONE/O6 cursor. Initial read-only probes A201–A203 run in fresh Astra High contexts; root alone owns canonical/shared state. Explicit synthesize-spec plan/run modes and scoped state preserve the original frozen program without repurposing its IDs or runner. See META_PLAN for dispatch/verification adaptation. No new source/external/build act follows. Continue through research/design and independent review; final exact adoption remains the concrete reviewed-packet step.

## v0.9 assigned-build recovery

For a separately authorized assigned v0.9 implementation ticket, follow docs/build/planning/v09/worker-context.md after this file and full current DEFERRALS. This bounded current-build exception replaces historical research-recovery loops for that assignment only. Complete manifest global rules and own/dependency/requirement rows remain mandatory current reads. No source/held/external gate is waived. Decomposition does not authorize implementation.

## 2026-11-16T17:05:12Z — v0.9.1 build authorized; SETUP complete

The operator authorized SETUP and implementation of the accepted v0.9.1 plan (verbatim:
`docs/build/planning/v09/build-authorization-2026-11-16.md`). This supersedes the planning-only and
no-implementation instructions above for the build phase only. Build workers recover in this order:
this file → `docs/build/planning/v09/SETUP.md` → `docs/build/planning/v09/worker-context.md` → full
`docs/tickets/DEFERRALS.md` → the ledger head → their ticket.

The build may run in any checkout of `origin/main`, including the original `/Users/stevenvitali/Enargeia`
(operator decision; the scan rules are lifted, see the top of this file). Ordinary engineering reads are
allowed everywhere. Held-file contents stay off-limits and must never be committed. The build grants code and isolated testing only: no source
acquisition, held data, permission renewal, paid services or model calls, deployment, publication,
production mutation, messaging beyond the GitHub PR workflow, or merging (mergePolicy OPERATOR). Human
appointments, truth labels, budgets, observations and gate answers are never inferred.

## Engineering commands (build code; added by FUND01.1)

Python 3.13 (`.python-version`) managed by `uv`; the lock `uv.lock` is committed. Decisions: `docs/adr/ADR-001-*`.

- Setup: `make setup` (= `uv sync --locked`). Add a dependency only with `uv add` and commit `uv.lock`.
  uv 0.12.6 cannot download CPython 3.13.18: install that exact interpreter first (CI: setup-python).
- Test: `make test` (= `uv run pytest`). PostgreSQL tests (`@pytest.mark.pg`) start a throwaway
  `postgis/postgis:18-3.6` container (pinned digest in `tests/conftest.py`, linux/amd64, random
  loopback port, removed at session end) or use `ENARGEIA_TEST_PG_DSN` (CI service). Without
  Docker they FAIL, never skip; run the offline subset explicitly with `make test-offline`.
- Lint: `make lint` (ruff check + ruff format --check + mypy strict on `engine/`); fix with `make format`.
- CI: `.github/workflows/ci.yml` runs setup, lint, test against a PG18 service, then the pinned
  build-memory validator (tree + history). Same image digest as the harness; keep them equal.
- Layout: code in `engine/<area>/<ticket_pkg>/` (e.g. `engine/foundation/fund01_1/`); tests mirror
  it under `tests/<area>/<ticket_pkg>/`. Shared fixtures (`pg_cluster`: throwaway databases and
  roles) live in `tests/conftest.py`; per-ticket fixtures in that ticket's `conftest.py`.
- DB tests: act as a NOSUPERUSER NOBYPASSRLS role via `pg_cluster.connect(db, role=...)` (set at
  connection start, so it survives rollback; superusers bypass RLS) and roll back; never rely on
  committed state from another test.
- The J1 base SQL is canonical: `engine/foundation/fund01_1/sql/` is byte-pinned (SHA-256 in
  `artifact.py`). Never edit it; FUND01.2 consumes it via `load_base()` / `assembly_binding()`.
- The complete J1 schema (FUND01.2, ADR-003): `engine.foundation.fund01_2.install(conn)` is the only
  installer (one atomic transaction, refuses non-empty/incompatible targets, grants nothing). Tests
  needing the schema use the shared `j1_db` fixture; code relying on it first calls
  `require_complete_installation(conn)`. The tail under `engine/foundation/fund01_2/sql/` is
  byte-pinned too. Adding objects inside `g2_contract`/`j1_contract` changes the pinned definition
  digest and needs its own verification extension and ADR; new schemas do not.
- CI runs once per PR head (`pull_request`); `push` runs only on `main` (ADR-004).
- The storage schema (FUND02.1, ADR-005): `engine.foundation.fund02_1.install(conn)` adds the exact
  platform overlay (`platform_contract`) then D201 (`engine_p2`) after J1, once; PostGIS 3.6 in
  `public` is an administrator prerequisite (created between the two migrations; never by an
  installer). Its D201 SQL changes three `g2_contract` constraints and the installer adds one
  `g2_contract.schema_catalog` row, so on a storage database
  FUND01.2's verifier fails by design: call `fund02_1.require_complete_installation(conn)` (it also
  proves J1). Tests use the shared `storage_db` fixture or `storage_factory`. Both SQL files are
  byte-pinned; the overlay carries exactly the declared AM-01 source amendment
  (`fund02_1.artifacts.SOURCE_AMENDMENTS`, ADR-014), so `check_page_tokens` compiles and
  `DEFERRED_BODY_CHECKS` is empty. Never edit the design source or the frozen packet copy.
- The codecs (FUND02, ADR-007): `engine.foundation.fund02` is the sole owner of engine-cjson/1
  (`parse` takes original bytes; numbers are exact `JsonNumber`, never float), the 14 registered
  digest profiles (`profiles.owner_digest` / `digest`, profile-bound `SubjectDigest`), the typed
  refs (`refs`), exact decimal literals (`values`) and the producer codecs (`producers`). Any code
  that computes or verifies a D201/D202 digest uses it, never a second serializer, and hashes the
  original bytes before JSONB storage. `fund02.conformance` runs the pinned source vectors.
- Security (FUND03, ADR-008): `engine.foundation.fund03` is the sole owner of the permission/role/
  operation catalog (`catalog`), `SecurityContext` (only its authenticator mints one),
  ReleaseCheck/NoticeReleaseCheck (`authorization`; the shipped witness `UNAVAILABLE_UNTIL_OPS01`
  denies everything until OPS01), principal/membership/credential/challenge generation, recovery
  and revocation (`identity.IdentityAuthority`, in-process store until D-FUND03-2), Django 5.2.19
  browser transport (`browser.BrowserSecurityMiddleware`, `DJANGO_SECURITY_SETTINGS`), service
  credentials (`services`) and database isolation (`isolation`). On an isolated database
  (`apply_isolation`) the FUND01.2/FUND02.1 verifiers report the revoked PUBLIC defaults by design:
  call `isolation.require_isolated_installation(conn, binding)`. Tenant-serving SQL runs inside
  `isolation.tenant_transaction(conn, decision, now)` with a fresh allowed ReleaseCheck decision. Operation owners grant EXECUTE on their fixed
  functions to the serving-gateway role; never grant table DML to runtime roles.
- Amendments (AMEND01, ADR-014): `engine.foundation.amend01.apply_amendment(conn, binding)` adds the AM-02
  policies (writer-only tenantless path for the `validated_writer` role; forced tenant RLS on the 9
  tenant-carrying `engine_p2` tables) on the isolated installation; it grants nothing. On an amended
  database call `amend01.require_amended_installation(conn, binding)` (it composes FUND03's verifier, which
  then reports the AM-02 policies by design). Tests use the shared `amended_db` / `amended_factory`
  fixtures. Writer grants are ADMIN01A's (D-AMEND01-2); new tables/types/policies in the four schemas
  must extend this verifier (F-013).
- The C202 populated fixture (SEM00F, ADR-016): `engine.semantics.sem00f.load_fixture(realm="synthetic-fixture")`
  is the only loader of the adopted `C202-contracts.json /x_review_journey` (SHA-256-pinned bytes; any other realm
  is refused). It returns validated immutable handles: `fixture.registry.resolve(ref)` by complete typed identity
  only (FUND02 refs), `schema_assignments()` for DATA00F0, `value(pointer)` / `selection(selector)` deep copies.
  `journey.journey_problems` runs the full original recipe plus typed checks. Static integrity only: never runtime,
  source, human or production evidence (D-SEM00F-1). Never edit the fixture or its digests to make a test pass.
- The D203 schema registry (DATA00J0, ADR-017): `engine.data.data00j0.j0_registry()` is the single in-process schema
  registry (library; no database object). It holds DATA00J0's 114 exact C201/C202/D201/F2 selections under their original
  URI (`$id`; F2 `urn:enargeia:schema:F2:1.0.0` root `/design_schema`), version and file SHA-256, read from the pinned
  committed bytes through FUND02. Look up with `lookup_uri(uri[, fragment])` / `lookup_file(path, selector)` / `require(...,
  version=, digest=)`; resolve `$ref` offline with `resolve_ref`. DATA00F0 adds its 66 with `j0_registry().extend("DATA00F0",
  [Selection(...)])` (a new registry; J0 entries unchanged; re-registration, changed documents and open `$ref` closure are
  refused) and never registers the 110 shared selections again. Static schema conformance only: no instance validation,
  runtime eligibility or authorization. Production code must not import `engine.semantics.sem00f`.
- The composed schemas and validator (DATA00F0, ADR-019/020/021): `engine.data.data00f0` is the interface for DATA00F1/SEM02A
  (do not depend on `engine.data.data00j0` directly). `f0_registry()` is DATA00J0's registry extended once with DATA00F0's
  66 own selections (D202 `urn:enargeia:engine-phase2:D202:contracts:1`, D201, C202, C201): 180 entries, closed `$ref`
  union, original URI/version/digest; never extend it again under `DATA00F0` and never re-register a shared selection.
  `f0_validator().validate(instance, uri[, fragment], version=, digest=)` is the only fixture-schema validator: JSON
  Schema 2020-12 via pinned `jsonschema`/`referencing`, offline in-memory projections of registered bodies only, ECMA-262
  `pattern` (`regress`), `format` annotation-only (the 2020-12 default), plain-JSON instances only (a FUND02 `JsonNumber`
  is refused: convert a FUND02 value with `json_instance(value)`, exact or `InstanceError`; a lone surrogate in a string
  or member name, a cycle, a container shared by two paths, a `str`/`dict`/`list`/`int`/`JsonNumber` subclass (exact
  types only), an `int` beyond the interpreter's integer-string limit (4300 digits) or nesting deeper than 128
  containers is refused as non-JSON, ADR-026/027/028). Within one call each `$ref` evaluation is memoized per (instance
  node, target, resolver state) and `ValidationIssue.alternatives` expand lazily, results equal to the unmemoized engine
  (ADR-028); the adapter refuses a non-plain row or record body before reading it and checks the caller's
  `parsed.exact` rows against the pinned digests and member order, validating only private copies taken as each caller
  value is checked (a row the caller's record code rewrites mid-case is reported), and resolves each assignment by exact
  type and typed value, never its `__eq__` (a subclass never vouches); a body holding `$schema` is refused (ADR-029). FUND04's closed record
  validator (`engine.foundation.fund04.schemas`, ADR-009 §1) validates FUND04's own F1/F2/F3/F6 records and, unlike
  `f0_validator`, asserts `format: date-time`; on the named corpus (FUND04 World bindings/evaluations and their mutants) it is never more permissive on JSON-valid instances of the shared F2 definitions; it accepts lone-surrogate strings, which `f0_validator` refuses as non-JSON (ADR-026, ADR-027, ADR-028; routed to REPAIR01A). Locate a failing keyword by `ValidationIssue.entry_uri` /
  `keyword_location` (absolute, through `$ref`), never by `schema_path` (it omits `$ref` steps). Do not add a
  second validator or call `jsonschema` directly. `run_c202_adapter(sem00f.load_fixture(realm="synthetic-fixture"))` runs
  the 83 C202 cases, each also checked against its pinned original row digest and its pinned member order
  (`C202_MEMBER_ORDER`, no serializer); repeated or unassigned artifact records are reported; a report passes only for
  exactly the pinned `C202_ASSIGNMENTS`, validated by exactly `f0_validator()` (a caller-supplied validator is used, recorded and never passes; each outcome names the resolved assignment, ADR-030) (call it from tests; the package never
  imports SEM00F). Structural only: no runtime eligibility,
  mutation-guard enforcement, source truth or authorization.
- The data fixture factory (DATA00F1, ADR-031): `engine.data.data00f1.build_corpus(sem00f.load_fixture(realm="synthetic-fixture"))`
  materializes the 30 companion records (`CORPUS`, companion order) from the SHA-256-pinned committed E201/D201/D202 bytes and
  returns an immutable `FixtureCorpus` (`record("<file>#<selector>").body()` deep copies; `passed` is derived, ADR-033: only the
  exact object `build_corpus` sealed from the pinned sources with exactly `f0_validator()`, no problem, records exactly `CORPUS` in order,
  each re-hashing to its node pin; a copy, constructed or rewritten corpus never passes; `corpus=` is read once). Per record it checks the exact node (per-record fixture-codec pin, both parsed views equal), its own identity
  only through FUND02 (E201 wrapper whole-body digest; D201 registry additions `verify_fixture_identity`; D201 artifacts
  `verify_logical_artifact`), its declared schema only through `f0_validator` (15 records; the rest say why not) and every
  `{kind,id,version,digest}` reference over the declared registries (C202 located by the caller's SEM00F `registry.resolve`,
  never trusted: identity equal to the reference, `verify_fixture_identity` on the full record, and the record equal to the
  committed node and identity at its pointer in the DATA00F0-registered C202 bytes; D201; E201 whole body only, never a
  wrapper body's inner artifact: operator decision B33, ADR-032). The 28 unresolved occurrences are a pinned oracle
  (`EXPECTED_UNRESOLVED`, D-DATA00F1-1/-5); any other is a problem. Handles hold frozen values; floats are refused. `inventory_problems(expected,
  corpus)` checks a caller's selection list. `a3.prepare_a3_inputs(corpus)` (refused unless `corpus.passed`) supplies the records/150 wrapper re-read from the
  committed bytes (the record must equal it) and verified against the pinned A3 binding's whole-body digest, resolved with A3's own
  resolver over the pinned bytes (of `corpus.resolver` it takes only the C202 locator, `corpus.resolver.c202_locator`, whose every answer is verified; ADR-033 §3, ADR-034), the four fixed current fields and their complete transitive current closure (no selector,
  phase or scope input); `a3.resolve_historical_scope_vector` always raises `A3HistoricalUnavailable` (fixture-content/1 missing).
  Never edit the pins, fixtures or the binding to pass a test; the package never imports SEM00F or DATA00J0. Static fixture
  conformance only: no eligibility, current authority, truth, approval or handler success (DATA03B validates A3, D-DATA00F1-4).

- The workbench (ADMIN01A1) builds with Node from .node-version. Run `make setup` for the locked Python
  and npm environments and pinned headless Chromium, `make workbench` for the isolated single-process
  Django server at http://localhost:8000, and `make test-browser` for the offline mounted keyboard,
  axe and reflow suite. Set ENARGEIA_WORKBENCH_PORT to choose another loopback port. `make lint`
  also checks the generated E201 read adapter, TypeScript and ESLint. `make test` includes Python
  with PostgreSQL, frontend unit tests and the headless suite. `make test-pg-teardown` explicitly
  exercises the default harness in a real separate pytest session even when the full suite used
  ENARGEIA_TEST_PG_DSN. The bundle is built locally and in CI. Refresh the generated wire projection
  with `uv run python tools/generate_workbench_wire.py` when its owning contract changes.

## 2026-11-18T18:49:58Z — ADMIN01A successor consumer routing

ADMIN01A1 owns the single-process session and fixed account forms, structural shell, versioned
E201 catalog and filtered registration reader (engine.admin.admin01a1), shared read client,
poll lifetime and H6 CSS tokens (frontend/src). ADMIN01A2 consumes these interfaces for common
inspection, history, accessibility and mounted parity. ADMIN01B extends the same transport with
commands, receipts, status and recovery. FUND05 owns the operational capability GET. Consumers
116, 117a, 126, 134, 138, 146 and 203 follow the B42/B43 dated notes in their live contracts.
B22 keeps durable identity at ADMIN02 and grants with each actual first writer. The B35 teardown
belongs to A1. H101/H105, composed control/storage/job/receipt and later domain proof retain their
original gates.

## 2026-11-26T03:59:02Z — engineering layout and conventions (B45, CODEORG01)

The code map is docs/engineering/architecture.md and the rules are docs/engineering/conventions.md
(ADR-069, ADR-070, ADR-071). Production paths and symbols are named by responsibility, never by
ticket; new code follows the target layout there. Until each corrective ticket (115f–115r,
CODEORG02 … CODEORG14, before ADMIN01A2) lands, the "Engineering commands" section above still
describes the live paths; each CODEORG ticket appends a dated note listing what it moved (old →
new, from docs/engineering/review/module-map.json). Do not add new code under `engine/foundation`,
`engine/data`, `engine/semantics` or `engine/admin`.

## 2026-11-26T07:24:13Z — CODEORG02 test support and live organization guards

Test support is the importable package `tests/support/`: `paths` (`REPO_ROOT`, found like pytest's
rootpath, and `packet(name)` for pinned planning packets; never `Path(__file__).parents[N]`),
`postgres` (the harness: `PgCluster`, `J1Db`/`StorageDb`/`AmendedDb`, the builders, the server body
`session_server` and its seams `_docker`/`_wait_ready`; the PG image digest is pinned here now, not in
`tests/conftest.py`), `django` (the one test Django configuration, applied in the root
`pytest_configure`; packages layer `override_settings` only) and `codec_guard` (the codec sole-owner
scan and its one path-keyed `ALLOWLIST`). Conftest files declare fixtures and hooks only; a test that
reaches the server (`pg_dsn`/`pg_cluster`, directly or through a fixture) without `pg` fails
collection. Harness tests live in `tests/harness/`. `tests/architecture/` holds the dependency-rules
test (layer table, owned known departures, empty fail-closed synthetic-import exception table), the
codec sole-owner guard and the library-entry-point test; every move ticket updates their tables in
the same change (ADR-073). `make lint` adds Prettier `--check`, mypy on `tools/` and `tests/support/`,
and the review checker (`inventory`, `map`, Ruff and strict mypy on `docs/engineering/review/`);
`make test` adds `pytest docs/engineering/review/test_check_review.py`.

## 2026-11-26T08:31:29Z — CODEORG02 repair round: correction and added guards (ADR-074)

Correction to the note above: "Conftest files declare fixtures and hooks only" holds for the support
CODEORG02 moved (the harness, the repository root, the codec guard, the Django settings), not yet
for area helpers. Area conftests still export helpers that tests import, and some test modules
import others (`test_mount`, `test_challenge_transitions`, the data00f0 `test_adapter` chain);
the area tickets remove them (DEFERRALS D-CODEORG02-1). The PG image digest named in "Engineering
commands" ("pinned digest in `tests/conftest.py`") is now pinned in `tests/support/postgres.py`
(`PG_IMAGE`). Added: `make lint` runs `check_review.py live` (every Python module under `engine/`
in the working tree is a map row, a planned file or inside a target package; `map` reads only the
reviewed commit). Known departures in the dependency-rules test pin the exact names they take, so
a new name behind a listed pair fails. The schema package's re-exports of the C202 case harness
are synthetic imports outside it. A test that reaches the server through
`request.getfixturevalue` without `pg` fails when it finishes.

## 2026-11-26T09:34:18Z — CODEORG03A engine.codec (ADR-075)

Moved (docs/engineering/review/module-map.json): `engine.foundation.fund02` → `engine.codec`, with
modules `cjson` → `canonical_json`, `profiles` → `digests`, `values` → `literals`, `producers` →
`producer_codecs`, `refs` and `conformance` unchanged; `engine/data/data00j0/pointer.py` →
`engine/codec/json_pointer.py`; `conformance.load_source` → `engine.codec.load_pinned_json` (new
`engine/codec/pinned.py`); tests `tests/engine/foundation/fund02/` → `tests/engine/codec/`. Read the
"codecs (FUND02, ADR-007)" bullet of "Engineering commands" with these names. Production code imports
every codec name from `engine.codec` (one path per symbol; `engine.codec.conformance` is the
vector-oracle module); tests may import the modules.
`engine.codec` is also the one owner of the RFC 6901 pointer (`resolve_pointer`, `escape`,
`unescape`, `PointerError`), the typed comparisons (`value_problems`, `typed_problems`) and pinned
JSON loading (`load_pinned_json`, `load_pinned_views`, `PinnedSourceError`). data00f1 and SEM00F
keep their `PointerError` subclasses through `resolve_pointer(..., error=...)`.
`tests/architecture/test_codec_sole_owner.py` refuses a second pointer or pinned loader under `engine/`.

## 2026-11-26T12:14:49Z — CODEORG03A repair: codec bullet correction (ADR-076)

Correction to the "codecs (FUND02, ADR-007)" bullet of "Engineering commands", which still names the
pre-move paths (kept as written): read `engine.foundation.fund02` as `engine.codec`, `profiles.owner_digest` /
`digest` as `engine.codec.owner_digest` / `digest` (module `digests`), `refs` as `engine.codec` refs (module
`refs`), `values` as `literals`, `producers` as `producer_codecs`, and `fund02.conformance` as
`engine.codec.conformance`. Import every name from `engine.codec`. The pinned loader takes exactly `bytes` or exactly
`bytearray` (an exact `bytearray` is copied once before hashing; anything else, subclasses included, is a
`TypeError` before hashing).

## 2026-11-26T13:34:21Z — CODEORG03B codec tests by behaviour (ADR-077)

The codec's review-round test files are gone. Codec tests in `tests/engine/codec/` are named after
the module they test (`test_canonical_json.py`, `test_digests.py`, `test_literals.py`,
`test_producer_codecs.py`, `test_refs.py`, `test_json_pointer.py`, `test_pinned.py`) or the behaviour
they pin (`test_canonical_json_bounds.py`, `test_adversarial_inputs.py`,
`test_fixture_identity_subject.py`, `test_fixture_codec_bounds.py`, `test_codec_guard_shapes.py`,
`test_digest_allowlist.py`, `test_digests_at_storage_boundary_pg.py`). Add a guard-evasion shape as one
row of `EVADING_SHAPES` in `test_codec_guard_shapes.py`. `tests.support.codec_guard` now folds
constant expressions and resolves run-time parser references (ADR-077 §7). Each new fold or resolution
needs a seeded control in `tests/architecture/test_codec_sole_owner.py`.

## 2026-11-26T15:46:05Z — CODEORG04 engine.database (ADR-079)

Moved (docs/engineering/review/module-map.json): `engine/foundation/{fund01_1,fund01_2}` →
`engine.database.core_contract` (`artifact.py` → `base.py`; SQL `sql/core_base.sql`,
`sql/core_tail.sql`), `fund01_1.sqlsplit` → `engine.database.sql_script`, `fund01_1.inventory` →
`engine.database.catalog_inventory` (`LATER_GUARDS` → `COMPLETENESS_GUARDS`, `missing_later_guards` →
`missing_completeness_guards`), `fund01_1.apply` → `tests/support/database/base_fragment.py` (test-only),
`fund02_1` → `engine.database.storage` (SQL `sql/engine_storage.sql`; `D201_SCHEMA` → `ENGINE_STORAGE`,
`SUCCESSORS` → `STORAGE_ARTIFACTS`, `load_successor` → `load_storage_artifacts`, `J1_DELTA` →
`CORE_CONTRACT_CHANGES`), `fund03/isolation.py` → `engine.database.isolation`, `amend01` →
`engine.database.row_security` (`apply_amendment` → `apply_row_security`,
`require_amended_installation` → `require_row_security`, `AM02_POLICY_DIGEST` →
`ROW_SECURITY_POLICY_DIGEST`). `MIGRATION_LOCK_KEY` and `InstallationReport` are in
`engine.database.migration` (preimage unchanged). Read the "J1 base SQL", "complete J1 schema",
"storage schema", "Security" isolation and "Amendments" bullets of "Engineering commands" with these
names (kept as written); the `engine/database/` docstring states the setup order. Fixtures:
`j1_db` → `core_contract_db`, `amended_db` / `amended_factory(amend=)` → `row_security_db` /
`row_security_factory(with_policies=)`; `storage_db` / `storage_factory` unchanged. Tests are in
`tests/engine/database/` (`core_contract/`, `storage/`, `row_security/`, `test_isolation_pg.py`,
`test_sql_script.py`, `test_installation_evidence.py`, `test_migration.py`). `artifact_path` names the
new paths; evidence with an old path is refused (ADR-069 §5). SQL bytes, digests and the lock key are
unchanged. Production code imports from the packages, never their internal modules.

## 2026-11-26T17:07:28Z — CODEORG05A engine.database shared migration modules (ADR-080)

Every setup step runs through `engine.database.migration.run_migration` (idle non-autocommit
connection, one transaction, READ COMMITTED unless the step keeps its own level, the one
`MIGRATION_LOCK_KEY`, commit only on success). Every database error derives from
`engine.database.migration.MigrationError` and keeps its built-in base (`ValueError`/`RuntimeError`);
the connection alias is `migration.Connection`. Packaged SQL is read by `pinned_sql.packaged_bytes`
and verified by `pinned_sql.verify_pinned_sql` (both statement-sequence digests live there). The
snapshot helpers moved out of `core_contract` (`SAFE_SEARCH_PATH`, `safe_search_path`,
`installed_definition(conn, schemas)` — the schema list is now required —, `definition_digest`,
`non_owner_privileges`, `declared_function_bodies`, `installed_function_bodies`) into
`engine.database.definition`; foreign-object, undeclared-property and privilege checks are
`engine.database.hygiene`. Fault-injection tests patch the two named seams
(`migration.execute_statements`, `pinned_sql.packaged_bytes`; helper
`tests/support/database/seams.py`), never installer internals. SQL bytes, digests, the lock key,
grants, policies and refusal messages are unchanged.

## 2026-11-26T18:21:59Z — CODEORG05B PostgreSQL test support (ADR-081)

Database tests build core-contract rows only through `tests.support.database.contract_rows.
CoreContractRows(conn, integrated=True|False)` (`seed=False` for a bare builder); open role
connections only through `pg_cluster.role_conn(db, role)` (always rolled back and closed; `None`
is the superuser login), run superuser statements with `pg_cluster.admin_execute(...)` and
register externally created roles with `pg_cluster.adopt_roles(...)` (never `_admin`/`_roles`);
narrow privileges with a dedicated probe connection, never `SET ROLE` on a fixture connection.
Never commit to the shared `storage_db`: the root conftest fails the test (use `storage_factory`).
Renamed fixtures: `seed` → `core_rows`, `rejected` → `refused_in_savepoint`, `base_seed` →
`base_rows`, `base_rejected` → `base_refused_in_savepoint`, `empty_conn`/`base_empty_conn` →
`empty_db_conn`, storage `owner_conn`/`admin_conn`/`target`/`target_conn` →
`storage_owner_conn`/`storage_superuser_conn`/`storage_target_db`/`storage_target_conn`,
isolation `owner_conn` → `isolated_owner_conn`, row-security `world` → `rls_world` (helpers in
`tests/engine/database/row_security/support.py`). `create_runtime_roles(cluster, db, binding)`
takes `runtime_binding(prefix)`.

## 2026-11-26T19:27:36Z — CODEORG06 engine.security and engine.control (ADR-084)

Moved (docs/engineering/review/module-map.json): `engine/foundation/fund03` → `engine.security`
(`catalog` → `permissions` + `limits`, `opaque` → `tokens`, `services` → `service_credentials`,
`browser` split into the framework-free `browser` and the Django adapter `middleware`
(`BrowserSecurityMiddleware`, `DJANGO_SECURITY_SETTINGS`, `settings_problems`), `identity.py` moved
whole; CODEORG07 splits it). The current-control witness is `engine.control`: `CurrentControl` and
`CONTROL_UNAVAILABLE` (formerly `UNAVAILABLE_UNTIL_OPS01`, the same object). Import from
`engine.security` (identity names resolve lazily; the root never imports `passwords` or
`middleware`, so it loads no Django); Django names `engine.security.middleware.BrowserSecurityMiddleware`.
Read the "Security (FUND03, ADR-008)" bullet of "Engineering commands" with these names (kept as
written). Tests are in `tests/engine/security/` (threat coverage by the registered `threat` marker);
`tests/architecture/test_django_free_imports.py` proves in a child process that the installers, the
policy evaluator, `engine.control`, `engine.codec` and `engine.security` load no Django.

## 2026-11-26T21:04:09Z — CODEORG07 engine.security.identity by flow (ADR-085)

`engine/security/identity.py` is now the package `engine/security/identity/`: one module per account
flow (`signup`, `sessions`, `api_keys`, `account_actions`, `recovery`, `email_change`, `challenges`,
`generations`) as mixins over `store.IdentityStore` (rows, indexes, the one lock, rate windows,
record readers; Django-free), composed by `authority.IdentityAuthority`. Import the eight names from
`engine.security` as before; the identity package root resolves them lazily. Tests read store state
through `engine.security.identity.store.snapshot`; fault-injection patch targets are
`identity.sessions._hash` (every flow that sets a password), `identity.sessions._mint`,
`identity.store._Credential` and `identity.challenges.require_transition`. Identity tests are in
`tests/engine/security/identity/` by flow (helpers in its `support.py`); security-wide helpers are
in `tests/engine/security/support.py`; conftests declare fixtures only.

## 2026-11-27T00:14:39Z — CODEORG08 engine.use_policy (ADR-086)

`engine/foundation/fund04` is now `engine/use_policy`, and `engine/foundation/` is gone. Modules:
`evaluation` (`evaluate_use`, `UseRequest`, `ContributingInput`, identity adapters), `gate` (the
sealed `Evaluation`/`Binding`/`GateFailure`, the one `_SEALED` seal, `gate`, `release_policy`,
`PolicySource`/`UNAVAILABLE_POLICY`), `registry` (`PolicyRegistry`) with its value types in
`registry_records`, `records` (F1 views; `VersionRef` is now `RecordVersion`), `vocabulary`
(formerly `catalog`; frozen tables), `scope_rules` (formerly `rules`), `entitlement`, and
`record_schemas` (formerly `schemas`: the closed policy-record validator) with
`record_schemas.json` (bytes unchanged, pinned by `RECORD_SCHEMAS_SHA256`, read on first use).
Import from `engine.use_policy`; the schema-derived names (`ACTS`, `DIMENSIONS`, ... and
`SCHEMAS`) resolve lazily, so importing the package reads no file. The root binds the function
`gate`: take the module with `from engine.use_policy.gate import ...`. Read the FUND04 sentences
of the "composed schemas and validator" bullet with these names (kept as written). Tests are in
`tests/engine/use_policy/` (fixture `policy_world`); the `World` builder, the `Available`
control fake and the historical Toronto use decisions are in `tests/support/use_policy.py`.

## 2026-11-27T02:01:23Z — CODEORG09 engine.schemas and engine.checkout (ADR-088)

`engine/data/data00j0` and the registry, selection, document and validator modules of
`engine/data/data00f0` are now `engine/schemas`: `documents` (the five pinned schema documents,
`SCHEMA_DOCUMENTS`; the D201 pin is the codec's `D201_CONTRACTS_SHA256`), `selections` (the one
ordered table `SELECTIONS`: 114 rows with provenance `DATA00J0`, then 66 with `DATA00F0`;
`SELECTION_INVENTORY` is the DATA00F0 companion's 176), `registry` (`schema_registry()`, the one
registry of all 180 entries; entries and registries say `provenance`/`provenances`, formerly
`registrar`/`registrars`; `inventory_diff`, the one ordered-inventory comparison), `shape` (the
public keyword vocabulary), `validator` (`schema_validator()`, `validator.registry is
schema_registry()`) and `singleton` (`BuiltOnce`; test seams `registry._REGISTRY.reset_for_tests`
and `validator._VALIDATOR.reset_for_tests`, which also restore a saved object). Read the
"D203 schema registry" and "composed schemas and validator" bullets above with these names:
`j0_registry()` and `f0_registry()` are both `schema_registry()` (a registry of the DATA00J0
slice alone is built with `register`; tests take it from `tests/support/schemas.py`),
`f0_validator()` is `schema_validator()`, `inventory_problems` is `selection_inventory_problems`.
Import from `engine.schemas`; `engine/data/data00f0` keeps only the C202 case harness until
CODEORG10A. `engine.checkout.repository_root()` is the one locator of checkout-only files (the
directory holding `engine/` whose `pyproject.toml` declares `enargeia-engine`); the schemas stay
checkout-only. The storage package no longer re-exports `D201_CONTRACTS_PATH`/`_SHA256` (import
them from `engine.codec`). Schema tests are in `tests/engine/schemas/`.

## 2026-11-27T03:43:40Z — CODEORG10A engine.synthetic: review journey and contract cases (ADR-089)

`engine/semantics/sem00f` is now `engine.synthetic.review_journey` and the case harness of
`engine/data/data00f0` is `engine.synthetic.contract_cases`; both old packages are gone. Read the
"C202 populated fixture" and "composed schemas and validator" bullets above with these names:
`sem00f.load_fixture(realm=...)` is `review_journey.load_journey(realm=REALM)` with
`from engine.synthetic import REALM` (the realm value `"synthetic-fixture"` is owned there once;
`load_fixture_bytes` is `load_journey_bytes`); `run_c202_adapter` is
`contract_cases.check_contract_cases`, `C202_ASSIGNMENTS` is `CASE_ASSIGNMENTS`,
`C202_MEMBER_ORDER` is `CASE_MEMBER_ORDER`, `AdapterReport`/`AdapterRefusal`/`Problem` are
`CaseReport`/`CaseRefusal`/`CaseProblem`; the journey's `Problem` is `IntegrityProblem`, its
`SchemaAssignment` is `ArtifactSchemaAssignment` (owner fields `*_provenance`) and its pointer
error is `JourneyPointerError`. Modules: `review_journey.{source,records,integrity}` (formerly
`source`, `registry`, `journey`), `contract_cases.{conformance,assignments,member_order}`
(formerly `adapter`, ...). The journey reads its pinned bytes through
`engine.checkout.repository_root()`; the C202 pin is `engine.schemas.C202`. Production code may
not import `engine.synthetic` (the exception table stays empty until DATA03B). Tests are in
`tests/engine/synthetic/`; import-ban guards use `tests/support/imports.reaching`.

## 2026-11-27T04:43:14Z — CODEORG10B engine.synthetic: corpus and generation inputs (ADR-090)

`engine/data/data00f1` is now `engine.synthetic.corpus` and `engine/data` is gone (no alias).
Read the "data fixture factory" bullet above with these names: `build_corpus`,
`FixtureCorpus`, `CORPUS`, `EXPECTED_UNRESOLVED` are unchanged (import them from
`engine.synthetic.corpus`); `a3.prepare_a3_inputs` is `prepare_generation_inputs`,
`A3GenerationInputs`/`A3PreparationError`/`A3HistoricalUnavailable` are
`GenerationInputs`/`GenerationInputsError`/`HistoricalScopeUnavailable`
(`resolve_historical_scope_vector` keeps its name; these five are the only names the planned
DATA03B adapter may import), `inventory_problems` is `corpus_inventory_problems` (it uses
`engine.schemas.inventory_diff`), the corpus `Problem` is `CorpusProblem`, its
`QUALIFICATION` constants are `CORPUS_QUALIFICATION`/`GENERATION_INPUTS_QUALIFICATION`, its
`FixtureSourceError`/`PointerError`/`LoadedDocument`/`SchemaAssignment` are
`CorpusSourceError`/`CorpusPointerError`/`LoadedSource`/`CorpusSchemaAssignment`,
`FixtureCorpus.f0_validated` is `schema_validated` and `CorpusSpec.semantic_owner`/`consumers`
are `semantic_owner_provenance`/`consumers_provenance`. Modules:
`corpus.{specs,factory,references,sources,generation_inputs}` (formerly `corpus`, `factory`,
`resolution`, `sources`, `a3`). The sources are read through `engine.checkout.repository_root()`
(checkout-only; patch seam `corpus.sources.repository_root`). One output text changed on purpose:
the reason of the two `EffectAllocationManifest` records names `schema_registry`, not
`f0_registry`. Tests are in `tests/engine/synthetic/corpus/`.

## 2026-11-27T05:41:44Z — CODEORG11A schema tests by invariant (ADR-091)

The schema tests are grouped by invariant; no file is named after a review round and no module
under `tests/engine/schemas/` imports a conftest or a test module (a fixtures-only area of
`tests/architecture/test_support_imports.py`). The schemas conftest declares fixtures only, with
qualified names: `closure_companion` (was `companion`), `shared_fixtures_companion_by_closure_decoder`
(was `f0_companion`), `shared_fixtures_companion`, `composed_registry` (was `registry`),
`closure_only_registry`, `composed_validator` (was `validator`), `journey_fixture` (was `fixture`),
`closure_originals` (was `originals`) and `lowered_int_digit_limit`. The decoders
(`decode_closure_companion`, `decode_shared_fixtures_companion`), `file_bytes` and the shared
builders are `tests/engine/schemas/support.py`. The validator tests of the contract-case round
files are now in `tests/engine/schemas/`; their adapter tests stay in place for CODEORG11B. A test
that must not hang uses `tests.support.deadlines.time_limit` (portable; never `signal.SIGALRM`);
a child-process probe reads its output with `tests.support.deadlines.output_after_ready`.

## 2026-11-27T07:01:07Z — CODEORG11B synthetic tests by behaviour (ADR-093)

The synthetic-fixture tests are grouped by behaviour; no file is named after a review round and no
module under `tests/engine/synthetic/` imports a conftest or a test module (a fixtures-only area of
`tests/architecture/test_support_imports.py`). Shared fakes and builders (`FakeFixture`,
`FakeRegistry`, the forged rows, `decode_corpus_companion`, `Rebuild`, the corpus paths) are
`tests/engine/synthetic/support.py`. The conftests declare fixtures only, with qualified names:
`journey_fixture` (one session fixture in `tests/engine/synthetic/conftest.py`; was `fixture`,
`c202_fixture` and `loaded`), `composed_validator`, `case_report`, `corpus_companion`,
`fixture_corpus`, `corpus_source_bytes`, `rebuild_corpus`, `altered_binding`, `journey_source_bytes`,
`journey_document`, `journey_copy`, `journey_recipe`, `journey_packet_root` and
`journey_interface_audit`. `tests/support/contract_cases.py` (`case_row`, `case_assignment`) and
`tests/support/schemas.py` (`c202_entry`) are shared by the schema and synthetic tests. The
contract-case outcome field is `CaseOutcome.schema_validated` / `CaseReport.schema_validated` (was
`f0_validated`), and an unsealed corpus without problems is refused with `not a sealed
schema-validated build`.

## 2026-11-27T07:45:10Z — CODEORG12A engine.workbench (ADR-094)

The workbench moved from `engine/admin/admin01a1` to `engine/workbench`; `engine/admin/` is gone.
Old → new: `accounts` → `account_forms`, `account_contract` → `account_operations` (rows selected
by `operation_id`), `catalog` → `capability_catalog`, `reader` → `registration` (it releases
bytes: `RegistrationRead.release()`; the view builds the HTTP response), `urls` → the URL table
only plus `views/` (`dispatch`: the per-route callable and transport checks, `accounts`, `shell`,
`assets`, `problems`) and `messages.py` (the copy); `routes`, `runtime`, `terms`, `settings` and
`__main__` keep their names; new `documents.py` (pinned documents, parsed once). Dotted names:
`python -m engine.workbench` (`make workbench`), `DJANGO_SETTINGS_MODULE=engine.workbench.settings`,
`ROOT_URLCONF=engine.workbench.urls`; the port is parsed once (`settings.ENARGEIA_WORKBENCH_PORT`).
The package root exports the Django-free catalog and registration names (`catalog`,
`read_registration`, …). Templates: `account.html` is the shared layout, each account page is
`templates/account/<page>.html`. Patch targets: the runtime is `engine.workbench.views.dispatch.runtime`,
the read is `engine.workbench.views.shell.read_registration`, the buffered release point is
`RegistrationRead.release`. The Playwright server `tests/engine/admin/admin01a1/browser_fixture.py`
is `tests/support/workbench_server.py`, run as `python -m tests.support.workbench_server` by the
one constant `WORKBENCH_SERVER_MODULE` in `frontend/tests/shell.spec.ts`. Workbench tests are in
`tests/engine/workbench/` (regrouped by CODEORG12B). `engine.security.middleware` and
`engine.security.passwords` are public framework modules (Django-loading; imported by their own
path; `PUBLIC_FRAMEWORK_MODULES` in the dependency-rules test). The shell copy reads "Current
control is unavailable: the current-control service is not connected."

## 2026-11-27T08:53:47Z — CODEORG12B workbench tests by behaviour (ADR-096)

The workbench tests are grouped by behaviour; `tests/engine/workbench/test_mount.py`, `test_reader.py`,
`test_snapshot_and_terms.py` and `test_error_precedence.py` are gone. Old → new: account forms →
`test_account_forms.py`; session and recovery transitions → `test_session_lifecycle.py`; the signup terms
reference → `test_signup_terms_reference.py`; the registration read → `test_registration_snapshot_loss.py`,
`test_registration_read_disclosure.py`, `test_registration_read_refusals.py`,
`test_registration_operation_guards.py`, `test_registration_release_boundaries.py`. Helpers (`ORIGIN`, `T0`,
`MAILBOX`, `PASSWORD`, `NEW`, `Fields`, `form`, `post`, `active`, `ControlWitness`, `ScopedProvider`,
`TextSubclass`, `unavailable_snapshot`) are `tests.engine.workbench.support`; fixtures are `workbench_mount`
(was `mount`), `workbench_client` (was `client`) and `registration_reader` (was `reader`). No module under
`tests/` may import a conftest or a test module in any form: `tests/architecture/test_support_imports.py`
checks every file (relative, absolute, dynamic, `fromlist`, `pytest_plugins`). Put shared test code in
`tests/support/` or the area's `support.py`.

## 2026-11-27T10:02:02Z — CODEORG13A frontend client modules and test layout (ADR-098)

`frontend/src/client.ts` is gone. Old → new: `ReadError` → `src/api/errors.ts`; `strictJSON` and bounded
body decoding → `src/api/json.ts`; the registration shape (`Maturity` is now `Evidence`) → `src/api/registration.ts`;
`WorkbenchClient` → `src/api/client.ts`; `RetrySchedule`/`retryDelay` → `src/polling/schedule.ts`; the visibility
bus → `src/polling/visibility.ts`; `ReadPool`, deliveries and `PollRequest` → `src/polling/pool.ts`; `poll`/`pollDelay`
→ `src/polling/poll.ts`; the `Shell` and its copy → `src/shell/`. Import the public API from
`src/workbench-client.ts` only. Tests: `frontend/tests/unit/` (node:test; `npm run test:unit` runs
`tests/run-unit-tests.ts`, which fails when it finds no test), `frontend/tests/browser/` (Playwright specs, any depth)
and `frontend/tests/browser/support/` (helpers). The browser server constant is in `frontend/tests/browser/shell.spec.ts`.
Tests lint with type-aware `no-floating-promises`; drop a promise deliberately with `void`. The shell copy no
longer names tickets ("Current authority could not be verified: the current-control service is not connected.").

## 2026-11-27T10:38:31Z — CODEORG13B frontend client unit tests by behaviour

The client unit tests are split by behaviour: `frontend/tests/unit/api/` (`json`, `registration`,
`client`, `client-authority`, `body-disposal`, plus `response-lifetime`, `transport-refusal`) and
`frontend/tests/unit/polling/` (`schedule`, `poll`, `poll-requests`, `retry-after`, `pool`,
`visible-refresh`), over the shared fakes in `frontend/tests/unit/client-fakes.ts` (named by what they
do; module-level fixtures deep-frozen). Wire identities come from `src/wire.generated.ts`
(`capabilityRead`) or `REGISTRATION_PATH`. `npm run test:unit` refuses any `*.test.ts` under
`frontend/tests/` outside `tests/unit/`; lint requires each `t.test` subtest to be awaited (ADR-099).

## 2026-11-27T11:29:55Z — CODEORG14 browser specs by feature (ADR-100)

`frontend/tests/browser/shell.spec.ts` is gone. Write a browser test against the signed-in-owner
fixture: `import { test, expect } from "./support/fixtures.ts"` and take `owner` (signed in,
current registration permitted, read tracker `owner.reads` installed at page creation), `server`
(the workbench test server; `server.command({ op: ... })` is typed by `ServerCommand` in
`support/workbench-server.ts`, mirrored by `Op` in `tests/support/workbench_server.py`; add a
command to both) and `accountFlows`. Specs: `account-lifecycle`, `holder-journeys`,
`registration-status`, `poll-refresh-races`, `session-end`, `layout-accessibility`,
`no-js-fallback`. Registration observation is `support/registration.ts` only (predicate, tracker,
hidden-document state machine, `withReloadedRegistration`); DevTools plumbing is `support/cdp.ts`;
body capture is `support/response-body/` — `withStreamedBody` for a fetch (pass the
`"single-json-value"` contract when the body is one JSON object or array, or a Chromium local
cancellation fails it) and `withPausedBody` for a navigation or form submission. Quiesce the
outgoing document before a `withReloadedRegistration` reload. The test server declares
`Content-Length` on buffered responses. The subtest lint rule covers `tests/unit/**`: a `t.test`
subtest is awaited (`void` is refused too: the parent's later code would run before it finishes).
Old → new test map: `docs/build/reports/CODEORG14-proof/test-id-map.json`.

## 2026-11-27T17:36:24Z — ADMIN01A2 common inspection library (ADR-102)

Common inspection components live in `frontend/src/inspection/` and are imported from
`src/workbench-inspection.ts` only: typed display states (`readDisplay`, `observationState`),
bounds (`pageOf` 50/200 rows, `neighbourhood` 3/20/200/500), `StateNotice`, `ProgressLedger`,
`ObligationPanel`, `ResourceHeader`, `EvidenceSummary`, `ActionMenu` (a control only for an
`available` action with an `onInvoke`), `VersionDiff`, `PagedTable`, `BoundedGraph`, `DraftForm`.
They hold no transport, cache or authority: ADMIN01B passes its own expected `base` and
`onInvoke`. The shell remounts the mounted `CapabilityInspector` on every authority change or
refusal. The module list has one owner (`engine.workbench.routes.MODULES`), served as the JSON
element `#workbench-modules`; never add a client copy. The browser test server adds `widen` and
`advance_epoch` (mirrored in `ServerCommand`).

## 2026-11-27T18:30:47Z — ADMIN01A2 repair round (ADR-103)

`ReadStatus` and `refusalStatus` are in `frontend/src/api/read-status.ts`, imported from
`src/workbench-client.ts` (also re-exported by `workbench-inspection.ts`); `shell/status.ts` keeps only
the status-line messages, and nothing under `inspection/` imports `shell/`. `neighbourhood` adjacency
entries may set `incoming` (a relation is its direction and label; key `edgeKey`); invalid producer
limits are refused and reported. `servedModules` returns `null` for a missing or malformed list and the
shell shows it as an unknown state. Every failed registration read discards the inspection's selection,
draft and held observations (A1's client signals an authority change on each). Unit tests that render
components use `frontend/tests/unit/render-components.ts` (esbuild bundle, `renderToStaticMarkup`).

## 2026-11-27T20:36:25Z — ADMIN01B shared HTTP command protocol (ADR-104)

Every mutating engine operation goes through `engine.workbench.commands` (Django-free; Django
adapter `engine.workbench.views.commands`, routes `engine.workbench.routes.COMMAND_ROUTES`):
`precondition` → admission `If-Match` (`AdmissionBook`, at most 300 s, never `*`) →
`submit` (`http-command/1` fingerprint, namespace `CommandLedger`, 202 `Operation`) → `lookup`
(found / authoritative_absent / unknown / expired / denied / conflict; read-only). Owners install
handlers only through `CommandRegistry.with_handler(op, handler)` (catalog mutations with an
`x-precondition`) or `with_kind(kind, KindOwner(author, read), stored_kinds)` (closed authoring
kinds) and connect current state by implementing `CommandProvider` on `Runtime.command_provider`;
nothing is installed or connected in the shipped runtime, so every command route is a typed 503.
Reads and commands share `engine.workbench.registration.current_scope`; actor and tenant come only
from the minted `SecurityContext`. The ledger and admission book are in-process (no database
writer, no grant; the durable ledger is D-ADMIN01B-2). Frontend: `WorkbenchClient.commands()`
(`src/api/commands.ts`; never a new key automatically, lost responses are outcome unknown),
`src/api/fingerprint.ts` (refuses values outside the workbench JSON domain), panels in
`src/commands/` public through `src/workbench-commands.ts`. Command tests use the
`command_world` / `signed_in` fixtures in `tests/engine/workbench/commands/`; the browser test
server's `connect_commands` op installs the fixture provider and kind owner.

## 2026-11-28T18:30:14Z — FUND06 engine.execution (ADR-106)

`engine.execution` is the one durable-execution and original-root budget kernel (G4 jobs over the
installed J1/G2 rows): `vocabulary` (states, transitions, dimensions, predicates, G2
projections), `budget` (`Usage`, `Limits`, `RootLedger`), `dependencies`, `leases`
(`LeaseScope`, `CancellationScope`, fences), `effects`, `retry`, `plans` (`JobPlan`), `context`
(`CurrentContext`) and `transactions` (`register_job`, `claim`, `renew`, `finish`, `cancel`,
`complete_cancellation`, `reclaim`, `reconcile`, `promote`, `require_effect_authority`,
`root_budget_state`). Layer `execution → control, codec`. Disabled: no route, worker, scheduler,
`__main__` or grant; with `CONTROL_UNAVAILABLE` every positive operation is refused. The
operational job owner mounts this kernel (never a second scheduler, budget ledger or effect
writer) and owes D-FUND06-1…5. Callers own the transaction and the tenant context
(`app.tenant_id`); `require_effect_authority` runs inside the writer's open transaction. Tests are
in `tests/engine/execution/` (fixtures `execution_conn`, `committed_execution_db`); shared
builders and the isolated-fixture witness are `tests/support/execution.py`.

## 2026-11-28T19:42:41Z — FUND06 repair round (ADR-107)

`CurrentContext(control, scope_id, policy_epoch, tenant_id)` names who acts; `require(now)` asks
the witness about its own tenant. Every `engine.execution` operation takes a context and acts only
on its scope and tenant (others are answered as missing): `cancel(conn, scope, authority_ref,
context)`, `complete_cancellation(..., outcome, context)`, `reclaim(conn, job_id, context)`.
`root_budget_state(conn, ledger_id, context)` returns `admitted`/`exhausted`/`absent` or `None`
(control unavailable), the shape of `CommandProvider.budget_root`. The transition table is G4
section 3 plus the operator's B57 amendment (`B57_AMENDMENT`); a completed cancellation succeeds
only through `reconciliation_hold` and an authorized `reconcile`. Reservation and attempt-document
ids are `scoped_ref(...)` digests; `RootLedger` takes `opened_at=` (wall time). Owes D-FUND06-1…8.

## 2026-11-28T21:24:16Z — REPAIR01A use-policy repairs and the pointer index grammar (ADR-108, ADR-109)

Read the use-policy and codec bullets above with these changes (kept as written). A `SourceHold`
binds every version of each resource id it names. Revoke an entitlement only with
`PolicyRegistry.revoke_entitlement(ref, version, actor=, now=)` (appointed operator, current
version, always recordable, final: `record_entitlement` refuses `revoked=True` and any version of a
revoked id). `record_delegation` refuses a decision-recording role to a collector or an unappointed
delegate; `record_decision` refuses self-review; `record_transition` needs `at == now`; an
exception opens pending and resolves only by naming a covering decision recorded after it. An
entitlement is bounded by its supporting decisions' mandatory dimensions. All seven readings are
provisional (B10, D-FUND04-6). `engine.use_policy.record_schemas` now refuses lone surrogates with
`SchemaError` (the "accepts lone-surrogate strings" sentence above no longer holds). The codec's
`resolve_pointer` accepts only RFC 6901 ASCII array indexes and raises `PointerError` (or the
caller's `error=` class) for every malformed or over-long one.

## 2026-12-01T21:23:20Z — FUND05 engine.ontology and the ONT-REG/ARCH-C01 owners (ADR-122, ADR-123)

`engine.ontology` (layer `ontology`, depends on the codec only) is the one ontology and type
registry: `HORIZONS` (H1-H8, pinned to B201) and the separate `APPLICATIONS` map (D8 the
cross-domain service), `decode_module_version` (the closed E201 `OntologyVersion`) and
`signature_problems`, `version_digest` (`logical-artifact/1`), `OntologyRegistry` (in-process,
per realm, tenantless; create/revise/review/activate/suspend/retire with independent review and
activation, held H7/H8, active dependencies and declared breaking changes; D-FUND05-1 owes the
durable store), `classify`/`check_consumer`/`frame_count`, `check_proposal`/`check_batch`
(C202 proposals against their predicate) and `ProfileBindings` (forward-only codebook intervals).
Consumers call these; never a second registry or signature check. The workbench owners are
`engine.workbench.ontology_registry` (`ont_reg_4`-`9` via `with_handler`, reads `ont_reg_1`-`3`,
purpose `ontology registry`) and `engine.workbench.inventory` (`arch_c01_1`-`5`, incl. the
operational capability GET `/v1/engine/capabilities`, purpose `operations inventory`; components
from a connected `ComponentSource`, D-FUND05-3). Owner routes share `views/owned_routes.serve_owned`
and the read shapes in `engine/workbench/resources.py`; panels share
`frontend/src/commands/owned-resource.tsx` (`useRead`, `prepare`, `CommandReview`, `History`).
The shell serves `#workbench-ontology-families` (owner `engine.ontology`) and
`data-meaning-purpose`. Tests: `tests/engine/ontology/`, `tests/engine/workbench/{ontology_registry,
inventory}/`, support `tests/support/ontology.py`; the browser server adds `connect_ontology`,
`lose_ontology_answer`, `revoke_meaning` and `advance_meaning_epoch` (mirrored in `ServerCommand`).
Nothing is connected in the shipped runtime: every ONT-REG and ARCH-C01 route is a typed 503.

## 2026-12-02T09:29:25Z — OPS02 the mounted execution kernel (ADR-125)

The one durable-execution kernel is mounted, never duplicated. `engine.execution` adds read-only
snapshots (`read_job`, `list_jobs`, `read_attempts`, `read_journal`, `read_ledger`,
`list_ledgers`, `read_ledger_journal`, `due_jobs`, `expired_claims`, `stored_policy_epoch`) and
budget adoption (`budget_adoption`, `require_adopted`: a root is adopted only by an appointed
budget owner's current `J1.BudgetDecision` of exactly its limits; the appointed set is passed in,
never inferred, and is empty in the shipped runtime). `engine.scheduling.JobWorker` is the one
scheduler (layer `scheduling → execution, control`): reclaim expired claims, claim adopted due jobs
of installed kinds, heartbeat, record the outcome (a stop without an observed outcome is an unknown
effect). A job kind's owner supplies a `JobHandler` (and a `Reconciler` for the job owner); none is
installed yet. `engine.workbench.jobs.JobsOwner` (edge `workbench → execution`) owns the 26
ARCH-C11/C12 and C201-UI10/UI16 operations under the purpose `operations execution`
(`routes.JOB_ROUTES`, view `views/jobs.py`, panel `frontend/src/jobs/jobs-panel.tsx`); `Runtime.jobs`
is `None` in the shipped runtime, so every route is a typed 503. Pause/resume are refused
(`g4_transition_unapproved`); budget decisions never change limits and are refused until a budget
owner and a source gate exist. No grant is added: runtime grants wait for the operator's F-018
decision (D-OPS02-1). Tests: `tests/engine/workbench/jobs/` (fixtures `jobs_db`, `jobs_session`,
`jobs_world`, `jobs_http`), `tests/engine/scheduling/` (`scheduling_db`, `scheduling_world`),
builders `tests/support/jobs.py`; the browser server's `connect_jobs` starts a throwaway PostgreSQL
installation (Docker or `ENARGEIA_TEST_PG_DSN`) and mounts the real owner.

## 2026-12-02T23:44:36Z — OPS02 continuation: work, decisions, origins, rates, costs, signed cursors (ADR-126)

All 26 job operations are mounted. `engine.workbench.jobs` adds `work_items` (`c201_ui16_5`),
`work_assignment` (`c201_ui16_7`), `budget_decisions` (`arch_c12_5`, `c201_ui16_6`), `origins`
(`c201_ui10_1/2`, the circuit `c201_ui10_4` refused 422 `circuit_transition_undeclared`),
`rate_policies` (`c201_ui10_3`, in-process proposals, no read route), `cost_readouts`
(`c201_ui16_4`) and `list_pages`. `JobsOwner` seams, all absent in the shipped runtime (every route
a typed 503): `decision_evidence` (`DecisionEvidence`), `origin_source` (`OriginSource`),
`rate_references` (`RateReferences`), `allocation_policy` (an exact versioned Ref), with
`budget_owners`, `reconcilers` and `wake`; `JobsOwner.provides(op)` decides `Runtime.installed`
and the capability GET. List cursors are opaque, HMAC-signed per process and bound to caller and
query: never build or parse one; an unverifiable cursor is 400, a changed manifest or epoch is 410
`expired` (start the list again); pages stop below 1 MiB. Kernel additions (`engine.execution`):
`lock_jobs`, `lock_root`, `record_decision`, `HeldRoot`, `charge_lookup`, `ChargedLookup` (the
caller's word, like `Usage`), `document_identity`, `read_attempts_of`, `lane_load`,
`list_job_ids`, `list_ledger_ids`, `CASH_UNIT`, `DECISION_CURRENCIES`; adoption enforces the G6
decision invariant and needs a JSON integer `revision`; `JobWorker(on_fault=)` reports faults. A
reconciliation lookup is charged in its own act; a witness factory that raises is unavailable
control. Text a column cannot hold (a NUL) is 400 `invalid_request`. `require_owner_result` is
public in `engine.workbench.commands`. Fixtures in `tests/support/jobs.py`: `FixtureEvidence`,
`FixtureOrigins`, `FixtureReferences`, `origin_record`, `decision_body`, `JobsWorld.admit(changes=)`;
work rows `tests/support/work_items.py`; the browser server adds `connect_job_producers` and
`admit_jobs`. Holds stay: D-OPS02-1 (no grant), -2 (pause/resume 422), -8 (`_require_budget_root`).

## 2026-12-07T07:34:42Z — OPS02 repair round 1 (ADR-127)

Budget owners are appointed per tenant: `JobsOwner(budget_owners=...)` and `JobWorker(budget_owners=...)`
take `engine.execution.Appointment(tenant_id, principal_id)` values (validated by `appointments`; a bare
principal set raises `TypeError`, on construction and on assignment). Adoption (`budget_adoption`,
`require_adopted`) needs the decision's authority appointed for the root's own tenant and an active
principal with an active membership there (`is_member`; reason `authority_not_member`). Test worlds
appoint with `world.appointed(...)` and seed a member with `world.member(...)` (`adopt` seeds its
authority; `budget_member` for other connections). A reconciler's `Lookup` settles only with an exact
`Usage` within the held attempt's reservation (kernel `settles_held`, `RootLedger.can_settle`), else
it is an unanswered lookup (202 hold). A lookup charge waits out lock contention
(`JobStore` guard `LOCK_WAIT`, `JobsOwner.charge_patience`) and one still unwritten is kept stranded
and charged by the next reconcile of the tenant or `JobsOwner.charge_stranded_lookups()`. Every kernel
refusal code has an explicit Problem status in `engine/workbench/jobs/store.py` (an unlisted one is 503):
add a row there with any new kernel code.

## 2026-12-21T17:08:25Z — OPS02 repair round 2 (ADR-128)

An owner may declare that an operation accepts a recorded but exhausted budget root:
`CommandRegistry.with_handler(op, handler, accepts_exhausted_root=True)` (read with
`registry.accepts_exhausted_root(op)`). The shared protocol then passes `exhausted` to that owner;
`absent` (422) and unknown control (503) are unchanged, and every undeclared operation and every
authoring kind keeps the 429. Only the jobs owner declares, for `arch_c11_6` cancel and
`arch_c11_8` reconcile (`jobs.owner.EXHAUSTED_ROOT_COMMANDS`, operator decision B70). A reconcile
lookup past the root's counted limits goes through the one kernel path
`RootLedger.reserve_past_limit` (`reserve_lookup(..., past_limit=True)`; default `False` keeps
`reconciliation_exhausted`); expiry, wall time, the outstanding bound and cash still refuse.
`RootLedger.past_limit()` / `overspent` are the recorded excess (`remaining()` clamps at zero);
never add another over-limit path. `JobsOwner` keeps permanently refused lookup charges as
`unchargeable_lookups()` and bounds each reconcile's stranded pass
(`charge_stranded_lookups(tenant, scopes=, limit=, seconds=)`; `STRANDED_PER_RECONCILE`,
`STRANDED_SECONDS`). Frontend overspend and result words: `frontend/src/jobs/budget-words.ts`.
The browser test server adds `hold_exhausted_job` (mirrored in `ServerCommand`). Owed:
D-OPS02-18 (expired or overspent roots' holds).

## 2026-12-21T19:51:43Z — OPS03 engine.provenance and the C201-UI17 owner (ADR-130, ADR-131)

`engine.provenance` (layer `provenance → use_policy, control`) is the sole F6 lawful-retention,
policy-lineage and propagation-run authority: `ProvenanceAuthority` composes `LineageBook`
(completeness to admitted roots, bounded impact), `BarrierBook` (a proposed barrier is installed
only under the current-control witness; versions append), retention dispositions (`Residual`,
`residual_refusal`), `PropagationRuns` (exactly the twelve F6 layers, `LAYERS`; each layer's work
is its consumer's registered `LayerAdapter` through `AdapterRegistry.with_adapter`; a missing
adapter or an incomplete impact never completes a run), `accept_repair` (recipient duties with a
real sealed `notify_correction` evaluation) and restore/replay from current state only. F6 records
are checked by `engine.use_policy.validate` (never a second validator) plus their invariants;
`release` withholds on incomplete lineage or a covering barrier, then calls the one gate. Physical
copy/disposition and semantic impact/recompute owners register adapters (and the `SemanticImpact`
seam); they are never second F6 writers. In-process store (D-OPS03-1); no grant. The UI17 owner is
`engine.workbench.containment` (purpose `operations containment`; `c201_ui17_1/3/4` via
`with_handler`, read `c201_ui17_2`; routes `routes.CONTAINMENT_ROUTES`; `Runtime.containment` is
`None` in the shipped runtime, so every route is a typed 503). The RecoveryPlanDraft decoder is
`engine.workbench.operations.decode_recovery_plan` (shared with rehearsals). `engine.use_policy`
gains `sealable_epoch`: an epoch the codec cannot seal is `policy_service_unavailable`. Tests:
`tests/engine/provenance/`, `tests/engine/workbench/containment/`, support
`tests/support/provenance.py` and `tests/support/containment.py`; the browser server adds
`connect_containment` and `revoke_containment` (mirrored in `ServerCommand`); browser spec
`suppression-recovery.spec.ts`.

## 2026-12-21T21:21:46Z — OPS03 continuation: the durable policy records (ADR-132)

`engine.use_policy.durable_records` is the policy registry's durable sink: `PolicyRegistry(appointments,
store=...)` runs its unchanged rules on a working copy of its state and commits it only after the store
accepted the write's records. `IN_PROCESS` (default) stores nothing; `DatabaseRecordStore(conn, scope_id=,
retention_disposition_ref=)` writes each write's F1 SourceResource/FieldPolicy/AdmissionDecision versions
as tenantless `g2_contract.validated_record` rows (bodies checked against their F1 type and identity; one
`commit_point` per write, its sequence the registry control scope's advanced `knowledge_high_water`;
`supersedes` edges; `semantic_head` compare-and-set; deterministic storage ids; inserts only) and
`record_evaluation(evaluation)` stores a sealed evaluation as its unversioned `F1.UseEvaluation` row of its
own tenant. Pass it an idle connection acting as `validated_writer` (`nested=True` only when the caller owns
the transaction, as the tests do); tenantless writes are refused under a tenant context; a conflicting
stored history raises `StoreConflict`; a lost commit outcome raises `StoreUnavailable(unknown=True)` and
the registry fails closed (no further writes, `snapshot()` is `None`). Transitions, exceptions, delegations,
holds, entitlements and the registry's record facts have no installed home (`UNSTORED_WRITES`; D-OPS03-9),
so the authority stays in process (D-FUND04-2 PARTIAL). No grant is shipped (F-018): tests grant the
writer only in throwaway databases (`tests/support/policy_store.py`: `build_policy_store_database`,
`store_in`, `new_scope`, `store_factory`). Every test in `tests/engine/use_policy/` runs on both backends
through the autouse `policy_backend` fixture; build registries with `tests.support.use_policy.new_registry`
(never `PolicyRegistry(...)` directly) so they follow the backend; a test may make at most two independent
registries (one database each). Durable-only cases are in `tests/engine/use_policy/durable/` (fixtures
`shared_policy_db`, `committed_policy_db`). The suite's postgres run compares every store with its
registry at teardown (`tests.support.policy_store.mirror_problems`).

## 2026-12-21T23:56:54Z — OPS03 repair round 1: bound barriers, bound evaluations, erasure that stays (ADR-133)

`ProvenanceAuthority.start_run`/`advance` refuse `barrier_scope_mismatch` unless `barrier_binding` holds:
the barrier names the directive and withholds every affected manifest (with its closure) at `serve`
from every audience; a tenant barrier fronts only its tenant's manifests; a product barrier never
fronts. `PropagationRuns.start`/`advance` take that `binding` (and `residual_bases`) as required
arguments: never pass a stub outside a test. `release` withholds `evaluation_inputs` unless the
evaluation names exactly the output and covers its closure's resources, field policies and (permit)
decisions; release tests build that evaluation with `tests.support.provenance.permit_for(world,
manifest, *resources)`. Erasure and withdrawal are `ProvenanceAuthority.withdrawal(ref)` (every
disposition version plus the runs naming the manifest; retention follows `disposition_of`, the ID's
current head) and release, restore and replay consult it over the closure. `impact_for` traverses the
caller's view (`LineageBook.impact(visible=)`); there is no `outside_caller_scope`. The UI17 owner
refuses tenantless barriers and runs with 403 `platform_scope_required` (D-OPS03-10) and counts only
the caller's barriers and dispositions; `seed_world(found, tenant_id, now)` seeds the caller's tenant.
The durable store refuses a head current in another registry scope (advisory lock class
`HEAD_LOCK_CLASS`). The containment view sends only operator-entered values (no default digest).

## 2026-12-22T01:21:03Z — OPS03 repair round 2: erasure by artifact, ordered heads, superseding corrections (ADR-134)

Erasure, withdrawal and supersession hold for the output bytes: `ProvenanceAuthority.withdrawal(ref)`
returns `erased` > `withdrawn` > `superseded_by_correction` (any run correcting or replacing it) and
includes its output artifact's state; `artifact_withdrawal(artifact)` is the strongest state of every
manifest whose output is that artifact. Release (`Withheld` `erased`/`withdrawn`/`superseded`),
restore and replay check every closure manifest and artifact; a restore item whose artifact is not its
manifest's output is `artifact_not_the_manifests`. The authority's `LineageBook(admit=)` refuses a new
manifest whose output is already withheld (`RecordRejected` `output_<state>`): a re-release is a new
artifact version. A disposition version is a canonical decimal above the ID's head (`version_not_ordered`,
`version_not_newer`); `disposition_versions` is ascending. `Residual(kind, disposition, description,
manifest)` names the affected manifest it keeps (only a coarse residual on the barrier's control
disposition may omit it); `ResidualBases.subject` maps manifest → head. A `RecordStore` exposes
`last_outcome_unknown` (the registry fails closed on a non-store exception unless it is exactly `False`);
a deadlock abort is a `StoreConflict`.

## 2026-12-22T02:22:53Z — OPS03 repair round 3: any-order disposition versions, tenant-scoped withdrawal (ADR-135)

`ProvenanceAuthority.record_disposition` accepts any unseen canonical decimal version (at most
`MAX_VERSION_DIGITS` = 64 digits, else `version_too_long`; `version_not_newer` is gone), keeps each ID's
versions in version order and takes the highest as the head. `withdrawal(ref, tenant_id=None)` and
`artifact_withdrawal(artifact, tenant_id=None)` answer for a viewer (`CurrentRetention` has the same
signatures): erasure (`ARTIFACT_WIDE`) counts from any manifest of the bytes, a withdrawal or supersession
only from a shared manifest or one of the viewer's tenant (a tenant-private manifest is viewed as its own
tenant). Release passes the audience's tenant, restore/replay the caller's, recording the new manifest's.
Replay is `corrected` only when no withdrawal holds for the manifest or its closure. `ResidualBases` gains
`affected`: a residual naming a manifest outside the directive fails (`residual_manifest_not_affected`),
coarse ones included.

## 2026-12-22T04:24:43Z — DISC01A engine.source_catalog, engine.review_decisions and their owners (ADR-136, ADR-137, ADR-138)

`engine.source_catalog` (layer `source_catalog -> codec`) is the one catalog of C201 catalog objects
(publisher … data service) and source groups: `SourceCatalog` (in process, per realm, tenantless;
D-DISC01A-1) assigns opaque identities (never from names, URLs or digests), decodes the closed C201
documents (`decode_catalog_object`, `decode_source_group`; tests check them against the one validator
over an extended registry, `tests/engine/source_catalog/support.py`), hashes versions with the codec's
`logical-artifact/1`, keeps head compare-and-set, freezes groups over exact current members
(`resolve_group` re-freezes with each member's eligibility, never upgrading), refuses a member kind
with no resolver (`register_member_kind` is the stream owner's) and returns immutable snapshots.
`SourceCatalog.bind_source` records, in the sole policy registry, that a policy resource id is a
recording of one catalog object (`PolicyRegistry.record_source_identity`; resources are joined
through recorded sources, `PolicySnapshot.same_source`), so a hold binds every recording of the
source; it only restricts and is never removed; its production caller is the admission owner
(D-DISC01A-6). `engine.review_decisions` (layer `review_decisions -> codec`) owns `ReviewTargets`
(one owner per exact kind: `with_target`) and `ReviewDecisionBook` (C202 `SemanticReviewDecision`);
a domain that owns a reviewable kind registers its `ReviewTarget` there, never a second handler.
Workbench owners: `engine.workbench.source_catalog` (`c201_ui01_*`, `c201_ui04_*`; purpose
`source catalog`; routes `routes.SOURCE_CATALOG_ROUTES`) and `engine.workbench.review_decisions`
(`sem_review_decisions_create`; purpose `semantic review`; `ReviewDecisionsOwner.with_target`);
`Runtime.source_catalog`/`review_decisions` are `None` in the shipped runtime (typed 503). Panels:
`frontend/src/catalog/` (`CatalogPanel` in the catalog module, `ReviewDecisionPanel` in the
evaluation module; the shell creates the command client on both). Tests: `tests/engine/source_catalog/`,
`tests/engine/review_decisions/`, `tests/engine/workbench/source_catalog/` (fixture `catalog_world`),
`tests/engine/use_policy/test_hold_source_identity.py`; support `tests/support/source_catalog.py`
(`CatalogProvider`, `FixtureReviewTarget`, `LosingCatalog`, document builders); the browser server adds
`connect_catalog`, `lose_catalog_answer`, `revoke_catalog`, `advance_catalog_epoch`,
`add_review_candidate` (mirrored in `ServerCommand`); spec `source-catalog.spec.ts`.

## 2026-12-22T06:01:34Z — DISC01A repair round 1: tenant-owned catalog records, checked review decisions (ADR-139)

Read the DISC01A note above with these changes (kept as written). Every `SourceCatalog` write takes a
required keyword `tenant_id=` (the creating or acting tenant; `None` is the platform scope, the
library's process owner only): only a record's own tenant changes it (another tenant
`record_of_another_tenant`, a shared record `platform_scope_required`, both `forbidden`; the routes
never act platform-wide, D-OPS03-10). `groups(realm, tenant_id=)` and `dependents(realm, id, tenant_id=)`
return only what that tenant may read (`RecordState.visible_to`: every object; a group of its own
tenant or a shared one); another tenant's group is 404 through the routes, and other tenants read an
object with its provenance withheld (`projection.document`). Member resolvers run outside the
catalog lock (they may read the catalog). `ReviewTarget.evidence(realm, tenant_id, cited, role)` takes
the cited role (`EVIDENCE_ROLES`); the book checks the target's ArtifactRefs, validates each decision
through `engine.schemas.schema_validator()` (layer `review_decisions -> schemas, codec`; the package is
now checkout-only), refuses a second decision per reviewer and exact candidate version, and
`decisions(realm, tenant_id)` is per tenant. `ReviewDecisionPanel` mounts in the meaning module.
Review-route tests are in `tests/engine/workbench/review_decisions/` (fixture `review_world`).

## 2026-12-22T08:05:33Z — DISC01B engine.admission and the C201-UI06 owner (ADR-140)

`engine.admission` (layer `admission -> source_catalog, use_policy, control, codec`) is the one
candidate triage and exact per-use admission desk: `CandidateAdmission(catalog, policy, control,
purpose_classes)` over the source catalog and the sole policy registry and evaluator (in process,
D-DISC01B-1). A candidate is a catalog object. `bind` (a platform-scope act: no tenant argument, no route until
D-OPS03-10) binds exact F1 `SourceResource` versions with `bind_source`. Triage (`triage`) by a
reviewer who did not author the candidate advances catalog readiness one metadata-review step
through `SourceCatalog.advance_readiness` (the only readiness writer) behind the recorded F1 review;
a tenant citing an unbound version is 403 `platform_scope_required`; past `rights_reviewed` it is
`sample_run_required`. `review_use` evaluates the exact submitted
`UseScope` with `evaluate_use` (stale `expected_policy_epoch` 412; purpose classes come from the
operator-supplied map, none in production). `propose` appends `AdmissionProposalDraft` drafts (no F1
write). `activate` executes F1 `qualified`/paused → `active` through `record_transition` only at platform
scope (a tenant grant is 403 `platform_scope_required`) and only on current exact-scope decisions,
every other scope resource active, and a current review whose only reasons the step removes; the
review owner authored no proposal version and made no relied-on review; `reject` of the proposal an
active use rests on suspends it and such a proposal is never revised; an unknown policy-store outcome is re-raised (outcome unknown); `reliance`
re-evaluates activated uses (REQ-POL-0007). F1 records are cited as E201 refs whose digest is
`engine.use_policy.body_sha256` of the recorded body. The workbench owner is
`engine.workbench.admission` (`c201_ui06_4`-`7` via `with_handler`, purpose `candidate admission`;
reads `c201_ui06_1`-`3`; kind `AdmissionProposalDraft` installed with `with_kind` for its read only;
routes `routes.ADMISSION_ROUTES`; `Runtime.admission` is `None` in the shipped runtime: typed 503;
panel `frontend/src/catalog/admission-panel.tsx`). Tests: `tests/engine/admission/`,
`tests/engine/workbench/admission/` (a second member of the author's tenant is a fixture membership
move, D-DISC01B-3), support `tests/support/admission.py`; the browser server adds
`connect_admission` and `lose_admission_answer` (mirrored in `ServerCommand`); spec
`candidate-admission.spec.ts`. No grant (F-018).

## 2026-12-22T10:10:33Z — DISC01B repair round 1: per-use activation and repair-only resumption (ADR-141)

The sole evaluator admits an operational or sharing act on an `active` version only when a decision
version its activation transition cited covers the exact tuple (`PolicySnapshot.activations`, a
required field: active version → that transition's `decision_versions`); `empty_projection` is
reported beside lifecycle reasons alone. `PolicyRegistry.record_transition(..., expected_epoch=)` is
a compare-and-set (`engine.use_policy.EpochChanged`, a `HistoryError`). The desk resumes a paused
version only through a repair (a proposal drafted after the pause, new evidence, decisions the paused
activation did not cite, a current review); a retired candidate takes no review, proposal or approving
activation; `CandidateAdmission.purpose_classes` is read-only (pass the map at construction:
`AdmissionWorld(purpose_classes=...)`, `qualified_world(...)` in `tests/support/admission.py`); a lost
activation outcome is recorded (`Activation.outcome_unknown`); bindings are keyed by resource id alone.
Fixture use reviews are made by `evaluator` (never an author); cited fixture refs carry non-zero digests
(an all-zero digest is refused).

## 2026-12-22T16:18:30Z — DISC02 engine.discovery and the C201-UI05/UI07 owner (ADR-142)

`engine.discovery` (layer `discovery -> admission, source_catalog, use_policy, execution, control,
codec`) is the one finite discovery campaign registry: `DiscoveryCampaigns(desk, source)` over the
admission desk's catalog, policy registry and witness (in process, D-DISC02-1). Seeds and a
campaign's `metadata_admission` cite desk use reviews of the caller's tenant for a metadata read
(`access_document`); every fetch re-evaluates the seed's exact recorded request with `evaluate_use`
(a non-permit keeps the entry `policy_blocked`). Campaigns are closed C201 `Campaign` proposals
(`decode_campaign`, through the catalog's one C201 base reader, now public as
`engine.source_catalog.C201Reader`/`plain_copy`); the server recomputes identity, state and spend;
every state change appends a version. `start_iteration` admits the attempt as a kernel job
**before** recording (`stepping.KernelIterations.register`: a child job of the job owning the
campaign's budget root ledger, G4 kind `acquire`, payload `discovery-iteration:<realm>/<id>`, one
lease key per iteration); `FrontierStepHandler` is its `JobHandler` for the one scheduler. The
frontier (`frontier.Frontier`) checks every C201 queue move, applies caps before enqueue (kept
unexpanded with a reason), ranks fairly with the exploration share and commits observation,
disposition, children and pending candidate at once; candidates become catalog objects under the
command id `discovery-candidate:<entry>` (recovery finds them). The boundary seam
`DiscoveryCampaigns(boundary=)` names five crash points (`BOUNDARIES`). `MetadataFreshness` keeps
per-field observations: a 304 renews only the exact retained representation, never row freshness
(`record_row_observation` and `expire_body` are the acquisition and retention owners' seams);
impactful drift records a `MetadataImpactEvent`. `MetadataSource` is a fixture seam (no network
before SEC01). The workbench owner is `engine.workbench.discovery` (purpose `source discovery`;
`c201_ui05_4`-`9`/`11` and `c201_ui07_2` via `with_handler`, reads `c201_ui05_1/2/3/10` and
`c201_ui07_1`; kind `MetadataCheckDraft` via `with_kind`; routes `routes.DISCOVERY_ROUTES`;
`Runtime.discovery` is `None` in the shipped runtime: typed 503; panel
`frontend/src/catalog/discovery-panel.tsx`, wire `frontend/src/api/discovery.ts`). Several
in-process kind owners share one authored-artifact lookup: `engine.workbench.commands.StoredKinds`
(pass it to every owner's `install`). The workbench client sends safe integers only (D-DISC02-5).
Tests: `tests/engine/discovery/` (fixtures `discovery_db`, `discovery_jobs`; PostgreSQL kernel test
`test_iteration_jobs_pg.py`), `tests/engine/workbench/discovery/` (fixture `discovery_world`);
support `tests/support/discovery.py` (`FixtureSource`, `DiscoveryWorld`, `DiscoveryProvider`,
`metadata_admission`); the browser server adds `connect_discovery` and `run_discovery` (mirrored
in `ServerCommand`); spec `discovery-campaigns.spec.ts`. No grant (F-018).

## 2026-12-22T19:36:03Z — DISC02 repair round 1: reads bound to their admission (ADR-143)

Read the DISC02 note above with these changes (kept as written). A seed is admitted only at a
locator its use review's catalog object records for its metadata (a `metadata_observation_refs`
entry of kind `metadata_observation` whose `locator_id` is the locator, normalized; refused
`seed_locator_not_admitted`), and a campaign's seeds lie on its routes (`seed_route_not_allowed`).
Each step reads an entry only on the current routes, while its seed is in the head, under the
review of the current seed covering its origin (`DiscoveryCampaigns._covering`; else kept
unexpanded `route_not_allowed`/`review_not_covering`/`seed_removed`/`seed_locator_not_admitted`).
Tests admit a locator with `tests.support.discovery.admit_locator` (`DiscoveryWorld.admit_locator`;
the worlds admit `SEED_URL`). `MetadataFreshness` keys every comparison by the read's locator
fingerprint (`record(..., locator=, observation_id=)`, `latest_of`, `validated`,
`retained_validator(..., locator)`, `due`); only a new representation or an exact revalidation
carries a validator. Each attempt's reservation is frozen per job (`reservation(realm, iteration,
job_id)`), `run_iteration(..., reservation=)` never reads past it, and a pause stops a running
attempt at its next step. Pause and cancel accept the campaign's own exhausted root
(`EXHAUSTED_ROOT_COMMANDS`); every control names the campaign's root. Campaign versions record the
producer `discovery campaigns`; a nameless candidate is `unnamed discovered <kind>`. Discovery test
helpers `HookedSource`/`hooked`, `revise`, `control` are in `tests/engine/discovery/support.py`.
Owed: D-DISC02-7 (F6 lineage of discovered metadata), D-DISC02-8 (nits).

## 2026-12-22T20:50:46Z — DISC02 repair round 2: seed locators bound to the reviewed catalog version (ADR-144)

Read the round-1 note above with these changes (kept as written). A seed is admitted, and a seed
entry is read, only at a locator recorded both on the exact catalog version the object's latest
triage approval reviewed and on its current head. That approval is made by an approver who never
created or revised the object. Read the version with `CandidateAdmission.reviewed_version(realm,
candidate)`; it is the approval event's `before`, and the desk records nothing new. A locator
the object's own tenant records later is admitted only by another independent approval of that
version; a use review never vouches for one. Tests: `DiscoveryWorld.record_locator` revises
unreviewed, `DiscoveryWorld.admit_locator` revises and triages (at most two more approvals
after the world's own), and `DiscoveryWorld(triaged=False)` has no approval. The module-level
`admit_locator(catalog, ...)` only revises: triage after it. An exact 304 keeps a field
`restricted` that a restricted answer marked since the validated representation. Discovery's
pause and cancel declaring `accepts_exhausted_root` amend ADR-128 §1 and the OPS02-r2 note's
"Only the jobs owner declares". Ratification is owed (D-DISC02-6).

## 2026-12-22T23:55:03Z — DISC02 repair round 3: a seed no longer admitted covers no page of its origin (ADR-145)

Read the DISC02 notes above with this change (kept as written). `DiscoveryCampaigns._covering` asks
`_admitted_locator` of every current seed on the entry's origin at every step. An entry is read under
its own seed (when it is on that origin and still admitted), else under the campaign's first current
seed on the origin that is still admitted. A seed's own page needs its own admission. When no seed on
the origin is still admitted, the entry is kept `seed_locator_not_admitted`. This applies after the
object is retired, after a later approval without the locator, or after a head without it, and it
covers rechecks, carried entries and children too. A test that needs a version reviewed (so that only
the locator rule refuses) calls `world.base.triage()` after its revision. Each world allows at most
two more approvals. The approver is any other member of the tenant holding `engine.catalog.triage`
(D-DISC02-6 note).

## 2026-12-23T04:08:58Z — SEC01 engine.egress and engine.parser_sandbox (ADR-147)

Two libraries own G3 section 6 (G3-SEC-01..09 at the fixture layer). Both are layered
`-> security, codec` and take every ceiling from `engine.security.LIMITS` (minimum with the
admitted value; zero or unset disables). Never add a second guard, limits table or parser.

- `engine.egress`, the fetch egress guard:
  - `EgressPlan` is built by the plan owner only (`plan_ref`, one canonical host, https/443,
    typed `PathTemplate`s, at most 3 exact `RedirectHop`s, `AdmittedLimits`, denied networks);
    `.effective` gives the `EffectiveLimits`.
  - `build_request`/`check_url`: two parsers must agree; the check is pure, so a refused URL
    makes zero resolver calls.
  - `resolve_and_pin(plan, resolver)` refuses the whole answer set if any answer is prohibited
    (`prohibition`, `DENIED_IPV4`/`DENIED_IPV6`) and returns a `PinnedPeer`.
  - `open_connection(pinned, dialer, tls)` dials the pinned address only; SNI is the original
    host and the floor is TLS 1.2.
  - `redirect_decision` (zero hops by default), `authorize_subrequest` with `SubrequestLog`.
  - `read_bounded` returns `BudgetExceeded`, never a truncated body.
  - `classify_response` returns `StopAct`, `RetryAfter`, `Redirect`, `NotModified`, `Proceed`
    or `Failed`.
- `engine.parser_sandbox`:
  - `admit_format` admits strict JSON only.
  - `bounded_json` pre-scans, then calls the codec's `parse`.
  - `hardened_xml` is not reachable from any plan.
  - `inspect_archive` with `ArchivePolicy()` is disabled; `ArchivePolicy.fixture_enabled()` is
    for tests only.
  - `run_sandboxed(entrypoint, input_bytes, SandboxLimits.effective(...))` runs a
    `"module:function"` entry point (bytes to bytes; `STRICT_JSON` is the shipped one) in a
    `-I -B` child. The child's audit hook is a fixture control, not an isolation boundary. Only
    `Completed` carries output. The runner names resolve lazily, so a child never imports
    `subprocess`.

No production module imports either package yet. Adopters (DISC03A/B, DISC04, any networked
`MetadataSource`) add themselves to `ADOPTERS` in `tests/engine/egress/test_library_boundary.py`
(D-SEC01-2).

Tests live in `tests/engine/egress/` and `tests/engine/parser_sandbox/`:
- an autouse network-free harness, `tests/support/network_guard.py`;
- doubles in `tests/support/egress.py`;
- child entry points in `tests/support/sandbox_entrypoints.py`;
- the threat-mark collector in `tests/support/threat_marks.py`;
- the G3-SEC-01..09 map in `test_fetch_and_parse_threat_coverage.py`.

Runtime evidence is D-SEC01-1 (H101, OPS04); the mounted G3-SEC-01 half is D-SEC01-3 (CAP.2).

## 2026-12-23T05:21:06Z — SEC01 repair round 1: what the fixture controls enforce (ADR-148)

Read the SEC01 note and ADR-147 with ADR-148. In `engine.parser_sandbox`:
- the sandbox hook judges every path argument where the kernel resolves it;
- it refuses `dir_fd`, directory opens, `chdir`, and listing or `os.stat` outside the readable
  roots;
- the runner treats any recorded refusal as `Rejected`, measures the wall clock itself and sets
  `RLIMIT_NPROC = 0` with a fork probe;
- `SandboxReport` gains `probes`, and `ENFORCING_PLATFORMS` (an allowlist) replaces
  `KNOWN_UNENFORCED`;
- the clock seam is `runner._clock`.

Limits:
- `SandboxLimits`, `ParseLimits` and `EffectiveLimits` refuse values above the G3 ceilings;
- an enabled `ArchivePolicy` comes only from `ArchivePolicy.fixture_enabled(**bounds)`;
- an `EgressPlan` lists redirect hops only with `activation=fixture_activation()`, because
  `LIMITS.redirects_initial` is 0. Test plans use `tests.support.egress.egress_plan`, which
  passes it. No production module may name either activation (`test_library_boundary.py`).

In `engine.egress`:
- only a `PinnedPeer` that `resolve_and_pin` sealed is dialled. It carries `request_seconds`, so
  `resolve_and_pin` needs a request bound;
- `Connection.limit_next_read(remaining)` bounds each read, and DISC03B calls it before every
  read;
- follow redirects with `RedirectChain`. Cross-origin headers are `forwarded_headers` (an
  allowlist), and `FollowRedirect.headers` never carries `Host`;
- test TLS fakes need `settimeout`.

New tests by behaviour:
- `tests/engine/parser_sandbox/test_sandbox_path_controls.py` and
  `test_sandbox_outcome_honesty.py`;
- `tests/engine/egress/test_dial_time_checks.py` and `test_redirect_chain.py`;
- the entry points they run are in `tests/support/sandbox_entrypoints.py`.


## 2026-12-23T06:23:55Z — SEC01 repair round 2: exact paths, strict imports, honest claims (ADR-149)

Read the SEC01 notes, ADR-147 and ADR-148 with ADR-149. ADR-149 wins where they differ.

The sandbox audit hook is a fixture tripwire, not containment. It judges only audited events
and wrapped calls. `runner.FIXTURE_BYPASSES` lists what code in the child can still do, and no
record may claim that writes outside scratch or reads outside the roots are impossible
in-process.

In `engine/parser_sandbox/bootstrap.py`:
- path arguments must be exactly `str` or `bytes` (an exact `int` descriptor where allowed;
  `os.PathLike` only via `os.fspath` to an exact type), and the hook never calls a subclass
  method;
- imports are a strict allowlist, `STDLIB_IMPORTS`, by exact names that cover the standard
  library. Add a module there only if a shipped entry point imports it, and never a module
  whose file access raises no refused event;
- the `_imp` factories, the `posix` aliases of the wrapped `os` functions, `statvfs` and
  `pathconf` are wrapped;
- the hook reads only locals of `main()`. Never make it look up a module attribute, a global
  or a built-in by name;
- a refusal writes the fixed marker `{"refused": "<event>"}` first, then exits in a `finally`.

A parser entry point imports every module and codec at module level: a lazy import during the
parse is refused.

In `engine.parser_sandbox.runner`:
- `Completed` needs the completion record with the run's token (from the `token_fd` pipe);
- a report line it cannot parse is `Rejected("report_unreadable")`;
- `OUTPUT_CEILING` caps `output_bytes`.

Archives: `inspect_archive` follows a ZIP64 locator as `zipfile` does and refuses directories
that disagree (`directory_mismatch`).

In `engine.egress`:
- build `RedirectChain(plan, request, headers=...)`; `follow(response, resolver)` takes no
  headers;
- `same_origin_headers` and `forwarded_headers` drop C0/C1 controls and U+2028/U+2029;
- a `DialedSocket` needs `settimeout`, which bounds the TLS handshake;
- the `PinnedPeer` seal is identity-keyed: never copy or pickle a peer.

Tests:
- `tests/engine/parser_sandbox/test_sandbox_exact_controls.py` and
  `test_archive_directory_agreement.py`;
- entry points: `tests/support/sandbox_entrypoints.py`, plus `tests/support/sandbox_imports/`
  for module-level imports;
- raw ZIP builders: `tests/engine/parser_sandbox/support.py`.

## 2026-12-23T08:28:12Z — DISC03A engine.native_contracts and the C201-UI03 owner (ADR-150)

`engine.native_contracts` (layer `native_contracts -> admission, source_catalog, use_policy, egress,
codec`) is the one registry of versioned native contracts: `NativeContracts(desk, observations)`
(in process, tenant-private, D-DISC03A-1) records stream contracts (C201 `StreamContract`; catalog
references exact and current, revision CAS by `ref`, native namespace fixed, `schema_ref`/
`connector_ref` bound only to a native schema of this stream or the tenant's connector version,
else cited and unbound), native schemas (C201 `NativeSchemaRevision`, recorded as the source states
it: unresolved meaning kept, nothing coerced; `none` drift refused when fields change), connector
profiles (E201 `ConnectorDraft`) and capability probe plans (E201 `CapabilityProbeDraft`; recorded
only, never executed, D-DISC03A-2); their capability claims are documentation only. Decoders:
`decode_stream_contract`, `decode_native_schema`, `decode_preservation_profile` (refuses any
canonical predicate) and `capability_problems`, over the catalog's one `C201Reader`. AC1:
`NativeContracts.qualify(realm, stream_id, capability, now, tenant_id=, expected=)` returns a sealed
`Qualification` only for a `qualified` claim of the stream's own deployment whose cited observations
(the `CapabilityObservations` seam; fixture `FixtureObservations`) match the exact capability,
deployment, API version, stream, epoch and connector, with the schema and connector bound at their
current versions and the desk use review permitting now; otherwise `QualificationRefused(code)`
(`qualification_states` lists each claim's code). `NativeContracts.egress_plan(..., routes=)` and
`plan_egress(qualification, route, now)` build SEC01's `EgressPlan` from a qualification only, over
the `AdmittedRoutes` seam (none connected, D-DISC03A-3); it is the first production adopter of
`engine.egress` (`ADOPTERS` in the egress boundary test). `register_stream_members()` makes
`acquisition_stream` versions source-group members: the catalog's `MemberResolver` now takes
`(realm, tenant_id, ref)` and `SourceCatalog.member_state(realm, ref, tenant_id=)`. The workbench
owner is `engine.workbench.native_contracts` (purpose `native contracts`; `c201_ui03_4`/`5`/`6`/
`10`/`11`/`15`/`16`/`17` via `with_handler`, reads `c201_ui03_1`-`3`/`7`-`9`/`12`-`14`; kinds
`ConnectorDraft` and `CapabilityProbeDraft` via `with_kind` for their reads; routes
`routes.NATIVE_CONTRACT_ROUTES`; `Runtime.native_contracts` is `None` in the shipped runtime: typed
503; panel `frontend/src/catalog/native-contracts-panel.tsx`, wire `frontend/src/api/native-contracts.ts`;
the shell serves `data-native-contracts-purpose`). Tests: `tests/engine/native_contracts/` (fixture
`contracts_world`), `tests/engine/workbench/native_contracts/` (fixture `contracts_routes`); support
`tests/support/native_contracts.py` (`contract_world`, `ContractWorld`, `FixtureObservations`,
`FixtureRoutes`, `admitted_route`, `ContractsProvider`, `LosingContracts`); the browser server adds
`connect_native_contracts`, `observe_capability` and `lose_native_contracts_answer` (mirrored in
`ServerCommand`); spec `native-contracts.spec.ts`. The shell bundle has about 2.3 KB of transfer
headroom left (D-DISC03A-6). No grant (F-018).

## 2026-12-23T14:51:15Z — DISC03A repair round 1: full coverage, fresh plans, identity seals (ADR-151)

Read the DISC03A note above with these changes (kept as written). A stream's use review must
cover its publisher, dataset, every distribution and every data service (`catalog_object_not_covered`
at each uncovered pointer); the fixture world binds R1 to the dataset, R2 to the publisher and R3
to the distribution and its acquisition review covers all three, so a test that adds an object to
a stream must cover it too. `plan_egress` is gone: `NativeContracts.egress_plan(realm, stream_id,
capability, now, *, tenant_id, expected=None)` is the only path to an `EgressPlan` (qualify, route
seam and the private `egress_planning._build_plan` under one lock; the egress boundary test pins
that). The route seam is bound at construction, `NativeContracts(desk, observations, routes)`, and
answers `route(realm, tenant_id, origin_policy_ref, deployment_ref)`; `AdmittedRoute` gains
`deployment_ref` (test worlds: `ContractWorld.route()`, `world.routes`, `FixtureRoutes.answer`).
A plan is a snapshot: the collector asks `egress_plan` again before each fetch (D-SEC01-2 (b)).
`Qualification` is sealed by identity (`sealed`; no `seal` field): never copy, replace or pickle
one. A connector's `origin_policy_ref` is an exact versioned `OriginPolicy`; only a
`documented_only` connector claim for the stream's own deployment counts; every listed catalog
object must be current at qualification (`<kind>_not_current`); an observation answer must be the
cited id and not in the future. A retirement basis is operator-entered, of a kind in
`engine.workbench.native_contracts.owner.RETIREMENT_BASIS_KINDS` under its E201 `$defs` URI (422
`retirement_basis_kind`). Stored text never holds a NUL (`nul_character`, 400); library writes
need a tenant. Owed: D-DISC03A-7 (the dedicated draft forms, bundle budget).

## 2026-12-23T17:13:18Z — DISC03B engine.acquisition and the C201-UI08/UI09/UI11 owner (ADR-152)

`engine.acquisition` (layer `acquisition -> native_contracts, admission, use_policy, egress, execution,
control, security, codec`) owns known-stream refresh schedules, acquisition runs and exact checkpoints, in
process (D-DISC03B-1). `RefreshSchedules` records versioned E201 `ScheduleDraft`s of an exact current stream
version (CAS at the head), triggers one run per due slot `(schedule, version, stream, tenant, slot)`, records
earlier pending slots `coalesced` and slots passed while paused `missed` (never observed), and run-now slots
by command; it is separate from discovery and admits nothing. `AcquisitionRuns.plan_run` freezes an F2
`RunPlan` of one qualified stream version (capability order `RUN_CAPABILITIES`, one required
`PartitionPlan` per pageable admitted template: `offset`, a `cursor` template with its same-path first page,
one page, or byte-range windows with `range_resume`). `run_step` reads outside the lock and commits each
read (attempt, evidence object, counters, checkpoint) atomically under the claim's fence; cancel wins
before commit; the boundary seam names `BOUNDARIES`. Every request goes through `Collector.fetch`: a fresh
`NativeContracts.egress_plan` each time, one token from the `OriginBudget` seam, SEC01's request, pin,
connection, `limit_next_read` before every read, `read_bounded`, `classify_response`, `RedirectChain`;
the HTTP framing is the `Exchange` seam and page rows/cursors come from the `PageReader` seam (both
fixtures only; D-DISC03B-4, -8). Resume checks every checkpoint binding (`binding_problems`) and the first
response (`response_problems`, `range_problems`: a `200` to a range window is never concatenated). Never
add a second guard, scheduler, ledger or validator: attempts are kernel child jobs of the run's budget root
(`KernelRuns`), run by `AcquisitionRunHandler`; one worker runs discovery and acquisition `acquire` jobs
through `engine.scheduling.PayloadHandlers` (exact payload prefixes). The workbench owner is
`engine.workbench.acquisition` (purpose `source acquisition`; ten handlers via `with_handler`, pause
`c201_ui08_6` and cancel `c201_ui09_8` accept the record's own exhausted root; fourteen reads; routes
`routes.ACQUISITION_ROUTES`; `Runtime.acquisition` is `None` in the shipped runtime: typed 503; panel
`frontend/src/catalog/acquisition-panel.tsx`, wire `frontend/src/api/acquisition.ts`; the shell serves
`data-acquisition-purpose`). The disabled-kernel test names the two kernel bridges by file. Tests:
`tests/engine/acquisition/` (fixtures `acquisition`, `acquisition_jobs`; PostgreSQL `test_run_jobs_pg.py`),
`tests/engine/workbench/acquisition/` (fixture `acquisition_routes`); support `tests/support/acquisition.py`
(`acquisition_world`, `ScriptedExchange`, `RangeFile`, `FixturePages`, `FixtureOrigins`, `FixtureJobs`,
`AcquisitionProvider`); the browser server adds `connect_acquisition`, `run_acquisition` and
`lose_acquisition_answer` (mirrored in `ServerCommand`); spec `refresh-acquisition.spec.ts`. The shell bundle
is 152,401 of 153,600 compressed bytes. No grant (F-018).

## 2026-12-23T20:08:06Z — DISC04 engine.extraction and the C201-UI12 owner (ADR-158)

`engine.extraction` (layer `extraction -> acquisition, admission, use_policy, parser_sandbox, security,
codec`) owns document observations, extraction runs, page and segment observations, source locators
and extraction reviews, in process (D-DISC04-1). `DocumentExtractions(evidence, desk)` reads retained
evidence only through its `EvidenceSource` (production: `engine.acquisition.AcquisitionRuns`), by exact
id and SHA-256, re-hashed at every read; it never fetches and keeps no second evidence store.
`observe_document` records a C201 `DocumentObservation` (no invented page); `plan` appends a `planned`
`ExtractionRun` (no start, times or events); `execute` (library only, the worker's act; D-DISC04-5)
runs an `Extractor` seam outside the lock and refuses its whole report (`quarantined`) when a claim lacks
its evidence (R3); `review` records an independent `ReviewInput` decision on the exact current version.
Every act re-judges the processor admission: the plan cites one F1 `UseEvaluation` of the `extract` act
in the guard's `authority_refs` (the shared client's `prepare` takes an optional `authority`). Locators
resolve with `engine.extraction.resolve` against the exact retained representation (half-open code
points after a named normalization, bytes, sandboxed JSON pointers, exact affine chains; never stronger
than declared). Every parse is `engine.extraction.parse_evidence_json` (format admission, the sandboxed
strict parse, the bounded read-back); `JsonPageReader(PageShape)` is acquisition's sandboxed
`PageReader`. The sandbox bootstrap no longer reads or loads the base `site-packages` and makes
`pwd`/`grp` unavailable (`UNAVAILABLE_IMPORTS`). Record ids are route-safe (`<run>-page-7-locator`).
The workbench owner is `engine.workbench.extraction` (purpose `document extraction`; `c201_ui12_5`/`6`
via `with_handler`, reads `c201_ui12_1`-`4`/`7`; routes `routes.EXTRACTION_ROUTES`; `Runtime.extraction`
is `None` in the shipped runtime: typed 503; the shell serves `data-extraction-purpose`). The panel is a
configuration of the shared catalog record view `frontend/src/catalog/record-panel.tsx` (the
acquisition panel is one too; `frontend/src/api/extraction.ts`); the shell transfer is 152,912 of
153,600 compressed bytes (D-DISC04-6). Tests: `tests/engine/extraction/` (fixtures `extraction`,
`acquisition`; oracle in `support.py`), `tests/engine/workbench/extraction/` (fixture
`extraction_routes`), `tests/engine/parser_sandbox/test_sandbox_host_data.py`; support
`tests/support/extraction.py` (`extraction_world`, `ScriptedExtractor`, `ten_page_output`, `Withheld`,
`ExtractionProvider`, `LosingExtractions`); `contract_world`/`acquisition_world` take
`extract_processors=`; the browser server adds `connect_extraction` and `execute_extraction` (mirrored in
`ServerCommand`); spec `document-extraction.spec.ts`. No grant (F-018); no PostgreSQL test (F-050 does
not reach these files).

## 2026-12-23T20:06:59Z — DISC03B repair round 1: suspended routes, linked recovery, act limits, admission before change (ADR-153)

Read the DISC03B note above with these changes (kept as written). A 401, 403 or challenge suspends
the run before any other partition is fetched (`route_denied:<reason>`); a suspended run resumes
only by `resume` after a fresh qualification. `partial`, `failed` and `suspended` are never
re-entered: `resume` of a suspended run and `retry` of a partial or failed one return a **linked
run** (`RunView.parent_run_id`; the parent's `children`; a recovered parent refuses
`run_recovered`); a non-terminal run still continues in place. A suspended run can be cancelled.
`plan_run`, `resume`, `retry` and `continue_run` take `admit=` (the kernel admission, called under
the registry lock): a refusal changes nothing (no run, no slot record, no charged retry); an
unknown answer keeps the change and re-raises. `Collector.fetch(..., route=)` refuses
`route_changed` when the fresh plan's `route_digest` differs from the run's; `FetchResult.limits`
carries the fresh plan's rows/retained bounds, judged at the commit (minimum with the frozen plan;
retained bytes per run). Framing headers are read once (`content_coding` joins every
`Content-Encoding` line for `read_bounded`; a repeated `Content-Type`/`Content-Range`/
`Content-Length`/`ETag` is `body:header_repeated:<name>`). A 206 window must match its
`Content-Range` length, coding (`range_encoded`), the first window's variant and validator; an
unrequested 206 is `range_unrequested`; page validators are per page. A `Retry-After` sets the
run's `not_before`: no request, retry, resume or continuation before it (`retry_after_pending`),
and `KernelRuns` sets the job's `not_before` to it. `continuations`/`continue_run` continue a run
past one attempt; `AcquisitionOwner.tick` does slots then continuations. Commits re-judge the use
review (a hold during a read is never committed). Schedules: `MAX_SCHEDULE_SECONDS`, slots owned
from a version's recording, pause/revision record due-without-a-run slots, run-now refused while
paused, `SLOT_RECORD_CAP` overflow named in history. `cursor_reference(cursor, key)` and
`binding_problems(..., cursor_key)` take the registry key (`AcquisitionRuns.cursor_reference`).
Triggers and retained bytes are keyed by tenant. Test harness: `tests/support/postgres.py` pins the
external DSN's host as `hostaddr` at session scope (`pin_host_address`, seam `_resolve`; F-050);
the network guard is unchanged. New tests: `tests/engine/acquisition/test_route_suspension_and_recovery.py`,
`test_act_limits_and_route_binding.py`, `test_response_framing.py`,
`test_retry_after_and_continuation.py`, `test_page_reading_and_tenancy.py`,
`tests/engine/workbench/acquisition/test_admission_and_tenancy_routes.py`,
`tests/harness/test_pinned_server_address.py`. Owed: D-DISC03B-10 (schedule last success).

## 2026-12-23T21:13:28Z — DISC04 repair round 1: text retention, whole reports, sandboxed input, exact admission (ADR-159)

Read the DISC04 note above with these changes (kept as written). `DocumentExtractions(evidence, desk,
retention)` takes an F6 `ArtifactRetention` seam (`artifact_withdrawal(artifact, tenant_id)`, the
signature of `ProvenanceAuthority.artifact_withdrawal`; the evidence's artifact is
`evidence_artifact(id)`); evidence is retained only while present, not withheld under F6 and
re-hashing to the observed digest (`_evidence_bytes`). `text_access` (`permitted`/`restricted`/
`unavailable`) governs segment literals, page labels and the representation; the routes withhold them
(`text_unavailable`/`text_withheld`, a withheld segment's ref digests the shown projection) and every
locator is `unavailable` once the bytes are gone. `execute` checks the report as one closed value and
commits it in one step or nothing (`quarantined`); `execute(..., clock=)` judges times at recording;
admission is re-judged at commit (`restricted`) and at review. `ExtractionInput` has no bytes: `parsed`
(the sandbox's strict parse) or `rendered` (the extractor's `renderer` entry point run by
`render_evidence` in the sandbox); `Extractor` has `identity` (exact; the F1 processor value is
`processor_value(id, version, digest)`) and `renderer`. A literal must equal its located span
(`literal_matches`); a critical field is read only inside its planned region (`region_within`); cited
observations are stored (`observation(...)`); page facts of the same bytes hold. Command keys are per
tenant; no sandboxed parse runs under the registry lock. The bootstrap's module factories refuse
`pwd`/`grp`; installed-tree paths compare case-folded. Plan/review inputs refuse a NUL (400) and a
malformed region selector (400); `JsonPageReader` refuses a `null` more flag. Tests: the fixture world
has `retention` (`FixtureRetention`) and `ScriptedExtractor(identity=, renderer=)` (default renderer
`tests.support.sandbox_entrypoints:render_document`; `renderer=None` for strict parse only);
`tests/engine/extraction/support.py::recorded_problems` checks every recorded document against C201;
route builders `plan_body`/`review_body`/`document_ref` are in the route `support.py`; module-factory
probes in `tests/support/sandbox_imports/module_factories.py`. Owed: D-DISC04-8 (F6 lineage), D-DISC04-9
(report size bounds).

## 2026-12-23T22:13:50Z — DATA02A engine.canonical_commits and the ARCH-C03 owner (ADR-162, ADR-163)

`engine.canonical_commits` (layer `canonical_commits -> execution, schemas, control, codec`) is the
sole TX-A writer of the installed `engine_p2` commit tables (commit groups and members, change sets,
`canonical_change` effects and outcomes, accepted manifests, canonical heads, commit requirements):
`decode_proposal` (the D201 `CanonicalChangeProposal` v2: one validator, the codec's fingerprint,
exact participant set, all before any lock), `accept_change(conn, proposal, *, tenant_id, validators,
gates, retention_ref)` inside the caller's transaction and `commit_change` (its own SERIALIZABLE
transaction, whole retry, `CommitOutcomeUnknown` on a lost COMMIT), `validate_vector`/`check_vector`
(cumulative frontiers; a future dependency or torn group is inconsistent, a missing frontier
unavailable; an accepted commit always requires itself), `list_groups`/`read_group` (a tenant's groups
only) and `CommitRefusal` (code, disposition, pointers, cuts). Subtype owners install exactly one
`SubtypeValidator` per validator id with `SubtypeValidators.with_validator` (dispatch by the exact
`validator_version`; none installed: `subtype_unavailable`, never executed) and never copy the
transaction; the `UseGate` seam judges each policy binding at the act (none connected: every change
refused). TX-A consumes `require_effect_authority` per participant and requires the D201
`schema_revision` row (it registers none). No grant (F-018). The kernel admits no cross-scope child
job (D-DATA02A-1): tests rebind `job-B` (`tests/support/canonical_commits.py` `CommitWorld`, seeded in
one rolled-back transaction; fixtures `commit_world`, `committed_commits_db`). The workbench owner is
`engine.workbench.commits` (`CommitStore`, `CommitsOwner`; purpose `canonical commits`;
`e201_canonical_commit` installed only with a subtype validator, `arch_c03_1`-`4` always; routes
`routes.COMMIT_ROUTES`; `Runtime.commits` is `None` in the shipped runtime: typed 503; panel
`frontend/src/operations/commits-panel.tsx`, a `RecordPanel` configuration; the shell serves
`data-commits-purpose`). Tests: `tests/engine/canonical_commits/`, `tests/engine/workbench/commits/`
(fixtures `commit_routes`, `commit_routes_factory`); shared support `tests/support/commit_routes.py`;
the browser server adds `connect_commits`, `lose_commits_answer` and `stale_commit_head` (mirrored in
`ServerCommand`); spec `canonical-commits.spec.ts`. The shell bundle is 153,071 of 153,600 compressed
bytes.

## 2026-12-23T23:45:22Z — DATA02A repair round 1: exact read scopes, one savepoint, the transaction's own reads (ADR-164)

Read the DATA02A note above with these changes (kept as written). A proposal's input vector names
exactly its owning and read scopes (`input_vector_scope`); an inconsistent vector's `cuts` are only in
those scopes (a requirement elsewhere is the pointer `/effect/read_scope_ids`). A read binding stands
for each read scope at its `current_policy_epoch_at_gate` and is judged for that scope (the `UseGate`
always gets a scope); a read scope with no binding at its epoch is `policy_epoch_changed`. Every
referenced artifact (and every `AllocationPartition`) must be staged in an owning or read scope:
`artifacts.resolve(conn, ref, *, scopes)` (required keyword). `accept_change` re-decodes the proposal
it is given (a `dataclasses.replace` value is `proposal_shape`) and runs under one savepoint: a refusal
at any step leaves the caller's transaction unchanged; a held derived identity is
`identifier_conflict`. The validator gets its own decoding (`change.proposal`) and read-only deep
copies (`change.references`); its result must be exact `ValidatedChange`/`Allocation`/`HeadChange`
tuples; the transaction reads the stored allocation itself (inline, or partitioned with every partition
resolved; held in an object: `allocation_unavailable`) and recomputes the fingerprint. Member identities
escape `%`, `-` and `:` in each component (`ChangeProposal.change_set_id`/`outbox_id`/`commit_id`;
`outbox-G2-A` unchanged). New codes: `read_binding_scope`, `current_use_failed` (a gate that fails),
`nul_character` (400), `commit_refused` (a COMMIT the database refused; nothing accepted). The group-ID
check runs after the gates, among the tenant's groups only. TX-A is the third named kernel bridge in
`tests/engine/execution/test_disabled_kernel.py`. Test support: `CommitWorld.scope`, `stage_in_object`,
`move_artifact`, `root(..., ledger=)`, `claim(..., scope=)`, `with_vector`, `FixtureUse(raising=,
denied_in=)`. Owed: D-DATA02A-10 (participant job binding), D-DATA02A-11 (commit-order paging).

## 2026-12-24T02:12:08Z — DATA02A repair round 2: the subtype writes phase, reserved operations, the owned prefix (ADR-165)

Read the DATA02A notes above with these changes (kept as written). A subtype owner that must write its
own rows at the assigned commits (rows with a non-deferrable foreign key to `g2_contract.commit_point`,
as the native handle tables) never copies the transaction or its retry loop: it passes
`then: SubtypeWrites[T]` (`type SubtypeWrites[T] = Callable[[Connection, Acceptance], T]`, exported
from `engine.canonical_commits`) to `commit_change(conn, proposal, *, tenant_id, validators, gates,
retention_ref, attempts=3, then=...)` (or to `accept_change(..., then=...)` inside its own open
transaction). `then(conn, acceptance)` runs inside the kernel's savepoint after every kernel write
(`acceptance.members` are the assigned `(scope, sequence)` cuts; the receipt's `accepted_at` is the
commit time), or after a replay resolved the original receipt (`acceptance.replayed` true: read the
stored rows, write nothing); its result is returned instead of the `Acceptance`. Anything it raises
rolls the whole acceptance back and propagates unchanged (a `CommitRefusal`, or the raw database error:
only the kernel's own writes are `identifier_conflict`, so type your own unique violations, e.g. in a
nested `conn.transaction()`); a serialization failure or deadlock in it retries the whole transaction
and re-runs it (`serialization_exhausted` after `attempts`); its rows share the kernel's COMMIT
classification (`CommitOutcomeUnknown` for a lost or operational COMMIT error, `commit_refused` for a
definite refusal such as a deferred constraint). Reserve an operation to one validator with
`SubtypeValidators().with_validator(validator, exclusive={"native_handle_registration"})` (a second
validator declaring it is refused at installation; `registry.reserved`). Record logical artifacts with
`seal_artifact(body, kind, artifact_id)` and `store_artifact(conn, scope_id, record, *, producer,
producer_ref, retention_ref, recorded_at)` (formerly the private `artifacts.sealed`/`store`; provenance
required: a non-empty producer and the producing validator's exact `VersionRef` JSON, else
`artifact_provenance`). TX-A now refuses an owning scope whose previous prefix requires a scope the change
neither owns nor reads (`inconsistent_knowledge_vector`, pointer `/effect/read_scope_ids` only): after a
group spanning A and B, a later change owning A must also read B. Prefix and parent frontiers and the
stored allocation are read before the validator; the use gate judges deep copies; a stale read-binding
answer comes only after the bindings are judged for that scope. `derived_identifiers(group, scope)`
returns `MemberIdentities`, the one spelling of the member identities. Test fixture `committed_world`
moved to `tests/engine/canonical_commits/conftest.py`; hook tests in `test_subtype_writes_pg.py`.

## 2026-12-24T00:05:41Z — DATA02B engine.native_handles and the ARCH-C09 read (ADR-166, ADR-167)

`engine.native_handles` (layer `native_handles -> canonical_commits, schemas, codec`) is the
`native_handle_registration` subtype of the canonical transaction: D201 `SourceRecordHandleV2`
handles registered at actual positive commits through the sole occurrence registry, with no
activation, before any semantic execution. `NativeRegistrationValidator(validator_ref)` is installed
with `SubtypeValidators.with_validator` (kinds `NativeHandlePlan`, operation
`native_handle_registration`, acts `{derive, store}`) and refuses any caller but the owner's own
registration (`native_registration_owner_required`): the kernel has no phase after commit
assignment (D-DATA02B-1), so `accept_registration(conn, body, *, tenant_id, validator, gates,
retention_ref)` runs the kernel's `accept_change` and then writes the handle's tenantless
`validated_record`, `native_occurrence`, `native_handle_v2`, `NativeHandleAttachment` artifacts and
rows, `source_subject` and C202 `observation_subject` at the member cuts, in its own savepoint;
`register_native_handles` is the committed SERIALIZABLE wrapper (whole-transaction retry, unique
tuple → `tuple_collision`, lost COMMIT → `CommitOutcomeUnknown`; the same proposal replays with no
write). A legacy F3 handle holding the tuple keeps its identity and storage and gains attachments;
a registered V2 handle gains attachments for new observations. Never write handles through the
generic commit route or a second occurrence index. The plan, seed and attachment definitions are not
in the production registry (closed decoder; D-DATA02B-2). `read_handle(conn, tenant, id)` serves a
handle to the tenant whose registration group created it. The workbench owner is
`engine.workbench.native_handles` (`e201_native_handle_read`, `GET /v1/engine/source-records/{id}`,
purpose `native handles`; routes `routes.NATIVE_HANDLE_ROUTES`; `Runtime.native_handles` is `None`
in the shipped runtime: typed 503; the shell serves `data-native-handles-purpose`); the knowledge
module mounts `frontend/src/knowledge/source-records-panel.tsx` (a `RecordPanel` configuration;
`RecordPanel` omits its command fieldset without commands). Tests: `tests/engine/native_handles/`
(fixtures `native_world`, `native_db`, `fresh_native_db`: row-security databases whose owner is a
member of the validated-writer role, test-only), `tests/engine/workbench/native_handles/`; support
`tests/support/native_handles.py` (`NativeWorld`, `accept`, `register`, `native_proposal`,
`legacy_handle`, `writer_database`, `oracle`) and `tests/support/native_handle_routes.py`; the
browser server adds `connect_native_handles`; spec `source-records.spec.ts`. Native batches are
installation-owner fixture rows until DISC03C (D-DATA02B-3). No grant (F-018, D-DATA02B-4).

## 2026-12-24T03:24:58Z — DATA02B repair round 1: the kernel's writes phase, one identity per observation (ADR-168)

Read the DATA02B note above with these changes (kept as written). `register_native_handles` is the
kernel's `commit_change(..., then=...)` and `accept_registration` its `accept_change(..., then=...)`:
the handle rows are the kernel's post-assignment phase (`registration._phase`, a replay reads the
stored rows in plan order), and retries, `serialization_exhausted`, `connection_busy`,
`transaction_required`, `commit_refused` and `CommitOutcomeUnknown` are the kernel's; never add a
retry loop here. Install the native validator only with `engine.native_handles.install_validator(validators,
validator)` (`exclusive={"native_handle_registration"}`). Attachments are recorded with the kernel's
`store_artifact` (producer `native handles`, `producer_ref` the validator's `VersionRef`). One accepted
observation is the subject of one identity (`observation_repeated` in one plan, `observation_registered`
across plans; `registry.observation_holders` locks the observation row). Only the seven-column unique
tuple is `tuple_collision`; the id is `handle_id_collision`; a held storage id or attachment identity is
`handle_storage_held`/`attachment_identity_held` (a race at the write is the raw unique violation). A batch
member needs its batch and observation in readable scopes. Two legacy intake adapters are
`legacy_adapter_ambiguous`. A second tenant may attach its own observation to a shared handle;
`read_handle` lists only attachments of groups the reader may read. Tests: `test_commit_classification_pg.py`,
`test_registration_identity_pg.py`, `test_cross_tenant_pg.py` (support `SecondTenant`, `permit_observation`,
`native_proposal(..., observation_ids=)`), `tests/engine/workbench/native_handles/test_identifier_bounds.py`.
Owed: D-DATA02B-9 (artifact-kind ownership).

## 2026-12-24T06:26:51Z — DISC03C engine.native_acceptance and the C201-UI13 owner (ADR-170, ADR-171)

`engine.native_acceptance` (layer `native_acceptance -> acquisition, native_contracts, extraction,
use_policy, execution, control, schemas, codec`) is the one completeness validator and acceptor of C201
§3: `NativeIntake` (in process, D-DISC03C-1) records `NativePreservationProfile`s of exact stream
versions (`record_profile`, through `decode_preservation_profile`), stages a finished run's retained
evidence as `NativeObservationV2` intakes under a current `extract` evaluation through
`engine.extraction`'s one sandboxed parse (`stage`; duplicates kept, conflicts `conflicting`,
`supersedes_batch_id=` is a re-extraction keeping the capture clock), records the run's
`CoverageAssessment`, checks acceptance proposals against the `NativeAcceptancePolicyBinding` sidecar
and a separate current `store` evaluation (`propose`, recorded only after the kernel admitted its
deciding job) and records immutable `RebaselineDraft` versions (`author_rebaseline`; exact stream and
checkpoint identity; applying one is D-DISC03C-5). `KernelAcceptances` admits one G4 `accept` job per
proposal as a child of the run's budget root; `NativeAcceptanceHandler` decides under the claim's fence
through `accept_batch`, which writes the `engine_p2.native_*` rows and one `NativeBatchReady` outbox row
together and moves the comparable head only for a complete comparable frame. `read_native_batch` and
`handle_seeds` are the reads (registration stays `engine.native_handles`'; the outbox consumer is
D-DISC03C-3). `SCHEMA_OF` names each kind's `#/$defs/<Kind>` URI; only the observation and batch are in
the production registry (D-DISC03C-2). The workbench owner is `engine.workbench.native_acceptance`
(purpose `native acceptance`; `c201_ui13_7`/`8` via `with_handler`, kind `RebaselineDraft` via
`with_kind` for its read, reads `c201_ui13_1`-`6` and `e201_native_intake_inspect`; routes
`routes.NATIVE_ACCEPTANCE_ROUTES`; `Runtime.native_acceptance` is `None` in the shipped runtime: typed
503; a tenantless grant is 403 `platform_scope_required`; the shell serves
`data-native-acceptance-purpose`). The catalog module mounts it as a `RecordPanel` configuration
(`frontend/src/catalog/native-acceptance-panel.tsx`, wire `frontend/src/api/native-acceptance.ts`);
`RecordConfig.listed` also takes the list of collections that have a list and a history. The shell is
at 153,354 of 153,600 compressed bytes: the next panel needs load-on-selection (D-ADMIN01A2-2).
`engine.native_handles.accept_registration` now refuses `serializable_required` unless its caller's
transaction is SERIALIZABLE (ADR-171, D-DATA02B-10). Tests: `tests/engine/native_acceptance/`,
`tests/engine/workbench/native_acceptance/` (fixture `acceptance_routes`),
`tests/engine/native_handles/test_concurrent_registration_pg.py`; support
`tests/support/native_acceptance.py` (`intake_world`, `IntakeWorld`, `LosingIntake`,
`AcceptanceProvider`) and `tests/support/native_acceptance_routes.py` (`AcceptanceMount`, shared with the
browser server); the browser server adds `connect_native_acceptance`, `decide_native_acceptance` and
`lose_native_acceptance_answer` (mirrored in `ServerCommand`); spec `native-acceptance.spec.ts`. No
grant (F-018).

## 2026-12-24T08:11:05Z — DISC03C repair round 1: what native acceptance stores and where the head moves (ADR-172)

Read the DISC03C note above with these changes (kept as written). The `store` gate covers the batch:
the recorded `store` evaluation's scope must contain the intake's resource and every projected field
policy (`resource_not_in_store_scope`, `field_policy_not_in_store_scope:<field>`; `StagedBatch.spec`).
A run has one live interpretation (`run_already_staged`; a stored batch of the run refuses another,
`run_already_accepted`); a re-extraction supersedes the current interpretation only
(`reextraction_superseded`) and keeps the run's epoch, namespace and key (`REEXTRACTION_KEEPS`). A
comparable frame moves a head only when captured after it (`capture_not_after_head`; a re-extraction
of the head is exempt). `accept_batch` refuses a retired stream, bytes no longer retained
(`check_retained`) and any isolation but READ COMMITTED or SERIALIZABLE
(`isolation_level_unsupported`), and writes in a savepoint. Profiles are keyed by tenant.
`handle_seeds` has no `continuity` keyword: continuity comes from the key status (`CONTINUITY_OF`) and
seed identities are derived from the batch and tuple. `IntakeWorld.use_review(resources, field_policies,
act=, **scope)` records another use review of the world's tenant. New tests:
`tests/engine/native_acceptance/test_store_scope.py`, `test_interpretation_order_pg.py`,
`test_head_isolation_pg.py`. Owed: D-DISC03C-8 (stranded `proposed` intake), -9 (F6 retention at
acceptance), -10 (production stager), -11 (`NativeBatchReady` packet), -12 (REQ-ACQ-0001/0002 legs).

## 2026-12-24T10:46:57Z — SEM01A engine.semantic_intake and the C201-UI14/SEM-C01 owner (ADR-175)

`engine.semantic_intake` (layer `semantic_intake -> admission, use_policy, schemas, codec`) is the one
C201 -> C202 seam owner, in process (D-SEM01A-1): `SemanticIntake(desk, references, batches)` consumes
closed C201 `SemanticPacket`s (`deliver`, `redeliver`) into `ConsumerReceipt`s that never claim
activation, and `EvidenceViews(intake, inbox)` assembles task-scoped C202 `SemanticEvidenceView`s
(`assemble`, one source packet per view; `profile_ref`/`knowledge_package_refs` refused) with a
selection receipt and `EvidenceNeed` proposals, and validates them (`validate`). Seams: `References`
(checked C201 ref resolution; fixture only, D-SEM01A-2), `NativeBatches` (production
`engine.workbench.semantic_intake.StoredBatches` over `read_native_batch`) and `EvidenceInbox` (the
admission owner's, D-SEM01A-3). A packet's admission is a desk use review of the caller's tenant
whose act is the kind's (`ACT_OF`) and whose purpose is the packet's, re-judged now by the one
evaluator; a batch is resolved by exact ID, locator, stream version and coverage. It imports no
fetching package (`test_no_fetch_boundary.py`): an evidence need never fetches. The workbench owner
is `engine.workbench.semantic_intake` (purpose `semantic intake`; `c201_ui14_5`, `sem_c01_5`,
`sem_c01_6` via `with_handler`, reads `c201_ui14_1`-`4`, `sem_c01_1`-`3`; routes
`routes.SEMANTIC_INTAKE_ROUTES`; `Runtime.semantic_intake` is `None` in the shipped runtime: typed
503; tenantless 403). Frontend: the acquisition, extraction and native acceptance panels are now
`RecordPanel` configurations (`frontend/src/catalog/*-records.ts`, mounted by the shell), as is
`SEMANTIC_INTAKE_RECORDS` in the meaning module (`data-semantic-intake-purpose`); the bundle is
153,594 of 153,600 compressed bytes. Tests: `tests/engine/semantic_intake/` (fixture `world`; PG
`test_native_batch_ready_pg.py`; AC-AUTH `test_materialized_closure.py`),
`tests/engine/workbench/semantic_intake/` (fixture `semantic_routes`); support
`tests/support/semantic_intake.py` (`intake_world`, `IntakeWorld`, `FixtureReferences`,
`FixtureBatches`, `FixtureInbox`, `SemanticIntakeProvider`). Owed: D-SEM01A-1..7; D-DISC03C-3 open.
No grant (F-018).

## 2026-12-24T11:51:42Z — SEM01A repair round 1: the admission bound to the packet's sources, every act re-judged (ADR-176)

Read the SEM01A note above with these changes (kept as written). Every act on a recorded packet judges
its use again now. A redelivery, or a repeated delivery, of an accepted packet whose use is withdrawn is
403 with nothing recorded (an unverified ref is 412). The `c201_ui14_5` precondition read is 403 like the
item read: `SemanticIntakeOwner(..., clock=)` is the runtime clock for it. A validation still records
`blocked`.

`SemanticIntake.admission` binds the review to the packet:
- its candidates cover every `catalog_refs` object and every source of the stream version. The sources
  come from the new `References.stream_sources` method (`FixtureReferences.add(..., sources=)`; the
  builder registers the dataset). An uncovered object is rejected `admission_not_covering:<pointer>`;
- the locator is `f1-use-evaluation:<id>`;
- `policy_epoch` is the review's epoch, as a canonical decimal;
- the envelope `schema_version` is `1`;
- a NUL in any packet string is refused at decode.

`SemanticIntake.batch_binding` checks a native packet at consumption, assembly and validation:
- the stored inspection's `store_binding` embeds exactly the packet's admission evaluation, at the batch's
  policy epoch, covering every observation's resource;
- the batch's `resource_epoch` is the packet's source epoch;
- `stream_ref.kind` is `STREAM_REF_KIND` (`acquisition_stream`).

Test worlds build this with `IntakeWorld.store_batch(packet, id, binding=, observations=)`.

Views and needs:
- a command's view is never replaced: the same request answers it, another is 409 `view_identity_reused`;
- need ids never depend on the command, and a recorded need is reused;
- the coverage bound as `population_ref` is a consumed ref;
- extraction selectors stop at `MAX_SELECTORS`, and the rest are named as an exclusion.

History names each entry's own operation. `projection.record_ref` refuses a kind with no contract schema
(503).

New tests: `tests/engine/semantic_intake/test_admission_binding.py`, `test_view_identity_and_needs.py`
and `tests/engine/workbench/semantic_intake/test_currency_and_guards.py`. The omitted producer bodies are
listed in `test_materialized_closure.py::OMITTED_PRODUCER_BODIES`.

## 2026-12-24T13:18:35Z — SEM01B engine.semantic_knowledge and the SEM-C02/SEM-C03 owner (ADR-178)

`engine.semantic_knowledge` (layer `semantic_knowledge -> semantic_intake, review_decisions, ontology,
schemas, codec`) owns source meaning profiles and knowledge packages, in process and tenant-private
(D-SEM01B-1):

- `SourceProfiles(evidence, book)` records C202 `SemanticMappingProfile` versions (validated by the one
  `schema_validator()`; unresolved, hypothesis and contradicted claims kept; `active` never authored).
  Each cited evidence item must be in the cited view, read only through the `EvidenceSource` seam
  (`IntakeEvidence(intake, views)` over SEM01A; never re-read a packet). The lifecycle is `draft` ->
  `proposed` -> the latest review decision on the head, apart from the authored `review_state`.
- `ProfileReviewTarget(profiles)` is the profile kind's `ReviewTarget`: register it with
  `ReviewDecisionsOwner.with_target("SemanticMappingProfile", ...)`, never a second review handler.
- `KnowledgePackages(artifacts, ontology)` records C202 `DomainKnowledgePackage` versions (closed decoder;
  tests check it against `schema_registry().extend("SEMANTIC-KNOWLEDGE-TEST-ORACLE", ...)`, never the
  production registry). Ontology refs resolve and are served at their exact version; artifacts resolve at
  exact version and digest through the `KnowledgeArtifacts` seam (fixture only, D-SEM01B-4).
- `retrieve` takes typed concept ids (E201 `OntologyType` refs over HTTP), returns hits in C202 precedence
  with counterexamples kept and `instruction_authority: false`, and a `RetrievalTrace` naming the
  unsearched space (`embedding_not_executed`: no model runs), concepts without a candidate and truncation.

The workbench owner is `engine.workbench.semantic_knowledge` (purpose `semantic knowledge`; `sem_c02_4`-`6`
and `sem_c03_4`-`8` via `with_handler`, reads `sem_c02_1`-`3` and `sem_c03_1`-`3`; routes
`routes.SEMANTIC_KNOWLEDGE_ROUTES`; no authoring kind). `Runtime.semantic_knowledge` is `None` in the
shipped runtime: typed 503. There is no panel (bundle budget, D-SEM01B-2): AC-UI is direct HTTP only.
Tests: `tests/engine/semantic_knowledge/` (fixture `knowledge`), `tests/engine/workbench/semantic_knowledge/`
(fixture `knowledge_routes`); support `tests/support/semantic_knowledge.py` (`knowledge_world`,
`KnowledgeWorld`, `FixtureEvidence`, `FixtureArtifacts`, `KnowledgeProvider`, `knowledge_grant`). No grant
(F-018).

## 2026-12-24T14:12:50Z — SEM01B repair round 1: contrary first, member kinds, evidence classes, references (ADR-179)

Read the SEM01B note above with these changes (kept as written). Retrieval charges every matching
counterexample to `max_entries`/`max_bytes` before any supporting entry; one that cannot fit is in
`RetrievalTrace.truncated_contrary` and `contrary_complete` is false (omission `contrary_incomplete`);
never read "0 contrary" as complete. `KnowledgePackages(artifacts, ontology, use)` needs an `EntryUse`
(production `DeskEntryUse(desk)`: the entry's E201 `UseScope` ref names a recorded desk use review,
judged again by `engine.use_policy.evaluate_use`; layer now `semantic_knowledge -> semantic_intake,
review_decisions, ontology, admission, use_policy, schemas, codec`); a non-permitted entry is
`withheld`. Retrieval re-checks every pinned ontology version (409 `ontology_version_not_current`),
refuses a concept that is not a type of its cited module (422 `concept_unknown`) and deduplicates.
Package members take one kind each (`MEMBER_KINDS`: `KnowledgeDefinition`, `KnowledgeRule`,
`PositiveExample`, `CounterExample`, `EvaluationRubric`), an artifact is declared once, manifest tags
are module types and a definition's own concept, conflicts compare `MEANING_MEMBERS`, overlays are scoped
refinements. Profiles: `BASIS_CLASSES` per basis, `evidence_both_ways`; `SourceProfiles(...,
references=)` resolves `REFERENCE_MEMBERS` through `ProfileReferences` (none in production,
D-SEM01B-7); an approval cites `claim_obligation(head_ref, claim_id)` for each required unresolved claim;
`current_use` gates profile reads (403, partial list). A review target may set `single_decision = True`
(the book refuses a second decision on that exact version under its lock). Texts with a NUL or lone
surrogate and non-JSON seam bodies are typed refusals. Tests: worlds carry `FixtureReferences` and
`FixtureUse` (`admit_pinned_references(references, tenant)` for a route tenant); new files
`test_retrieval_contrary_and_currency.py`, `test_package_member_rules.py`, `test_profile_guards.py`,
`tests/engine/workbench/semantic_knowledge/test_read_and_owner_guards.py`. Owed: D-SEM01B-6 (joins),
-7 (references), -8 (the shared 16 KiB body limit).

## 2026-12-24T14:48:01Z — SEM01B repair round 2: indexed counterexamples, exact use scopes, scoped profiles (ADR-180)

Read the SEM01B notes above with these changes (kept as written). A package is refused unless every
declared counterexample has a manifest entry with a concept tag (`counterexample_unindexed`) whose tags
include the concept of each package definition or overlay citing it in its E201 `counterexample_refs`
(`counterexample_concept_mismatch`); at retrieval one the re-read manifest does not index for a
searched concept it is about is in `RetrievalTrace.unindexed_contrary` and `contrary_complete` is
false. A manifest entry's `use_scope_ref` must be exactly `engine.semantic_knowledge.use_scope_ref(review)`
(version `USE_SCOPE_VERSION`, digest `engine.use_policy.body_sha256` of the review's recorded F1
`UseScope`); `DeskEntryUse` withholds any other ref `use_scope_not_exact`. The profile precondition
read is 403 once the view's use is withdrawn. A profile's `scope` lies within its cited view's
(`SCOPE_SUBSETS` subsets, `SCOPE_EQUALS` equal: `scope_beyond_view`) and its `workload_binding` is the
view's (`workload_binding_differs`). Tests: `FixtureEvidence.add(..., scope=, workload_binding=)` (the
pinned profile's by default); new file `tests/engine/semantic_knowledge/test_counterexample_and_use_scope_binding.py`.

## 2026-12-24T15:23:39Z — SEM03A engine.task_configuration and the SEM-C06 configuration owner (ADR-182)

`engine.task_configuration` (layer `task_configuration -> semantic_knowledge, admission, use_policy,
execution, schemas, codec`) owns task policies, model programs, prompts and model observations, in process
and tenant-private (D-SEM03A-1). No model is ever called:

- `TaskConfigurations(budgets, processor, references, packages)` records C202 `TaskPolicyVersion` and
  `ModelProgramVersion` versions and E201 `PromptVersion` versions (`create`/`revise` by kind; every
  revision a challenger version, a provider or model change `revised:substitution`). Policies and budgets
  go through the one `schema_validator()`; programs, receipts and prompts through closed decoders (tests
  check the C202 ones against `schema_registry().extend("TASK-CONFIGURATION-TEST-ORACLE", ...)`).
- Budgets are the kernel's dimensions: `kernel_ceiling(profile)` gives an `engine.execution.Usage` over
  every dimension (`KERNEL_OF`); never add a second budget ledger or adopt a root here (D-FUND06-5).
- A program's processor permission is `DeskProcessorAuthority(desk)`: its `processor_authority_ref` is
  exactly `processor_authority_ref(review)` of a desk use review of `process_external`, judged again by
  `evaluate_use`. Retrieval packages are SEM01B's `KnowledgePackages` versions by exact ref.
- `record_receipt(realm, observation, ...)` is the executor's (SEM03B's) seam for C202 `ModelCallReceipt`
  observations: pass the observables only; the server judges `change_status`/`revalidation_state`
  (`observe`) and a `required` revalidation disables that version for new policies.

The workbench owner is `engine.workbench.task_configuration` (purpose `task configuration`; `sem_c06_10`,
`11`, `15`, `16`, `20`, `21` via `with_handler`, reads `sem_c06_7`-`9`, `12`-`14`, `17`-`19`,
`22`-`24`; routes `routes.TASK_CONFIGURATION_ROUTES`; no authoring kind). `Runtime.task_configuration` is
`None` in the shipped runtime: typed 503. There is no panel (bundle budget, D-SEM03A-3): AC-UI is direct
HTTP only. Tests: `tests/engine/task_configuration/` (fixture `tasks`),
`tests/engine/workbench/task_configuration/` (fixture `task_routes`); support
`tests/support/task_configuration.py` (`task_world`, `TaskWorld`, `FixtureBudgets`, `FixtureReferences`,
`FixtureProcessor`, `TaskConfigurationProvider`, `task_grant`). No grant (F-018).

## 2026-12-24T16:28:55Z — SEM03A repair round 1: carried revalidation, provider-bound processors, expected heads (ADR-183)

Read the SEM03A note above with these changes (kept as written).

- `TaskConfigurations.revise(..., expected=)` is required: a policy's or program's exact C202 `ArtifactRef`
  of the head being revised (`None` for a prompt, whose `expected_previous` is its expected head). It is
  compared inside the lock (409 `<kind>_head_changed`). The workbench owner can pass only the head it reads
  at handler start (no admitted head reaches a handler): D-SEM03A-8. `TaskWorld.revise` passes the previewed
  head.
- `ProcessorAuthority.judge(realm, tenant_id, program, now)` takes the program body.
  `DeskProcessorAuthority(desk, task_purposes)` also needs the review's `processors` to name the program's
  `provider` and its `purpose` to be in `task_purposes`, which the operator declares and production does not
  yet have. Test it over the real desk (`contract_world(native_acts=("process_external",))`, purpose
  `tests.support.admission.PURPOSE`).
- A `required` receipt stays with the record. A new version is disabled too unless it answers every outstanding
  requiring receipt: the same provider, and `observe` of that receipt against it is
  `same_observable_identity`. A declared revision or fingerprint reported null is `unknown`/`required`.
- A receipt is never `observed_before_version`. One provider response per version is one receipt, and a
  replay returns it. Build observations with `TaskWorld.observation` (`observed_at` defaults to the world
  clock; route tests pass the mount's time).
- `program_problems` judges a program's prompt, retrieval packages and cited refs at recording, at every
  `availability`, in `policy_omissions` and when a policy cites it (409 `model_program_dependency_stale`).
  Policy citations are judged at every read.
- Decimals are stored and hashed exact (`documents.exact_number`: `JsonNumber`/`Decimal` as given, a float as
  its own value). The owner serves the equal float, or refuses 503 `exact_number_unservable`.
  `TaskWorld.create` copies through `json`, so call the library directly to pass a `Decimal`.
- The `ResourceState` availability is `unavailable` for an expired policy or a disabled program, and
  `partial` for any other omission or unknown authority.
- A model view lists its own version's receipts. The model page stops before
  `engine.workbench.task_configuration.owner.PAGE_BYTES` and names item truncations. A prompt page's cursor
  always names its last item.
- `engine/task_configuration/budget.py` is a permitted kernel importer, named by file in
  `tests/engine/execution/test_disabled_kernel.py`, which pins its four names.
- New tests: `tests/engine/task_configuration/test_revalidation_carried_to_challengers.py`,
  `test_expected_heads_and_races.py`, `test_dependency_currentness.py`,
  `test_exact_numbers_and_instants.py`, and
  `tests/engine/workbench/task_configuration/test_resource_states_and_pages.py`.

## 2026-12-24T17:54:10Z — SEM03A repair round 2: revalidation by declared identity, withheld list items (ADR-184)

Read the SEM03A notes above with these changes (kept as written).

- There is no record-wide answered set. A requiring receipt disables every version of the record whose declared
  identity it contradicts, whether recorded before or after it. "Contradicts" means not observed from that
  version's provider, or judged by `observe` anything but `same_observable_identity`. The block lasts until a
  receipt observed later matches that identity. Receipts are taken in `observed_at` order. A revert to a
  contradicted identity stays disabled, and a later matching receipt releases every version declaring it.
- A list page (`sem_c06_7`/`12`/`17`/`22`) withholds a record holding an exact decimal that no JSON float
  equals. It names the record as `exact_number_unservable:<record id>` (`partial`) and pages past it.
  Withheld records do not count toward `limit`. The record's item and model reads stay 503.

## 2026-12-24T18:13:33Z — SEM02A engine.semantic_rules and the SEM-C05 owner (ADR-185)

`engine.semantic_rules` (layer `semantic_rules -> schemas, codec`) is the one in-process registry of C202
typed semantic rules, transform rules and pinned operator registry versions (`SemanticRules`, per tenant;
D-SEM02A-1). Nothing in it compiles, activates or executes an operator, rule or transform. Each create
records one immutable version under a server identity (`scoped_id` from the command; `seal`: the C202
`ArtifactRef` plus its `logical-artifact/1` digest; the client's `artifact` is replaced). `SemanticRule`
and `OperatorRegistryVersion` are decoded by the one `schema_validator()`; `TransformRule` by the closed
`decode_transform` (tests check it against `schema_registry().extend("SEMANTIC-RULES-TEST-ORACLE", ...)`;
never extend the production registry). Operators are the closed 23 of `OPERATORS` (IR, condition and
emission; no SQL, Python, shell or network), each once per version; `model_extract`/`model_classify` are
never deterministic and all others always are; contract and implementation must be reviewed. A transform's
`operator_contract_ref` must be exactly a recorded registry entry's contract for its operator in the same
tenant, and its config the operator's own variant. A condition is bounded (`MAX_EXPRESSION_DEPTH` 32,
`MAX_EXPRESSION_NODES` 1024) and the `$source_record` handle never feeds a deriving operator. Every
reference resolves exactly (kind, id, version, digest and, when carried, schema version; never a latest
fallback): this owner's kinds in the registry itself, everything else through the `PinnedArtifacts` seam
(fixture `tests.support.semantic_rules.FixtureArtifacts`; none in production, D-SEM02A-2); `currentness`
re-judges citations at every read. The workbench owner is `engine.workbench.semantic_rules` (purpose
`semantic rules`; the three `e201_semantic_*_post` creates via `with_handler` (catalog mutations with
`collection_admission`, not authoring kinds), the three item reads; routes `routes.SEMANTIC_RULES_ROUTES`;
`Runtime.semantic_rules` is `None` in the shipped runtime: typed 503). No panel is mounted (179 gzip bytes
needed, 6 left; D-SEM02A-3). The JSON form of an exact decimal is the shared
`engine.workbench.resources.servable` (SEM03A's private copy removed). Tests: `tests/engine/semantic_rules/`
(fixture `rules`), `tests/engine/workbench/semantic_rules/` (fixture `rule_routes`); support
`tests/support/semantic_rules.py` (`rules_world`, `FixtureArtifacts`, `registry_body`, `transform_body`,
`rule_body`, `condition`, `SemanticRulesProvider`). Transport: a 23-operator registry version is 20,137 bytes
and exceeds the 16 KiB body limit (D-SEM02A-5). No grant (F-018).

## 2026-12-24T20:53:07Z — SEM02A repair round 1: re-judged binding, structural selectors, servable numbers (ADR-186)

Read the SEM02A note above with these changes (kept as written). A transform's operator binding is judged at
create and at every read: its `operator_contract_ref` must be reviewed and at least one registry version binding
it must itself be current (`operator_registration_stale` at create; `cited_stale:<registry id>` at read). A
record citing a stale record of this owner is refused `cited_stale`. `Currentness` gains `disabled` (a third
field, default `False`): such a record reads `unavailable` with the reasons in `omissions`. Selectors are parsed
by `engine.semantic_rules.parse_selector` (`Selector`, `require_selector`; `[alias ":"] ("$source_record" |
JSON pointer)`, else `selector_malformed`) in expression reads, key transform components, extent endpoints and
evidence selectors; the handle never reaches a key or extent (`source_handle_derived`) or an evidence cell
(`source_handle_not_allowed`). `require_plain` runs before every decoder (`value_shared`, `value_cyclic`,
`value_not_plain`, `value_too_deep`); every number has at most `MAX_NUMBER_DIGITS` (64) digits
(`number_too_long`) and a non-integer must be its float's shortest form (`number_not_servable`), so a served
document re-hashes to its digest. A measure rule and an uncertainty rule are pinned artifacts only. A lookup node
states its codebook's `unknown_behavior`; every date format reaches the declared precision. New tests:
`tests/engine/semantic_rules/test_{operator_binding_currentness,selector_grammar,recorded_numbers,
library_input_shapes,grammar_agreement}.py`, `tests/engine/workbench/semantic_rules/
test_binding_and_served_numbers_routes.py` (route helper `RulesRouteWorld.raw_command`).

## 2026-12-25T04:44:17Z — SEM02A repair round 2: bounded citation depth (ADR-187)

A record of `engine.semantic_rules` has a citation depth fixed at create: 1 when it cites no record of this owner,
else one more than the deepest record it cites (a transform counts its binding registry versions, so it is 2
deep). A record deeper than `MAX_CITATION_DEPTH` (32) is refused `citation_too_deep` (422 at the SEM-C05 owner)
at the citing pointer, before anything it cites is re-judged, and nothing is recorded; every read re-judges at most
32 records. Read it with `SemanticRules.citation_depth(realm, record)`. New tests:
`tests/engine/semantic_rules/test_citation_depth.py`,
`tests/engine/workbench/semantic_rules/test_citation_depth_routes.py`.

## 2026-12-25T05:24:21Z — SEM01C engine.semantic_proposals and the SEM-C04/join/SEM-C12 owner (ADR-188)

`engine.semantic_proposals` (layer `semantic_proposals -> semantic_knowledge, semantic_rules, review_decisions,
ontology, schemas, codec`) owns mapping proposals (`MappingProposals`), joinability proposals
(`JoinabilityProposals`), approved join contracts (`JoinContracts.record`, library only: E201 has no create
route) and ontology extension drafts (`OntologyExtensions`), in process and tenant-private (D-SEM01C-1). Nothing
executes a mapping or a join. C202 bodies decode through the rule owner's `engine.semantic_rules.decode_c202`;
expressions are walked by `value_citations`/`value_selectors` and judged by `SemanticRules.judge_citations`
(never a second judge); profiles and views resolve through their owners; every other citation is compared by exact
identity through the `ProposalReferences` seam, emission rules through `EmissionRules` (neither connected;
D-SEM01C-2). A broad or approximate edge never emits its narrower target; an unmapped relation has a null target
and abstains; an extension draft is never a mapping target. A proposed join refuses unknown cardinality or time and
missing key authority; a contract reviews schema admissibility only (`pair_truth_not_reviewed`); `judge_pair` is
the pure per-pair guard (null keys, ambiguity, fan-out, unknown time, key authority, endpoint type). Extension
adjudication is one decision in the one review book through `ExtensionTarget` (approve local/shared, request
changes needs_evidence, reject reject or `out_of_horizon`); only `register_candidate` (platform scope, no route)
hands a shared candidate to `OntologyRegistry` as a draft. Review kinds `MappingProposal` and
`JoinabilityProposal` register `MappingReviewTarget`/`JoinReviewTarget` on the shared `sem_review_decisions_create`
handler. `ProposalProfileReferences` answers a profile's mapping and joinability refs. The workbench owner is
`engine.workbench.semantic_proposals` (purpose `semantic proposals`; `sem_c04_4`-`7`,
`e201_semantic_join_proposals_post`, `sem_c12_4`-`6` via `with_handler`; `OntologyExtensionDraft` via `with_kind`
for its read; eight reads; routes `routes.SEMANTIC_PROPOSALS_ROUTES`; `sem_c04_7` answers 503
`join_diagnostics_unavailable` after its guards, D-SEM01C-3; `Runtime.semantic_proposals` is `None` in the shipped
runtime: typed 503). No panel (+247 gzip bytes measured, 6 left; D-SEM01C-5); six mapping edges exceed 16 KiB
(D-SEM01C-6). No grant (F-018). Tests: `tests/engine/semantic_proposals/` (fixture `proposals`),
`tests/engine/workbench/semantic_proposals/` (fixture `proposal_routes`), `tests/engine/semantic_rules/
test_shared_expression_helpers.py`; support `tests/support/semantic_proposals.py` (`proposals_world`,
`ProposalsWorld`, `FixtureReferences`, `FixtureEmissions`, `ProposalsProvider`).

## 2026-12-25T07:08:04Z — SEM01C repair round 1: emission identity, current use, reviewed contracts (ADR-189)

Read the SEM01C note above with these changes (kept as written). A predicate's identity is its id: a broad or
approximate edge never emits its target in any version (`narrower_target_emitted`, also by
`emit_native_relation`) and emits only a predicate the references seam vouches native at the member
`native_predicate_ref`, never an ontology kind (`emitted_predicate_not_native`). One source is never both
mapped and unmapped or related to one target two ways (`relation_contradicted`); unmapped selectors are parsed
(`checks.selector_key`; a bare field name is a final token) and compared by overlap. `Resolver` takes
`ontology=` (the one `OntologyRegistry`): ontology refs, ontology targets, extension dependencies and nearest refs
must be active versions. Cited rules are current (`cited_stale`) and cited profiles their head
(`profile_superseded`) at create, review and contract binding; each store's `current_use` re-judges a record and
the owner calls it at every item, history and authored read (403 with the reason, 503 unknown) and omits it from
lists (`partial`, `use_not_current`). A contract binds exactly its approving review (one contract per approval,
409 `approval_already_contracted`), key pairs ending in the proposal's components, sides that are the source
profiles, and the owners' statements through the seam members `key_authority`, `grain`, `relation_endpoints`;
without a temporal rule its extent rule has mode `unknown`. Join scopes lie within the source views; namespace
evidence supports a `key`/`namespace` claim. `judge_pair` refuses unequal keys, time words outside
`TEMPORAL_COMPATIBLE`, counts below one and unknown cardinalities. `register_candidate` registers under the
extension's author (409 `extension_authors_not_single`, D-SEM01C-8); a shared type equal to a served one is
`duplicates_served_type`; `ProposalProfileReferences` resolves only `proposed`/`reviewed` heads; `sem_c12_6`
with another kind is 422 `target_wrong_kind`. Test worlds: `FixtureReferences.add_native`,
`contract_statements`, `namespace_claim` (`tests/support/semantic_proposals.py`). New tests:
`tests/engine/semantic_proposals/test_emission_identity_and_coherence.py`, `test_current_use.py`,
`test_profile_references.py`, `tests/engine/workbench/semantic_proposals/test_read_currentness.py`.

## 2026-12-25T07:54:59Z — SEM01C repair round 2: profile meaning lineage, judged commands (ADR-190)

Read the SEM01C notes above with these changes (kept as written). A cited profile version is current while no
later version changes its meaning (`profile_meaning`: its body without `PROFILE_LISTING_MEMBERS`, i.e.
`artifact`, `review_state`, `review_decision_ref` and the listed proposal refs), not while it is the head:
SEM01B's same-content reviewed snapshot and a version that only lists proposals never supersede it
(`profile_superseded` only for a meaning change). Its review is the latest decision on its meaning lineage
(`meaning_lineage`, `lineage_decision`; `Resolver.profile_reviewed`): `reject` withdraws it
(`profile_withdrawn`), only `reviewed` approves. `ProposalProfileReferences` resolves a proposal ref only
for a servable `proposed`/`reviewed` head (its `current_use`; unknown control raises SEM01B's
`unavailable`). `target_head` and the library item acts (mapping propose, revise, join diagnostics; extension
revise, decide) judge current use as reads do (403/503). Mapping and join `current_use` run the record's full
`check`. Contradiction is judged only where edge scopes overlap (`scopes_disjoint`: a listed member non-empty
on both sides with no common item). Contract sides follow the grain profile, else the proposal's source order
(left first, right last); a key selector reads exactly `/fields/<component>` (`joins.component_tokens`). Test
support: `revise_profile`, `change_profile_meaning` (build a superseded profile with it, never by a same-content
revision), `snapshot_profile`, `decide_profile` (`tests/support/semantic_proposals.py`). New tests:
`tests/engine/semantic_proposals/test_profile_lineage.py`, `test_edge_scope_coherence.py`.

## 2026-12-25T08:39:34Z — SEM01C repair round 3: repairable withheld records, re-judged contract statements (ADR-192)

Read the SEM01C round-2 note with these changes (kept as written). A withheld head refuses only the acts that rely
on it: `propose`, `join_diagnostics` and an extension approval (403 with the reason). A revision
(`MappingProposals.revise`, `OntologyExtensions.revise`) is the repair and is refused only by its new body's
own check; an extension `reject` or `request_changes` is recorded on a withheld draft. Both run the head's
`current_use` under `engine.semantic_proposals.unless_withheld` (a `forbidden` judgement passes; unknown
control is still 503). `target_head` serves the head and its ETag for `sem_c04_5`, `sem_c12_5` and
`sem_c12_6` (the precondition cannot see the decision; the library refuses an approval) and keeps the full
judgement for `sem_c04_6`/`7`. `JoinContracts.current_use` re-judges the contract's seam statements (key
authority, endpoints, grains) through `_statements`, the function its recording uses (403 with the reason, 503
unknown).

## 2026-12-25T07:43:51Z — DATA02C engine.canonical_content: the content subtype (ADR-191)

`engine.canonical_content` (layer `canonical_content -> canonical_commits, execution, schemas, codec`;
library, Django-free, no route, panel or grant) is the sole `ContentManifest` subtype validator: decode
content and allocation documents only through its `documents` (`decode_manifest`, `decode_partition`,
`decode_dependencies`, `decode_allocation`, `decode_allocation_partition`; `PartitionContent` and D201
`EffectAllocationManifest`/`AllocationPartition` are compositions over registered definitions, so the
registry stays at 180), assemble with `assemble(manifest, resolve, ContentLimits())` (every partition
verified in order, bounds before work, an overflow `content_deferred_oversize`), and register semantic
owners with `ContentHandlers().with_handler(h)` (one `ContentHandler` per D202 category returning a
`Judgement` of exactly its keys and owning-scope owners). A category with items and no handler refuses
(`semantic_handler_missing`); none is registered in the shipped runtime (D-DATA02C-2). Install with
`install_validator(SubtypeValidators(), ContentValidator(ref, handlers))`. Stage content only with
`stage_content(conn, scope, body, job_id=, fence=, context=, producer_ref=, retention_ref=,
recorded_at=)`; inspection is `inspect_content(conn, ref, tenant_id=)` / `inspect_staged(conn, ref,
scopes=)` (internal; DATA02E owns the operational surface, D-DATA02C-3). Kernel changes: an installed
validator may define `apply(conn, change, acceptance)`, called in TX-A's savepoint after its writes and
before `then`; a phase that ends the caller's transaction makes the outcome `CommitOutcomeUnknown`
(reconcile by resubmitting), one that rolls back to the savepoint and returns is `subtype_phase_escaped`;
`store_artifact(..., schema=)` and `ARTIFACT_KIND_PRODUCERS` reserve each derived kind to its producer
(`artifact_kind_owned`). Tests: `tests/engine/canonical_content/` (fixture `content_world`),
`tests/engine/canonical_commits/test_subtype_phase_integrity_pg.py`; support
`tests/support/canonical_content.py` (`d202_example`, `oracle` (the extended-registry test oracle),
`RuleOwners`, `content_validator`, `two_partitions`, `with_manifest`).

## 2026-12-25T10:11:57Z — DATA02C repair round 1: resolved references, phase integrity, sealed producers (ADR-193)

Read the DATA02C note above with these changes (kept as written). Every closure, support and plan
reference in a content union must resolve (`engine.canonical_content.references`: in the union, or the
exact artifact accepted in a readable scope by the base cut, `accepted_in_base`), else `closure_unknown`
/ `reference_unresolved`; a native reference needs the owner's seam `ContentValidator(...,
native_references=)` (none exists: `reference_resolver_unavailable`, D-DATA02C-5). A partition entry's
`dependency_manifest_ref` must be the manifest's; an already accepted partition is `partition_accepted`
before any handler. The kernel owns the one allocation reading (`engine.canonical_commits.allocations`,
`read_allocation`, `plain_copy`; bounded by a validator's `allocation_bounds`) and hands it to the
validator as `PendingChange.allocation`. A phase that ends the transaction (COMMIT or ROLLBACK, then
return, error, close or a new transaction) is `CommitOutcomeUnknown`; validate, apply and then may not
change the kernel's rows of any scope (`KERNEL_TABLES`, per-transaction counters; `subtype_kernel_write`;
`track_counts` off is `phase_integrity_unavailable`). A test whose phase stands for a concurrent writer
calls `tests.support.canonical_commits.kernel_writes_unguarded(monkeypatch)`. Content identities are
`<scope>/<name>` of the staging scope (`staging_identity_scope`); re-staging the identical body returns its
ref. Reserved artifact kinds are stored only with the owner's `ProducerSeal` (`producer_seal(name)`,
minted once in `engine.canonical_commits.artifacts`, `engine.canonical_content.staging` and
`engine.native_handles.registration`); a string producer never stores one. New tests:
`tests/engine/canonical_content/test_reference_union.py`, `test_reference_resolution_pg.py`,
`tests/engine/canonical_commits/test_producer_seals.py`.

## 2026-12-25T11:55:27Z — DATA02C repair round 2: complete kernel write guard, closure-held seals (ADR-194)

Read the round-1 note above with these changes (kept as written). The kernel write guard is
`engine.canonical_commits.phase_guard` (`KERNEL_TABLES` now also lists `engine_p2.schema_revision` and
`artifact_head`; `kernel_writes(conn)` returns `(table, inserted, updated, deleted, exclusively_locked)`).
One baseline is read at the kernel's first statement after dispatch (before any validator code runs),
checked again right before the kernel's own writes and replaced only after them; every phase (validate,
apply, then) is checked when it returns. A phase may write kernel rows only through the
kernel's path: `store_artifact` in one of the change's owning scopes (else `phase_write_scope`) and the
new `engine.canonical_commits.accept_artifact(conn, ref)`, which binds an artifact stored in an owning
scope to that scope's assigned commit, only in `apply`/`then` (`acceptance_phase_required`,
`artifact_unavailable`). Any other insert, update, delete, TRUNCATE or DDL of a kernel table, a phase
leaving the transaction unusable (`subtype_phase_escaped`) or a nested acceptance on the same connection is
refused; a kernel table already exclusively locked is `phase_integrity_unavailable`. The content
validator's `apply` binds partitions with `accept_artifact`. `kernel_writes_unguarded` patches
`phase_guard._require_unwritten`. Seals: `producer_seal` and its registry live in closures; an owner
keeps its seal only inside the function that stores with it (`stage_content`,
`registration._store_attachment`, `artifacts._store_kernel_record`); no module attribute holds a seal
(`artifacts.SEAL`, `_MINTED`, `staging._SEAL`, `registration._SEAL` are gone; a guard among trusted
owners, not against reflection). `plain_copy` refuses a cyclic or shared container with the caller's code.

## 2026-12-25T13:46:30Z — DATA02C repair round 3: the guard's threat model, definitions, deferred triggers (ADR-197)

Read the DATA02C notes above with these changes (kept as written). The phase guard is a fail-closed
detector among cooperating owners, not a sandbox (ADR-197 §1): a phase that commits inside itself, a
second connection from `conn.info`, a thread writing after the last check and deliberate reflection are
residuals; database containment is D-DATA02C-6 (F-018). Read "TRUNCATE or DDL ... is refused" as: a kernel
table locked in any mode but `phase_guard.ROW_LOCK_MODES`, or any change of the kernel tables' definition
fingerprint (`kernel_definitions`: children, triggers and their functions, rules, policies, indexes), is
`subtype_kernel_write`; already so at the baseline, or with a child table, is
`phase_integrity_unavailable` (commit DDL before an acceptance). Before `accept_change` returns,
deferred triggers are fired and checked in a rolled-back savepoint (`Guard.settle_deferred`).
`SubtypeValidators.dispatch` returns `Dispatched(validator, identity)`; the identity is copied once at
`with_validator`. `phase_guard.guarding(conn, scopes, *, validator=, validator_type=)` yields a closure
`Guard`; `active_phase(conn)` (`phase_guard.active`) returns an immutable `PhaseView`; the one
counting call (`phase_guard.counter()`, issued once) lives in the closure of `store_artifact` and
`accept_artifact`. `accept_artifact` refuses a replay (`acceptance_phase_required`) and anything not
produced for the dispatched validator (`acceptance_producer`): a reserved kind needs the validator type
its producer bound with `bind_producer_validator(seal, type)` (content binds `ContentValidator`); a held
binding at the same commit is returned, at another `artifact_accepted`. `registration._store_attachment`
writes only inside the native registration's own phase. `seal_artifact`/`store_artifact` refuse a
non-tree record `artifact_shape`; `plain_copy` bounds depth while walking.

## 2026-12-25T15:34:48Z — DATA02C repair round 4: deferred failures refuse, declared kernel hooks (ADR-200)

Read the round-3 note above with these changes (kept as written). A deferred check that fails when
`Guard.settle_deferred` fires the deferred triggers refuses the acceptance: `commit_refused` with the error as
its cause, for any SQLSTATE but a serialization failure or deadlock (`phase_guard.RETRIED`, retried by
`commit_change`); a kernel write made before it is still `subtype_kernel_write`. A caller of `accept_change`
in its own transaction must satisfy its own deferred checks first. A kernel table with a non-internal trigger
or a rule other than `phase_guard.INSTALLED_HOOKS` (the packaged `KERNEL_TRIGGERS`, enabled, pinned by
`tests/engine/canonical_commits/test_kernel_hooks.py`) is `phase_integrity_unavailable` at the baseline: a
migration that adds one to a kernel table updates `KERNEL_TRIGGERS` and needs an ADR. The guard's SQL names
everything in `pg_catalog` (operators as functions); keep it so. `registration._store_attachment` stores only
inside the registration's own `then` (`registration._writing`). A supplied `Dispatched` is re-copied.

## 2026-12-25T11:26:27Z — RES01A engine.interpreter, the pure typed operator and interpreted-program runtime (ADR-195)

`engine.interpreter` (layer `interpreter -> semantic_rules, schemas, codec`) is the one pure runtime of the
D202 value algebra and validated C202 IR. `Interpreter(rules, registry_ref, pinned, budget)` binds an
expression (`bind`: the one schema validator, the rule owner's `value_citations`/`judge_citations`, every
operator bound by the exact registry version, every transform and condition rule read current through the
`RuleSource` seam, whose implementation is `RecordedRules(SemanticRules, realm, tenant_id)`) and evaluates it
over an `ExecutionFrame` (`admitted_record`/`execution_frame`: cells checked as C201 `F2_NativeCell`,
native numbers exact `int`/`JsonNumber`, the subject binding as C202 `NativeSubjectBinding`). Results are the
five D202 states (`value_result` renders; `value_result_problems` is the semantic check: a schema pass is not
a semantic pass). Conditions are Kleene with error; `case` abstains on unknown or error and runs neither
branch. `decode_condition_parameters`/`evaluate_condition_parameters` own the D202 condition artifact.
`run_program(programs, rules, pinned, budget, ...)` runs a compiled program through `CompiledPrograms`; the
shipped `NO_COMPILED_PROGRAMS` is `unavailable` until SEM02B (D-RES01A-1). Every table is passed in
`PinnedInputs` (TZif bytes via `zone_rules`, `interpreter_unicode_tables()`, CRSs, pipelines): never the host
zone database, locale or clock. Never add a second registry, compiler, selector parser or validator; nothing
imports it in production and nothing is mounted (D-RES01A-3). Tests: `tests/engine/interpreter/` (fixture
`interpreter_world`); support `tests/support/interpreter.py` (`interpreter_world`, `pinned_inputs`,
`fixture_tzif`, `cell`, `frame`, `read`, `literal`, `compose_key`, `validated`).

## 2026-12-25T12:34:20Z — RES01A repair round 1: sealed bindings, one budget per run, typed outcomes (ADR-196)

Read the RES01A note above with these changes (kept as written). A `BoundExpression` is sealed to the
`Interpreter` that bound it: never construct, copy, pickle or hand one to another interpreter
(`invalid expression_not_bound_here`); `evaluate`/`holds` re-judge its registry, transforms, condition
rules and citations as bind does (`stale`/`unavailable`). One `Interpreter` is one run: its
`StepBudget.max_nodes` spans every bind, `bind_condition`, `evaluate` and `holds` (`Interpreter.steps`),
binding asks for cancellation, binds each distinct condition rule once and refuses compositions deeper than
`vocabulary.MAX_COMPOSED_DEPTH` (128) or 32 citations (`exhausted`). Program literals are checked at bind
(64 digits; floats only when exact). `admitted_record(..., schema_ref=)` states the record's D201 schema
VersionRef: a `ConditionParameters` selector reads only a record admitted under its `input_schema_ref`.
`ProgramValue` gains `relation`, `target_predicate_ref`, `emits_target` (SEM01C's relation sets are
mirrored in `engine.interpreter.vocabulary` and held equal by a test). `collapse` never trims. A test that
reproduces a runaway fault (exponential binding, deep recursion, huge inputs) takes
`@tests.support.bounded_process.bounded(seconds=, max_rss_mib=)`: it runs in a child pytest killed past a
memory or time bound. Program-test helpers `journey_program`, `program_frames`, `run_journey_program` are in
`tests/support/interpreter.py`.

## 2026-12-25T14:15:45Z — RES01A repair round 2: a charged, ordered re-judge, hostile structures, bounded children (ADR-198)

Read the RES01A notes above with these changes (kept as written). A binding keeps the judgments it rests on as
ordered `engine.interpreter.Authority` acts; a `RuleSource` must implement `rejudge(acts, charge)` (replay in
order, report how many records and citations each act judged). `RecordedRules` replays through one
`engine.semantic_rules.CurrentnessWalk` per call (`SemanticRules.currentness_walk(realm, tenant_id=)`), so each
record is judged once. The replay is charged to the run's budget, except the registry act. The one digit counter is
`engine.semantic_rules.number_digits` (the runtime's `plain_digits` is gone). Caller structures pass
`engine.interpreter.frame.require_tree` before any copy. A cycle or more than 128 nested containers is
`invalid`: `expression_not_json`, `reference_not_json`, `program_not_json`, `condition_parameters_invalid`
or the frame's `*_invalid` codes. A non-JSON host literal (a `Decimal`) is `literal_type_unsupported`.
`parse_decimal` ignores the ambient decimal context. Joins count fan-out across key groups and follow
`multiple_matches` (`join_subject_repeated` is gone). `Interpreter` refuses attribute assignment.
`@bounded` children load `tests.support.bounded_child` (parent-death pipe, own memory and deadline watchdog),
fail closed when `ps` cannot measure, and pass only on exactly one passed test. Harness seam:
`bounded_process.Guards`, `run_bounded(..., guards=)`. A fixed-offset zone for tests:
`tests.support.interpreter.fixed_tzif(offset_seconds)`.

## 2026-12-25T16:52:36Z — RES01A repair round 3: structure bound, one join pair, harness sweep (ADR-202)

`engine.interpreter.frame.require_tree` also refuses a value that would copy to more than `MAX_TREE_NODES`
(2^20) nodes, judging each shared container once. `AdmittedRecord` and `ExecutionFrame` check themselves on
construction (new refusal `frame_record_not_admitted`); the factories only construct. `join_frame` reports each
`(left, right)` pair once. Pinned pipelines run under `geometry.PIPELINE_PRECISION` digits (`decimals.exact_context`,
formerly `_exact`). `engine.semantic_rules.CurrentnessWalk` gains `spent`: after a raise the walk answers nothing more.
`tests.support.bounded_process` sweeps every descendant and the child's group before reaping (`waitid(WNOWAIT)`);
new names `DEATH_SIGNAL` (catchable `SIGUSR2` on Linux), `CHANNELS`, `STOP_CHANNELS`, `PS_SECONDS`, `Listed`,
`process_table`, `descendants`, `kill_quietly`, and `Guards.stop_channels`. A bounded test must not rely on a
descendant outliving its child.

## 2026-12-25T19:07:47Z — RES01A repair round 4: exact descendant cleanup (ADR-205)

Read the RES01A round-3 note above with these changes (kept as written). `tests.support.bounded_process` no longer
claims to leave no descendant: its docstring lists exactly what it kills and what it can miss. On Linux the bounded
child is a child subreaper; the child stops and kills its listed descendants when pytest ends in it
(`pytest_unconfigure`) and at every stop; the parent's sweep stops the child's group before it lists. New names:
`STOP_ROUNDS`, `stop_descendants(roots)` (stop, list again until stable; returns what it stopped and whether `ps`
answered) and `Guards.record_descendants` (a harness seam). The private seam `_ps_listing` returns
`(listing, ps_pid)`. `engine.interpreter.frame.require_tree` reads a container's members (`_members`) once;
`deduplicate_witnesses` keeps apart a witness value `require_tree` refuses. Test support `edge_fold_tzif()` builds a
zone folded on 9999-12-31.

## 2026-12-25T17:15:57Z — SEM02B engine.semantic_programs and the SEM-C05 program owner (ADR-203)

`engine.semantic_programs` (layer `semantic_programs -> semantic_proposals, interpreter, semantic_rules, schemas,
codec`) is the one closed IR compiler and IR registry (in process, D-SEM02B-1). The modules are:
- `EmissionRuleRegistry` (C202 `EmissionRule` versions; `rule()` is the mapping owner's `EmissionRules` seam:
  build `MappingProposals(..., emissions=registry)`);
- `DependencyManifests.pin` (closed, acyclic, each `(kind, id)` once, no program/compile/activation entry);
- `walk_closure`/`draft_closure` (`closure`);
- `Compiler.prepare` (`compiler`);
- `SemanticPrograms` (`programs`).

`SemanticPrograms.compile(realm, request, *, tenant_id, actor, command_id)` records an immutable
`interpreted_ir_v1` `SemanticProgram` and its passed `CompileRecord`, never an activation. A refused compile
records nothing (D-SEM02B-4).

`SemanticPrograms` is the interpreter's `CompiledPrograms` seam: pass it to `run_program`. It answers the
exact program only after re-running the compile judgment (stale or unavailable otherwise).

What a compile checks and reads:
- Every reached reference must be an exact manifest entry stated in its parent entry's `requires`.
- Bodies are read through their owners. Leaves go through the review book, the ontology resolver or the rule
  owner's `PinnedArtifacts`.
- IR is bound by the one `Interpreter`, never a second evaluator.
- A compiler identity's targets come from the `CompilerTargets` seam (D-SEM02B-2).
- Manifests and emission rules have no route (D-SEM02B-3).

The workbench owner is `engine.workbench.semantic_programs` (purpose `semantic programs`):
- `sem_c05_6` is installed via `with_handler`, with the path proposal's precondition head. The path id must
  equal `proposal_ref.id`.
- The reads are `sem_c05_1/2/3`.
- The routes are `routes.SEMANTIC_PROGRAMS_ROUTES`.
- `Runtime.semantic_programs` is `None` in the shipped runtime, so every route is a typed 503.
- There is no panel (D-SEM02B-5).

Tests are in `tests/engine/semantic_programs/` (fixtures `programs` and `full_programs`) and
`tests/engine/workbench/semantic_programs/` (fixture `program_routes`). Support is
`tests/support/semantic_programs.py` (`programs_world`, `ProgramsWorld`, `FixtureTargets`,
`ProgramsProvider`, `programs_grant`).

The interpreter's boundary test now names the compiler's two importer modules. No grant (F-018).

## 2026-12-25T18:11:57Z — SEM02B repair round 1: withheld uses, owner-read task inputs, complete manifests (ADR-204)

Read the SEM02B note (ADR-203) with these changes. A proposal use its owner withholds is `forbidden`:
a compile answers 403, `ProgramState.withheld` names the code, the item and history reads are 403, the
list omits it with `use_not_current`; unknown authority on the item and history is 503. The layer is now
`semantic_programs -> semantic_proposals, interpreter, semantic_rules, task_configuration, schemas, codec`:
task policies, model programs and budget profiles are read exactly through
`engine.task_configuration.TaskConfigurations` (`Compiler(..., configurations)`), and the compiler's
budget profile must be read (`budget_profile_unread`). `emission_rule_refs` are the EmissionRule entries an
edge cites and `model_program_refs` those the closure reaches; uncited ones are ignored. The manifest states
every cited ArtifactRef, D202 VersionRef (drafted with `schema_version` "1") and C201 Ref (exactly) in
`requires`; leaves state none; `role`/`schema_def` name the entry's kind (`KIND_ROLES`). One
`CurrentnessWalk` serves a compile (`RecordedRules(..., walk=)`, `EmissionRuleRegistry.check(..., walk=)`,
`Compiler.rule_body(..., walk)`); the list pages before it judges; `PROGRAMS_PER_TENANT` bounds a tenant.
The CompileRequest is validated first (422 `compile_request_shape` at `/input/...`). Test worlds:
`ProgramsWorld.model_program()`, `budget_ref`, `configurations`, `budgets`, `task_references`,
`processor`; `draft` no longer adds every emission rule. New tests:
`tests/engine/semantic_programs/test_owner_judgments.py`. Owed: D-SEM02B-7 (readings).

## 2026-12-25T19:05:11Z — SEM02B repair round 2: owner-first withheld records, declared emission rules (ADR-206)

Read the SEM02B notes (ADR-203, ADR-204) with these changes. The proposal owner's `current_use` is asked
before any superseded or not-compilable check, so a withheld record is 403 on every program read. Every
manifest `EmissionRule` is the program's again (`declared_emissions`; `compile_roots(request, target,
emissions, contracts)`); a rule no edge cites must pass the SEM01C owner method
`MappingProposals.program_emission` (native value, narrowing, native predicate, slot roles) or the
compile is refused `invalid`. `ProgramsWorld.draft` declares every recorded emission rule by default
(`emissions=[]` for none). Prompts are read through `TaskConfigurations` and judged by the new SEM03A
`prompt_problems`; knowledge packages are read through their owner and their C202 citations are
manifest entries. `_OwnerReader.leaf` only records: call `judge_leaves()` after a walk. The new
`RefusalKind` `misconfigured` (`budget_profile_unread`) is 503 `dependency_unavailable`.

## 2026-12-25T21:30:47Z — SEM02B repair round 3: owner-first drafts, unmapped selectors, misconfigured reads (ADR-207)

Read the SEM02B notes (ADR-203, ADR-204, ADR-206) with these changes. `Compiler.draft_manifest` asks
SEM01C `current_use` before the walk (a withheld record is `forbidden`). The SEM01C method is now
`MappingProposals.program_emission(realm, tenant_id, ref, proposal, at)` (the recorded proposal body,
was `edges`): a program-level rule reading a selector the proposal lists unmapped is refused
`selector_mapped_and_unmapped`; its direct tests are `tests/engine/semantic_proposals/test_program_emission.py`.
`ProgramState.misconfigured` names a server-side misconfiguration: the item and history answer 503
`dependency_unavailable` (the compile's code) and the list omits it with `dependency_unavailable`.

## 2026-12-25T23:59:03Z — DATA00J2 engine.synthetic.native_starting_state, the D203 native starting state (ADR-209)

`engine.synthetic.native_starting_state` (synthetic realm; production never imports it; layer `synthetic ->
native_handles, canonical_commits, semantic_intake, schemas, codec, checkout`) owns the twelve native members of
the SHA-256-pinned `docs/design/engine-phase2/D203-execution-journey.json` (`OWNED_SELECTORS`: `/evidence_class`,
`/codec`, source document and registry, native observations, accepted batch, native handles, bindings, parent
packet, consumer receipt, policy authority, locators). `/artifacts` and `/imports` are DATA00J1's and the other ten
DATA00J3's (`OTHER_PRODUCER_SELECTORS`): never read or replace them. `build_native_starting_state()` returns a
`NativeStartingState`: `passed` only for the sealed build of the pinned bytes with exactly `schema_validator()`;
`selection(selector)` copies; `oracle_problems(selector, candidate)` is the exact typed original;
`selection_problems(selected)` runs every check over a caller's selection (`selector -> stdlib body`): the one
validator (`SCHEMA_ASSIGNMENTS`; the packet is the registered C201 `SemanticPacket`, `NativeBatchReady` is
unregistered), the owners (`engine.native_handles.decode_plan`/`handle_body`/`subject_binding`, now exported with
`SEED_MEMBERS`; `engine.semantic_intake.decode_packet`, kind `native_batch_ready`) and `checks.CHECKS` (digests under
the fixture codec, references, joins, clocks, recorded policy bindings) plus the workload-binding files. Pinned
oracles: `UNRESOLVED_IN_SOURCE` (two bodiless native-continuity evidence refs) and `OTHER_PRODUCER_OBSERVATIONS`
(two correction observations cited by locators). Static only: no registration, acceptance, admission or current
authority (D-DATA00J2-1 for DATA00J3/PROOF04; readings D-DATA00J2-2). Tests: `tests/engine/synthetic/native_starting_state/`
(fixtures `native_state`, `owned_selection`; mutation helpers `put`/`drop`/`swap`/`edit`/`combined`/`resealed` in its
`support.py`; every static check has a sole-reporter case in `test_decisive_checks.py`).

## 2026-12-26T00:51:01Z — DATA00J2 repair round 1: intake conflicts, exact seal, bounded checks (ADR-210)

Read the DATA00J2 note above with these changes (kept as written). Correction: DATA00J3 owns the other
**eight** members (besides the two shared ones), not ten. The packet now also goes through the semantic-intake
owner's static consumption rules (`owners.intake_problems`: `SemanticIntake.packet_refusal`, new, and
`admission`/`batch_binding` over seams answering only with owned members). The committed journey breaks them
(admission and batch locators; behind them the stream kind), so `SOURCE_CONFLICTS` pins the three reports
(D-DATA00J2-3, the operator's): a state carries them in `source_conflicts` and passes only with exactly those, and
the receipt's `accepted` is not vouched for. `selection_problems` reports any other refusal, or a pinned one no
longer holding. Never edit the journey or its pins to clear them. Handles' derive bindings are judged by the
registration's own rule, `engine.native_handles.use_binding` (now public; `_binding` calls it). The seal binds
every field `passed` reads and an exact private copy of the bodies (member order, types, list not tuple).
`selection_problems` never raises: members are bounded (`MAX_MEMBER_DEPTH` 127, `MAX_MEMBER_VALUES` 100,000), every
leg runs in the `checks.UNEVALUABLE` wrapper, and workload files are read only by `read_checkout_file` (relative,
inside the root, a regular file, non-blocking, at most 16 MiB). Instants are strict RFC 3339 `...Z`; the oracle
refuses a `JsonNumber` for the original's int. New check `join:packet_bindings`. Every condition has its own case
in `tests/engine/synthetic/native_starting_state/test_condition_coverage.py` (exact check, pointer and detail):
add one with any new condition. Other new tests: `test_intake_owner.py`, `test_bounds_and_inputs.py`; support
adds `reported` and `reverse_members`. Importing the package loads control, policy, admission and execution
through its owners; nothing in it calls them.

## 2026-12-26T17:03:10Z — DATA00J2 repair round 2: type-exact seal, journey-spelling relations (ADR-211)

Read the DATA00J2 notes above with these changes (kept as written). Correction to the round-1 note's "the three
reports": the three pinned `SOURCE_CONFLICTS` are the admission refusal (`admission_locator_mismatch`), the
batch refusal (`batch_locator_mismatch`) and the receipt's `accepted`; the stream kind stands behind the batch
refusal and is not pinned. The seal is type-exact for numbers: a `JsonNumber` where the sealed copy holds an
`int` fails `passed`. `checks.ADMISSION_LOCATOR` and `checks.HANDLE_BATCH_LOCATOR` are the journey's own
spellings, kept as relations among the members (the value-free pin cannot see a further change); they belong to
D-DATA00J2-3's change set and fire when the journey is corrected (ADR-211 §2). Never re-spell them to pass a test.

## 2026-12-26T17:39:45Z — ADMIN02 operator work and access surfaces: the grant book, bulk, the duty register, filters (ADR-212, ADR-213, ADR-214)

ADMIN02 is partial: the durable identity store is continuation 3 (D-ADMIN02-1). Landed so far:
- `engine.security.AuthorityGrants` (`engine/security/grants.py`) is the root security owner's scoped-grant book.
  It is not a second identity authority. A grant is one principal, tenant, realm and purpose with exact operations
  and their catalog permissions (`permission_of`). It needs independent recorded approval, the issuer's step-up and
  the subject's current `IdentityStore.membership_generation`. There is at most one active grant per subject and
  purpose (never unioned), no roles, and a final revocation. It is in process (D-ADMIN02-2), and only a command
  provider applies it (fixture only, D-ADMIN02-8).
- `Invocation.security` (ADR-213) is the minted context `submit` authenticated. Only the bulk owner (per-member
  `scope_for`, passed on to each member's handler) and the access owner (step-up proof) read it. Any other reader
  needs its own ADR. `require_budget_root`, `Guard` and `Scope` are public in `engine.workbench.commands`.
- `engine.workbench.bulk.BulkOwner` (purpose `operations bulk`; `e201_bulk_1/2`, read `e201_bulk_3`; routes
  `routes.BULK_ROUTES`). A plan has at most 100 members, each with a server-recomputed `membership_digest`. Only an
  explicit `selection:<digest>` manifest is accepted (D-ADMIN02-4). Every member is rechecked at its own act and
  dispatched to its one installed handler as `<plan>:<index>`. Outcomes are
  `succeeded`/`accepted`/`blocked`/`failed`/`skipped`/`outcome_unknown`. An owner's `cancelled` is `accepted`
  (D-ADMIN02-9).
- `engine.workbench.access.AccessOwner` (purpose `access administration`; `e201_access_4/5`, reads
  `e201_access_1/2/3/6`; routes `routes.ACCESS_ROUTES`). Approvals come through the `Approvals` seam, with none in
  production (503 `approvals_unavailable`, D-ADMIN02-6).
- The duty register (`engine.workbench.access.duties.DUTIES`) holds the 28 H5 duties, pinned to the H5 and E201
  bytes by `test_duty_register.py` (never edit the pins). Each duty's work comes from `JobsOwner.duty_work` (new;
  SQL helper `work_items.duty_heads`). Without a work source every duty is `unknown`; the later customer-service
  duties stay `restricted`.
- `engine.workbench.filters.FiltersOwner` (purpose `catalog filters`; `e201_filters_create`, read
  `e201_filters_read`; routes `routes.FILTER_ROUTES`) stores closed `FilterDraft`s. The first is `first-filter`.
  Drafts are immutable and never evaluated (no SQL).
- `Runtime.bulk`, `.access` and `.filters` are `None` in the shipped runtime, so every route is a typed 503. There
  is no panel (F-054, D-ADMIN02-5) and no grant (F-018, D-ADMIN02-7).
- Tests: `tests/engine/workbench/operator_surfaces/` (fixtures in its conftest; `SurfaceWorld` in its
  `support.py`), `tests/engine/security/test_authority_grants.py`,
  `tests/engine/security/identity/test_membership_generation.py`, and the PostgreSQL
  `tests/engine/workbench/jobs/test_operator_surfaces_pg.py` and `test_duty_work_pg.py`. Support
  `tests/support/operator_surfaces.py` holds `SurfaceProvider` and `RealOwnersProvider`.
- The durable identity store follows ADR-214: `engine/database/`, a public store seam, the same
  `IdentityAuthority` API.

## 2026-12-28T16:56:08Z — ADMIN02 continuations 3-4: grants re-check the membership generation; the durable identity records (ADR-215)

- `engine.security.AuthorityGrants(permission_of, membership_generation=...)` takes the identity store's
  reader (`IdentityAuthority.membership_generation`) and asks it again at every use (`in_force`): a grant issued
  under an older membership generation is out of force (G1). Compromise recovery keeps the membership revision,
  so a grant comes back after it (D-ADMIN02-12, operator).
- `IdentityAuthority(..., store=...)` takes an `engine.security.IdentityRecords` backend (default
  `IN_PROCESS_RECORDS`). The J1 backend is `engine.database.identity_records.IdentityRecordStore(conn,
  policy_binding_id=, retention_disposition_id=, nested=)`, acting as the validated writer. Each outermost hold of
  the store lock is one act: its tenant, principal, membership, credential metadata, mailbox verification and
  recovery-request records are written in one transaction (compare-and-set on the current rows); a refusal
  restores the act and is 503 `identity_store_unavailable`; an unknown commit outcome fails the authority closed.
  Checks re-read the stored rows. Verifiers, hashes, sessions, challenges and rate windows stay in process (no J1
  home, D-FUND03-2). `RateWindow` is bounded (`RATE_KEYS_MAX`). Nothing is wired into the workbench
  (D-ADMIN02-10); no grant ships (D-ADMIN02-7).
- Tests: build identity authorities with `tests.support.identity_store.new_authority` so they follow the
  `identity_backend` fixture (the identity and authorization suites run on both backends, with a teardown mirror
  check). A test that plants or tampers with in-process rows outside an act takes `@in_process_only`. Durable-only
  cases are `tests/engine/security/identity/durable/` (fixtures `identity_store_db`, `committed_identity_db`).

## 2026-12-28T18:14:22Z — ADMIN02 repair round 1: bulk outcomes kept, exact grants, a fail-safe rate window (ADR-216)

Read the ADMIN02 notes above with these changes. They are kept as written, and ADR-216 wins where they differ.

- **Bulk** (`engine.workbench.bulk`):
  - A member's whole check, guard and dispatch run inside `BulkOwner._member`, which never raises.
  - `execute` re-reads the head under its claim (412 `plan_head_changed`) and appends the version reached in a
    `finally`.
  - Members bypass the namespace ledger (no receipt; D-ADMIN02-3). Their identity is `<plan>:<index>`, then
    `<plan>:<index>:<n>` (`member_identity`, `PlanVersion.attempts`). A recorded dispatch is never resent under
    one identity.
  - A member owner's typed refusal adds no work. A refusal outside the closed codes is typed, never a `KeyError`.
  - A never-run member reads `skipped`. `cancelled` is `succeeded` only for `CANCEL_OPERATIONS`. An all-failed
    plan is `partial`.
- **Invocation.security** is `None` unless the owner registers with `with_handler(..., reads_security=True)`.
  Only the bulk and access owners do. A new reader must be added to `tests/architecture/test_invocation_security_readers.py`.
- **Grants** (`engine.security.AuthorityGrants(permission_of, *, purpose_of, membership_generation)`):
  - `issue(..., issuer_operations=, approvals=)` takes `Approval` records that bind subject, tenant, realm,
    purpose and exact operations. Each one backs one grant.
  - The operations must be of the purpose and held by the issuer.
  - Expiry is at most `GRANT_SECONDS_MAX` (90 days).
  - A closed tenant ends a grant. A grant opens exactly its operations (`GrantVersion.opens`).
- **Access owner:** `AccessOwner(..., service=mount.commands)`. The `Approvals` seam answers
  `approval(realm, tenant, ref)`. An identity outage on issue is 503 `current_authority_unknown` and keeps the key.
- **`RateWindow`:** each key keeps at most `limit` hits. At the key cap the least recently hit key is evicted, and
  an untracked key is never throttled.
- **Database errors:** `IdentityRecordsConfigurationError` and `IdentityChangeTypeError` (ADR-080). A nested
  identity act restores the caller's `app.tenant_id`.
- **Tests:** `tests/engine/workbench/operator_surfaces/test_bulk_member_outcomes.py` (`FixtureMembers.calls`,
  `steady`, `answers`, `securities`) and `test_access_grant_bindings.py` (`FixtureApprovals` records
  `Approval`s).

## 2026-12-28T19:20:51Z — ADMIN02 repair round 2: an approval's own identity (ADR-217)

Read the round-1 grants bullet with this change. `engine.security.Approval` has a first field, `approval_id`: the
source's identifier of the approval itself. The grant book consumes and de-duplicates approvals by
`(realm, tenant, approval_id)`, never by the form of the reference. An `Approvals` source answers the same
`approval_id` for every reference form that resolves to one approval (D-ADMIN02-6). The 90-day
`GRANT_SECONDS_MAX` is a reading taken from G3's default API-key lifetime; the operator confirms it
(D-ADMIN02-14). A duty row's `required_handler_operation_ids` comes only from the duty's work items; the
duty-to-handler source is D-ADMIN02-15.

## 2026-12-28T20:25:57Z — OPS04 the policy-registry journal schema (B71, ADR-219)

Setup step 6 is `engine.database.policy_registry.install_policy_registry(conn, binding)` (after row
security; pinned SQL `sql/policy_registry.sql`, pinned definition with the writer normalized; verify
with `require_policy_registry`, which composes `require_row_security`). Its one table
`policy_registry.registry_write` is the append-only journal of every `PolicyRegistry` write
(`engine.use_policy.RegistryFact`, nine kinds in `FACT_KINDS`), with forced row security (writer-only
tenantless SELECT/INSERT) and a trigger refusing UPDATE/DELETE/TRUNCATE for every role. Every write
applies its fact through `PolicyRegistry._apply`, the one state transition replay also uses; rebuild
with `PolicyRegistry.load(appointments, store=)` and catch up with `refresh()`; a registry behind the
journal is refused ("refresh the registry from the store"). `UNSTORED_WRITES` is empty. The use-policy
suite's postgres run rebuilds every registry at teardown (`tests.support.policy_store.rebuild_problems`);
a test that plants private registry state is marked `planted_registry_state`. Tests grant the writer
USAGE on `policy_registry` and SELECT, INSERT on the journal only in throwaway databases (F-018). Tests:
`tests/engine/database/policy_registry/`, `tests/engine/use_policy/durable/test_registry_journal*.py`.

## 2026-12-28T21:03:35Z — OPS04 continuation: engine.release and the ARCH-C17/C18 owner (ADR-220, ADR-221)

`engine.release` (layer `release -> control, codec`; Django-free, in process, fixture layer) owns runtime
qualification and release control. Never add a second matrix, guard or repair ledger.
- `evidence`: `design`/`fixture`/`staging`/`live`/`human`; only the exact class satisfies a check and design never
  passes. This package produces `fixture` only.
- `compatibility`: `build_matrix(...)` over `CANDIDATES` (historical pins are candidates), `locked_packages(lock
  bytes)`, `observe_runtime`/`observe_installed`/`observe_database(conn)`/`observe_roles(conn, names)`;
  `require_verified(matrix, components, evidence_class=)`; PostgreSQL is the only canonical plane
  (`require_canonical_authority`). Gunicorn and the MFA library are not locked: `candidate_only`.
- `records`: closed G4 decoders (`RecordError(pointer, code)`) and `proposal_digest` (G4's own JSON
  serialization; codec-guard ALLOWLIST entry). `guard.check_release(decision, phase, now, registries, current)`
  returns every reason; unknown denies. `repair.RepairLedger` runs the nine G4 steps (appointed owners,
  evidence, kept failing results, no self-admission or agent authority, rollback or forward repair after a
  denied post-deploy check). `operational.OperationalBook`, `licenses.LicenseInventory` and
  `check_public_artifact` (the shipped `NO_PUBLICATION` refuses every public artifact).
The ARCH-C17/C18 owner is `engine.workbench.qualification.QualificationOwner` (purpose `operations
qualification`; `arch_c17_4`/`arch_c18_6` via `with_handler`; eight reads; seams `CaseResults` and
`OperationalSources`; routes `routes.QUALIFICATION_ROUTES`, view `views/qualification.py`). `Runtime.qualification`
is `None` in the shipped runtime (typed 503). `engine.workbench.inventory.metric_observation` is the one closed G5
metric check. No panel (F-054): AC-UI is direct HTTP. Tests `tests/engine/release/`,
`tests/engine/workbench/qualification/` (fixtures `qualification`, `unconnected`); support
`tests/support/qualification.py`. No grant (F-018). Owed: D-OPS04-2…D-OPS04-9.

## 2026-12-28T22:18:07Z — OPS04 repair round 1 (ADR-222)

Read the two OPS04 notes above with these changes (kept as written). Release: `RepairLedger` binds the
authorized decision by `engine.release.decision_digest` (only state and deployed digest may differ),
spends proposal digests and decision IDs ledger-wide, keeps a failing result per artifact (a pass needs a
new artifact version), requires strictly increasing aware step times, refuses the author on regression,
replay and impact (`self_review`), takes the authorization from the decision's `release_owner_id` with
`deployer_id=` (only that deployer observes the deploy), and checks rollback against current control and
`Current.schema_compatibility_ref` (new, default `None`); an unplanned recovery is recorded, then
raises. `check_release` needs three distinct principals for the two approvals and the release owner.
Evidence: only `design`/`fixture` are minted (`evidence.require_mintable`; `staging`/`live`/`human` are
refused until D-OPS04-11). Compatibility redacts every secret-like configuration value (`REDACTED`,
`secret_reason`) and `observe_roles` reports reachable privileged roles (`RoleObservation.reaches`).
`OperationalBook` withdraws a pass on any later failure and resolves an incident only on a canary after
detection and a review after it (`Incident.resolved_class`, `resolved_on`). `check_public_artifact`
matches held paths after `normalize_path`, checks `path_category` and the manifest (`manifest_digest`).
Policy registry: replay runs the live write rules with the loading registry's appointments
(`ReplayRefused`), so load with the appointments the history was written under; `writes_after`,
`journal_head`, `load` and `refresh` refuse a tenant context (`TenantContextRefused`); `snapshot()`
refreshes from `journal_head` first and answers `None` when it cannot (`require_fresh` raises
`StaleRegistry`). The journal trigger guards ordinary roles only: the owner and a superuser can bypass it
(the notes above saying "the superuser included" overstate; D-OPS04-13). ARCH-C17 records are per author
within the tenant for reads, history, list and the compare-and-set; any failing source is a typed 503 and
a NUL in a Ref is 400 `nul_character`. Tests: `tests/engine/release/test_repair_bindings.py`,
`test_record_controls.py`, `test_role_reach_pg.py`, `tests/engine/workbench/qualification/
test_owner_boundaries.py`; repair helpers (`Appointed`, `step`, `through_impact`, `authorized`) moved to
`tests/engine/release/support.py`. Owed: D-OPS04-10…13.

## 2026-12-29T01:27:26Z — OPS04 repair round 2 (ADR-223)

Read the three OPS04 notes above with these changes (kept as written). Policy registry: every store call,
reads included, runs under the registry lock (and `DatabaseRecordStore`'s own lock), so never call a
store from inside one of its callbacks. `PolicyRegistry.load(appointments, store=, appointment_history=)`
takes `((last_epoch, appointments), ...)`: each replayed row is judged by the appointments in force
through its epoch, later rows by `appointments` (the journal does not record them: D-OPS04-14).
`ReplayRefused` has `.fact`; `PolicyRegistry.unavailable_cause` says why `snapshot()` answered `None`
(`StaleRegistry` chains it). `journal_head`/`writes_after` raise `JournalReaderRefused` unless the
role is named by the journal's SELECT policy (the binding's writer) or is a superuser/BYPASSRLS role.
Release: a failing result binds its artifact digest for good (every later regression of it carries the
test, still failing). `CompatibilityMatrix` refuses an unmintable class and `require_verified` an
unminted matrix. `OperationalBook(clock)` stamps records and transitions; `detect(id, subject,
severity, actor)` and `advance(id, state, actor, *, evidence_class)` take no time; a record's `at`
after the clock is `time_in_future`; tests inject `tests.engine.release.support.BookClock`.
`path_category` returns `None` for an unknown extension (`category_unknown`) and reads every suffix.
Secret-like configuration adds `key_value_pair` and the names `pass`, `pwd`, `private`, `auth`,
`cookie`, `session`. ARCH-C17 capacity is per author (`RECORDS_PER_AUTHOR`). The suite's rebuild
comparison skips only a failed-closed registry and never refreshes it (`tests/support/policy_store.py`,
`journaled_world` there too). Owed: D-OPS04-14.

## 2026-12-29T02:20:14Z — OPS04 repair round 3 (ADR-224)

Read the OPS04 notes above with these changes (kept as written). Secret-like configuration names are
matched by exact token (`engine.release.compatibility.name_tokens`, `SECRET_TOKENS`; `session` and
`oauth` are not secret tokens), and values add quoted pair keys, `flag` (`--name value`; `-p x` only in
a `PASSWORD_CONTEXT`) and `oracle_credential`; the module docstring states the rules. `RepairLedger`
regressions take `manifest=` (the test IDs whose `regression_manifest_digest` is the proposal's
`test_manifest_digest`; every listed test runs, nothing outside counts); a failing test ID binds every
later regression of its repair and of its `base_release_digest`. Release tests' `step` defaults the
manifest to `MANIFEST` (`TESTS`); two-test cases use `MANIFEST2`/`TESTS2`. `PolicyRegistry.load`
refuses an `appointment_history` entry past the journal head, and a registry loaded with one refuses
later rows (`appointment_history_not_covering`) until reloaded. `OperationalBook.advance` is one
critical section.

## 2026-12-28T23:02:15Z — EVAL01A engine.evaluation_design and the E201-EVAL owner (ADR-225)

`engine.evaluation_design` (layer `evaluation_design -> codec`; in process, tenant-private,
D-EVAL01A-1) is the one evaluation design registry: `EvaluationDesigns(authorities, evidence)` over two
required seams it never owns, `ReviewerAuthorities` (actual current appointments: `freezer`, `labeler`,
`adjudicator`; H103, none in production, never inferred) and `EvidenceAccess` (D-EVAL01A-2); an unknown
answer refuses. It decodes the eleven closed E201 bodies (`decode_*`; tests check them against the one
validator over a registry extended with the E201 closure, `tests/engine/evaluation_design/support.py`
`oracle()`), records the six authored kinds (`expected_previous` compare-and-set), metric policies (a null
gating threshold keeps a `draft` and refuses every freeze citing it; nothing defaults), split policies
(server-derived assignment, partition and contamination refs; a failed check is kept), rubrics, frame drafts,
their freeze (`freezing.freeze_frame`: every opportunity in the denominator, exclusions with reasons, disjoint
dependence groups, strata `inconclusive` below minimum; an immutable `frozen` version, never re-frozen),
labels (a frozen included opportunity, its frozen rubric, a permitted basis, readable evidence; supersession
keeps history; only `independent_native`/`independent_human` count as independent) and adjudications (an
appointed adjudicator who labeled none of the set, a real disagreement). The workbench owner is
`engine.workbench.evaluation_design` (purpose `evaluation design`; seven handlers via `with_handler`, the
six kinds via `with_kind` with a real author under their own permission; eight reads: workloads
`e201_eval_1`-`3` are frames as `StatusDocument`s, the frame and label reads serve the bare bodies; routes
`routes.EVALUATION_DESIGN_ROUTES`; `Runtime.evaluation_design` is `None` in the shipped runtime: typed 503;
no panel, F-054, D-EVAL01A-3). A transport number must be exactly a binary float (use 0.5, never 0.95, in HTTP
fixtures). Tests: `tests/engine/evaluation_design/` (fixture `world`), `tests/engine/workbench/evaluation_design/`
(fixture `design_routes`: the author, four members of the author's tenant and another tenant); support
`tests/support/evaluation_design.py` (`design_world`, `DesignWorld`, `FixtureAuthorities`, `FixtureEvidence`,
`evaluation_grant`, `EvaluationDesignProvider`, the body builders). No grant (F-018).

## 2026-12-29T01:22:37Z — EVAL01A repair round 1: independent freezer per input, the frozen corpus over HTTP, protected labels (ADR-226)

Read the EVAL01A note above with these changes (kept as written). `EvaluationDesigns.freeze` refuses a
freezer who authored any version (up to the cited one) of any input: `independent_freezer_required:<input>`
(the five frame members, `rubric`, `metric_policy` and its three policy refs; the draft itself keeps
`independent_freezer_required`). Every evidence item of the manifest must be readable by the freezer. The
freeze refuses `rules_empty` (`all` over no rules), `denominator_undefined` (nothing included),
`dependence_unverifiable:<dimension>` (an unknown value too), `promotion_metric_undefined` and
`promotion_stratum_unknown`. A cell with no opportunity is `inconclusive`. The frozen record adds
`exclusion_rules`, `source_refs`, `evidence_refs`, `partition_refs`, `omitted_opportunity_refs`,
stratum `ref`s and `undefined` (nulls a readout or promotion needs: `confidence_undefined`,
`promotion_undefined`; D-EVAL01A-5). Label sets are keyed by the claim's complete typed identity
(`related_labels` spans every form). `label_readable` lets the labeler read a label, plus an appointed
independent adjudicator once labeling closed. Only appointed independent bases count. `command_reused` is
refused. Over HTTP, `e201_eval_1?filter_ref=<frame id>` lists the frame and then its frozen corpus
(`EvaluationOpportunity`, `EvaluationPartition` and `EvaluationStratum` `StatusDocument`s), and
`e201_eval_2/<opportunity ref id>` reads one. Any other reader of a label gets 404, and a NUL is 400
`nul_character`. Route tests read every cited ref over HTTP (`DesignRouteWorld.corpus`, `opportunity_ref`).
The fixture inclusion rule set holds `INCLUDE_RELATIONS`, and `DesignWorld.build(by={input: principal})`
names an input's author. Readings: D-EVAL01A-6.

## 2026-12-29T02:32:37Z — EVAL01A repair round 2: labelers and adjudicator separate in both orders (ADR-227)

Read the EVAL01A notes above with these changes (kept as written). Read a label's verdict only through
`EvaluationDesigns.read_label(realm, label_id, *, tenant_id, reader, now)`. It answers what `label_readable`
allows and records any reader but the labeler. A label is then refused (403) from a principal who adjudicated
any form of its claim on that opportunity (`labeler_adjudicated_claim`) or read a label of it as adjudicator
(`labeler_read_verdicts`). A labeler is still refused the set's adjudication. `e201_eval_1?filter_ref=` naming
no frame of the caller's tenant is 404. Labels are indexed by opportunity: use `labels_on` / `labels_in`,
never a scan of the tenant's labels.

## 2026-12-29T03:30:28Z — EVAL01A repair round 3: label refs only to their labeler (ADR-228)

Read the EVAL01A notes above with these changes (kept as written). The corpus and workload reads (`e201_eval_1`,
`e201_eval_2`) name a label's ref and its evidence omissions only to the label's own labeler. They never name
another's label, not even to an adjudicator who may read it. Their shape is the same before and after labeling
closes. A non-labeler gets a label's ref only through `read_label`: the label read, or the adjudication
precondition, whose `target_head` reads the label as the caller. That hand-over is recorded, so the caller never
labels the claim on that opportunity. A caller the read rules refuse gets the safe absent 404 there.
`EvaluationDesignOwner(..., clock=)` takes the shared service's clock (the route world passes `mount.now`). Never
serve a label digest to anyone else: it is the verdict under a dictionary. Tests:
`tests/engine/workbench/evaluation_design/test_label_ref_disclosure_routes.py` and
`tests/engine/evaluation_design/test_label_index_and_read_scope.py`.

## 2026-12-29T03:37:46Z — EVAL01B prospective study protocols (ADR-230)

`StudyProtocolV1` is a closed authoring kind of the one evaluation design registry
(`engine.evaluation_design`, `PROTOCOL_KIND`). It is recorded only through `EvaluationDesigns.author`
on the generic `e201_authoring_create` / `e201_authoring_read`, behind SP-AUTHOR (422 at the body
pointer): `study_documents.decode_study_protocol` (exact numbers, asserted date-times),
`study_methods.method_problems` (designs, weights = 1/pi exactly, roles, protected groups, estimators,
intervals with alpha = 1 − confidence, Bonferroni allocations, looks and stopping, exact-binomial power
recomputed by `tail_probability`, freeze order) and `study_frame.frame_problems` (rows exactly the frozen
frame's, partitions and groups the split's, strata the frame's). An undecided cap, count, end, seed or
resample count, or an exposed or unknown-exposure untouched row, keeps the protocol a `draft`
(`protocol_blockers`, named on read). Run, lock and readout owners call
`EvaluationDesigns.runnable_protocol` (404 inexact, 409 `protocol_blocked:<reason>`) or `study_protocol`.
Never re-check the body rules or default a null. Cited evidence must be readable by the author, and on
read each unreadable item is named (`evidence_inaccessible:<pointer>`), never dropped. The fixture's
non-binary decimals (0.1, 0.05, 0.95) cannot cross the shared transport (D-SEM03A-5): HTTP tests use
`tests.support.evaluation_design.http_protocol`, library tests use `fixture_protocol` (exact decimals),
and both are rebound to a frame frozen from `study_bodies()` (`DesignWorld.study()`,
`DesignRouteWorld.study()`). `binomial_protocol` is the exact-binomial variant. No panel (F-054,
D-EVAL01B-1); no grant (F-018).

## 2026-12-29T07:38:09Z — EVAL01B repair round 1: reliance at now, included rows, exact time (ADR-231)

Read the EVAL01B note above with these changes (kept as written). The signature is now
`EvaluationDesigns.runnable_protocol(realm, ref, *, tenant_id, now)`. Pass the server's admission time.
A superseded version is 409 `protocol_superseded`, and an expired one is 409 `protocol_expired`;
the blockers come after both. A protocol's rows are the frozen frame's **included** opportunities only.
An excluded one is refused `opportunity_excluded_by_frame`, and a frame with an unstratified included
opportunity is refused `frame_opportunity_unstratified`. `frozen_at` may not predate the frame's freeze
(`frozen_before_frame`). `study_documents.parse_instant` returns exact POSIX seconds (a `Fraction`, never
truncated); compare a `datetime` through `instant_of`. Every reference location of the schema is
classified once in `study_methods.REF_FIELDS`: a new evidence location goes there and into
`cited_evidence`. `EXACT_POWER_BITS` (2^17) is a total per body, checked first. Test worlds:
`DesignWorld.study(**overrides)` freezes the frame at `STUDY_FRAME_AT` (2026-01-01), before the
fixture's freeze. `DesignRouteWorld.study()` adds `frame_frozen_at`, and `s.rebind` then moves a body's
instants with `retime`. Tests: `test_study_protocol_reliance_and_frame_join.py`,
`test_study_protocol_inference_consistency.py` and `test_study_protocol_evidence_and_time.py`.

## 2026-12-29T08:15:51Z — PROOF01A engine.workload_profiles: NYC native occurrence profiles and type modules (ADR-234)

`engine.workload_profiles` (layer `workload_profiles -> ontology, codec, checkout`; Django-free, in process, no
writer) is the one reader of the pinned D203 first-workload members (`D203_CONTRACTS_SHA256`; `load_workload()`,
`workload_members()` deep copies): the five NYC profile plans (`decode_profile`, `profile_problems`,
`occurrence_type`, `required_bindings`), the type and predicate rows (`decode_registry`, `registry_problems`), the
H2/H3 module templates (`module_templates`, `template_problems`) and the PLUTO LandUse codebook (`decode_land_use`,
`LandUseCodebook.read_code`; no broader use mapping). Templates are not registrable as they stand: author them with
`author_module(template, AuthoringBindings(policies, dependencies))` (every synthetic policy/plan ref bound to a
caller-supplied owner ref, every non-own type to a versioned ref into a named dependency module; nothing
defaulted) and register through `OntologyRegistry` / the ONT-REG routes, the sole writer. `occurrence_identity(plan,
None)` is observation-local; only a `KeyQualification` of the plan's exact components with exact evidence refs is
source-scoped. `admission_outcome(owners, ...)` asks the `AdmissionOwners` seam for one exact receipt per
`ADMISSION_GUARDS` guard (current authority first) and never activates; `None` owners is
`unavailable:admission_owners_not_connected`. `source_link_problems` judges the `SourceRecordHandle` envelope by the
`HandleTypes` seam (never `check_proposal`). `engine.ontology.LITERAL_TYPES` gains `geometry` and `native` (never
canonical). The ONT-REG module state of a head with dependencies is readable again (ADR-234 §11). No seam is
connected, no panel (F-054), no grant (F-018). Tests: `tests/engine/workload_profiles/` (fixtures `workload`,
`members`, `nyc_modules`), `tests/engine/workbench/ontology_registry/test_nyc_type_modules.py`; support
`tests/support/workload_profiles.py` (`NycModules`, `bindings`, `b201_physical`, `FixtureOwners`, `profile_cases`).
Owed: D-PROOF01A-1…6.

## 2026-12-29T09:43:20Z — PROOF01A repair round 1: identity grain, B201 reuse, the module-family check (ADR-235)

Read the PROOF01A note above with these changes (kept as written). The layer is `workload_profiles -> ontology,
schemas, codec, checkout`. `engine.ontology.OntologyRegistry.register_family_check(family, module_ids, check)` is
the module-family seam (`ModuleFamilyCheck = (version, resolve) -> problems`, run by `create`/`revise` under the
registry lock after the signature checks pass; registers once, before any version of its modules; `family_of`).
Register the NYC check with `engine.workload_profiles.register_workload_checks(registry, b201=<exact B201
OntologyVersion ref>)` before registering NYC modules; ONT-REG create/revise then return 422 for any version that
is not the template under consistent bindings. Authoring is
`AuthoringBindings(policies, dependencies, clocks, b201)`:
- identity policies must be `IdentityPolicy/<the row's identity_scope_kind>` (`source_occurrence`);
- clocks are keyed by temporal role, never by a `time-` placeholder;
- evidence requirements carry their placeholder id;
- reused entity types (`Building`, `Parcel`) bind only to `b201`;
- an H2 source type binds only to the module declaring it.

`authored_problems(..., resolve)` also checks dependency types' grain and definition. Admission owners return
`AdmissionReceipt(guard, realm, tenant_id, profile_ref, receipt_ref)`; the profile is an exact
`SemanticMappingProfile`; `AdmissionOutcome.unchecked_steps` names the D203 steps not asked. `KeyQualification(components,
discriminator_selector, evidence={null, collision, multiplicity, reuse: ref}, profile_ref, resource_ref, epoch)`.
`source_link_problems(..., predicate_ref=, tenant_id=, handle_types=)` with `HandleTypes -> ResolvedHandle(type_id,
type_version, tenant_id)`; shapes are `schema:<keyword>`. `CodeReading` carries `status`, `source_namespace`,
`dictionary_version`. Test support: `bindings(template, b201, **deps)`, `fixture_clocks`, `NycModules(checked=)`.
Owed: D-PROOF01A-7…10.

## 2026-12-29T10:27:33Z — PROOF03A milestone protocols and the BR-PROOF guard (ADR-238)

`MilestoneProtocolV1` (effective O207 + O208) is a closed authoring kind of `engine.evaluation_design`:
- `decode_milestone_protocol` decodes it closed and exact;
- `EvaluationDesigns.author` runs MP-AUTHOR (each role's exact frozen frame, the metric policy and rubric frozen with it, an exact
  study over that frame and rubric, thresholds equal to the frozen entry, readable lineage evidence, outside references through
  the optional `CitedReferences` seam) and records it under its O207 ref, whose digest is the SHA-256 of the body's engine-cjson
  bytes;
- a null threshold, a role study that is not proposed or an unchecked outside reference keeps a named draft (`derived.pending`).

`milestone_inputs(realm, ref, tenant_id=, task_kind=<stored>, submitted_role=, now=)` answers a run's role inputs. The role comes
from the stored task kind only; the role's own pending items block it, other roles' never do.

The evaluation design owner installs the kind with `with_kind` and records it only when `Invocation.phase == "author"` (else 503
`milestone_phase_untrusted`). Its read names the pending items, `MILESTONE_DUTIES` and each later operation as an
`unsupported` action with its catalog owner.

A milestone-bound operation owner calls `engine.workbench.evaluation_design.MilestonePhases.admit(invocation,
stored_protocol_ref=, stored_task_kind=, submitted_role=)` inside its handler. The phase is only `Invocation.phase`, checked
against `engine.workbench.commands.proof_phases`. `run` and `descriptive_lock` need the `RoleChain` seam (PROOF03D);
`complete_claim` needs `CompleteReadiness` (PROOF03B). Each is 503 while absent. `read` names what is pending. Ordinary paths
and records with no stored protocol keep only their own gates.

Test support: `tests/support/milestone.py` (`milestone_world`, `protocol_body`, `FixtureReferences`); the oracle is
`tests.engine.evaluation_design.support.milestone_valid`; HTTP builders are `milestone_chains` and `http_milestone`.

Owed: D-PROOF03A-1…5.

## 2026-12-29T11:54:16Z — PROOF03A repair round 1: current state, no demotion, trusted read phase (ADR-239)

Read the PROOF03A note above with these changes (kept as written):
- `milestone_inputs(..., principal_id=, ...)` and `milestone_pending(realm, ref, tenant_id=, principal_id=, now=)` judge the
  protocol now: each role's cited study *version* (`study_superseded`/`study_expired`/`study_draft`), a role with no threshold
  row (`criteria_unadopted`), null thresholds, and `CitedReferences`/`EvidenceAccess` asked again (a read names a revoked or
  unknown answer; a run is blocked by a revoked one and 503 on an unknown one). `derived.pending` is the authoring record only.
- The library records a milestone protocol only under `operation_id="e201_authoring_create"` (else `milestone_operation_untrusted`).
- `MilestonePhases(designs, catalog, role_chain=)` has no readiness seam: a complete claim uses `Invocation.complete_readiness`,
  the provider's owner the shared submission checked (`None` on every other phase), and needs the exact current protocol first.
- With no stored association, a run or lock with a milestone task kind or a submitted role is 409 `milestone_protocol_required`
  (a read names it); an ordinary record keeps its own gates.
- A BR-PROOF read is a GET: `CommandRegistry.read_invocation(op, principal_id=, tenant_id=, realm=, purpose=, scope=, now=)`
  mints a `ReadInvocation` (phase from `proof_phases`; GETs only). Every `AuthoredReader` takes a fifth argument,
  `invocation: ReadInvocation`; the guard accepts `read` only on a `ReadInvocation`. The milestone authoring read goes through
  `EvaluationDesignOwner.milestones` (its omissions: current pending, `role_chain_unavailable`, then `MILESTONE_DUTIES`).

Test support: `milestone_world(fixture=True)` / `fixture_chains` / `fixture_milestone` (the whole O208 protocol, 21 thresholds);
`DesignWorld.study(metrics=)` / `build(metrics=)` replace a metric policy's entries.

## 2026-12-29T12:42:02Z — SEM03B engine.semantic_tasks and the SEM-C06/SEM-C13 task execution owner (ADR-242)

`engine.semantic_tasks` (layer `semantic_tasks -> semantic_intake, task_configuration, execution, control, schemas, codec`)
runs bounded semantic tasks, in process (D-SEM03B-1). There is no provider client: a model call goes only through the
`ModelGateway` seam, and nothing connects it. Test doubles answer it (no model, provider, paid or network call).
- `SemanticTasks(configurations, packets, jobs, *, gateway, procedures, tools)`:
  - `invoke` judges the exact current policy head, method, tools, scope, budget and deadline **before** `Packets.packet`
    reads the accepted packet (`IntakePackets` over `SemanticIntake`). It replaces the client's task id and effect
    fingerprint, then admits attempt 1 at the kernel before recording it. A refusal records nothing.
  - `cancel(expected=)` and `retry(expected=)` (only after `failed_transient`); `run_attempt`; the reads `task`, `tasks`
    and `reservation`.
  - Lifecycle names are G4 job states (`ready`, `running`, `succeeded`, `failed`, `cancelled`, `reconciliation_hold`).
- `Broker` meters every dimension from the frozen reservation:
  - a zero or missing cap dispatches nothing; an unknown charge bound is `price_unknown`; a bound above the cash left is
    `paid_dispatch_blocked`; a lost send or over-reservation usage is `outcome_unknown`;
  - it records every answered call with `TaskConfigurations.record_receipt` and stops on a required revalidation;
  - it never dispatches `submit_proposal`; packet sections are data envelopes.
- Outputs are one closed envelope of C202 drafts, each checked by `schema_validator()` and sealed server-side.
- `KernelTasks(connect, witness, scope_id, authority)` admits each attempt as a child job of the job owning the task's
  root ledger: G4 kind `normalize` (D-SEM03B-5), payload `semantic-task:<realm>/<tenant>/<task>`, and a job id scoped by
  the ledger. `SemanticTaskHandler` is its `JobHandler` for the one `JobWorker`; compose it by payload prefix.
- A recorded attempt yields the O207 `DraftProductionV1` (`TaskState.draft()`), built only from the stored invocation,
  result, trace and accounting (origin `trusted_semantic_task_owner`). No route takes a client draft.

The owner is `engine.workbench.semantic_tasks`:
- purpose `semantic tasks`; commands `sem_c06_4`, `sem_c06_6` (accepts the task's own exhausted root) and `sem_c13_5`,
  installed with `with_handler`; reads `sem_c06_1/2/3` and `sem_c13_1/2/3/6/7`; routes `routes.SEMANTIC_TASKS_ROUTES`;
- `sem_c06_4`/`sem_c06_2` call `MilestonePhases.admit` with association `None` (D-SEM03B-3), so a milestone task kind
  is 409 `milestone_protocol_required`;
- the task's root must be the admitted root; refusal codes are field errors;
- `Runtime.semantic_tasks` is `None` in the shipped runtime: typed 503. There is no panel (F-054, D-SEM03B-2) and no
  grant (F-018).

Tests:
- `tests/engine/semantic_tasks/` (fixture `world`; PostgreSQL `test_attempt_jobs_pg.py`, fixture `semantic_jobs`);
- `tests/engine/workbench/semantic_tasks/` (fixture `task_runs`);
- support `tests/support/semantic_tasks.py`: `semantic_task_world(tenant=, start=)`, `ScriptedGateway`,
  `FixtureProcedures`, `FixtureJobs`, `SemanticTasksProvider`, and the O207 oracle `o207_valid`.

## 2026-12-29T14:14:21Z — SEM03B repair round 1: held charges, packet-resolved support, G4 attempts (ADR-243)

Read the SEM03B note above with these changes (kept as written):

- **Unknown charges are held.** `Meter.hold(bound)` takes a call's whole bound from the cash left.
  An unknown spend is `outcome_unknown` (`charge_unknown`) and the task waits in
  `reconciliation_hold` with no result and no draft. A bound that is not a non-negative `int` is
  `price_invalid`. Negative or non-`int` tokens are `usage_unreported`.
- **Evidence resolves against the packet.** Support, contrary and join `namespace_evidence` resolve
  through `engine.semantic_tasks.resolve_evidence(item, packet, receipt_ref)`:
  - `capture_ref` must be one of the packet's `catalog_refs`/`extraction_refs`;
  - `representation_ref` its `projection_ref`/`schema_ref`;
  - `locator` one of its locator ids;
  - `current_use_ref` the accepted receipt (`documents.receipt_artifact`).

  The class is derived from the capture's source. An entry that does not resolve keeps
  `needs_evidence`. The owner sets each draft's `author_task_id` and `production_trace_refs`
  (`seal_outputs`). A draft that leaves its scope or claims a review or activation is
  `failed_contract`.
- **Fixtures.** Test evidence comes from `SemanticTaskWorld.evidence()`. `envelope(world, ...)`
  takes the world. `unverified_evidence()` is the old invented one.
- **States are G4's.** The `SemanticTasks` states are `ready`, `running`, `cancel_requested`,
  `retry_wait`, `succeeded`, `cancelled`, `dead_letter` and `reconciliation_hold`. The exports are
  `CANCEL_REQUESTED`, `RETRY_WAIT`, `DEAD_LETTER` and `TERMINAL`; `FAILED` is gone.
  `TaskState.results()`/`drafts()` keep every attempt's records, and retries append.
- **Attempt context.** `AttemptContext` needs `deadline`, `scope`, `receipt` and `receipt_ref`.
  Build it in tests with `attempt_context(world, ...)`. Each step checks cancel and then the
  deadline (the invocation's, capped by the profile's wall time).
- **Tools.** Only `ADAPTIVE` (`adaptive_proposal`) is offered tools. `submit_proposal` is refused
  at invoke (`sink_tool_not_brokered`).
- **Before the packet is read.** `TaskJobs.root_state(realm, tenant_id, budget_root_id)` is asked
  first (fixture `FixtureJobs.root`).
- **Lease key.** The lease key includes the root ledger.

New tests:
- `tests/engine/semantic_tasks/test_unknown_charges.py`;
- `test_trusted_support.py`;
- `test_attempt_exceptions_and_receipts.py`;
- `test_attempt_limits_and_discretion.py`.

Owed: D-SEM03B-7 (evidence the packet cannot resolve), D-SEM03B-8 (fixed-model evidence
assembly), D-SEM03B-9 (the SEM-C13 `{id}` reading).

## 2026-12-29T15:55:18Z — SEM03B repair round 2: kernel agreement, nested evidence, whole-item matching (ADR-244)

Read the two SEM03B notes above with these changes (kept as written):

- **The store follows the kernel job.** `SemanticTaskHandler` passes the worker's own heartbeat to
  `run_attempt(..., heartbeat=)`; the broker renews before every step, and a refusal
  (`engine.semantic_tasks.LeaseLost`) stops the attempt `outcome_unknown` (`lease_lost:<code>`). A
  known report is `staged` (task `running`) and recorded with its draft only once
  `TaskJobs.job_state(realm, tenant_id, job_id)` is `succeeded`, at the next read or control; any
  other final kernel state leaves the task in that state (or `reconciliation_hold`) with no result
  or draft. `FixtureJobs.kernel_state` (default `succeeded`) is the offline answer.
- **Every EvidenceRef is resolved.** Profile claims' and mapping edges' `support`/`contrary` too
  (`NESTED_EVIDENCE`), and their own `scope` must lie within the task's (`scope_within`).
  `resolve_evidence(item, packet, receipt_ref, role)` matches one item of
  `packet_evidence(packet, role)` as a whole: capture, its own representation (`schema_ref` for a
  schema capture, else `projection_ref`), a locator of the role (never the packet's opposed list),
  schema version, SHA-256 digest, the receipt in every member.
- **Fixtures.** `mapping_draft(scope, evidence)` and `profile_draft(world)` cite only packet
  evidence; `envelope(world)` uses them.
- **Recheck failures** are `failed_transient` (`recheck_error:<type>`). A lost admission offers
  `sem_c13_5` (`TaskState.admission_unknown`).
- **PostgreSQL tests** install the handler by payload prefix (`PayloadHandlers`) and use an
  `accept` root, which stays `ready`.

New tests: `tests/engine/semantic_tasks/test_kernel_agreement.py`, `test_nested_evidence.py`, and
four kernel-agreement tests in `test_attempt_jobs_pg.py`.

## 2026-12-29T16:07:15Z — EVAL02A engine.evaluation_runs and the SEM-C07 / E201-EVAL / C201-UI18 owner (ADR-246, ADR-247)

`engine.evaluation_runs` (layer `evaluation_runs -> evaluation_design, execution, control, codec`; the
kernel only in `stepping`) is the one registry of evaluation charters, runs and their trusted readouts:
`EvaluationRuns(designs, artifacts, observations, jobs)`, in process (D-EVAL02A-1). Charters bind an exact
frozen frame, its split and metric policy, current arms and oracle and, optionally, a study protocol and a
milestone binding. `admit_run` is SP-RUN (`runnable_protocol` at the server's now, one run per protocol,
evaluator neither the charter's nor the protocol's author, the charter's root admitted) and registers the
run as a kernel job **before** recording it. Truth is read only through
`EvaluationDesigns.resolved_truth(..., label_cutoff=)`; never read a verdict from a label body. Results
are produced only by the job handler: `stage` (inside the claimed attempt; `step` is the heartbeat),
`settle` (served only when `RunJobs.outcome` says the kernel committed exactly that attempt and
`result_ref`; cancelled or dead-lettered is `withheld`), `discard`; never add a path that serves a
result before the kernel's `finish`. The bridge is `engine/evaluation_runs/stepping.py` (`KernelRuns`,
`EvaluationRunHandler`; G4 kind `normalize`, payload `evaluation-run:`, composed through
`PayloadHandlers`; named in `test_disabled_kernel.py`). Under a protocol an output counts only with
`Observation.features_at` at or before `feature_cutoff`. The workbench owner is
`engine.workbench.evaluation_runs` (purpose `evaluation runs`; `sem_c07_4/11/12` and `c201_ui18_3` via
`with_handler`; ten reads, each settling first; MP-RUN through `MilestonePhases.admit`, the read through
`CommandRegistry.read_invocation`; `Runtime.evaluation_runs` is `None`: typed 503; no panel, F-054).
Tests: `tests/engine/evaluation_runs/` (fixture `world`; PostgreSQL `test_run_jobs_pg.py`, fixture
`evaluation_jobs`), `tests/engine/workbench/evaluation_runs/` (fixture `evaluation_routes`); support
`tests/support/evaluation_runs.py` (`run_world` retimes the library protocol to the world clock;
`RunWorld.stage`/`produce`, `FixtureJobs.commit`). No grant (F-018).

## 2026-12-29T16:55:38Z — EVAL02A repair round 1: exposure, usefulness, results, units (ADR-248)

Read the EVAL02A note above with these changes (kept as written). Outcome exposure has one writer,
`EvaluationDesigns.record_outcome_exposure(realm, frame_ref, ids, *, tenant_id, exposed_by, at)` (read
`outcome_exposure`); `EvaluationRuns.settle` calls it when it serves a run, and `runnable_protocol`
then refuses any protocol with that frame's opportunity as an untouched row
(`protocol_blocked:untouched_exposed`; `exposed_before=` for a reader re-judging an earlier run). A
pending run over the frame blocks another protocol's run (`untouched_outcomes_pending`); a withheld run
releases its protocol; `settle_pending` settles every admitted run. Never read `Observation.useful`:
usefulness is supported truth on an independent basis. A binding's `result` is `inconclusive` until a
threshold policy is adopted. The exact binomial counts distinct dependence groups. `ArmBinding` takes
`author_ids` (required); a labeler, adjudicator or arm author never evaluates. Every evaluation read
calls `EvaluationRuns.current_reliance`. Registry reads and acts return deep copies. A raising kernel
seam is 503 `kernel_unavailable`. Owed: D-EVAL02A-9 (accounting as MetricReadouts).

## 2026-12-29T17:33:35Z — EVAL02A repair round 2: the evaluator's own truth, a role study's own lock (ADR-249)

`EvaluationDesigns.resolved_truth(..., excluded_actors=)` sets aside every label any version of
which an excluded actor recorded and never lets one's adjudication decide (only such labels:
`truth_by_evaluator`); `EvaluationRuns` passes the run's evaluator at `stage` and in
`current_reliance`. `EvaluationDesigns.milestone_inputs(..., exposed_before=)` and
`MilestonePhases.admit(..., stored_run_admitted_at=)` (forwarded on `descriptive_lock` only): the
lock owner passes its bound run's admission instant so that run's own served outcomes never block
its lock; a run passes none. "Confirmed useful" = independently supported is an operator
ratification item (D-EVAL02A-7).

## 2026-12-29T23:12:00Z — EVAL03 engine.economics and the scenario/cost readout owner (ADR-250)

`engine.economics` (layer `economics -> codec`; Django-free, in process, D-EVAL03-1) is the one
arithmetic owner of all-in accounting, scenario branches and lifecycle/reuse decisions. It never
reserves, charges or authorizes spending (`engine.execution` stays the only spend record). Modules:
`documents` (`decode_economic_scenario`, `decode_cost_readout`, their owner rules; `EconomicsRefusal`
with kind invalid/conflict/absent/stale/forbidden), `scenarios` (`ScenarioBook`, `scenario_readout`,
`branch_table`: alternatives are separate versions and never add), `accounting` (`attempt_totals`,
`cash_report`, `convert_subtotals`, `work_hours`, `whole_cost`, `cost_per_correct_useful`: unknowns
and unverified denominators stay null with a reason), `growth` (sensitivities, `growth_readiness`
only under adopted caps) and `lifecycle` (`method_decision`, `reuse_orders`, `reuse_claim`,
`expansion_increment`). Never add a second cost arithmetic or invent a price, rate, conversion,
hours, valuation, cap or scenario value. The owner is `engine.workbench.economics` (purpose `cost
accounting`; `e201_economicscenario_propose` via `with_handler`, reads `e201_economicscenario_inspect`
and `e201_cost_inspect`; actual readouts only through the re-checked `ActualCostReadouts` seam,
D-EVAL03-2; routes `routes.ECONOMICS_ROUTES`; `Runtime.economics` is `None` in the shipped runtime:
typed 503; no panel, F-054, D-EVAL03-3; no grant, F-018). Tests: `tests/engine/economics/`,
`tests/engine/workbench/economics/` (fixture `economics_routes`; one command per instant, HTTP numbers
binary floats only); support `tests/support/economics.py` (SHA-256-pinned F201 and G6 oracles).

## 2026-12-29T23:57:12Z — EVAL03 repair round 1: exact numbers, counting once, the caller's word (ADR-251)

Read the EVAL03 note above with these changes (kept as written; its stamp 2026-12-29T23:12:00Z is a
rounded time, see DEFERRALS). Arithmetic in `engine.economics` is `Fraction` throughout, never a
`Decimal` context: read a library input with `documents.exact_value` (exact `int`/finite `Decimal`
only; floats and bools refused; non-negative unless `minimum=None`) and write a result with
`exact_decimal` (`None` when no finite decimal exists: report its reason, never zero) or
`decimal_of`; both refuse values outside `engine.codec.MAX_NUMERIC_TOKEN` (`number_out_of_range`).
References are decoded with `require_ref` (a full E201 Ref). API changes: `convert_subtotals(...,
at=)` (latest dated policy per pair); `ModelCost.subtotals` is basis → currency → amount
(`per_attempt_basis`); `noncash_valuation` returns `Valuation(value, reason)`; `PeakWeek` and
`ScenarioFigures` carry a `reason`/`founder_value_reason`; `ReuseStep` takes `source_id` after
`domain`; `BurdenFigure` takes `evidence_refs`; `CashReport.missing_categories`;
`AttemptTotals.unresolved_attempts`; `ScenarioBook.propose(admit=)` (the owner refuses an
unservable readout 422). Cash: one `entry_id` once, paid cash names its payment event, categories are
F201 `C_all`. The seam withholds a self-reported count (503 `denominator_unverified`); every owner
503 has its own detail (`owner.DETAILS`). Test builders `actual_body`/`receipted_line` are in
`tests/support/economics.py`.

## 2026-12-30T00:29:10Z — EVAL03 repair round 2: unverified wholes, declared volumes, remaining instruments (ADR-252)

Read the EVAL03 notes above with these changes (kept as written). The actual-readout seam withholds
`whole_cost_known: true` (503 `whole_cost_unverified`); a known whole needs lines. API changes:
`whole_cost(entries)` and `cost_per_correct_useful(entries, useful)` take `CashEntry` values and
derive their exclusions; a category is covered only by paid spend, or by one committed outflow of
exactly zero (`tests.support.economics.no_spend`, `whole_entries`, `cash_entry`). `CashEntry.entry_id`
is the invoice line; the key is line plus `payment_event_id`. `documents.volume_role` is gone: only
`attempted_task` and `semantic_tasks_month` are known all-attempt volumes, and what any other volume
counts is the caller's unchecked declaration. `require_ref` decodes a reference and never resolves it:
a result resting on one carries `qualification` (`EVIDENCE_UNRESOLVED`); add it to any new such
result. `reuse_delta` returns `ReuseDelta`; `ModelCost.reasons`. Read a seam document's floats with
`stated_decimals`. New modules: `quantities` (`Quantity`, `Tally`: a null names its unknown inputs),
`repair_burden` (`correction_work`, `deletion_work`, `backfill_work`), `workload` (`opportunity_yield`,
`discovery_recall`, `latency_total`, `latency_quantile`, `query_work`, `storage_byte_months`) and
`control_demand` (the G6 planning fixture; its storage total has no finite decimal, read `.exact`).
They are arithmetic over the caller's inputs, never a measurement, price or cap.

## 2026-12-30T01:15:23Z — EVAL03 repair round 3: one semantic rate, omitted inputs, disclosed exclusions (ADR-253)

Read the EVAL03 notes above with these changes (kept as written). A semantic rate on `attempted_task` or
`semantic_tasks_month` excludes every other semantic rate of that scenario
(`alternative_rates_in_one_scenario`); token, storage and review charges on their own volumes stay
accepted. API changes: `latency_quantile(outcomes, q, assigned=...)` (null `assigned_unknown` or
`assigned_outcomes_missing`; more outcomes than assigned are refused); `expected_recovery_work(items,
unit=...)` returns a `Quantity`; `correction_work` with no steps is unknown unless every work count is
zero. In a `CostReadout`, a line of unknown cost and an actual amount without a receipt must have their
stage in `unpriced_categories`, and that amount is in no subtotal. `ActualCostReadouts.readout` answers
`(document, omissions)`, the shape of `jobs.cost_readouts.readout`: `cost_lines_restricted` is served in
`state.omissions`, `(None, omissions)` is 503 `cost_readout_withheld` and `(None, ())` is 404.

## 2026-12-30T00:36:47Z — EVAL02C readout lock and invalidation (ADR-254, ADR-255)

`EvaluationRuns.lock_readout` and `invalidate` are the only writers of a readout lock and its
invalidation; the rules are pure functions in `engine/evaluation_runs/locking.py`, the recorded
states are in `states.py`. The run's stored charter selects the lock shape (`check_branch`), never
the request. Independence is recorded authorship (`barred_reviewers`) plus the appointment owner's
current answer. Items other owners hold resolve through `LockEvidence` (`EvaluationRuns(...,
evidence)`; unconnected: 503). Each act appends a `StudyReadout` version: read the latest with
`ArmOutcome.head_readout` (`readout` stays the produced one), and judge reliance only with
`current_reliance`/`current_readout`, never from a stored `locked` or `current_eligibility`. A lock
is never a pass (`lock_omissions`). An eligible readout with no defined promotion expiry is served
`inconclusive`. Routes: `sem_c07_6` lock, `sem_c07_7` invalidate (accepts an exhausted root) on
`EvaluationRunsOwner`; typed 503 in the shipped runtime; no panel (F-054, D-EVAL02C-3), no grant
(F-018). An operation needing an independent actor declares
`CommandRegistry.with_handler(..., stored_subject=)`; without it the shared check refuses 403.
Tests: `tests/engine/evaluation_runs/test_readout_lock.py`, `test_lock_reliance.py`,
`tests/engine/workbench/evaluation_runs/test_readout_lock_routes.py`; support
`RunWorld.reviewed/lock/invalidate/current` and `FixtureLockEvidence` (nothing resolves by default)
in `tests/support/evaluation_runs.py`.

## 2026-12-30T01:38:32Z — EVAL02C repair round 1: one independence list, ended locks, failing owners (ADR-256)

Read the EVAL02C note above with these changes (kept as written). What a frozen frame rests on has one
list, `_frame_inputs` in the design registry: use `EvaluationDesigns.frame_authors(realm, frame)` for who
made it, never a second list. `LockEvidence.resolves` answers `"current"`, `"superseded"` or `"absent"`
(`None`: unknown), never a boolean. Ask an outside owner through `engine.evaluation_runs.records.answered`
and the appointment owner through `EvaluationDesigns.appointment`: a raising owner is unknown authority
(503). `lock_readout(reason=)` is required. A lock first seen fallen is recorded as ended (`ReadoutLock.ended`,
`former_locks`) and can be replaced; a read can therefore record a `lock_ended:` event. Serve an evaluation
from `EvaluationRuns.judged(...)` (one consistent state), never from separate calls. Study roles are
`engine.evaluation_runs.MILESTONE_ROLES`. Put an omission through `bounded_omission` (256 characters). Test
support: `run_world(by={input: person})`, `FixtureLockEvidence.supersede/fails/during`,
`FixtureArtifacts.fails/arm_authors`, `FixtureAuthorities.fails`, `tests.support.milestone.o207_ref`,
`milestone_run(w, role)` and `FixtureRoleChain` in the evaluation run route support.

## 2026-12-30T02:13:24Z — EVAL02C repair round 2: instants, declared answers and lasting duties (ADR-257)

Read the two EVAL02C notes above with these changes (kept as written). A judgment at an instant before the
lock, or before the reviewer's authorship that would end it, is 503 `instant_before_record` and records
nothing (a list names the row `reliance_unknown:`); so is a new lock older than anything recorded of its
evaluation. `locked_at <= ended_at` always holds: pass one true `now`, never an older saved one.
`EvaluationDesigns.appointment` returns exactly `"appointed"` or `"not_appointed"` (`STANDINGS`), else
`None` (503) for every role; hold any new owner answer to its declared values and exact type the same way.
`EvaluationDesigns.frame_authorship(realm, frame)` gives each author with the instant (`frame_authors` is its
names). A replacement lock keeps the duties of the locks it replaced: read them with
`engine.evaluation_runs.locking.owed_obligations(outcome)`, never from the current lock's review alone.
Clock tests are in `tests/engine/evaluation_runs/test_lock_instants.py`.

## 2026-12-30T02:53:14Z — EVAL02B engine.method_comparison and the baseline-comparison owner (ADR-259, ADR-260)

`engine.method_comparison` (layer `method_comparison -> evaluation_runs, evaluation_design, economics`)
compares the arms of one completed run on their one frozen frame, in process (D-EVAL02B-1).
`MethodComparisons(runs, methods, costs)`:

- `comparison`/`compared` judge every arm again at `now` from one unchanged stored run (503
  `instant_before_record` before what it rests on, `evaluation_changed` when it never settles). Arms that
  do not prove the same frame are 409 `arms_not_same_frame:<members>:<arm>`.
- Eligibility names every blocker in order. No threshold policy is adopted, so every comparison is
  `inconclusive`; never add one here.
- `ArmMethods` and `ArmCosts` are seams with no production owner (D-EVAL02B-3): an unknown method is 503,
  no cost owner is `cost_unavailable`. Never compute a metric or a cost here; the ratios are nearest
  binary floats with exact counts.
- `propose` appends one `ReviewInput` by an independent appointed reviewer on exactly every arm's latest
  readout; only `approve` must pass `claims`. It promotes nothing: C202/SEM04E activates.
- `record_investigation` appends versions of the "continuing bounded investigation" (library only; no
  contract operation exists).

`engine.evaluation_runs` exports the one reviewer, appointment, evidence and readout checks
(`barred_reviewers`, `reviewer_appointed`, `require_evidence`, `check_readout`, `answered`) and
`recorded_rows`; reuse them. The workbench owner is `engine.workbench.method_comparison` (purpose
`method comparison`; `e201_comparison_inspect`, `c201_ui18_2`, `c201_ui18_4`; routes
`routes.METHOD_COMPARISON_ROUTES`; `Runtime.method_comparison` is `None` in the shipped runtime: typed
503; no panel, F-054). List windows use `engine.workbench.resources.page_window`. Tests:
`tests/engine/method_comparison/`, `tests/engine/workbench/method_comparison/` (fixture
`comparison_routes`), support `tests/support/method_comparison.py`. No grant (F-018).

## 2026-12-30T04:11:30Z — EVAL02B repair round 1: groups, whole costs, scope and one state judged and recorded (ADR-261)

Read the EVAL02B note above with these changes (kept as written). A frozen stratum's `count`/`state` counts
rows: for independent groups use `engine.evaluation_design.untouched_groups`. An approval also needs a known
whole cost (no owner verifies one, D-EVAL03-2), every arm's scope within the predicate's `max_scope`
(`scopes.scope_beyond`), a current charter (409) and no pending milestone duty. What a cost readout charges is
`engine.economics.charges_of`; two arms sharing a receipt, attempt or effect have no cost of their own.
`MethodComparisons.standing(realm, proposal, comparison, now)` judges a proposal again (reviewer, citations,
locks, readouts) and `next_action_blocker` an investigation's next action. Only an actor outside
`barred_reviewers` decides `adopt`, `reject` or `continue`; an author may only add evidence. A draft also needs
`evidence_scope`, `limitations`, `acceptance_refs` and `stop_limit` (at least `effort_limit`). Write only
inside `EvaluationRuns.still(realm, state)`, and never ask an outside owner inside it: judge first, twice.
`owed_obligations(*outcomes)` and `obligation_name(ref)` are the one owner of duties and their names. Test
support: `next_study(world)` (a study a run could still bind), `verify_whole_costs`, `ARM_SCOPE`,
`ComparisonWorld.standing`/`action_blocker`.

## 2026-12-30T05:49:11Z — EVAL02B repair round 2: whole groups first, open investigations, recorded falls (ADR-262)

Read the two EVAL02B notes above with these changes (kept as written). The one grouping of a frame is
`engine.evaluation_design.dependence_groups(opportunities, split)`: it joins every opportunity of the frame
first. `untouched_groups(rows, opportunities, split)` now returns the whole groups that are untouched
evidence, not a number for one cell; count the ones that reach a stratum. A power plan's `n` is checked against
the same groups in `study_frame`. The readout's `independent_group_count` still counts split keys
(D-EVAL02B-6): do not read it as independent groups. A next investigation version resolves only the
references it adds (`investigations.added_refs`); `MethodComparisons.basis_changes` says which held ones are
no longer current, and only a deciding version is judged on current state. `standing` records the first
observed fall on the stored proposal (`fallen`, `fallen_at`) and it never stands again; an unknown answer is
no fall, and its reviewer may propose again. `contrary_search` may only be continued. `Comparison.at` is the
instant it was judged. `_fresh` returns the command key: take it only together with the record.

## 2026-12-30T07:35:26Z — EVAL02B repair round 3: one count of independent groups (ADR-263)

Read the EVAL02A, EVAL02C and EVAL02B notes above with these changes (kept as written). Independent groups are counted
only by `engine/evaluation_design/independence.py`; never count `dependence_group_id`s or rows. For a recorded protocol
ask `EvaluationDesigns.study_groups(realm, protocol_ref, tenant_id=)` (from the run owner:
`engine.evaluation_runs.independent_groups`, 503 without an answer), then `StudyGroups.count(ids, plan)` or
`.untouched`. `stated_groups(body)` is what a protocol shows before its frame is read. Rows join by split key, the split's
grouping dimensions, sampling unit, and copy, entity, revision or correction cluster; an interval plan's own dimensions
join for its count. A null joins nothing and proves nothing. `dependence_groups` and `untouched_groups` are gone.
`compute_metric(..., groups=)`, `metric_problems(document, groups)` and `check_readout(designs, realm, run, outcome)`
need them. Linked rows get no exact-binomial bound, and a readout counted by another rule is 409 at the lock and the
comparison. A later read of a run whose producer reports nothing, or something undeclared (`declared_observation`), is
503; only a declared non-emission is `invalidated:observation_changed`. Test support: `compute_stated`,
`count_by_split_keys` (`tests/support/evaluation_runs.py`); `over_sources`, `sharing`, `one_unit_protocol`
(`tests/support/evaluation_design.py`).

## 2026-12-30T08:37:46Z — EVAL02B repair round 4: what a bound needs, and old locks (ADR-264)

Read the round-3 note above with these changes (kept as written). Read all interval plans of an estimand together, never
the first one: `estimation.plans_of`, `counted_groups` (the fewest groups, `StudyGroups.fewest`) and `bound_allowed` are
the one rule for the metric and the lock. A plan's dimension that any counted row leaves null gives no bound
(`unstated_dimensions`), and authoring refuses it for exact-binomial plans as for the bootstrap; a null no plan names
still joins nothing and removes no bound. A lock recorded on an earlier count is named by every read
(`EARLIER_COUNT`, `lock_counted_by_earlier_rule:`) and its bound and `eligible_scoped` are not served; stored bytes stay.
Pass the judged reasons to `lock_omissions(outcome, reasons)` when you serve a lock. An emitted report that later leaves
out a member it stated to the run is 503 `observation_incomplete:<member>:` (`stated_members`): add a new report member
there, or say why its silence means nothing. `count_by_split_keys` now applies the old rule at the lock too.

## 2026-12-30T05:07:53Z — SEM04E engine.semantic_eligibility (ADR-265)

`engine.semantic_eligibility` is the one current eligibility check of a C202 activation. It adds no
operation, record, token or grant, and nothing constructs it in the shipped runtime (D-SEM04E-1).

- `SemanticEligibility(owners, stores, standing, controls)`: `require_activatable(conn, candidate, act)`
  for a binding about to be activated, `require_current(conn, binding_ref, act)` for one a caller relies
  on, and `confirm(conn, held, now)` right before the caller's first write. All run inside the caller's
  open transaction and raise `EligibilityRefusal(kind, code, pointer)`. `Eligible` is never permission.
- Call it again on every path. The canonical kernel returns a completed effect's receipt without asking
  the content handler, so DATA02D must call it first (D-SEM04E-3).
- `LandedOwners` reads the program, review, join, policy and evaluation registries. Activation, promotion
  and replay stores, authority, reviewer roles and the control generation are ports; `UNCONNECTED`
  answers unknown. Never default one of them.
- Locks: control scope rows ascending `FOR SHARE`, then the stores' locks on `conn`, then the in-process
  registries.
- `AssertionEligibility` is the `assertion_effects` content handler. It reads no native table: evidence,
  clocks and replaced assertions come from `AssertionEvidence`.
- A new member of an interpreted body goes into ADR-265 §7's table in a new ADR, with its rule or its
  owner.

`engine.semantic_proposals` now exports `scope_problems`. Tests: `tests/engine/semantic_eligibility/`;
support `tests/support/semantic_eligibility.py` (`journey_chain`, `standing_chain`, `reseal`, `change`,
`AssertionWorld`).

## 2026-12-30T05:46:44Z — SEM04E verification run (ADR-266)

Read the SEM04E note above with these changes (kept as written).

- An owner's answer value cannot be made with a member of another type: build `Held`, `PolicyHeld`,
  `EvaluationHeld` and the others with every member stated. `EvaluationHeld` now carries `against` (the
  reasons not to rely on the result), `eligibility` (its study readout's current word) and
  `charter_superseded`.
- A replay and a promotion need `Held.recorded_at`, and the activation takes effect no earlier.
- An evaluation counts only when its study readout says `eligible_scoped` and its lock has no pending
  duty.
- A new unprefixed reason in `engine.evaluation_runs` refuses every activation until it is listed in
  `engine.semantic_eligibility.vocabulary.NAMED_ONLY`.
- Every failure is an `EligibilityRefusal`, a database error on a control row included.
- ADR-266 §6 holds the rows it adds to ADR-265 §7's table.

## 2026-12-30T07:40:19Z — SEM04E repair round 1 (ADR-267)

Read the two SEM04E notes above with these changes (kept as written).

- **Locks.** The check takes control scope rows as the kernel does: `Act.scope_ids` (owned) `FOR UPDATE`,
  `Act.read_scope_ids` `FOR SHARE`, ascending over both. Pass the proposal's owning and read scopes, call the
  check before any other lock, and accept in the same transaction. An `Eligible` is good for no other one.
- **Promoter.** `Standing.may_promote` is asked for each person who recorded the promotion.
- **Scope.** `AssertionEvidence.placed` states the C202 `Scope` one assertion falls in, and the handler compares
  it with the activation's. Return facts, never a copy of the scope you are given.
- **Replacement.** `AssertionEvidence.replaced` returns a `Replaced` (subject, predicate, owner, effective).
- **Time.** Evidence, then promotion, then activation. `EvaluationHeld.locked_at` replaces `locked`.
- **Errors.** A serialization failure or a deadlock passes through the check and the handler as itself; every
  other failure is an `EligibilityRefusal`.
- ADR-267 §8 corrects ADR-265 §7's table; members nobody judges are in D-SEM04E-6.

Support: `succeeding`, `modelled`, `approved_for` build variants of a chain, and `asked_with(question)` returns
what each question was asked with. Test a new port argument there.

## 2026-12-30T08:46:44Z — SEM04E repair round 2 (ADR-268)

Read the SEM04E and EVAL02A notes above with these changes (kept as written).

- **Never ask the kernel under a registry's lock** when a caller that holds control scope rows may read that registry.
  PostgreSQL sees one of the two waits and aborts nothing. Ask first, then judge again under the lock and record.
  `EvaluationRuns` does this for admission, staging and settlement.
- `EvaluationRuns.refused_admissions(realm, tenant_id=)` names a kernel job whose run was refused after it was
  registered. Such a job stops at `run_absent`. `stage` refuses `attempt_superseded` when a later attempt has staged.
- A policy write waits at most `durable_records.LOCK_WAIT` (5 s) for a lock, unless its connection sets
  `lock_timeout`. Past it: `StoreUnavailable(unknown=False)`, nothing stored; make the same write again.
- `ActivationStores.active` takes `activating`. A store locks what it reads `FOR SHARE`, and the slot row
  `FOR UPDATE` when `activating`. `ports.py` says what no port may do.
- A point has both ends known and equal, with `closed_point` bounds. A predecessor activation needs
  `Held.recorded_at` and is no later than the promotion that cites it.
- After rolling back to a savepoint set before the check, call `confirm` or hold nothing.

Tests: `test_kernel_outside_the_lock.py` and `test_kernel_and_scope_rows_pg.py` (evaluation runs),
`test_write_lock_wait_pg.py` (policy store), `test_scope_of_the_journeys_own_evidence.py`. Support:
`evidence_scope()` is where the journey's evidence falls; `AssertionWorld`'s default `placed` answer is a stand-in.
Registries that still ask the kernel under their lock are in D-SEM04E-7.

## 2026-12-30T10:38:17Z — SEM04E repair round 3 (ADR-269)

Read the round 2 note above with these changes (kept as written).

- `admit_run` refuses 409 `run_job_ended` when the command's job has ended or its handler found no run. Send a new
  command. A `RunJobs` implementation raises `RunRefusal("conflict", JOB_ENDED)` for a job that will run no attempt.
- `LOCK_WAIT` (5 s) is for each lock and each queued policy write, not a total.
- A hold or revocation refused `StoreUnavailable(unknown=False)` is **not in force**, and nothing repeats it. Its caller
  must.

## 2026-12-30T14:24:36Z — RES01B engine.normalization (ADR-270)

`engine.normalization` (a library: no route, worker or grant; Django-free) is the one kernel that admits accepted
native records and executes an activated program over them. Never add a second admission, executor or run effect.

- `Normalization.run(conn, request, tenant_id=, scope_id=)` takes a D202 `NormalizeRequest` and returns
  `NormalizationRun(result, replayed)`. The caller owns the transaction, and this call is its first locking act.
  It commits nothing. After any exception, roll back. After a COMMIT with no answer, send the same effect again.
- A refusal is `NormalizationRefusal(kind, code, pointer)` and records nothing. A serialization failure or a
  deadlock passes through as itself: run the whole transaction again.
- **Withheld** (outside the use or the approved scope), **abstained** (the program cannot state it) and **refused**
  (false, stale, unknown, over a limit) are three different answers (ADR-270 §9).
- A new owner question goes through `asked` or `known` (`records.py`), never a bare call.
- The unlanded owners are the ports `Runs` (D-RES01B-1) and `ExecutionFacts` (D-RES01B-2). `UNCONNECTED` answers
  unknown, so nothing runs in the shipped runtime. Never give a fact a default.
- Only `first_mapping`, unknown extents, model-free programs and joins without aggregates run (D-RES01B-3, -4, -7).
- `test_disabled_kernel.py` pins the names this package takes from `engine.execution`.
- Also new: `RecordedRules.rule` (one current rule body by kind) and `engine.native_handles.read_subject_binding`.

Tests: `tests/engine/normalization/`. Support: `tests/support/normalization.py`; `NormalizationWorld` runs
execution-AB, and a test edits one member of it (`world.request`, `world.native`, `world.facts`, `world.changes`).

## 2026-12-30T15:47:37Z — RES01B repair round 1: edge scopes, whole frames, epochs and traces (ADR-271)

Read the RES01B note above with these changes (kept as written).

- **Edges.** An edge applies only where its own `scope` covers the observation's placement (`Admitted.within`). A relation
  also needs the edges behind it, at both ends. A placement with an unsaid part refuses `observation_scope_unknown`.
- **Frames.** A batch the reader calls `partial` gives values but no relation. Test batches use the comparable effect key
  (`tests/support/native_handles.py`); a fake batch must state its `completeness`.
- **Epochs.** `Eligible.epochs` holds the stored epoch of every scope of the act. The one use must be at all of them.
- **Corrections.** `engine.native_acceptance.read_corrections` finds every accepted correction. A corrected observation is
  abstained, never mapped; asking for both is refused.
- **Traces.** Each refused pair, unmatched record, missing key and collapsed witness is a diagnostic that names its
  records. Never drop an outcome silently.
- **Answers.** `records.document` measures an owner's document before it copies it; `known` takes the exact type. Test the
  bound with a small `MAX_ANSWER_NODES`, never with a large input.
- **Recorded runs.** `RecordedRun.result_digest` is `documents.result_digest(result)`; a store returns it unchanged.
- `engine.semantic_eligibility.current_transaction` is exported. Test helpers are in
  `tests/engine/normalization/support.py`.
- Not judged yet: a job's payload (D-RES01B-8); grain texts, review limits and the members of D-RES01B-9.

## 2026-12-30T16:47:40Z — RES01B repair round 2: an abstention is never a yes (ADR-272)

Read the two RES01B notes above with these changes (kept as written).

- **A value stands or it does not.** `emission._refusal` is the one rule, for an edge's own assertion and for the relation
  behind it. Never ask only whether an edge has a value: an abstention is a value object too.
- **Several edges behind a relation:** one that stands is enough, and any abstaining edge that applies refuses.
- **Pairs.** `Joined.groups` holds the supported pairs by witness grain. A pair is `stated` only once `_relate` returned
  `None`, so another contract or another pair of the group can take over. Every refusal is `join_pair_unsupported`.
- **Edges** are judged by every cell they read (`_Edge.reads`). An empty list in an edge's scope is the activation's list.
- **Limits.** A batch or a result over the answer bound is `exhausted`, not unknown (`document(..., too_large=)`).
- **Corrections** outside the request are never named or counted (`Admitted.superseded` is a yes or no). A corrected
  capture is no witness (`join_witness_superseded`) and stops no other capture of its record.
- **Clocks.** A bound nobody can read makes only that clock unknown (`Admitted.clock_unreadable`). `earliest_instant`
  returns `None` for it.
- Owed: D-RES01B-10 (an index), D-RES01B-11 (`parse_state` in the interpreter). ADR-272 lists eight operator questions.
- Tests: `test_relation_edges.py`, `test_stated_pairs.py`; the edge helpers moved to `support.py`.

## 2026-12-30T17:26:20Z — RES01B repair round 3 (ADR-273)

Read the RES01B notes above with these changes (kept as written).

- A witness group is settled as soon as **any** of its pairs is stated, by whichever contract.
- A corrected capture without a whole key is left out of the join when its record has a current capture (`joins._keyed`).
  One that states a key still counts as a match. ADR-273 §2 has the table for every rule over the whole frame.
- A pair without current captures on both sides is `pair_witness_superseded`. Only the corrected observation itself is
  `observation_superseded`, on its key cells too, at either end.
- Admission asks for corrections only after every requested ID was found in a named batch. Keep that order.
- A trace of a join names cells of its own records only: the missing key cells for a missing key, else the whole key of each
  side it names. Add one through `Joined.note(code, reason, lefts, rights)`, never with a selector picked by hand.
- An edge's condition sees one record. Put a condition over both records in the approved join contract (D-RES01B-12).

## 2026-12-30T21:14:34Z — DATA00J1 the D203 semantic bodies and the shared journey package (ADR-275, ADR-276)

- **`engine.synthetic.execution_journey`** holds what every slice of the D203 journey needs: the pinned bytes, the problem
  record, `run_checks`, `split_conflicts`, the bounds, `validate_body`, and `JourneySlice` with `seal_slice`. A new factory
  subclasses `JourneySlice` and states `OWNED`, `CONFLICTS` and `NAME`. Never copy the seal or the oracle.
- **`engine.synthetic.semantic_artifacts`**: `build_semantic_artifacts(contracts)` takes the review journey its caller
  loaded (`review_journey.load_journey(realm=REALM)`). No engine module imports `review_journey`, this one included.
- `passed` means static conformance with exactly the pinned findings. It never means that a review, promotion or
  activation in these bodies is current.
- **`SOURCE_CONFLICTS`** are what the committed bodies contradict, and **`UNRESOLVED_IN_SOURCE`** what they name without a
  body. Never edit a pin to pass a test: a changed finding is a decision, made by ADR (D-DATA00J1-3).
- A new check gets a case in `test_relation_conditions.py` or `test_owner_refusals.py`. A member moves out of
  `ORACLE_ONLY` when a check reads it; `tests/engine/synthetic/semantic_artifacts/member_coverage.py` lists the rest.
- Generic mutations for journey tests: `tests/engine/synthetic/mutations.py`.

## 2026-12-30T22:10:22Z — DATA00J1 repair round 1: a private seal, whole conflict lists, honest member coverage (ADR-277)

- `seal_slice` is gone from the note above. A factory's last act is `built._seal_build()`; name a new caller in
  `tests/architecture/test_journey_seal.py`. Never export it.
- `SOURCE_CONFLICTS` are 22 and `UNRESOLVED_IN_SOURCE` 25. A repair of a pinned conflict must pass every check and owner:
  add it to `REPAIRS` in `tests/engine/synthetic/semantic_artifacts/test_source_findings.py`.
- What the native starting state or the execution members state of the same thing is pinned in
  `semantic_artifacts/other_producers.py` and compared with the committed members by `test_other_producers.py`.
- Ask an owner only through `owners._ask` (or `_Asked` for the manifest), as a generator: a refusal or a failure is then a
  problem of that body and the leg goes on.
- `member_coverage.py` says what holds each member: an owner, agreement, a typed value, the schema, a pin of the same text,
  or only the file's hash (`ORACLE_ONLY`). The test tries every other value of `member_changes.py`; a finding counts only
  when it is about that member.
- Never name a module constant `_ACTIVATION`: `tests/engine/egress/test_library_boundary.py` refuses the name in all of
  `engine/`. A new engine module needs every test that scans `engine/`, not only `tests/architecture`.

## 2026-12-31T05:24:48Z — RES01E the normalization workbench and views loaded on demand (ADR-280)

- `engine.workbench.normalization` owns the five normalization operations over `engine.normalization`, under the purpose
  `native normalization`. `Runtime.normalization` is `None` in the shipped runtime, so every route is a typed 503.
- **A preview never spends the effect.** The store is the port `RunRecords` (one namespace of effect keys per mode);
  `RecordedAs` is the kernel's `Runs` in one mode. Read a kept run only through `KeptRuns`: it asks the current-use gate
  for every record and scope. A withheld run is absent, never counted; an unknown one is unknown, never an empty list.
- **Admit a normalization job with `job_plan` / `payload_of`.** Its `payload_digest` is the request's
  `normalize-effect/1` fingerprint, and the kernel refuses a job of another payload.
- **A new small record view goes into `frontend/src/catalog/record-views.ts`,** not into the shell: give `PANELS` in
  `shell.tsx` a row with `LoadedRecordPanel` and the name of its served purpose. The shell has about 90 bytes left.
  `idMember` names the member that identifies a listed document.
- Shared list pages are `ListQuery`, `PageCursors` and `serve_page` from `engine.workbench.jobs`.
- Tests: `tests/engine/workbench/normalization/` (fixture `routes`; PostgreSQL `test_normalization_store_pg.py`), support
  `tests/support/normalization_routes.py`; the browser server adds `connect_normalization`, `lose_normalization_answer`
  and `judge_normalization_use`; spec `normalization.spec.ts` (no database).

## 2026-12-31T06:21:34Z — RES01E repair round 1 (ADR-281)

Read the RES01E note above with these changes (kept as written).

- **Who may be told of a run** stands once, at the head of `engine/normalization/kept.py`. Each record is judged by itself; an
  execution that does not stand takes its run with it; a withheld preview is left out without a word. A record stands by any
  use it was served under: a replay keeps its use as one more `Authority` (`RunRecords.authorize`, only added to).
- **`engine/normalization/current_use.py` is the one statement of a run's current use.** The kernel and the reader both
  call it. A reader takes a scope's epoch, control and barrier from `StoredControls` (`stored` for a read-only transaction,
  `observed` with the witness), never from a query of its own.
- **`KeptRuns.listing` and `read` only find.** Nothing they return may leave before `released` judged it in a second
  transaction (`NormalizationStore.read(tenant, view, released)`).
- A list covers the latest `LISTED_MAX` runs and says so always. `filter_ref` takes a run ID or the digest of one result.
- **An identifier that a route must carry** is checked with `engine.security.is_path_segment`, or with
  `engine.workbench.routes.addressable(pattern, id)`, which also refuses a fixed route's name. Never copy the grammar.
- `PageCursors.verify(query)` refuses a bad cursor before the store is read; `history_parameters` does so for a history.
- `JobHeld` has the job's `kind` and `payload_ref`.
- **Every record view of the shell is in `record-views.ts`.** Give `PANELS` a row with `records("<the view's title>")`. The
  shell has 3,904 bytes left. `sideEffects` in `frontend/package.json` lists the entry points and CSS: a new module
  that must run for its effect alone has to be added there. `RecordConfig.filter` gives a view the list's filter.
- Tests: a second transaction's view is scripted by `MountedNormalization.at_begin` and `control`.

## 2026-12-31T07:26:14Z — RES01E repair round 2 (ADR-282)

Read the two RES01E notes above with these changes (kept as written).

- `KeptRuns.read(conn, tenant, run_id, now, only)` with a result's digest judges only the records that have it (`Told.exact`),
  so a standing preview is given although its run is not. `Told.named` is gone. Whoever shows an exact preview says so:
  the page is `partial` with `preview_says_nothing_of_an_execution`.
- `KeptRuns.released` observes every scope of everything found once, ascending, before it judges a run. Never ask a witness per
  run. A deadlock or serialization failure passes through; `NormalizationStore.read` runs the second judgement again (three
  times at most). Build and serialize an answer only after `store.read` has returned.
- `AUTHORITIES_MAX` counts later uses that have not ended (`current_use.has_ended`).
- **Correction:** when the policy epoch or the control generation of a base scope moves, a run is absent for good. Serving the
  effect again cannot bring it back, because the activation states both. The same facts need a new effect key.
- A normalization's history has signed cursors over its entries (410 when they changed). `history_parameters` is gone.
- `RecordPanel`'s filter asks on submit. D-RES01E-3's last note alone is to be read.

## 2026-12-31T07:57:38Z — RES01E repair round 3 (ADR-283)

Read the RES01E notes above with these changes (kept as written).

- **Correction:** a moved policy epoch ends reads and replays of a run. A moved control generation ends replays only, and a read goes on.
  To stop reads use the barrier, the control or the use, never the generation.
- `KeptRuns.released(conn, tenant, found, clock)` takes the clock and returns `(answers, moment)`. It asks each witness at a moment
  of its own and judges the uses after the last scope was observed. Never pass a moment read earlier.
- Every page with a result found by its digest is `partial` with `may_be_a_preview_and_says_nothing_of_its_run` (`owner.ALONE`),
  whichever record has it. `preview_says_nothing_of_an_execution` is gone.
- The landed witness turns a deadlock into "no", so its scope is unknown and nothing runs again. D-RES01E-3's last note
  alone is to be read.

## 2026-12-31T08:40:30Z — DATA02D engine.semantic_acceptance (ADR-285)

- **`SemanticAcceptance(validator, gates).commit(conn, proposal, identities, tenant_id=)` is the one act that accepts semantic
  proposals.** Never call `commit_change` with a content validator for them: that writes a group without assertion rows. It
  needs an idle connection and opens its own transaction. The validator's assertion handler must be an `AssertionEligibility`.
- The activation is judged first and confirmed last, on every path, also a replay (`commit_change(first=)`). A new locking step
  goes after that check, never before it.
- `identities` maps each effect ID to an `AssertionIdentity` the caller states (D-DATA02D-1). A replay states the same ones.
- Refused for want of an owner: a proposal with `replaces` (`closure_unowned`) and any other content category
  (`content_rows_unowned`). Their owners extend this package; they write no second act.
- Read an accepted assertion with `read_accepted` or `read_accepted_assertion`. Its envelope is built from the stored rows and
  both digests are computed again. Never read `assertion_index` as the authority: a `native_only` row holds no value.
- `PolicyUseGate(policy, control, uses)` is the `UseGate` over `evaluate_use`. It needs the exact `UseRequest` kept beside its
  evaluation (`RecordedUses`): never rebuild one from an F1 binding.
- `StoredHandles`, `OntologySignatures` and `StoredEvidence` are what landed owners answer the assertion handler. `placed` and
  `located` stay unknown until an owner records them.
- Nothing constructs any of this in the shipped runtime, and no grant is added.
- Tests: `tests/engine/semantic_acceptance/`; worlds in `tests/support/semantic_acceptance.py` and `bound_uses.py`. For many
  tests that commit, seed one database per module and copy it with `pg_cluster.database(prefix, owner=, copy_of=)`; nobody may
  be connected to the source. Removal mutants: `docs/build/reports/DATA02D-proof/mutants.py`.

## 2026-12-31T09:39:27Z — DATA02D repair round 1 (ADR-286)

Read the note of 2026-12-31T08:40:30Z with these changes.

- **A recorded use counts only inside its own window**, and the new evaluation must give the same answer in every member.
- **A binding's retention policy is judged.** The governing decisions and field policies must name it. For a `store` use the recorded use
  must also state its exact version: `RecordedUse(evaluation, request, retention)`. `ReviewedUses` states none, so its store uses are unknown.
- **After a `CommitOutcomeUnknown`, a refusal of the same request settles nothing** when its detail says that the effect was not looked
  up. `read_accepted` with the change's group settles it.
- **`read_accepted` gives the whole group or refuses.** It compares the rows with the kept change and its content, and each index column
  with the body. After hand-made changes to these rows in a test, expect a refusal. `read_accepted_assertion` says nothing of its group.
- **The stager mints each `assertion_id` once, at random** (08 §4). Never derive one from content.
- Content with a fraction cannot be staged yet (D-DATA02D-7). Never turn a stored number into a binary float to get past that.
- A `first` given to `commit_change` must not end its transaction (`transaction_left`), change the tenant setting or write the kernel's rows.
- Tests over scripted rows: `tests/support/accepted_group.py` (a stored group), `scripted_registry.py` (the registries) and
  `change_cases.py` (the edits of the database tests). Put a new database case's edit in `change_cases.py`, and `test_change_cases.py`
  judges it offline first.
- The seeded database of these tests comes from `writer_database(cluster, factory, prefix)`: only a row-security installation admits a row
  without a tenant (an F3 handle), and only to a member of the writer role. A plain `storage_factory` database never does.

## 2026-12-31T10:43:24Z — DATA02D repair round 2 (ADR-287)

Read the notes of 2026-12-31T08:40:30Z and 2026-12-31T09:39:27Z with these changes.

- **`None` from `read_accepted` settles nothing while the first COMMIT may still run.** It takes no lock. A group that it finds settles a lost answer.
- A test that changes a stored content manifest gets `content_digest_differs` unless it seals the body again.
- A `first` given to `commit_change` must not swallow a database error (`transaction_left`).

## 2026-12-31T13:22:08Z — RES01C engine.reconciliation and the RES-C08 reads (ADR-288, ADR-289, ADR-290)

`engine.reconciliation` (library) is the one owner of what accepted assertions say together and of support attachments. Never add a
second judgement, grouping or attachment writer.

- **`judge`** is pure: a question (one subject, one exact predicate version, one exact extent), its statements, the registered facts, a
  policy and the known dependence give `supported_single`, `supported_set`, `conflict`, `unknown` or `unavailable`. It elects no winner,
  counts nothing and makes no identity. `REASONS` holds every reason code: add one there with its sentence.
- **Values** are compared only by `engine.interpreter.compare`; `values.py` decides what it may be asked. Never convert or normalize one.
- **Ports without an owner** (D-RES01C-2): `DependenceOwner`, `PolicyOwner`, `Restatements`. Unconnected or failing, they have said
  nothing. Two groups are never called independent.
- **Attachments** go through `SemanticAcceptance(validator, gates, rows)` with `SupportHandler`, `SupportReferences`,
  `StoredAssertions` and `SupportRows` (`tests/support/support_attachments.py`: `support_act`, `attach`). The owner of another content
  category implements `ContentRows` and is passed in `rows`; never a second act.
- **Reads**: `AcceptedQuestions(records, use, controls)`; `reading(conn, tenant, now)` is one pass (`listing`, `about`, `read(cut=)`), then
  `released` and `Found.answer()`. A missing assertion makes the answer `unavailable`, a missing attachment only not whole. Never tell which.
- **Shared rules**: `UsesNow`, `last_pass` and `every` (`engine.normalization`) judge a use for a reader; `ReleasedReads`
  (`engine/workbench/released_reads.py`) holds the two transactions of a read. Use both for the next reader of kept or accepted records.
- **Workbench**: `engine.workbench.reconciliation` (purpose `assertion reconciliation`, routes `routes.RECONCILIATION_ROUTES`,
  `Runtime.reconciliation` is `None` in the shipped runtime: typed 503). The view is `frontend/src/knowledge/reconciliation-records.ts`;
  `RecordConfig.leads` opens a listed document that cannot name itself. The mounted shell has 265 compressed bytes left.
- **Tests**: `tests/engine/reconciliation/`, `tests/engine/workbench/reconciliation/`; in memory `tests/support/accepted_questions.py`
  (`QuestionWorld`) and `reconciliation_routes.py`; the browser server adds `connect_reconciliation` and `judge_assertion_use`. Put each
  new database change through `test_later_changes.py` first. Removal mutants: `docs/build/reports/RES01C-proof/mutants.py`.

## 2026-12-31T14:41:45Z — RES01C repair round 1: silence, one time and dissent (ADR-291)

Read the note of 2026-12-31T13:22:08Z with these changes.

- **Two cases of missing.** What could change the answer gives `unavailable` with `evidence_unavailable`. What cannot (a closed assertion, an attachment) leaves no
  trace in any reason, omission, history, cut or ETag. Every answer and list has the constant words `ALWAYS` and, for a list, `COVERS`. Never add a word that varies with a
  withheld record. `base_vector` is the last told commit in each scope, not a frontier.
- **A stated cut is judged first** (`validate_vector`): one that tears an atomic group is refused. A whole one must name each scope that has an assertion of the question, or the answer is `unavailable`.
- **One time** (`values.one_time`): an instant, or a state's period with both ends known and apart. The precision is read by `engine.interpreter.is_moment`; make no second
  reading. Tests take extents from `point`, `period` and `YEAR` in `tests/support/reconciliation.py`, never a bare text.
- **An unread source is never dissent**, and everything others say is (`Alternative.undecided` for what neither asserts nor denies).
- **Attachments**: `support_at` starts at the accepted artifact and returns `Attached` or `Unread`. Only a reader who may be told of an `Unread` learns of it. `capture_of` is the one
  reading of a capture. What an attachment cites counts for dependence and never for the state.
- **A later change in a test** states the whole cut its base requires (`BESIDE` in `tests/support/support_attachments.py`). Put it through `go_through` in
  `tests/support/first_change.py` first: the kernel's own checks up to its first write, without a database.
- **An owner of rows** (`ContentRows`) must name one activation reference for each item, and a replay reads the content too.

## 2026-12-31T16:06:55Z — RES01C repair round 2: what the owners are asked, and two corrections (ADR-292)

Read the two RES01C notes above with these changes.

- **`PolicyOwner.policy` and `DependenceOwner.assignments` take `Cut | None`.** `None` is the latest state of the snapshot: whatever it holds is known, in any scope. A
  stated cut is passed on as it is. Never make a cut of rows for an owner: a withheld row would choose what is known.
- **"No trace" holds below the bound**: withheld attachments and closed assertions use up the 1,000 that a pass reads (D-RES01C-3).
- **`go_through` runs only a part of the kernel's checks**: read bindings, vector, prefixes, references, manifest, allocation, validator and handlers, fingerprint. Not the locks,
  participants (jobs, leases, fences, own bindings), budget root, group check, effect lookup or phase guard, and its head row is a fixed answer.

## 2026-12-31T18:08:13Z — RES04A engine.causal_lineage, assertion dependencies and the RES-C10 routes (ADR-293 to ADR-297)

- **What an assertion rests on** has one reading: `engine.semantic_acceptance.dependencies` (`body_dependencies`, `stated_dependencies`). The one act writes the rows
  `engine_p2.assertion_dependency` and every reading of a group compares them with the body and the lineage manifest (`accepted_dependencies_differ`). A new member of an
  assertion body that names a record needs its role there. A manifest must declare or follow each accepted assertion it has as a parent, and may name none that was accepted after the change's base.
- **`engine.causal_lineage`** (library) is the one graph: `DependencyGraph(records, coverage, domains, limits)`; `impact(conn, tenant, roots, cut)`. Never add a second reverse
  index. An impact is `none` only if it is `complete`, and today it never is: nobody proves an index (`NO_COVERAGE`) and none of the nine `DOMAINS` is connected. A
  consumer of accepted assertions implements `ConsumerDomain` and is passed in `domains`. `full_impact` and `differences` are the same-base oracle: use them in the tests of any new domain.
- **Causes and containment**: `cause_of(Evidence)` never guesses; `Unclassified` is held as a withdrawal is. `contain` plans whole components; `whole_scope` is the coarse form. `RepairRun` is RES04B's.
- **F6** meets this graph only in `TenantSemanticImpact`, the implementation of `engine.provenance.SemanticImpact`, one for each tenant.
- **Workbench**: `engine.workbench.causal_lineage` (purpose `causal lineage`, routes `routes.CAUSAL_LINEAGE_ROUTES`, `Runtime.causal_lineage` is `None` when shipped: typed 503). `res_c10_4`, `res_c10_5` and
  `arch_c16_4` are admitted commands. Every document and receipt says the same constant words (`ALWAYS`): never add one that varies with a withheld record. `arch_c16_4` is in
  `OperationsOwner(state, catalog, impact=whole_scope)`. `decode_graph_input` is in `engine.workbench.commands`.
- **Tests**: `tests/engine/causal_lineage/`, `tests/engine/workbench/causal_lineage/`; in memory `tests/support/causal_lineage.py` (`LineageWorld`) and `lineage_routes.py`; the browser server adds
  `connect_lineage`, `lose_lineage_answer` and `contain_scope`. Removal mutants: `docs/build/reports/RES04A-proof/mutants.py`. The mounted shell has 305 compressed bytes left; a new view goes to the on-demand asset.

## 2026-12-31T19:35:58Z — RES04A repair round 1 (ADR-298)

Read the RES04A note above with these changes (kept as written).

- **The manifest of a change** is judged whether or not the change has assertions: `require_sound` and `engine.semantic_acceptance.claims.require_claims`. It has no `unknown_influence_reason`, contradicts neither a body nor an accepted record,
  has a parent's true digest, and adds nothing to what an earlier change accepted. Test manifests take their digests from the bodies.
- **A new kind of parent** is held (`parent_not_read`) until `engine/causal_lineage/nodes.py` lists it: in `LEAVES` with the owner who says what it rests on, and in `VERSIONLESS` if its records have no version. A root has a version exactly when its kind has one.
- **Causes**: `cause_of` answers `Unclassified` for two causes that do not explain each other, for a word nobody listed and for a comparison nobody made.
- **F6**: `SemanticImpact.affected(nodes, tenant_id)` answers for one tenant. For another, or for none, it says incomplete.
- **A cut is found by its receipt** (`StoredLineage.received`). A receipt's ID is `receipt:<group>`; never take it apart, and give doubles that form (`tests.support.causal_lineage.receipt_of`).
- **Together, an impact and a lineage show that something withheld lies between.** One answer alone does not. Never write that nothing varies with a withheld record (D-RES04A-4).
- **Receipts**: `result_visibility` gets the target of the receipt as well as its results. The shared protocol still prints both (D-RES04A-7).
- A change of the browser protocol needs `tests/engine/workbench/test_workbench_server.py`: each member of `ServerCommand` is one line.

## 2026-12-31T21:37:38Z — RES04A repair round 2: a correction (ADR-299)

Read the two RES04A notes above with these changes (kept as written).

- **What the act judges of a manifest.** "Adds nothing to what an earlier change accepted" is true of assertions only. An edge about an attachment or another artifact that was accepted earlier is not compared with anything, and a cycle through stored rows is not found.
- **An artifact is read** only where the change that accepted it describes it in its own manifest, an activation's closure lists it, or a consumer domain answers with it. What another change says of it is an edge and leaves it `parent_not_read`.
- `Graph.accepted_in` and `Graph.stated_in` keep the facts, and `impact` and `full_impact` judge them separately: never let the scan decide for both. In tests, `Records.commit(..., artifacts=[node])` accepts an artifact.
- **A model in an activation's closure** counts as read even when its `requires` is empty.

## 2026-12-31T22:26:31Z — RES04B engine.repair_runs and the release holds of open repairs (ADR-301 to ADR-304)

- **`engine.repair_runs`** (library) is the only writer of `repair_run`, `repair_transition`, `repair_action` and `repair_outbox`: `RepairRuns.request`, `advance`, `record_action`, inside the caller's open
  transaction, or `transact` for one step alone. Never write these tables another way. `PAIRS` (`transitions.py`) is `D202-contracts.json#/x_repair_transitions` as data; a pair of ours is marked `reading`.
- **RES04C must call `RepairRuns.require_acceptable`** in the transaction that accepts a correction (D-RES04B-9). `RepairOutcomeUnknown` is resolved by `find_repair` or by sending the same step again.
- **What an open repair holds is told to nobody.** `UsesNow`, `KeptRuns` and the readers of accepted questions and lineage take a required `holds` (`engine.normalization.ReleaseHolds`); `StoredHolds` answers from
  the rows of the tenant's open runs. A new release path asks it too (D-RES04B-1). Tests pass `tests.support.release_holds.NO_HOLDS`.
- **Only the owner of a layer settles an action** (`LayerOwner`), and only a real receipt completes a run. No landed owner makes a control or comparison receipt (D-RES04B-4).
- **The repair tables and `j1_contract.job` have no row security** (D-RES04B-3): each statement joins the run's job by tenant and scope. Keep that join in every new statement.
- **Tests**: `tests/engine/repair_runs/`; `tests/support/repair_runs.py` (`RepairWorld`, `node_plan`, `new_plan`). Removal mutants: `docs/build/reports/RES04B-proof/mutants.py`.

## 2026-12-31T23:27:03Z — RES04B repair round 1 (ADR-305)

Read the RES04B note above with these changes (kept as written).

- **The end of a repair**: every containment that holds something needs `Impacts.now` at the last commits; what the plan does not hold is `impact_grew`. No kind of repair can be completed today (D-RES04A-3).
- **A change belongs to one run** under its root, for ever: `change_already_accepted`, `change_is_anothers`, `group_is_anothers`. "Accepted" is key and fingerprint. Whoever takes over names a new key.
- **An heir** is another run of another job (the root may be the same) with the same trigger, every declared action and the evidence of each failure.
- **`PropagationLayers` never answers an action without targets** (D-RES04B-12): a plan that F6 is to settle names them. A control receipt is of kind `ControlReceipt` and names the exact barrier; a comparison is of kind `ComparisonReceipt`.
- **`StoredHolds`** raises when the row and the body of a run, or its plan and its reference, disagree. Test damage has to keep them equal or expect that.
- `transact` refuses work that ended or broke its transaction (`transaction_left`). `operation_effect_outcome` gets one row when a repair effect ends (`rows.end_effect`).
- **Tests**: the fixture `repairs` runs each case over rows in memory (`tests/support/repair_rows.py`) and on PostgreSQL (mark `pg`). The first judges the writer's rules only. A new statement in `rows.py` or `holds.py` needs an answer there and a PostgreSQL case. `tests/engine/repair_runs/support.py` has `refused`.

## 2027-01-01T01:04:43Z — RES04B repair round 2 (ADR-306)

Read the two RES04B notes above with these changes (kept as written).

- **A new plan, and the plan of an heir, name every root** of the plan before it and have no older base (`plan_drops_roots`, `plan_base_older`, `replacement_unfit`). A run that ever named a change is planned again only with `impact_complete: true`.
- **A receipt needs the impact as the end does**: `ready → propagating` asks `Impacts.now`. A test that gives one uses `node_plan(complete=True)`.
- **`require_acceptable(..., owning_scopes)`** locks the scopes of the change first. Call it before anything that takes the root ledger.
- **`DependencyGraph.impact_and_graph`** replaces `impact_now`: the impact at a cut, or at the last commits, with the graph it was read from.
- **Tests**: `GraphWorld` in `tests/engine/repair_runs/support.py` runs a repair over the real graph with records in memory; `new_plan(roots=...)`.

## 2027-01-01T01:25:22Z — RES04B repair round 3 (ADR-307)

Read the three RES04B notes above with these changes (kept as written).

- **A root may be left out only if nothing accepted ever had its name** in this tenant: `Impacts.never_accepted` (assertions and support only; `GraphImpacts` needs everything read and every consumer domain to answer, so none may be left out today). Otherwise `plan_drops_roots` or `replacement_unfit`, never saying why. `checked_plan` refuses a root that `engine.causal_lineage.root_problem` refuses.
- **A new plan that holds less is also asked what is reached now** (`impact_grew`). Bases are compared by the plans' `base_snapshot` (`Plan.reads_as_late_as`).
- **`require_acceptable`** takes the acting scope with the `owning_scopes`, which must be a collection of names and never one text.
- **An heir** is planned at exactly the base of the plan before it, or holds everything; at later commits it calls more clear and is unfit.
- **Tests**: `tests/engine/repair_runs/test_replaced_plans.py`; `FixtureOwners.never` is what the fixture owner answers.

## 2027-01-01T03:50:22Z — DATA02E engine.content_inspection and the reads of accepted content (ADR-308, ADR-309)

- **`engine.content_inspection`** is the one reader of accepted content: `AcceptedContent.reading(conn, tenant, now)` gives `commit`, `partition` and `artifact`; `released` judges again with the witness before anything is told,
  a refusal about a stored body included. It writes nothing.
- **A change is told whole or not at all.** Its own uses, each assertion's use and every open repair are asked about every record. Content of a category without an owner (membership and relation plans, closures, publication
  obligations) is refused: whoever lands one adds its question here.
- **A body is told only as the exact one that was accepted**; never serve a part of it, or a changed one, under its digest. One partition is compared with `engine.canonical_content.verify_partition`, never by a second comparison.
- **`UsesNow.all_stand(use, scopes, nodes)`** asks about many records under one use; `stands` is the same for one.
- **Routes**: owner `engine.workbench.content_inspection` (purpose "content inspection"; `routes.CONTENT_ROUTES`; nothing connected in the shipped runtime, so each is a typed 503). `{id}` of an artifact is
  `engine.workbench.path_names.path_name((kind, id, version))`, read back by `named_by`.
- **View**: `frontend/src/knowledge/content-records.ts`. `RecordConfig.shown` lets a record view choose what is shown and what each link opens. `record-views.js` has a budget of 8,192 compressed bytes; the shell has about 216 left.
- **Tests**: `tests/support/content_inspection.py` (`ContentWorld`, records in memory) and `content_routes.py`; the browser server adds `connect_content` and `spoil_content` (mirrored in `ServerCommand`). Removal mutants:
  `docs/build/reports/DATA02E-proof/mutants.py`.

## 2027-01-01T05:30:32Z — DATA02E repair round 1 (ADR-310)

Read the DATA02E note above with these changes (kept as written).

- **The bytes of an artifact are named as E201 has it**: its ID in the path, `kind` and `version` beside it; without `version` 422 `artifact_version_required`. Only the partition route still takes `path_name(...)`; a text that is no such name is 400 there. `{id}` of any route takes only letters, digits, `_` and `-`: check `routes.addressable` before you link.
- **`HeldNow` has two questions.** `blocks(node)` is for a record that the causal graph reads. `names(node, scope_id)` is for what no graph reads (a manifest, a partition, a receipt): whether an open repair names it, holds its scope whole, or holds everything. `UsesNow` has `current`, `free` and `unnamed` for a reader with many records under one use; `all_stand` is gone.
- **Who may be told** is `engine.content_inspection.reads.told`. What a change could only half read comes as `Partly`: it can say no and never yes. Bounds: `USES_MAX` different uses, `RECORDS_MAX`, `ARTIFACTS_MAX`. `CHANGE_USES` (`engine.normalization`) is the one path to the uses of a change.
- **View**: the shared record panel drops the place of a page with the identifier and has "Show from the start".
- **Tests**: the first change of `observed_again` was accepted under uses that ended on 2026-11-13. A positive case over it needs a change whose participants' bindings reach `UNTIL` (`two_scopes` in `test_stored_content_pg.py`). `FixtureHolds(rule, named=...)` answers both questions. Never look for a short text in `str(...)` of records with random identifiers.

## 2027-01-01T08:02:53Z — DATA02E repair round 2

`FixtureHolds(rule, named=...)`: `named` takes the node and the scope now, as `HeldNow.names` does. `reads.told` asks `blocks` once for each record in a pass, however many uses let it out. New mutants go at the end of their list in `docs/build/reports/DATA02E-proof/mutants.py`: the run ledger names them by number.

## 2027-01-01T09:36:12Z — RES01D engine.relation_planning and the RES-C07 owner (ADR-311 to ADR-313)

- **`engine.relation_planning`** is the one relation planner (in process, D-RES01D-2): `RelationPlans.create` records a D202 `RelationPlan` with the server's own ten checks (`checks.CODES`) and decision; the caller's are never kept. Only a supported plan keeps an effect. A later plan about the same question supersedes one that was not applied. Relations as evidence and inferences are refused `composition_unregistered`.
- **Never write a second join, pair judgement or signature check.** It uses `join_frame`, `judge_pair`, `endpoint_admits` and `OntologySignatures`. What was observed comes through the port `PairObservations`, which nobody answers yet (D-RES01D-1).
- **`PlanApplication.apply`** writes nothing itself: it hands one change of a `ChangeStager` to `SemanticAcceptance.commit`, once `ApplyEvidence` has answered for the validation, reviews, evaluations and impact (empty lists too). Neither port has an owner (D-RES01D-3). After an unknown COMMIT only the same change is sent again.
- **Accepted plans**: install `RelationHandler` and `RelationRows` beside the act's other handlers. `engine.content_inspection` tells them with their change; membership plans, closures and publication obligations are still refused.
- **Routes**: owner `engine.workbench.relation_planning` (purpose "relation planning"; `routes.RELATION_PLANNING_ROUTES`; each a typed 503 in the shipped runtime). Apply requests are decoded by `engine.workbench.commands.decode_apply_input`. View: `frontend/src/knowledge/relation-plan-records.ts`.
- **Tests**: `tests/support/relation_planning.py` (`PlanWorld`), `relation_plan_changes.py` (`ApplyWorld`, plans over the journey's assertions), `relation_plan_routes.py` (`MountedPlans`); the browser server adds `connect_relations` (mirrored in `ServerCommand`). Removal mutants: `docs/build/reports/RES01D-proof/mutants.py`.

## 2027-01-01T13:00:04Z — RES01D repair round 1: one accepted change per question (ADR-314)

Read the RES01D note above with these changes (kept as written).

- **State is kept by question** (`engine.relation_planning.questions`): contract, predicate, both subjects by kind and ID, and the bounds of the valid time; its words do not count. While one plan is applied or its outcome is unknown, no other plan of the question is superseding it or sent (409 `relation_unsettled`); once a relation is accepted, every other apply is 409 `relation_already_accepted`. `RelationHandler` enforces the same inside the transaction, also from the stored rows. It is built with a `PlanRelease` (not `RelationPlans`).
- **An unknown COMMIT** is settled only by finding the group, or by a refusal with `CommitRefusal.effect_absent`, which only the kernel sets after its own lookup under locks. Never settle on another refusal. The settling read runs before telling is judged.
- **`PairFacts.extent`** is what the contract's rule gives for exactly this pair (`None`: nobody can say, and the plan abstains). The registered cardinality `one` and the contract's evidence selectors are judged; `contrary` evidence abstains.
- **`RelationPlans.require_current(..., may_use)`** asks the uses of the facts it just read. Inside a transaction use `PlanRelease.standing`.
- **The list** judges the latest 1,000 plans and tells at most 200. `PlanApplication.blocked` is the one statement of why an apply could only be refused.
- **Tests**: `plan_world(mode=, cardinality=)`, `PlanWorld.rule`, `plan_release`, `looked_up`; `connect_relations` returns a plan of each state.

## 2027-01-01T18:01:03Z — DATA03A engine.canonical_projections and the ARCH-C10 owner (ADR-316 to ADR-320)

- **`engine.semantic_acceptance.index_rows`** owns what the index rows of an accepted assertion are: `write_rows` (the act), `indexed` (each reading), `project_again` (a rebuild). `projection.py` alone decides what can be held. The version is `assertion-index/2`; a changed rule needs a new one. Each row names a computed receipt (`receipt_of`); none is stored. Rows of `/1` are read and cover nothing.
- **`engine.canonical_projections`** (Django-free; grants nothing): `coverage_at` counts every accepted assertion at a vector (`complete_for(predicate, operator)` is `None` where nobody can say); `build` / `compare` / `read_generation` are the interface for DATA03B, which alone validates or publishes a generation. The required components come from `CAPABILITIES`. A component that nobody can build is in `UNBUILT` with its reason and owner: whoever builds one moves it to `BUILT`.
- **Rebuild and validate** are one kernel job each (`admit`, `IndexOperationHandler`, payload `index-operation:<id>`, kind `publish`). One is open for a tenant at a time. An unknown COMMIT is settled by `recorded`, never by running again.
- **Routes**: owner `engine.workbench.indexes` (purpose "canonical projections"; `routes.INDEX_ROUTES`; `Runtime.indexes` is `None` in the shipped runtime, so each is a typed 503). Never tell a coverage count over HTTP. View: `frontend/src/operations/index-records.ts`.
- **Tests**: `tests/support/canonical_projections.py` (`read_row`, `generation`, `operation`), `index_routes.py` (`MountedIndexes`, `IndexRecordsInMemory`); the browser server adds `connect_indexes`, `end_index_operation` and `lose_indexes_answer` (mirrored in `ServerCommand`). Removal mutants: `docs/build/reports/DATA03A-proof/mutants.py`.

## 2027-01-01T18:59:16Z — DATA03A repair round 1 (ADR-321)

Read the DATA03A note above with these changes (kept as written).

- **Vectors**: whoever chooses one uses `latest_vector`, or asks `require_every_scope` in the same snapshot. A recorded vector is read by its own cut and never asked for later scopes.
- **The registry is an input.** A generation pins it in its account (`accounts.py`). The same work after a registration is another revision (`generation-<hex>-2`). `restore(conn, tenant, generation, builder, now=)` writes damaged rows again as that generation had them. `build` takes what the registry has now.
- **`current_generation(conn, tenant, vector)`** is what an index is judged by: the last live revision at the vector, else the newest. The states are the DDL's four; there is no `published`.
- **Never put a count under a digest that is told.** Counts go in the account. Plans and outcomes are told without version or digest (`projection.named`), and failure codes only through `told` (`OPEN_CODES`).
- **Locks**: the tenant's (`try_lock_tenant` in a command, `lock_tenant` in a job), then the kernel's.
- **A name that a route carries has no colon**: `scoped_ref(...)` has one. Check it with `routes.addressable`.
- **Links**: a stated target type that is not the registered one is `native_only`; `relation_scope` is named as not held. Coverage leaves out what is closed by the cut, and has neither unit nor currency.
- **The query compiler is DATA04A (174).** Text is DATA03B's, spatial provisionally DATA04B's, vector nobody's.
- **Tests**: a database case that registers a job pays from `fresh_root(conn)`, never from the root of a shared state. `damage(...)` in `test_generations_pg.py` asserts how many rows it changed. `accept_later` is in `tests/support/support_attachments.py`.

## 2027-01-02T00:48:06Z — CI runs in three parallel parts (B78, ADR-322)

Read the CI bullets of "Engineering commands" with this change (kept as written). `.github/workflows/ci.yml`
runs one matrix job with the parts `python` (`make test-python`), `browser` (`make test-browser`) and
`records` (`make lint test-unit test-review`, then the validator in both modes). The job `check` passes only
if all three did: read `check`, never a part, as the result of a head. `make test` runs the same commands as
before. A new kind of test gets its own make target, called by `make test` and named in exactly one part;
`tests/harness/test_harness_config.py` enforces it.

## 2027-01-02T02:49:28Z — DATA03B engine.generation_releases and the ARCH-C04/C05 owner (ADR-323 to ADR-328)

- **`engine.generation_releases`** (Django-free; grants nothing) is the only writer of a release: `validate` (the sealed candidate), `publish` (TX-P; its order is ADR-325 §1), `observe`. `engine.release` is the guard of a read and another thing. Validating and publishing are one kernel job each (`admit`, `ReleaseOperationHandler`, payload `release-operation:<id>`, kind `publish`); an unknown COMMIT is settled by `recorded`, never by running again.
- **Nobody states yet** the resolution view, the coverage, the exact compiler or the serve uses of a release (`PublicationSources`, D-DATA03B-1). Never fill one in: without them nothing is published.
- **A rebuild may not take the rows from under a published head** (`release_rests_on_rows`) unless `arch_c10_4` names that release in `basis_refs`. Whoever answers a question from the rows of a release asks `require_rows` in the same snapshot.
- **Telling**: judge every manifest with `may_be_told`, last, in a snapshot of its own. One that may not be told is as if it never was; nothing says that one was left out. Readers lock nothing (their snapshot is READ ONLY).
- **Locks**: the tenant's, control rows by ascending ID, the release head, then the kernel's.
- **A publication scope** is a control scope of exactly one tenant, given by the composition (`homes`).
- **`fixed_generation.py`** is the one production module that imports `engine.synthetic`, for the five names of ADR-071 §1. Import it by its own path; the package root does not. An unreadable binding is `GenerationInputsError("binding-altered")` now.
- **Routes**: owner `engine.workbench.generation_releases` (purpose "generation releases"; `routes.GENERATION_RELEASE_ROUTES`; `Runtime.generation_releases` is `None` in the shipped runtime, so each is a typed 503). Views: `frontend/src/operations/release-records.ts`.
- **Tests**: `tests/support/release_routes.py` (`MountedReleases`, `ReleaseRecordsInMemory`, `ReleasesProvider`); the browser server adds `connect_releases`, `end_release_operation` and `lose_releases_answer` (mirrored in `ServerCommand`). Removal mutants: `docs/build/reports/DATA03B-proof/mutants.py`.

## 2027-01-02T03:18:51Z — the Python suite runs in two parts (B81, ADR-329)

Read the note on CI of 2027-01-02T00:48:06Z with this change (kept as written). The part `python` is now `python-1`
(`make test-python-1`, the directories in the Makefile's `PYTHON_PART_1`) and `python-2` (`make test-python-2`,
everything else through `--ignore` of the same list). A new test directory needs no entry. `make test-python` runs both.

## 2027-01-02T04:09:51Z — DATA03B repair round 1 (ADR-330)

Read the DATA03B note above with these changes (kept as written).

- **Heads** (`heads.py`): `require_ahead` refuses `generation_superseded` unless a generation has every scope of the served release at the same commit or a later one. Ask it wherever a head could move. A rollback needs an operator decision.
- **Uses and epochs**: each scope needs a serve use at its own stored epoch (`gates.require_served`). A reader is judged by the uses that `PublicationSources.serving` states now, never by the ones in the manifest (`reading.standing_of`, `Mark`). Mark a release with `release_ref`, a candidate with `manifest_ref`.
- **Exact records**: a kind in `engine.canonical_commits.EXACT_PROFILES` is stored by `store_exact_record` with its exact body; `store_artifact` refuses it. The release manifest is the one such kind (`release-record/1`).
- **Withheld is as never was, for commands too**: a name that is there and one that is not get one answer, also while nobody can say. The codes of the head go through `projection.told(code, head_told)`.
- **The build keeps each scope's policy epoch** in its account (`epochs_at_build`); a generation from before is `build_epoch_unstated`.
- **References on the wire** have three members or all five: never send a null version or digest. A container must stand in one place of a document only: copy what is named twice.
- **Tests**: `tests/support/schemas.reaching_by_name` lets an oracle follow E201's references to C201. `action(...)` gives `blocked` for an owner's reason and `disabled` only for a missing permission.

## 2027-01-02T04:25:20Z — DATA03B repair round 2 (ADR-331)

A build finds a generation again only through `accounts.rests_on`: the same registry, and the policy epochs of its
build stated. Otherwise the same work is another revision. Whoever calls `publish` holds the tenant's lock and has asked
for the last validation and its root in the same transaction. Scripted rows are not undone by a refusal as PostgreSQL's
are: a loop over refused builds resets them in each turn.

## 2027-01-02T05:52:59Z — DATA06A engine.canonical_segments (ADR-332 to ADR-339)

- **`engine.canonical_segments`** (Django-free; no route, job kind or grant; nothing in production imports it) is the only writer of `canonical_segment` and `segment_member`. A set is one range of commits of one scope, one tenant and one exact retention policy, in six Parquet files: entities, assertions, closures, lineage, `key_index`, `reverse_index`. What no set holds is in `UNHELD`.
- **The rows stay the authority.** Ask `body_authority(generation)`: `relational_rows` or a refusal. Never make one list of accepted rows and `SegmentAssertion`s. The migration is 183's.
- **Writing**: `SegmentSets.write` (plan, stage, seal; call it again after any interruption) or its three parts. `cohorts` says how to cut a longer range. It needs a running job of the scope, a current `store` use under the range's policy, and READ COMMITTED. Locks: the scope's sets, its control row, then the kernel's.
- **Reading**: `SegmentReader.assertions`, `entities`, `resting_on`, `index_coverage`, at one cut. `None` is "there is no such record"; whatever is not known is refused. It does not judge the use of a record: the caller does.
- **Octets** are behind `SegmentStore` (create-only `put`, bounded `get`); no store is connected. Nothing is deleted: `SegmentSets.staged` lists every location that an attempt named, for 181.
- **PyArrow** is pinned and used in `files.py` only, loaded by the first file. A change of a column, field ID or order is a new `FORMAT`; `test_segment_files.py` pins the digest of the layouts.
- **Tests**: `tests/engine/canonical_segments/` (fixture `segment_world`, one database copy for each test); `tests/support/canonical_segments.py` has `FixtureStore`, which loses, damages, truncates and replaces.

## 2027-01-02T06:34:56Z — DATA06A repair round 1 (ADR-340)

Read the DATA06A note above with these changes (kept as written).

- **The uses of a caller have to name what they store.** `Authority(uses=(…))`: together every resource and field policy of the range, else `use_not_covering`. Any owner that stores, serves or copies records asks `engine.canonical_commits.require_parts_covered(needed, uses)` with `parts_of(binding)`; never compare them anew. An entity or a closure is covered by the `store` uses of the change of its commit.
- **Writing**: `SegmentSets.stage` needs a connection with no transaction open; it asks before each file whether the plan is the last one and the caller still may. `set_aside(..., decision)` is the way out of a plan that was never sealed. A plan proves the whole set before a byte is stored.
- **The store** gets a time limit with each call (`put(location, data, seconds)`, `get(location, version, most, seconds)`) and its late answers are none. Pass a `Traffic` to learn what was sent and read.
- **Sets before** are compared with the accepted rows, never read for a seal. One unavailable object closes its set for every reader. Another tenant is told nothing that it would not be told without a set.
- **Whoever writes `entity_anchor` or `assertion_closure` first** writes each row at a commit that a group made, or its scope gets no further set (D-DATA06A-9).
- **Tests**: `SegmentWorld.authority(uses=…)` and `narrowed(member, *kept)` for a use of less; `FixtureStore(named=…)` names versions.

## 2027-01-02T08:11:21Z — RES02A engine.resolution_candidates and the RES-C02 owner (ADR-342 to ADR-349)

- **`engine.resolution_candidates`** (Django-free; grants nothing) is the one search for candidates: which pairs of entities share a declared key, and what was not searched. It matches nothing, makes nothing a member and measures no recall.
- **Nobody in production writes an entity** (D-RES02A-1), and nobody says that a resolution policy is active (`PolicyStanding`, RES02B, D-RES02A-2). So in a real installation a population is empty and every task is refused. Never answer an empty or open search as "no match": ask `outcome_of`, and show every row of the account.
- **Before a task**: `declare_policy`, `freeze_population` (accepted assertions by name, at the tenant's latest vector). **The task**: `admit`, one kernel child job (`normalize`, payload `candidate-run:<id>`), run by `CandidateRunHandler`. The same task under another command continues it, partition by partition.
- **Passes**: `declared.RUNNABLE` (scoped identifier, native cross-reference) and `declared.UNAVAILABLE` with the reason of each other family. Whoever registers what a family needs moves it in the same change. A null is no key; a key is searched whole or left whole and counted; an unknown number is `null`, never 0.
- **Check 3 of D202** is `run_problems`: use it wherever a `CandidateRun` is written or read.
- **Telling**: a run is told whole while every assertion of its population may be used, and otherwise never was (ADR-347).
- **Locks**: the tenant's (advisory, class 164), then the kernel's.
- **Routes**: owner `engine.workbench.resolution_candidates` (purpose "resolution candidates"; `routes.RESOLUTION_CANDIDATE_ROUTES`; `Runtime.resolution_candidates` is `None` in the shipped runtime, so each is a typed 503). View: `frontend/src/knowledge/candidate-run-records.ts`.
- **Tests**: `tests/support/resolution_candidates.py` (frames and features in memory), `resolution_candidate_rows.py` (entities on PostgreSQL), `resolution_candidate_routes.py` (`MountedCandidates`, `CandidatesProvider`); the browser server adds `connect_candidates` and `end_candidate_run` (mirrored in `ServerCommand`). Removal mutants: `docs/build/reports/RES02A-proof/mutants.py`.

## 2027-01-02T08:56:23Z — RES02A repair round 1: what "complete" means (ADR-350)

Read the RES02A note above with these changes (kept as written).

- **Complete** (`algorithm_complete`, `candidates`, `no_candidates_in_searched_frame`) is said only when every eligible entity was looked at by every pass that has to look at it, and nothing is unknown. Change it in `accounting.outcome_of` only, and let `run_problems` and `runs.frame_problems` refuse what is false; the writer and each reader ask both.
- **An entity without a key**: *unseen* (the index does not hold its value, or its native state is no true absence) makes every partition of that pass `partial` with `null`; with a key in another pass that runs it is covered there; without one in any it is an `overflow`.
- **The index is not trusted**: eligibility is read from `assertion_version`. A row that is missing or differs is damage (`accepted_index_differs`): the freeze refuses, a run fails as transient, and the same task goes on after `canonical_projections.build` at the same vector. In tests build the generation after the data.
- **A side without anybody** is `blocked` and named. **How much there was** (`Frame.eligible`) is fixed in the frame and told first in the state.
- **A used-up limit of the task** is `deferred_budget` if pairs were found, and a new task with a larger limit goes on. Time: the same task.
- **A run without an outcome** is told with what was recorded up to its own number, never as complete (`told_of`, which gives a `Statement`). Past its deadline and without a live lease it is not open.
- **The lock** (class 164) is of the effect key, not of the tenant. Each transaction of an attempt, the last one too, asks uses, repairs, policy and generation (`CandidateRunHandler._stands`).
- The cross-reference family is `native_cross_reference_same_target` (`SAME_TARGET`).

## 2027-01-02T09:05:51Z — `make lint` is twelve targets (ADR-351)

`lint` depends on `LINT_STEPS` (`lint-ruff`, `lint-format`, `lint-mypy`, `lint-wire`, `lint-frontend`, `lint-prettier`, `lint-review-*`), and each can be run alone. `make lint` stops at the first failure; `make -k lint` reports them all, and so does the CI part `records`. A new check is a target in that list and a line in `LINT` of `tests/harness/test_harness_config.py`. Never pass `-j`.

## 2027-01-02T09:14:27Z — RES02A repair round 2: a stated value without a key (ADR-352)

Read the RES02A notes above with these changes (kept as written).

- **Unseen** is also an entity whose identifier lacks a part that the pass takes into the key (a declared qualifier, issuer, namespace or literal that is null or empty), whatever another pass has of it. ADR-352 §2 lists every way in which a stated value ends without a key: extend it with `passes._keys`.
- `Statement.unseen` says whether a searched partition met one; the state's word comes from it. Do not derive it from the status of the rows.
- `record_store.store_record` refuses a name that was taken meanwhile as `candidate_record_taken` (conflict, 409).

## 2027-01-02T11:28:54Z — RES04E the mounted repairs (ADR-353 to ADR-357)

`engine.workbench.repairs` (`RepairsOwner`, purpose `repairs`) mounts `res_c09_1` to `_8` and `res_c14_1` to `_5` over the one writer `engine.repair_runs`; `Runtime.repairs` is `None` in the shipped runtime (typed 503).

- **A command on a repair acts through `repair_runs.act_as_job` only**: a child job of the named root that is registered, claimed, used and finished in the command's one SERIALIZABLE transaction. Never queue a step for a person, and never write one without a job.
- **A reader takes `witnessed=False` in its snapshot and then `require_current`** in a second transaction (`RepairStore.read`).
- **Pause is refused** (`g4_transition_unapproved`). What a command rests on is in `basis_refs`, by kind: `ServingBarrier`, `RepairPlan`, `RepairRun`. An obligation's path ID is `projection.obligation_id`.
- **A planner of repairs** implements `PlannedRepairs` and is passed as `planner=`; without one a replan is 503.
- **A reader of stored records that no causal graph reads** (a receipt, a handle, a batch) asks `engine.workbench.held_records.held_records`. `CommitStore(holds=)`, `NativeHandlesOwner(store, holds)` and `NativeAcceptanceOwner(holds=)` take who answers; `None` refuses every such read. A new path that tells of a record asks the same.
- A record view whose collection has the part `history` shows its history there and not as the common table (`record-panel.tsx`).
- Tests: `tests/support/repair_routes.py` (`MountedRepairs` in memory, `StoredRepairs` on PostgreSQL); the browser server's `connect_repairs`.

## 2027-01-02T12:24:50Z — RES04E repair round 1 (ADR-358, ADR-359)

Read the RES04E note above with these changes (kept as written).

- **`act_as_job` returns `CommandDone(result_ref, made)`**; `made` is `None` when the command was done before. A receipt tells `result_ref`, never the run's last transition. A step that appends a transition has `command.ref` in its evidence; an obligation's evidence never has it.
- **`repair_runs.root_standing` is the one judgement of a root**, for a command and for what a reader is told. `change_accepted` says whether an undecided run waits for the record of its acceptance.
- **A refusal is made by `repairs.refusals`** (`problem`, `refused`). A new code of the writer needs its words in `TEXTS`; a test reads the codes from the source. `detail` is fixed text; places go into `field_errors`.
- **Bounds**: `require_tellable` (a plan that one answer could not hold), `SETTLING_ROOM` (evidence of an open action), `HOLDS_MAX` open runs of a tenant (the last place for an heir). What a page says beside an item is `serve_page(beside=)`.
- **`held_records`**: use `weighed`, `batch` and `handle`, and ask nothing when `nothing`. `StoredBatches(store, holds)` takes who answers too. `ReleaseHolds`' `HeldNow` has `nothing`; a double needs it.
- **A planner that raises or gives another record is 503** `repair_planner_unavailable`, for `containment` and `plan`.
- **The assets are built by `frontend/build.ts`** (`npm run build`). A component that is loaded on demand takes React and the shared parts from `src/shell/shared.ts` only, gets an entry with the plugin `fromShell` and a route in `engine.workbench.routes`, and has a limit in `layout-accessibility.spec.ts`. `record-panel.tsx` is the first.

## 2027-01-02T12:41:18Z — RES04E repair round 2 (ADR-360)

Read the two RES04E notes above with these changes (kept as written).

- **The limits are asked of people only.** `RepairRuns.request` and `advance` record a worker's repair whatever the number of open ones (above `HOLDS_MAX` everything of the tenant is withheld) and whatever the size of its plan. Whoever acts for a person calls `repair_runs.require_within_limits(conn, context, run, added=)` after the step, in the same transaction. Never put such a limit into the writer.
- **What time or others can change is judged of a new command only**: in `work`, or in `act_as_job(..., first=)`, which is asked before the job is registered.
- The room of an open action (`leaves_room`) is asked of what is added, never of what is stored.
- A place of the commit list is its caller's (`PLACES_EACH`, `CALLERS_MAX`); another caller's is 410.
- A double of the kernel gives `JobState` values only.
- A code in a record view is worded by `frontend/src/catalog/omission.ts` only; the one code left as it is names an item of a page.
