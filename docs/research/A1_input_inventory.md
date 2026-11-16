# A1_input_inventory — Inputs, provenance, recovery, and persistence

Stream: A — Foundation and input recovery  
Researched: 2026-10-14 UTC  
Author: `/root/a1_inventory`; read-only local search by `/root/a1_inventory/companion_search`  
Ledger rows covered: A1  
Confidence overall: high for inspected local bytes, archive integrity, and documented authority; medium for original bundle lineage because its local arrival mechanism and original source-chat bytes were not independently established  
Inputs: A1 brief; meta-plan §§1–3, 8–12; conventions; decisions Q-1/Q-2 and answered Q-6 and pending Q-3–Q-5; A1 outline mappings; strategy introduction, relevant companion/limitations passages, §§7, 21–22, 25–26, Appendices A–D; recovered local ZIP; local synthesize-spec SKILL.md and modes/run.md. Exact versions are in the manifests below.  
Allocated requirements: REQ-PROV-0001 through REQ-PROV-0049; none emitted.

The strategy and every companion category it promises are now available locally. A ZIP appeared in the project during A1, after the first filename search; its embedded strategy exactly matches the preserved original. This resolves local companion availability, but does not recover the original chat transcript or establish the ZIP's chain of custody. The package contains research notes and proposed contracts, not the underlying bulk datasets or evidence of commercial viability. The project is already a Git checkout; the plan's earlier statement to the contrary is stale.

## Scope, method, and evidence locators

This unit inventories inputs, their authority, reproducibility limits, recovery options, and persistence. It does not select a market, validate current external source/competitor facts, admit data commercially, produce a canonical specification, execute bundled code, initialize Git, publish, purchase, contact prospects, or start another unit. The current founder direction permits deep research before scope selection. Prior source statements are not upgraded to current observations by copying them into this note.

The A1 worker read the required contract and relevant strategy passages; inspected all bibliography entries; hashed the project inputs and explicitly named precedent/skill files; delegated bounded filename searches; inspected ZIP member names, types, sizes and bytes before extracting only Markdown/JSON/CSV; parsed the structured companions; compared manifest hashes, CSV/JSON pairs and bibliography metadata; independently recalculated the three economic scenarios from their stated inputs; and read Git state without mutation. The 140 linked external pages were not fetched. The bundled Python was inspected as text and was not executed or extracted.

Retained evidence lives under `/Users/stevenvitali/Enargeia/docs/research/A1_artifacts/` after coordinator installation:

| Locator | What it retains |
|---|---|
| [input_manifest.json](A1_artifacts/input_manifest.json) | Point-in-time hashes, sizes, inspection depth and authority for 23 project files and 13 named external skill/precedent/instruction files; source-mirror and Git observations at 15:45:08Z. |
| [input_snapshot_manifest.json](A1_artifacts/input_snapshot_manifest.json), [input_snapshots/](A1_artifacts/input_snapshots/) | Eleven byte-preserving captures of the brief, authority documents, review and skill contracts at 15:49:02Z, plus later DECISIONS/OUTLINE_TRACE captures preserving answered Q-6. Captures preserve this note's evidence; live coordinator files own current state. |
| [bundle_manifest_verified.json](A1_artifacts/bundle_manifest_verified.json) | All 25 ZIP members, computed hashes/sizes, retained paths, safe-member inspection and extraction record. |
| [bundle_checks.json](A1_artifacts/bundle_checks.json) | Independent internal-integrity, row-count, reference, CSV/JSON and three-scenario arithmetic checks at 15:48:11Z; explicit exclusions. |
| [local_search_report.json](A1_artifacts/local_search_report.json) | Search roots/commands, initial results, excluded surfaces and later local-availability correction. |
| [coordinator_remote_recovery.json](A1_artifacts/coordinator_remote_recovery.json) | Coordinator's actual thread-read error and browser-policy denial; recorded 15:44:28Z, exact per-call timestamps unavailable. |
| [git_state.json](A1_artifacts/git_state.json) | Read-only Git status, tracked paths, log, configured remote and limited filesystem metadata. |
| [execution_authorization_relay.json](A1_artifacts/execution_authorization_relay.json) | Latest execution instruction relayed by coordinator, separated from the Q-1/Q-2 decisions. |
| [strategy_bibliography_derived.json](A1_artifacts/strategy_bibliography_derived.json) | Newly generated locator index from the strategy, created before ZIP recovery; explicitly **not** recovered `sources.json` and not independent corroboration. |

