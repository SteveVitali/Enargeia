# Enargeia research and canonical specification program

> Current phase (2026-11-16T17:05:12Z): **v0.9.1 build AUTHORIZED and IN_PROGRESS.** Build checkout and read boundary: docs/build/planning/v09/SETUP.md; live state: docs/build/LEDGER.md; chain: docs/tickets/00_MANIFEST.md. Research, design and decomposition stay DONE. Code and isolated testing only; no source/held/external/paid/deploy/publish/merge action is authorized.


Canonical repository: `/Users/stevenvitali/Enargeia`.

Before any repository discovery, use exact named paths. Do not run repository-wide
`rg --files`, `find`, `ls`, `tree`, broad globbing or `git status`, even with output filters:
held-file metadata restrictions apply during bootstrap too. Read the exact recovery files
below. If an assigned path is missing, report that path to the coordinator instead of
searching the repository. The coordinator supplies exact skill/input paths in dispatch.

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
any ledger (record `provided: yes/no`); every date comes from `date -u`. Before validators or scanners, establish an isolated/allowlisted read boundary that excludes held files and metadata. The standard checker traverses repository metadata; never invoke it directly here while that boundary is unresolved. Record exact projected inputs and their hashes; do not weaken checks or claim unrun passes. Future history checks require the same boundary resolution.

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

The build runs in a fresh clone of published `origin/main` (no held files or held metadata). Inside such
a clone, ordinary engineering reads (`git status`, `rg`, `ls`, tests, validators, CI) are allowed; the
no-enumeration rule at the top of this file stays absolute for the original `/Users/stevenvitali/Enargeia`
checkout, which build work never touches. The build grants code and isolated testing only: no source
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
  `f0_validator().validate(instance, uri[, fragment], version=, digest=)` is the only schema validator: JSON Schema 2020-12
  via pinned `jsonschema`/`referencing`, offline in-memory projections of registered bodies only, ECMA-262 `pattern`
  (`regress`), `format` annotation-only, plain-JSON instances only (a FUND02 `JsonNumber` is refused: convert a FUND02
  value with `json_instance(value)`, exact or `InstanceError`). Locate a failing keyword by `ValidationIssue.entry_uri` /
  `keyword_location` (absolute, through `$ref`), never by `schema_path` (it omits `$ref` steps). Do not add a
  second validator or call `jsonschema` directly. `run_c202_adapter(sem00f.load_fixture(realm="synthetic-fixture"))` runs
  the 83 C202 cases, each also checked against its pinned original row digest; a report passes only for exactly the
  pinned `C202_ASSIGNMENTS` (call it from tests; the package never
  imports SEM00F). Structural only: no runtime eligibility,
  mutation-guard enforcement, source truth or authorization.
- The data fixture corpus (DATA00F1, ADR-022/023): `engine.data.data00f1` — `FixtureFactory.load(*, root=REPO_ROOT, registry=f0_registry(), validator=f0_validator())` loads the three pinned documents (wrong/missing bytes refuse) and `.corpus()` produces the 30-record immutable `FixtureCorpus` in `F1_SELECTIONS` order (`f1_fixture(**kwargs)` is the one-call form). `corpus.record(selector)`/`corpus.generation()` give `FixtureRecord` handles; `record.entry()`/`record.body()`/`record.identity()`/`factory.document(doc)` return only deep copies. `record.body_digest`/`computed_body_digest` are declared/recomputed digests — `fixture-python-json-ascii/1` for records/registry-additions/schema-examples, FUND02 `logical-artifact/1` for correction `artifact` identities — both via `engine.foundation.fund02.producers` (never a second digest). `corpus.problems` collects typed defects; `require_clean()` refuses while D-DATA00F1-1 stands. `factory.resolver(accepted=sem00f.load_fixture(realm="synthetic-fixture").registry)` resolves `{kind,id,version,digest}`/`{kind,id}`/owner refs under the E201 `reference_resolution` order across all layers and raises `RefError` — never substitute bodies. `a3_binding(corpus, resolver)` requires the resolver and yields exactly the four approved A3 fields; it is not an authorization or eligibility claim. Production code never imports `engine.semantics.sem00f`; the accepted registry is injected structurally (`resolve_json`/`resolve_native`).

- The authenticated workbench shell and closed E201 registry (ADMIN01A-1, ADR-024): `engine.admin.admin01a` mounts the single-process Django shell on FUND03 primitives only — `BrowserSecurityMiddleware` + its closed `RouteTable` + `DJANGO_SECURITY_SETTINGS` (`check_settings` asserts `settings_problems == []`), `IdentityAuthority` sessions bound through `identity_mount` (the session carries only the session secret; login/reauthenticate cycle the key and rotate the CSRF secret; logout revokes and flushes), `MailSink` for fixture `Delivery`s. `capabilities.load_registry()` reads the SHA-256-pinned `E201-capabilities.json` + `operation-owners.json` and registers the fixed denominator: 84 capability entries, 478 operations, 478 canonical routes plus 17 route aliases dispatching to their canonical operation and 9 pruned operations kept as `unsupported`. Only a construction-time injected `OperationProvider` can make an operation `available`; every unlanded route answers 503 `dependency_unavailable` naming its owning ticket (and producer capability where they differ). `problems.problem`/`problem_response` is the only error emitter (closed 14-code `urn:enargeia:engine:error`); `contracts` carries the E201 `Ref`/`Progress`/`ActionAvailability`/`Operation` types. No ORM domain path, no model admin, no privileged SSR, no Node/React (115b), no writer grants.