The original ZIP remains untouched at `/Users/stevenvitali/Enargeia/commercial_event_factory_research_bundle.zip`; a byte-identical durable capture is [original_bundle.zip](A1_artifacts/original_bundle.zip). The original ZIP capture also preserves the unexecuted Python member without relying on the root copy remaining in place. The extracted text/data remain historical reference captures. No bundled file has authority to override the founder or the current research program.

## Findings

### F1 — The available strategy has stable, matching local identities

Claim: The preserved strategy, the previously recorded input hash, and the strategy inside the locally recovered ZIP identify identical bytes.

Status: VERIFIED  
Observation type: directly inspected implementation  
Evidence: `/Users/stevenvitali/Enargeia/docs/0_commercial_event_factory_strategy.md`; `docs/planning/INPUTS.json`; `input_manifest.json`; `bundle_manifest_verified.json`. The strategy declares version 1.0, prepared 2 October 2026; it is 205,713 bytes with SHA-256 `e32b209961ea718225e7bf92e931a3662ca742e0e249b2c1858d690e396e25d5`. The ZIP member was compared byte-for-byte. Its Appendix D has 140 unique source entries and matching Markdown definitions; all 135 distinct body citations resolve. Recovered `sources.json` has 140 unique IDs and keys; titles, URLs, source types and stated access dates match the strategy bibliography.

Retrieved: local manifest 2026-10-14T15:45:08Z; bundle checks 2026-10-14T15:48:11Z.  
Limitations / counterevidence: Matching hashes prove byte identity, not author identity, research accuracy, original download provenance, permission, or current freshness. The bibliography says its pages were consulted on 2 October; A1 did not revisit those pages.  
Implication for the spec: Preserve this strategy as the stable research input. Use its source IDs as legacy locators with dated evidence labels; record new source observations separately. Do not silently replace it with the extracted copy or treat the derived locator index as a second source.  
Outline delta: CONFIRMS OL-APP-D and OL-SEC-26 — retrievable local input identity and a complete internal citation map are available.

### F2 — All promised companion categories are locally available, while original-chat provenance remains incomplete

Claim: The local ZIP supplies the promised companions, but current original-chat access is inaccessible and the ZIP's arrival mechanism is unestablished.

Status: PARTIALLY VERIFIED  
Observation type: observed operation  
Evidence: `local_search_report.json` records no relevant bundle or companion found in the initial filename searches of Downloads, Documents, project mirrors and Enargeia. The coordinator subsequently reported the new root ZIP; A1 directly observed it at 2026-10-14T15:46:35Z. It is 119,938 bytes, SHA-256 `a71fce1399eac75846c1ec8ca76864e7072ab66b30e50229bbd5cf5fd5648f2e`; observed filesystem mtime was 15:45:24.579935Z. `bundle_manifest_verified.json` inventories 25 safe regular members totaling 384,064 uncompressed bytes. All 24 entries in the bundle's own manifest match computed hashes and sizes; the manifest itself is the sole unlisted member and has its hash in the A1 manifest. All eight CSV/JSON pairs agree after scalar values are stringified; CSV decoding uses UTF-8 with BOM handling.

The original conversation locator is `https://chatgpt.com/c/6abefaaa-5794-83ea-85a8-631cc6649328`, reported in DECISIONS as **Identify AI Business Opportunities**, with `sandbox:/mnt/data/commercial_event_factory_research_bundle.zip`. The current coordinator capture records `read_thread` returning `cloudflare_challenge`; browser navigation was denied because the admin-enforced policy could not be verified. No alternate network/browser workaround was attempted. The A1 worker read that capture, not the original conversation. Earlier conversation-content findings remain historical reports in DECISIONS.

Retrieved: first direct local ZIP observation 2026-10-14T15:46:35Z; internal checks 2026-10-14T15:48:11Z; coordinator capture recorded 2026-10-14T15:44:28Z.  
Limitations / counterevidence: The initial negative search was bounded, and was overtaken by new local evidence; it is not a continuing absence claim. ZIP timestamps and filesystem mtime do not authenticate source or transfer history. Matching the strategy and internal hashes strongly supports version consistency, but is not proof that these are the exact original-chat ZIP bytes. No independent original ZIP hash or successful source-chat download exists in this evidence set.  
Implication for the spec: Admit the archive as an inspected local historical research input, with incomplete transfer provenance. Original-chat access need not block independent research. If the original file or an authenticated transfer record later becomes available, compare hashes and append a reconciliation; preserve any differences instead of overwriting this evidence.  
Outline delta: EXTENDS OL-SEC-26 and OL-APP-D — recovery now includes machine-readable companions; unresolved original-chat provenance is explicit.

### F3 — The recovered companions are research seeds with explicit limits

Claim: The recovered package improves access to research structure without supplying the missing empirical evidence behind source, market, quality or operating claims.

Status: VERIFIED  
Observation type: documented statement  
Evidence: Recovered README, CODEX_HANDOFF, `sources.json`, source/competitor inventories, research observations and quality checks; strategy evidence contract, §25.3 and Appendix A. All 36 source-inventory rows set `complete_dataset_profiled` to false and commercial admission to “Unresolved; source-specific access and rights review required.” R013/R016 are labeled limited parsed Chicago samples; other rows are documentation/catalog entries. R identifiers are internal research IDs, not verified upstream keys. Competitor rows state “Advertised; not independently audited.” `research_observations.json` contains ten analyst summaries, not raw downloaded records. Prospective-customer entries are hypotheses, with no outreach or buying interest verified. `quality_checks.json` explicitly limits itself to document QA; its statement that an arithmetic script was executed is historical author-reported evidence, not an A1 execution result.

Retrieved: bundle inspection 2026-10-14T15:47:01Z–2026-10-14T15:48:11Z; exact retained per-member read timestamps are in `bundle_manifest_verified.json`.  
Limitations / counterevidence: The archive is useful and internally consistent; it should not be dismissed as valueless. It preserves candidate probes, evidence limitations, test cases, formulas and citations. Nevertheless, duplicated narrative/JSON/CSV representations are one research lineage, not multiple independent confirmations. Current availability, terms, prices, schemas, populations and vendor performance have not been revalidated.  
Implication for the spec: A2/A3 can consume the companion seeds. A4/B/C must establish actual source particulars before dependent contracts; D/E must establish comparable market evidence. The strategy's phase labels and proposed ADRs cannot preselect Florida/Chicago or supersede the current research breadth.  
Outline delta: CONFIRMS OL-APP-A, OL-APP-D and OL-SEC-26 — recovered records retain their original limited evidentiary force.

### F4 — The original research limitations survive bundle recovery

Claim: The available inputs explicitly withhold the source, commercial and operating observations needed to substantiate a production or investment claim.

Status: VERIFIED  
Observation type: documented statement  
Evidence: Strategy introduction, §§1.2, 7.2, 10.3, 24.3, 25.1–25.3, 26 and Appendices A/C/D; recovered README and `evidence/research_observations.json`. The limitations are enumerated in the missing-evidence register below.

Retrieved: strategy identity captured 2026-10-14T15:45:08Z; recovered bundle inspected by 2026-10-14T15:48:11Z.  
Limitations / counterevidence: These are verified statements of the dossier's limits, not a fresh finding that every source is currently inaccessible or a market is infeasible. The dossier reports failed Florida container/binary retrieval; it explicitly rejects interpreting that as a general institution outage. Chicago samples were small, parsed and nonrandom. No source response captures, query/sample selection transcript, raw sample rows, or denominator sufficient to reproduce those exact observations is in the 25-member package.  
Implication for the spec: Keep unobserved claims gated. Reacquisition today can produce new evidence; it cannot recreate historical publication or observation time. A research note can be accepted while these observations remain open.  
Outline delta: CONFIRMS OL-APP-A and OL-SEC-26 — limitations remain load-bearing after recovery.

### F5 — Current operator directions and program authority override the seed strategy

Claim: The current operator decisions require evidence-led scope selection and deep alternatives, while the planning packet defines process rather than completed research or ratified product behavior.

Status: VERIFIED  
Observation type: operator report  
Evidence: Captured DECISIONS Q-1/Q-2; meta-plan §§1–3 and 8–10; ledger at the A1 dispatch; coordinator execution-authorization relay. Q-1 says “Decide scope after source research.” Q-2 calls for deep alternative entry-market and growth research, permits replacing Florida/Chicago, leaves budget/founder involvement/time flexible, prefers total starting monthly cash cost in the hundreds, prioritizes quality, and requires active founder participation with timely consequential questions. The current execution instruction, relayed exactly in `execution_authorization_relay.json`, authorizes proceeding in this session; the coordinator chose fresh contexts per unit.

Retrieved: initial captured documents 2026-10-14T15:49:02Z; answered Q-6 and execution authorization reread in current DECISIONS and captured at 2026-10-14T15:54:51Z. The original user-message transcript was not independently reread.  
Limitations / counterevidence: The total-cost interpretation explicitly covers research/build/model tools, initial operations, acquisition and source fees, with recurring and one-off spending and separate noncash founder time. This is a flexible preference, not a purchase authorization or a hard cap. The original mature ten-hour weekly operating model is a thesis to examine, not a present research cap. Q-3 market/scope, Q-4 design tradeoffs, and Q-5 ratification remain pending. The founder subsequently answered Q-6 exactly: “US-centered, with international screening.” The later DECISIONS capture records a US-centered deep comparison, initial international screening, and additional contracted depth when evidence could materially change entry selection or expansion design; a screen is not full feasibility validation. No scope exclusions are currently authorized.  
Implication for the spec: Retain deep alternatives and founder gates. Treat bundle ADRs, phases, stack choices, prices and Florida-first language as proposals. Current authorization permits research/design work; it does not authorize outreach, purchases, publication, production builds, or self-ratification.  
Outline delta: CONFIRMS OL-USER-01 and CORRECTS any fixed-market reading of OL-SEC-26 — a narrower old handoff cannot override current decisions.

### F6 — The project is already versioned in Git, but the research packet is not yet tracked

Claim: The project is a Git checkout with the original strategy tracked, contradicting the meta-plan's “not yet a Git checkout” statement.

Status: VERIFIED  
Observation type: directly inspected implementation  
Evidence: `git_state.json`: root `/Users/stevenvitali/Enargeia`; HEAD `6aea45a936d33a99d96b47d3f1d3c36397f067e6`, commit timestamp 2026-10-14T11:06:19-04:00, subject `Merge pull request #1 from SteveVitali/add-initial-docs`; configured origin `https://github.com/SteveVitali/Enargeia.git`. `git ls-files` lists only `docs/0_commercial_event_factory_strategy.md`. The planning files and newly appeared ZIP were untracked at inspection. Captured meta-plan §10 states the opposite checkout status.

Retrieved: initial Git observation 2026-10-14T15:45:08Z; fuller status captured 2026-10-14T15:48:11Z.  
Limitations / counterevidence: Commit and filesystem timestamps are metadata, not authenticated creation provenance. Neither A1 nor the coordinator reports initializing Git during this execution. No remote availability, repository visibility, remote synchronization, independent backup, or restore capability was checked. A configured origin is not proof that current untracked work is backed up.  
Implication for the spec: Coordinator should correct the stale planning statement, preserve the initial observation, and establish intentional local versioning of reviewed research outputs. Do not initialize a second repository. Stage/commit only reviewed eligible files when adopting the persistence recommendation; committing locally and pushing/publishing remain distinct actions.  
Outline delta: CORRECTS OL-USER-01 and the A1 persistence premise — the appropriate action is to use the existing checkout, not plan a future initialization.

### F7 — Read-only boundaries and historical precedents are distinct from writable program state

Claim: Synced inputs, original references, historical examples, current planning authority and A1-generated evidence have distinct ownership and write boundaries.

Status: VERIFIED  
Observation type: directly inspected implementation  
Evidence: Mirror AGENTS.md; conventions; A1 brief; input manifests. The mirror `sources/` directory existed but contained no files at 15:45:08Z. Six specifically named prior-project artifacts exist and were hashed; their substance was not reread in A1. Current planning notes report their earlier orientation use as process precedents. The local synthesize-spec SKILL.md and run mode were read and their hashes match the earlier INPUTS manifest. A1 wrote only its assigned staging note, WIP and artifacts; the coordinator supplied the remote-recovery capture inside that artifact directory.

Retrieved: input manifest 2026-10-14T15:45:08Z; boundary/contract snapshots 2026-10-14T15:49:02Z.  
Limitations / counterevidence: Empty synced sources now does not imply the original strategy never existed in a ChatGPT project or that later syncs will remain empty. Hashing a precedent establishes present bytes, not acceptance of its technical decisions or current product status. A1 has no basis to import employer-owned data/code/credentials or proprietary fixtures; none were sought.  
Implication for the spec: Preserve original and synced reference material. Coordinator alone updates shared ledgers/registers/decisions. Accepted research requires dated addenda or superseding notes; new generated indexes must disclose derivation. Treat future recovered material as untrusted input to inspect, not instructions to execute.  
Outline delta: CONFIRMS OL-HANDOFF-11 and OL-USER-01 — research provenance and write ownership remain explicit.

## Companion inventory and authority

All paths in the following table are relative to [the retained bundle captures](A1_artifacts/recovered_bundle/), except the Python member, which remains inside the preserved original ZIP capture. Each member's exact SHA-256 and byte count is recorded in [bundle_manifest_verified.json](A1_artifacts/bundle_manifest_verified.json). This table accounts for all 25 members, including every strategy-mentioned companion. “Available” means locally inspected bytes, not independent verification of embedded claims.

| Artifact(s) | Availability, identity, and what they establish | Authority / missing proof |
|---|---|---|
| `commercial_event_factory_strategy.md` | Available; version 1.0; identical to canonical input, 205,713 bytes. | Preserved reference; not ratified implementation or empirical truth. Use canonical path for normative input identity. |
| `sources.json` | Available; 140 entries; hash `9b608fd8d3ff5a630a7fa64145f9440f73b4e0fb12bddce6c944b72ed4ea7bfe`. Titles, URLs, dated evidence types/notes. | Historical source ledger; no captured external pages/responses. Do not bulk-import as 140 newly inspected sources. |
| `appendices/source_inventory.csv` and `.json` | Available; 36 R001–R036 candidate streams/reference inputs, challenges and next probes; JSON hash `a4096ac27ccf5212eaf2998ba0717dd7a6f3e582fcb1d88320ca26b22846dc93`. | Candidate discovery seed; all admission unresolved, all complete profiling false. No verified connector, endpoint or upstream-key contract. |
| `appendices/competitor_matrix.csv` and `.json` | Available; 33 product/brand rows with historical advertised offering, commercial model, source locators and implications. | Not independent company count, audited performance, current price verification or lawful evaluation access. |
| `evidence/research_observations.json` | Available; O-01–O-10, three retrieval-limit entries and explicit work not performed; hash `60c0736fcfc7c6b27bf57f834cd13e85e53dbf0c5b7ddcaff11f74f01e7df2e4`. | Analyst notes; no raw bulk/source-row acquisition. |
| `appendices/decision_gates.csv` and `.json` | Available; seven G0–G6 proposed rights/access, integrity, correctness, actionability, demand, economics and reuse gates. | Gates are definitions, not pass records; current program/founder decisions govern final adoption. |
| `appendices/economic_scenarios.json` | Available; three scenarios plus acquisition, sample-size and labor illustrations; hash `c8ee42a4b887418394974df9068019b6b351bcc6728f01cd88b95b60fe01ed61`. A1 independently recalculated the three scenario totals and they match. | Hypothetical inputs; no achieved customers, retention, costs, margin or founder workload. Arithmetic agreement cannot establish the inputs. |
| `tools/economics.py` | Available inside ZIP; 4,469 bytes; hash `18a7ce24aae3eafe373d64aa8dd32d40c0fc187b0849fe24686f1ef5f9ba6170`. Read as text; standard-library reproduction formulas present. | Historical calculation code; not extracted/executed by A1, no pinned interpreter or captured historical execution log. |
| `appendices/implementation_work_packages.csv` and `.json` | Available; W01–W20 with dependency and acceptance seeds. | Not build tickets, not current research-unit authority, not implementation proof. Decomposition remains later work. |
| `appendices/counterexample_test_cases.csv` and `.json` | Available; T01–T24 semantic/security/delivery cases. | Test specifications, not executable fixtures or passed tests. |
| `appendices/architecture_decisions.csv` and `.json` | Available; ten proposed ADRs and revisit criteria. | Proposals, not founder decisions or selected architecture. |
| `appendices/validation_backlog.csv` and `.json` | Available; ten decision-changing questions with evidence needs. | Unperformed empirical work; route through current units and observation register. |
| `appendices/prospective_customer_examples.csv` and `.json` | Available; ten named organization hypotheses. | No verified interest, contacts, budgets, purchase commitments, buyer count or outreach authorization. |
| `CODEX_HANDOFF.md` | Available; 3,479 bytes; hash `ad8e3a3b37f6f38645c467854e47fa88d557ba138d478d12cf66d86765b2ace8`. Historical handoff and companion descriptions. | Reference instructions subordinate to current user/program; not the future canonical decomposition handoff. |
| `README.md` | Available; dated package inventory and limitations. | Package guide; its contents/counts were checked where reported above, not independent evidence. |
| `quality_checks.json` | Available; document QA declarations/counts. | Historical QA claims only. A1 independently checked specified subsets; it did not rerun all original checks. |
| `manifest.json` | Available; 24 entries match observed hashes/sizes; excludes itself. | Internal integrity reference, not signed provenance. A1's external manifest hashes all 25 members. |

The bundle explicitly says it contains no licensed competitor dataset, scraped national database, or production implementation. Their absence is expected, not a failed recovery. Future §26.1/26.3 outputs—ADRs finalized from evidence, exact admissions, real permitted fixtures, executable schema/interface contracts, deployment/security design and a dependency-ordered build backlog—are prospective deliverables, not promised completed companion files.

## Available program inputs, precedents, and write boundaries

Exact full paths, hashes, byte counts and inspection depth for each named input are in `input_manifest.json`. Abbreviated groups here do not hide additional authority.

| Available material | What it establishes | Authority and boundary |
|---|---|---|
| `docs/1_meta_plan.md` | Version 0.1 research/design scope, depth, gates, readiness and process. | Program authority subject to current founder decisions; coordinator edits. Its Git assertion needs correction. |
| `docs/planning/DECISIONS.md` | Q-1/Q-2/Q-6 exact words and interpretations; pending Q-3–Q-5; execution authorization and historical recovery report. | Current operator-decision register; coordinator updates actual answers only. A1 retained an initial snapshot plus a later Q-6/current-execution capture. |
| `docs/research-ledger.md` | A1 in progress; no completed contracted unit at capture; current next-unit/owner/change history. | Sole unit-status authority. Historical setup digest saying “all open” is stale once dispatch occurs. |
| `docs/planning/units.json` and generated `WORK_UNITS.md` / `briefs/A1.md` | Work contracts/dependencies; readable projection; exact A1 dispatch contract. | units.json owns contract metadata; WORK_UNITS is generated; worker reads bounded brief and does not alter shared catalog. |
| `docs/OUTLINE_TRACE.md`, conventions, register README and CSV registers | Seed obligation mapping, evidence/acceptance contract, source/finding/observation/dispatch/resource/requirement schemas. | Coordinator-owned coverage and shared evidence accounting; sources.csv was only a header at A1's initial read. |
| `docs/planning/INPUTS.json`, RESUME, setup digest, README, planning tool and review | Historical hashes, procedures, navigation, structural validation and prior review/repairs. | Supporting/generated planning artifacts. Review records five repaired findings closed at 15:30:48Z; that is planning review, not market proof or founder ratification. |
| `~/agent-skills/skills/synthesize-spec/SKILL.md` and `modes/run.md` | Current one-unit/fresh-context, evidence-note and single-writer workflow. | Read external execution contracts; no shared-skill changes. Coordinator adapter controls shared ledger closeout. |
| Rhēma ledger and decomposition handoff; HarnessHarness meta-plan and ledger; Eleutheria gap audit; Episteme planning ledger | Six files named by meta-plan §12 exist; hashes retained. | Historical process examples; A1 checked existence/bytes only. Earlier orientation lessons are reported context, not a fresh substantive audit. No Enargeia tech or market conclusion inherited. |
| decompose-spec, orchestrate-build, build-memory layout and validator | Named future-stage/process references exist; hashes retained. | Hash-only inventory in A1; no decomposition, build or skill edits. |
| ChatGPT project mirror AGENTS.md and `sources/` | Read-only sync boundary; empty sources directory at inspection. | Synced sources may be replaced. Never edit/rename/move/delete them; do not rely on the mirror as durable research storage. |
| This note, WIP, manifests, derived index and captures | New A1 research evidence and proposals. | Worker owns assigned staging outputs only; coordinator installs, independently accepts and merges proposals. Generated captures never silently become authoritative originals. |

The precedent paths are `/Users/stevenvitali/Rhēma/docs/2_research-and-design-ledger.md`, `Rhēma/docs/6_ticket-decomposition-prompt.md`, `MetaHarness-harnessharness/docs/3_MetaHarness_Meta_Plan_and_Research_Ledger.md`, `MetaHarness-harnessharness/research/LEDGER.md`, `Eleutheria/docs/research/_meta/GAP_ANALYSIS.md`, and `Episteme/docs/build/planning/2026-09-30_planning-ledger.md`, all relative to `/Users/stevenvitali/` after the first fully qualified path. No contents from unrelated filename matches were opened.

## Missing-evidence and recovery register

The promised companions are **available**; the following gaps concern lineage or evidence they never supplied. These distinctions prevent treating a missing historical record, an intentionally absent dataset and an unperformed experiment as the same problem.

| ID | Missing or inaccessible evidence | Consequence and next owner/action |
|---|---|---|
| M-A1-01 | Original chat transcript and authenticated transfer record/original ZIP checksum. | Exact original-chat lineage remains unknown. Coordinator may reconcile if normal authorized access resumes or the user provides provenance; no workaround or new prompt is needed to continue independent units. Only claims of exact original-chat recovery remain restricted. |
| M-A1-02 | Original external response captures, retrieval logs, raw Chicago sample rows, selection/query details and denominators. | Historical observations cannot be independently reproduced from summaries alone. A4/B3 specify capture/sample protocol; C4 conducts new permitted observations. New rows must carry current timestamps and must not be labeled recovered 2 October evidence. |
| M-A1-03 | Complete Florida extracts and profiles, Sunbiz complete extract, Chicago permit bulk profile, source-wide counts or representative error estimates. | Original research explicitly did not obtain/profile these. C1–C5 and applicable C branches must inspect real permitted data before adapter/schema claims. Failure in the original container is not proof of general unavailability. |
| M-A1-04 | Current endpoints, source permissions/terms, exact schemas/keys/update semantics, library versions and comparable current competitor packages. | Source IDs and URLs are dated seeds. A3/B1/C and later G1 refresh relevant facts before implementation and commercial admission; no A1 external-fact validation claimed. |
| M-A1-05 | Longitudinal publication-lag observations, production-scale collection, prospective forecast outcomes, representative entity-resolution/event evaluation, bounded review/maintenance measurements. | No freshness, predictive accuracy, full-coverage or low-workload promise established. B3/C/I/G6 own prospective protocols and actual evidence; elapsed time cannot be backfilled from application/effective dates. |
| M-A1-06 | Customer interviews, signed commitments, independent payments/renewals, paid acquisition cohorts, measured keyword volumes, audited competitor comparisons, Census buyer counts or representative buyer survey. | No demand, reachable customer total, acquisition economics, useful lead-time advantage, contactability or profitable scale established. B2/D/E/I3 route comparable market work; any external outreach or spending remains separately authorized. Named examples and illustrative 180-customer arithmetic are not a TAM estimate. |
| M-A1-07 | Legal opinion and exact source/use-specific admission determinations. | Public availability is not a transferable downstream-rights grant. B1/F1 own framework and intended-use decisions; present bundle grants no third-party rights. |
| M-A1-08 | Historical economics execution log/interpreter version and realized cost inputs. | Formulas/script are present and three scenario totals reproduce independently, but this is not measured economics or proof of the original execution environment. B2/G6 replace assumptions with explicit measured/ranged inputs. |
| M-A1-09 | Confirmed durable independent backup/restore evidence for new research. | Git history currently covers only the strategy; untracked packet and captures require intentional persistence. Coordinator selects the private versioning/backup arrangement and records a restore check before relying on it. |

The strategy also deliberately withholds probabilities of reaching $10,000/$100,000 MRR, obtainable customers, actual opening accuracy, actual cost per valid event and reliable founder hours at scale. None is inferred here. Appendix C's refresh cadences are proposals; A1 created no scheduled collection or automation.

## Alternatives, strongest countercase, and recommendation

Recovery options use the same criteria: preserved source identity, evidentiary completeness, reproducibility, privacy/permissions, and progress of independent work.

| Option | Assessment |
|---|---|
| Wait for source-chat access before doing any research | Could strengthen transfer provenance, but current tools cannot access it and waiting would not provide the raw datasets the bundle lacks. No need to block independent work. |
| Use only the standalone strategy and reconstruct companion files | Was a defensible fallback before the ZIP appeared. The derived bibliography is labeled reconstruction. Now inferior because the actual local companion bytes are available; keep reconstruction history but use recovered structured files as the historical package. |
| Use the inspected local ZIP with explicit lineage limits, then perform new source research | Recommended. Matching strategy, internal hashes and consistent structures support this package as a useful versioned input. Retain original ZIP, member hashes and limits; do not claim authenticated original-chat download. |
| Seek broader private caches or bypass blocked browser controls | Outside this unit's permitted recovery boundary and unnecessary. No such search or bypass occurred. |

The strongest countercase is that an archive with matching internal hashes and matching strategy could still be a later reconstruction or modified compilation. No authenticated original ZIP checksum resolves that possibility. Its proper role is therefore an inspected local research reference. This limitation does not undermine directly observed byte integrity or prevent independently redoing the empirical research. If later provenance conflicts, preserve both versions and assess the substantive deltas.

For persistence, use the **existing** Git checkout as the durable authored-work home. Correct stale pre-Git language and record accepted notes, authority files, registers, generated-contract source and permitted small captures through reviewed local commits. Retain immutable original strategy/ZIP identities; keep large, sensitive or rights-restricted future datasets outside ordinary Git with separately controlled storage and retained manifests. Do not automatically commit all downloads. Confirm remote visibility and intended publication before any push; configured origin alone supplies no permission or backup guarantee. A second private copy with an actual restore check is preferable to assuming local Git alone protects against disk loss. No remote state was changed in A1.

If operating in a future pre-Git folder, use timestamped immutable snapshots, SHA-256 manifests and a single coordinator append-only change record until a repository is deliberately established; then import the reviewed baseline preserving those identities. That remains useful transition guidance, but is not this folder's current state. The replaceable ChatGPT mirror is a working surface, not the persistence authority.

## Acceptance checks and downstream proof

| A1 contract item | Result and evidence |
|---|---|
| Every claimed companion located or explicitly unavailable; no reconstruction passed off as recovery | PASS for local availability: table accounts for all 25 ZIP members and all originally named categories. Original-chat provenance stays partial. Derived bibliography is explicitly separate. |
| Strategy research limitations represented | PASS: F3/F4 and M-A1-02 through M-A1-08 preserve sampling, failed retrieval, commercial, temporal, legal and arithmetic limits. |
| All current operator steering represented | PASS at recorded inputs: Q-1/Q-2, answered Q-6 (US-centered with international screening), latest execution authorization and pending Q-3–Q-5 distinguished; no market/exclusion/ratification invented. Coordinator must append any later answer as a dated delta. |
| No synced or reference material modified | PASS for A1 writes: confined to assigned staging paths; original strategy/ZIP and external references only read. Final hash comparison retained in `final_checks.json`; any coordinator changes after capture are identified as later shared state, not silently incorporated. |
| Must-answer: available/missing inputs | Answered by F1–F4, companion/program inventories and missing-evidence register. |
| Must-answer: authority/read-only/historical/generated distinctions | Answered by F5/F7 and program inventory. |
| Must-answer: actual evidentiary force and reproduction gaps | Answered by F2–F4 and M-A1 register; no external observation claimed from a citation alone. |
| Must-answer: versioning/persistence and nonblocking recovery | Answered by F6 and alternatives/recommendation; stale Git premise explicitly corrected. |
| Alternatives, counterevidence, exclusions and resources | Included; source/register proposals supplied separately. |
| Independent acceptance / shared closure | Pending coordinator review. This note is acceptance-ready; A1 has not marked itself done or altered shared state. |

A1 acceptance is documentary review, including independent spot-checks of hash equality, recovered companions and limitations. It is not a production acceptance layer. For downstream work, propose: `engineered` contracts for retained provenance/state boundaries (A4/F2/F6); `fixture-verified` deterministic parsing/replay/counterexample checks using permitted fixtures (C/F/I); `live-executed` actual admitted source retrieval and prospective observation (C/B3/I3); and `human-completed` founder decisions and required buyer/rights judgments (E4/J3/O5 and relevant obligations). No fixture substitutes for live source behavior or buyer evidence, and no `public` proof or publication is authorized by this inventory.

Resource accounting: no paid purchase or external outreach was initiated. Monetary/model/token usage is **not measured**, not zero. The coordinator's dispatch time is 2026-10-14T15:42:03Z; actual retained local inspection/capture times appear in manifests. A final snapshot interval is not the same as summed agent CPU time or founder labor. Founder time and opportunity cost were not measured. Recorded output byte counts are storage observations, not operating-cost estimates. Proposed resource rows preserve unknown monetary usage as blank with an explicit limitation.

## Open questions

1. **Original package lineage:** Can an ordinary authorized future transfer or source-chat read identify the original ZIP checksum and transfer provenance? Owner: coordinator. Earliest readout: access restored or provenance supplied. Blocks only a claim of exact original-chat recovery; local-byte use and independent research continue.
2. **Historical sample reproducibility:** Are the original Chicago row captures and retrieval/sample-selection logs available anywhere in the original evidence set? Owner: A4/B3 with C4. If unavailable, record that limitation and obtain new permitted samples; do not fabricate the historical trace.
3. **Persistence:** What private remote/backup and restore verification will protect accepted research and future permitted captures? Owner: coordinator. Existing repository visibility, synchronization and backup status remain unverified. Correct the stale Git statement now; do not infer permission to publish.
4. **Current scope questions:** Q-3, Q-4 and Q-5 remain at their established gates. Q-6 is answered: US-centered, with international screening; its inclusion here is a dated evidence delta from the initial snapshots. A1 requests no additional decision to finish its documentary contract.

Other evidence gaps have downstream owners in the M-A1 register; they are not silently resolved by A1 completion. Proposed source, finding and observation rows are in `A1_artifacts/proposed_register_rows.json`. The coordinator chooses stable shared-register identifiers and dispositions, merges accepted evidence, and advances the ledger after independent review.

## Spec requirements emitted

None. A1 establishes input provenance, missing evidence and a corrected persistence premise; it does not yet justify a new product behavior beyond obligations already assigned to A4/F2/F6/G3/G6/I. REQ-PROV-0001–REQ-PROV-0049 remain allocated and unused. The proposed acceptance layers above guide later contracts; they do not create normative requirements or pass production/commercial gates.
