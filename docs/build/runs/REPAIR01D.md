# REPAIR01D — Atomic account transitions and current registration reads

Spec: docs/tickets/115d_REPAIR01D__atomic-account-transitions-and-current-registration-reads.md
Base: aaeb149160661e0e815d1eaff1ccaa9a53fd5e8e, initial adoption 3a0ef1d9fad1dd3ac47021c44dc4565f3080f3aa, PR target main
Branch: stevenvitali/enargeia-v09-repair01d
Harness: codex-cli/gpt-6.2-astra/high (locally reported, server identity and effort independently unverified)
Skills: implement-spec and self-review at e981ec57d487a2c41d416672483b5a4df15b1233
Started: 2026-11-19T09:33:01Z (initial startup receipt)
B51 continuation: 2026-11-19T21:23:25Z (same-thread startup receipt)
Config: Same logical author, B51 permitted implementation, offline fixture environment. Full verification pending.

## Deferrals read

D-FUND03-1 remains open for H101/H105, -2 partial for ADMIN02 durable identity, -3 open for privileged/MFA admission. D-ADMIN01A1-1 retains composed control, storage, roots, jobs and receipt proof. D-ADMIN01A1-2 retains actual people and devices. This client handles digest strings only. No writer grants, ontology registry, deployment, source use or CODEORG intake in this change.

## Requirements

115a retains REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 and REQ-P2-ADMIN-0001/0002/0004/0021. A2 owns REQ-UX-0500/0501 and REQ-P2-ADMIN-0020, with shell and transport contributions from A1. FUND03 retains REQ-SEC-0001/0002. Preserve the original 115 and 115a interfaces, six deliverables, five parent criteria, nine global invariants and downstream owners.

## Acceptance criteria

AC1–6 require both corrected behavior and the two forms of decisive evidence in verification.md. AC7 requires the integrated account/registration journey and independent final-head dispositions. B51 retains the verification hold and prohibits a provisional landing.

## Plan

Repair each owner in place, then exercise both the original callers and the integrated mounted flow. Verify against the frozen sources, run clean detached lint, the full local suite and the real default teardown, and submit one guarded draft against main.

## Test matrix

| AC | Owner and planned change | Corrected-tree observations |
|---|---|---|
| 1 · R6-01 | Resolve authoritative pending principal, mailbox and reverse index under the consuming lock, including after password preparation. | Both redemption forms refuse owner loss without account effects. The intact token and password flows keep distinct credential outcomes and share one activation. |
| 2 · R6-02 | Share valid challenge event-time semantics across redemption and historical evidence. | Check both mailbox proof purposes, elapsed-code bookkeeping, exact lower/upper edges, invalid clocks and genuine retained evidence after expiry and generation changes. |
| 3 · R6-05 | Prepare the restricted password replacement and action replay before changing shared identity state. | Fail a late preparation, compare before/after account and credential state, retry successfully and verify the old session, replacement, surviving key and same-action replay. |
| 4 · R6-06 | Resolve exact purpose-keyed proof and validate deciding fields at their owner. | Check present/absent fields on normal public, restricted and historical paths. Preserve status precedence, genuine optional fields and restricted change-email replay. |
| 5 · R6-03 | Classify grant and deciding subject facts during preparation and release. | Distinguish unknown authority, established inaccessibility and denied permission. Verify buffered failure, filtered rows, late stream termination and neighboring permitted reads. |
| 6 · R6-04 | Keep ownership of the refused response from fetch completion through disposal. | Observe cancellation before attachment, while stalled and for unused media. Preserve typed refusal and retry interval during reentrant close. Check page teardown and recovery on a new session. |
| 7 | Exercise the actual mounted and direct account/registration seam with the existing isolated owners and source projections. | Sign up, verify, set password, sign in, compare permitted reads, reset, observe old-session refusal and establish a new permitted read. Preserve unavailable-default proof and higher-layer debts. |

## Progress

B51 permits defensive implementation and corrected-tree tests. AC1–6 pre-fix demonstrations and copied-implementation guard-removal receipts are UNVERIFIED. These original obligations block full verification. No provisional landing, state advancement or independent verdict is authorized by this pass.

## Evidence log

Clean detached baseline at the adoption head. Initial offline sync reported a missing locked wheel. Normal locked dependency restoration in the original checkout followed by an offline sync into the detached worktree’s own environment succeeded. Clean make lint passed Ruff, format (181 files), strict mypy (81 sources), wire generation, TypeScript and ESLint. Original editable import resolved to /Users/stevenvitali/Enargeia/engine/__init__.py. The pinned linux/amd64 PostGIS image was restored by digest. The separate default teardown passed and confirmed absence of its owned container and anonymous volume.
The complete adoption-head baseline passed 2,047 Python tests, 34 Node tests and four Chromium tests. All 334 PG-marked tests were selected in the full suite. No skips. The default harness separately verified absence of container d6436fa0… and its observed volume 162b902f….

The first corrected-tree full run passed 2,245 Python tests in 259.14 s, 35 Node tests and four Chromium tests. The clean corrected product worktree passed make lint. An additional lint attempt in the original checkout picked up a pre-existing untracked research bundle and failed E501 there. Its files were left untouched. Two development checks caught a test clock captured before the intended change and a test-only Promise API outside the pinned TS lib. The fixes inject a mutable clock before preparation and use ordinary promise constructors. The original clock/status and settlement assertions were retained.

F032 checks the two original child programs and terminal assertions against 97cb4401 and 3f15f864. A 5.32 s pre-readiness setup completed and a post-readiness stall was killed and reaped at 5.02 s (exit −9). The unchanged F034 depth-128 case passed standalone before and after the repair and in both full runs. The original five-second timer, leaf, chain, entry, assertion ASTs and validator bytes were compared to Git. The earlier R4 full/standalone timeouts remain unexplained.

The original requirements partitions reconstruct. The three-era source oracle compared 1,434 HTTP associations, including order, type, owner, permission, binary representations, aliases and protocol rules. Each era retained 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 manual duties. All 21 documentary account substitutions, 23 envelope substitutions and 44 product projection substitutions hit their intended comparison. The projection checks change documentary values in memory. They supply no account-guard removal receipts. The predecessor’s 842-row inventory matched its Git objects (833 unchanged pairs). Its saved helper initially resolved the root one directory too deep when invoked from the archived review directory. After fixing the local locator, the unmodified verification function checked every row. Working/Git checks preserved the canonical specification and packet pins and 1,355 tracked design, research, packet, SQL/JSON fixture and lock paths against the ticket fork.

The mounted journey observed a 503 default, then a 200 injected registration with only permitted operations. A separate preauthentication browser performed ordinary reset at generation 3. The previous page lost its results and observation. A new sign-in produced matching mounted and direct responses on the same session. The fixture saw the stalled HTTP peer close during the actual Shell pagehide path before server completion or teardown. Headless Chromium checked keyboard, axe, 320 CSS px reflow, doubled computed text and layout, CSSOM readiness and 44 px targets. The largest measured aggregate in the first full corrected run was 88,044 compressed bytes (839 HTML + 86,063 JS + 1,142 CSS), below 153,600. A real loopback GET returned the 279,326-byte bundle with SHA-256 911f5a48071f68eb94fe7fe118f63efc7017213b906bcb4b26f286bceda1fc76, identical to the rebuilt asset.

### Final verification and self-review

The final test changes strengthened refusal-state comparisons to cover every account effect store and keep verifier values out of pytest diagnostics. Both changed test modules were reread. All 126 focused challenge and generation checks passed. A new clean detached worktree at 4813fa1317d372a8002f27baf5d660e46da82d4b held the same ten product/test files as the staged result. Its own locked offline environment passed make lint (182 formatted Python files, 81 mypy sources, generated wire, TypeScript and ESLint).

The final make test passed 2,245 Python tests in 287.66 s with all 334 PostgreSQL selections, 35 Node tests and four Chromium tests in 19.4 s. Zero skips. The largest HTML/JS/CSS gzip total on this final run was 88,038 bytes. The served JavaScript digest and byte count matched the rebuilt asset. The standalone original depth-128 test passed in 0.45 s including pytest overhead. The final child controls allowed 5.33 s setup before readiness and killed/reaped the stalled child after 5.04 s. Final make test-pg-teardown separately confirmed absence of its actual container 3325ae48… and observed anonymous volume a2b311bf…. The three owned tmpfs full-suite containers were also confirmed absent. All owned detached worktrees were removed and the original editable import resolved to /Users/stevenvitali/Enargeia/engine/__init__.py.

The mechanical pass checked new failure paths, typed call sites, staging boundaries and the generated ADR index. The design pass traced account preparation and replay through the lock, before-header and per-chunk classification, and read ownership across fetch, notification, disposal and subsequent sign-in. In addition to the strengthened snapshot, the mixed installation/expiry test was corrected to advance the clock actually captured by the prepared read. Both diagnostic status expectations stayed intact. All original test functions in the two extended Python test modules (21 and 4) have identical ASTs. The 131 client and 51 browser assertion statements in the predecessor remain in order. The other changed Python test file is the loopback fixture, whose extension is identified in ADR-041. Independent work is still pending.

Tree validation reported zero violations and 18 existing ownership warnings. The unmodified staged history validator reported zero violations and zero warnings. Both tools are pinned to e981ec57d487a2c41d416672483b5a4df15b1233. Final external head and Actions evidence is recorded in the handback under F033.

## Gap table

| Local criterion | Required and achieved layer | Evidence on corrected code | Pre-fix receipt | Removal receipt |
|---|---|---|---|---|
| AC1 / R6-01 | Fixture behavior exercised, criterion partial | Both redemption forms, pending owner/index consistency, loss during hashing, unchanged effect stores, single-use and no-preclaim in test_challenge_transitions.py and test_account_effects.py | UNVERIFIED | UNVERIFIED |
| AC2 / R6-02 | Fixture behavior exercised, criterion partial | Both mailbox proof purposes and ordinary reset, exact boundaries and purpose ceilings, commit-time refusal, retrospective validity and genuine later replay | UNVERIFIED | UNVERIFIED |
| AC3 / R6-05 | Fixture behavior exercised, criterion partial | Replacement creation and metadata preparation failure, unchanged state, valid retry, old sessions revoked, one replacement, surviving key, actor-bound replay | UNVERIFIED | UNVERIFIED |
| AC4 / R6-06 | Fixture behavior exercised, criterion partial | Typed or absent indexed fields, integer generation, post-hash public acknowledgement identity, purpose-specific optional fields, same-key replay and safe errors | UNVERIFIED | UNVERIFIED |
| AC5 / R6-03 | Fixture behavior exercised, criterion partial | Twelve fields at initial, buffered and both chunk boundaries, damage to either prepared/live grant, mixed 401/403/404/503 precedence, deciding subject members and invalid maturity | UNVERIFIED | UNVERIFIED |
| AC6 / R6-04 | Fixture behavior exercised, criterion partial | Unattached, attached and unused response bodies, late completion, genuine peer closure, typed reentrant diagnostic, status/Retry-After, replacement and byte-boundary controls | UNVERIFIED | UNVERIFIED |
| AC7 | Mounted synthetic journey exercised. Injected positive authority is met-engineered only | Same-session direct/mounted bodies matched after a genuine reset and fresh sign-in. Independent final-head dispositions and real service transactions remain owed | D-REPAIR01D-1 | D-ADMIN01A1-1 |
| Universal phase gate | Partial | Checks and decisions recorded in this draft. Root owns the independent review, corrections and rechecks, whole-repair audit, separate blind whole-A1 audit, integration, F036 and final readiness | F037 open | B51 prevents landing |

### Original 115 and 115a

| Deliverable or criterion | Disposition |
|---|---|
| 115 D1 / 115a D1 | Engineered. The existing single-process shell, six modules, fixed routes, safe bootstrap and disabled owners ran in Chromium and Django. |
| 115 D2 / 115a D2 | Account forms and rotation fixture-exercised. Common evidence/history panels and their accessible interactions remain with A2. Durable identity remains D-FUND03-2. |
| 115a D3 | All three catalog stages conserved. Actual registration filtered under an injected provider. FUND05 owns the operational GET. Three original denials reached the declared internal 403 guard with a permitted neighboring operation. |
| 115a D4 | Read transport, observation lifetime, bounded decoding, 2/10/30-second polling, retry and revocation exercised. Real service/transaction and control proof remains D-ADMIN01A1-1. |
| 115a D5 | Pinned Node, Chromium, generated bindings and accessibility seed suite exercised. Measured bytes and local layout remain fixture evidence. H105/G103/PROOF04 retain representative human, device and AT proof. |
| 115a D6 | Real pinned PG ran. Separate real default teardown and command/external-DSN controls passed. H101 retains actual recovery proof. |
| 115/115a AC1 | Engineered contribution exercised. All owner capabilities retain the declared unavailable/producer states. |
| 115/115a AC2 | Partial fixture evidence. Original associations, testing and enforcement checks passed on the corrected tree. D-REPAIR01D-1 blocks the decisive-evidence conclusion. |
| 115/115a AC3 | Met-engineered(D-ADMIN01A1-1). Actual current control, roots, budgets, jobs, receipts and composed API/browser service evidence remain gated. |
| 115/115a AC4 | Original required gates preserved. D-ADMIN01A1-2 retains H105 tasks and representative evidence. D-FUND03-1/-3 retain runtime and privileged identity proof. |
| 115/115a AC5 | Partial. The parent quality hold, independent sequence and full verification remain outstanding. B51 authorizes no index or state advance. |

### Requirement contributions

| Requirement | Evidence and remaining duty |
|---|---|
| REQ-P2-EPI-0001 | Six distinct evidence dimensions validated by the registration and client tests. Runtime and quality remain producer claims. |
| REQ-P2-EPI-0005 | Safe access, unavailable reasons and transport failures exercised. A2 and actual domain handlers own further inspection/control/history. |
| REQ-P2-ELE-0007 | All operation associations and declared handlers conserved across three eras. Full API/admin test and operational evidence stay with each producer. |
| REQ-P2-ONT-0008 | Domain declarations retained. FUND05 owns operational registry and mounted ONT-REG evidence. |
| REQ-P2-ADMIN-0001 | Matched direct/mounted read. Actual task-specific effects, services and all operation-level parity remain with producers. |
| REQ-P2-ADMIN-0002 | Versioned denominators and historic readouts passed original source comparisons. No J01 readout asserted. |
| REQ-P2-ADMIN-0004 | Django bootstrap, one React client and real isolated forms exercised. No ORM or writer grant added. |
| REQ-P2-ADMIN-0021 | Shared shell and registry support later producer activation. Jobs, receipts and common panels retain their existing owners. |
| REQ-UX-0500 | A1 contributes keyboard/reflow/enlargement and display retirement. A2 owns common components, H105 actual users. |
| REQ-UX-0501 | Stream bounds and mounted shell bytes exercised. Representative network/device and live performance remain gated. |
| REQ-P2-ADMIN-0020 | A1 contributes the mounted account/registration path. A2 and PROOF04 retain the broader three-workflow/43-step and independent obligations. |
| REQ-SEC-0001 | FUND03 remains the sole identity owner. Fixture-level generation, proof and recovery evidence only. |
| REQ-SEC-0002 | FUND03 owns isolation and release primitives. No grants or new data access. H101/OPS01 runtime evidence remains owed. |

### Manifest operating clauses

| Clause | Disposition |
|---|---|
| Clock | New timestamps use UTC clock readings. Historical event clocks retain their source. |
| CI | Exact pushed/provider/Actions head must agree. Coordinator retains final readiness and stacking. |
| Status | Local fixture results, engineered injected control, real runtime and human legs recorded separately. |
| Gates | B51 permits defensive authoring. Original human and source gate decisions remain with the operator. |
| Production | Isolated test accounts, loopback services and owned disposable PG only. |
| Tests | Existing expectations retained. Added behavioral checks. D-REPAIR01D-1 records missing decisive evidence. |
| Harness | Same logical author and cumulative occupancy, locally reported Astra/high. Coordinator harness unchanged. |
| History | New ADR and generated index. Coordinator records batched with substantive work. No landing or historical rewrite. |
| Deferrals | Full current ledger reviewed. D-REPAIR01D-1 appended. D-CODEORG01-1 and all later owners retain their duties. |
| Reporting | Baseline, development failures, final checks and limits recorded at their actual layers. |
| Read boundary | B24 permits engineering reads in this checkout. Held contents excluded. |
| Context | B43 cumulative ceiling 700,000, effective window 828,400. Current B51 dispatch covers permitted work only. |
| Full tail | CAP.1–3, GATE-ACCEPT, REC.1–3 and DOC.1–2 retain their original order and gates. |
| Extension | Root prices additional material work. F037 stays open, with no silent reduction of its original criteria. |

All nine cross-cutting invariants apply. Source versions and native semantics were conserved, current checks and single writers preserved, observations and effects kept distinct, and the mounted read exercised. No independent truth, expansion or economics inference follows from the fixture. CAP.2 retains the original scenarios. Source authority and evidence layers keep their separate gates, with scoped actual inputs consumed by the landed owners. Out-of-scope domains, writers and grants receive no implementation here.

## Evidence report

B51 partial author handback. The full-product draft is held on D-REPAIR01D-1 and F037. Exact-head hosted checks belong in the external handback to avoid a second evidence-only push.

## CI repair at 2026-11-19T22:17:04Z

Base `ea131ff36825393202f08e246c732694947ad29b` (tree `297cb38be02e6f8bdc844885009624808a2e9f4a`). Harness `codex-cli/gpt-6.2-astra/headless`, high effort requested and locally reported, effective window 828,400. Server identity and effort independently unverified. The base commit’s historical Harness suffix and missing co-author trailer are recorded in the coordinator ledger.

Hosted run 44623213748 returned HTTP 200 for both registration reads. Chromium could not retrieve the mounted body for the complete JSON equality check at shell.spec.ts:505. In a separate normal registration through the public WorkbenchClient at this head, the returned object deep-equaled the supplied valid response but the observed fetch signal was aborted (expected false, Node exit 1). Five independent local same-browser journeys at that head passed with Playwright retries disabled. The local browser did not reproduce the hosted CDP error.

Repair plan and test matrix. AC6 requires the successful request to keep its signal when it first establishes an epoch and when it changes one, while the pending capability request is physically aborted and its late result rejected. Exercise these signals in the existing epoch transition test. AC7 retains the unmodified same-browser account setup, reset, new sign-in and complete mounted/direct response comparison. Run it repeatedly with zero retries and in the full suite. Recheck subscriber close, disposal, coalescing, polling and typed failures through the original suite. AC1–5 keep their corrected-tree checks. All AC1–6 pre-fix authentication and guard-removal receipts in F037 retain their original UNVERIFIED dispositions.

### Repair verification

The success branch now calls `retireReads(lifetime)` after the query has settled. It still advances the version, clears shared reads and observations, and rechecks currency after notification. The controller stays tracked until the existing `finally`. A corrected-tree public-client check exercised a subscriber disposing during the epoch notification and a subscriber resetting and immediately starting a new registration. Both retired the outgoing request. The replacement returned its full expected body with a live signal and a 200 observation. The refusal, pagehide and coalescing paths use their existing owners.

The exact extended test, `a new current epoch discards earlier observations and in-flight reads`, failed at client.test.ts:565 on the base client (true versus expected false, exit 1). It passed on the repaired client (exit 0), observing live signals after first and changed epoch and an aborted pending capability signal. All original client assertions remain in order. The complete browser test is byte-identical to the base (SHA-256 `5b6e585b9b6e4187fe1aed7bd03c310a973cf1307882c9e29c610151f80d6f85`). Ten independent full same-browser journeys passed with zero retries, including both 200 responses, complete body equality, recovery and real peer closure. The maximum compressed HTML/JS/CSS total in those ten was 88,046 bytes. A separate HTTP 200 GET returned the exact built 279,327-byte script, SHA-256 `c3b5d77ca3fe8f7214fdd86538c7d4b6047bb75716f06b6bd2fddaf6c76ecaba`.

Clean detached baseline and repaired lint passed Ruff, format (182 files), strict mypy (81 sources), generated wire, TypeScript and ESLint. The repaired detached product snapshot was `625fc484930e5f9ecaa8d39208b9920d6e9fc22d`, with both changed TypeScript files byte-equal to the original checkout. The separate locked environment and worktree were removed. The original editable import resolved to `/Users/stevenvitali/Enargeia/engine/__init__.py`. Node used the original `file:///Users/stevenvitali/Enargeia/frontend/src/client.ts`. Chromium 156.0.8078.4 matched pinned revision 1248.

The initial PG launch failed before test collection because the pinned image was absent (Docker 125). Restoring its exact digest allowed the fresh full baseline to pass 2,245 Python tests, all 334 PG selections, 35 Node tests and 4 Chromium tests. The baseline default teardown independently confirmed absence of its observed container and volume. F032 compared both original child programs and terminal assertions against `97cb4401` and `3f15f864`. Baseline/final setup before readiness took 5.34/5.32 seconds, and the stalled child was killed and reaped at 5.04/5.02 seconds. F034’s leaf, chain, entry, timer, complete timed assertion and validator match those Git objects. The unchanged depth-128 test passed standalone before/after in 0.64/0.46 seconds including pytest overhead. Its earlier unexplained timeouts remain in F034.

The earlier results used here are limited to documentary source comparisons from `ea131ff36825393202f08e246c732694947ad29b`. The comparison inputs under `engine/`, `tests/`, `tools/`, `docs/design/`, `docs/research/`, `docs/planning/`, `docs/build/planning/`, `docs/build/reports/`, the referenced original ADRs, both locks, generated wire and toolchain/config files match that tree. Both external comparison wrappers match their original creation commands and their underlying oracle matches the tracked Git blob. This preserves the original requirement reconstruction, 21 account, 23 envelope and 44 projection comparisons and the 1,434 complete HTTP associations in three eras. The two changed frontend files are outside these checks’ inputs. No runtime or CI result was carried forward. Fresh conservation checks found all 1,355 design/research/packet/SQL/JSON/lock paths equal to the ticket fork and all 842 predecessor inventory rows correct against their source Git objects. The canonical and packet SHA-256 values remain `9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9` and `4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8`.

### Final correction evidence · 2026-11-19T22:34:38Z

An exact, separate copy of the final TypeScript client, generated wire, unchanged final test and package manifest passed the selected epoch test (exit 0). Removing only the `keep` argument from the successful epoch transition in that copy produced `true !== false` on the first winning signal at client.test.ts:565:10 (exit 1). Node resolved the target to `file:///private/tmp/enargeia-repair01d-ci-repair-20261119T220400Z/success-lifetime-nj2f5rlw/frontend/src/client.ts`. The copy was removed. This receipt concerns ordinary successful transport only.

Final `make test` exited 0 with 2,245 Python passes in 415.14 seconds, including all 334 PG tests, 35 Node passes and 4 Chromium passes in 19.7 seconds. Zero skips. The full browser suite covered keyboard, axe, 320 CSS pixels, doubled computed text and layout, 44-pixel targets and stylesheet readiness. Maximum compressed HTML/JS/CSS in that run was 88,043 bytes. PostgreSQL 18.6 and PostGIS 3.6.4 used the pinned linux/amd64 image and owned tmpfs. Both full-suite containers were confirmed absent. Separate final `make test-pg-teardown` exited 0 and confirmed absence of container `81a5ef28de75…` and its observed anonymous volume `fc36a4e90397…`.

The mechanical self-review covered the actual diff, generated wire and ADR index, typings, original assertions and staging boundaries. The design pass traced both read callers through validation, epoch publication, synchronous subscriber disposal/reset, query settlement and Shell cleanup. The gap was the missing observation of the successful fetch signal. The added checks and ADR-042 cover that gap. The earlier AC, parent deliverable, requirement and operating-clause tables still govern this correction. AC6 has the additional successful-read evidence above. AC7 has fresh mounted/direct fixture parity under injected authority. The two original F037 receipts for each of AC1–6 remain UNVERIFIED. D-REPAIR01D-1 remains OPEN. Root owns the affected recheck, independent full-ticket reviews and audits, F036 and integration. CODEORG01 stays held.

## Reentrant retirement and mounted response repair · 2026-11-19T23:04:42Z

Fresh correction on `76b7423ddf13a0faf2bce3322889965a4e1541e4` (tree `1e56e7a21ec407d288d469bd94db9a496e212077`). Harness `codex-cli/gpt-6.2-astra/headless`, high effort requested and locally reported, effective window 828,400, noncompacting ceiling 700,000. Server identity and effort independently unverified. The frozen independent finding and its original probes accompany this correction in `reports/reviews/REPAIR01D-ci-r1/`. ADR-043 records the two decisions. The earlier `ea131ff3` trailer exception remains historical.

| Question | Observation on the original public entry |
|---|---|
| AC6, obsolete-body cleanup | The base passed clean detached lint, 35 Node and four Chromium tests, plus five zero-retry repetitions of the same-browser journey. Its independent Node probe and the new regression both failed because the replacement signal was aborted. The final client retired the old body once. Reset during cancellation and reset during notification both returned the complete replacement with a live signal and 200 observation in Node and pinned Chromium. The outgoing calls rejected. |
| AC6, ownership through reentry | The new test covers changed epoch, explicit fresh registration, reset and disposal. It checks physical cancellation, shared promise identity, full replacement body, current observations and notification count. A second test checks synchronous transport startup. Both tests passed intact. Replacing only the captured-query removal with a live cache clear in a detached copy failed the new signal assertion (`true !== false`). Removing only the generation condition on promise publication failed the reference-equality assertion, also seen on the predecessor. These controls concern successful reads. |
| AC7, mounted/direct parity | Hosted 44630154263 failed during DevTools body retrieval after two 200s. A test-only observer now clones the genuine first registration fetch in the renewed document. The direct GET retains the same session and fresh CSRF. Four Chromium tests and ten additional same-browser journeys passed with zero retries or skips. They exercised reset, stale display removal, complete JSON equality, the rendered success state, subsequent pagehide during refusal, and actual loopback peer closure. The default 503 and injected 200 remain separate. |
| Observer sensitivity | In a detached control both real GETs returned 200. Flipping only the first direct expectation’s nested `evidence.fixture_tested` value failed the complete comparison (expected false, received true). The intact journey passed. In a separate timing control both whole bodies compared equal, then an explicit same-origin navigation made the original Playwright response handle fail with `Network.getResponseBody` / no resource for the identifier. This establishes a lifetime limit of that observer. The hosted loss cause remains unresolved. |

Final local results were **37 Node tests and four Chromium tests**, zero skipped. Clean detached `make lint` on product/test snapshot `f9b0f453fa7f41d7c6b2f2aa29b13ec305ea4bee` passed Ruff, formatting (182 files), strict mypy (81 sources), generated wire, TypeScript and ESLint. Node 26.13.0 loaded the original checkout’s `frontend/src/client.ts`. Chromium 156.0.8078.4 exercised CSSOM readiness, 44-pixel targets, keyboard, axe, 320-pixel reflow and doubled computed text/layout. The largest full-suite HTML/JS/CSS gzip total was 88,117 bytes against 153,600. A loopback GET returned exactly the freshly built 279,632 JavaScript bytes, SHA-256 `3cbeaa09c5041fc2730139a286d6176f5adca67a542505b21cf8d56c3d28da11`. The detached checkout and environment were removed. With UV_PROJECT_ENVIRONMENT unset, the original import resolved to `/Users/stevenvitali/Enargeia/engine/__init__.py`.

**Proof carried from the predecessor.** Compared the exact predecessor above to the named final product/test snapshot and original checkout. The only differences in that snapshot are `frontend/src/client.ts`, `frontend/tests/client.test.ts` and `frontend/tests/shell.spec.ts`. Equality includes `engine/`, `tests/`, `tools/`, both locks, Python/Node pins, Makefile, pyproject, CI, frontend configuration, generated wire, shell and CSS, canonical/design/research, planning, original evidence, ticket and oracle trees. Rechecked the two external documentary helpers, two retained wrappers and four original source receipts against their recorded SHA-256 values. The digest-pinned linux/amd64 PG image was absent at inspection and restored by exact digest. The locked Python environment matched. The predecessor's 2,245 Python passes (334 real PG selections), separate real default container/anonymous-volume teardown, F032 child controls, F034 standalone depth-128 check and three-era source comparisons are carried evidence. No new local Python/PG/default-teardown run is claimed. The earlier F034 timeouts remain unexplained. Source comparisons cover 1,434 HTTP associations and the 21/23/44 documentary substitutions. Canonical and packet pins match. The 842-row original inventory was checked mechanically against its two source revisions, with zero mismatches.

**Self-review and gap disposition.** The mechanical pass checked the actual current sources, call sites, pinned tools, no extra dependencies or production instrumentation, memory/stream cleanup, generated ADR index and exact staging. The design pass traced snapshot timing, synchronous cancellation, startup, diagnostic close/dispose, generation checks, notification and promise publication from both public read paths through Shell teardown. It led to checking session continuity before notification and a distinct regression for synchronous startup. All 35 predecessor Node test bodies remain exact. All 139 original Node and 63 browser assertion statements retain their order and expected behavior, with the single mounted body observer change documented in ADR-043. The earlier per-AC, 115/115a deliverable, requirement and manifest operating-rule tables remain the scope of this correction. AC1–5 have unchanged implementation and prior corrected-tree evidence. AC6 gains the two lifetime regressions. AC7 gains current fixture parity under the injected witness. F037’s pre-fix and guard-removal receipts for each AC1–6 remain **UNVERIFIED**. D-REPAIR01D-1 stays OPEN. The universal phase gate, fresh affected recheck, full-ticket review, whole-repair audit, separate blind whole-A1 audit, F036 disposition and final integration remain pending. CODEORG01 stays held.

## Refusal during registration refresh · 2026-11-19T23:45:22Z

Fresh correction from `5bbcd37bbe30a36ba80aae37969aa1d15fd89524` (tree `3fd8f8bf04e85a65169eced5249a528041050fc4`). Harness `codex-cli/gpt-6.2-astra/headless`, high requested and locally reported, effective window 828,400, ceiling 700,000. Server identity and effort independently unverified. Full implement-spec and self-review at `e981ec57`. The PR guard returned existing draft 37. Its unwaived predecessor CI was 44634860000. The frozen reviewer files accompany the fix under `reports/reviews/REPAIR01D-r2/`.

| AC6/AC7 check | Predecessor and corrected observation |
|---|---|
| Public registration | The original Node probe seeded a valid registration, then observed a stalled 503. A fresh registration cancelled it once and the original caller got 401, no Problem and zero delay. Ordinary and uninterrupted controls returned the complete 503 with 19,000 ms. All three now return that same diagnostic with two total fetches, one notice and zero cancellations. |
| Mounted visibility and recovery | With a valid renewed session, a second visible event produced sign-in text and closed the peer. The no-refresh control reported OPS01. Both direct GETs returned 503. On the corrected build the frozen Chromium probe passed both ways with one mounted request, OPS01, the peer open through server completion, and direct 503 `current_authority_unknown`. The committed journey checks removal of rows, search and time while the body is pending. It separately observes actual peer closure on pagehide. Its earlier renewed 200/200 whole-JSON comparison is intact. |
| Poll and retirement reentry | Tests cover typed 401/403/404/503 and retry timing, active and settled sibling reads, explicit disposal of an already settled refusal, and authorized replacement. On the base, a sibling poll received 401 instead of 403 with 7,000 ms. Closing during obsolete-body cleanup replaced 503 with 401. A 200 or 503 callback could reset and start a successful new read, then stop its poll before the replacement observation. Both callback regressions failed on the missing replacement and pass on the final tree. |
| Isolated sensitivity | Nine single changes to a detached copy of the final client each exited 1 at its intended observation. Removing stopped-registration admission cancelled the 503 body. Discarding the poll’s diagnostic produced 401 instead of 503. Moving idempotent close back outside sibling retirement lost the 503/11,000 ms refusal. Omitting disposal’s diagnostic clear or delivering a settled observation unconditionally each exposed the prior 503/19,000 ms instead of local 401. Dropping the cause from a pending sibling or a later capability read each gave 401 instead of 403/7,000 ms. Omitting either post-callback generation check lost the replacement observation. The intact detached suite passed before and after these frontend controls. |

Baseline clean detached lint, 37 Node and four Chromium tests passed. Final product/test snapshot `7f75ac7d8e63cf5bc3985efba4ebdce8fbee2bd4` passed clean detached `make lint` and 42 Node tests. The original checkout also passed 42 Node tests and four pinned Chromium tests, zero skips or retries. Chromium exercised real account reset/sign-in, keyboard, axe, stylesheet readiness, 44-pixel targets, 320-pixel reflow and doubled computed text/layout. Maximum HTML/JS/CSS gzip total was 88,273 bytes against 153,600. Served JS was 280,103 bytes, SHA-256 `b6f0eabd9baa5c57d90640cce21e41247c6d7c3adc4d8ac141e8936de3784f86`. Node 26.13.0 loaded the original checkout’s `frontend/src/client.ts` and the isolated counterpart in the owned detached worktree. Playwright 1.64.1 used the pinned Chromium. The detached environment was removed and the original editable engine import reverified. No local PG container or volume was created.

**Inherited proof scope.** Compared the full predecessor and final verification snapshot above for `engine/`, `tests/`, `tools/`, `docs/{design,research,planning,tickets,adr}/`, `docs/build/{planning,reports}/`, BUILD_INDEX, canonical v0.9.1, AGENTS, .github, Makefile, both version pins, pyproject/uv.lock, frontend package/lock, TypeScript/ESLint/Playwright configs, generated wire, shell and CSS. The new ADR/index and the frozen review additions have no input role in these proofs. Four source helpers, four documentary receipts and six Python/PG/teardown/timing receipts matched the predecessor’s recorded identities. The 1,355 tracked source/SQL/JSON/lock paths matched the ticket fork and all 842 historical inventory rows verified against Git. Original canonical and packet pins remain `9d8fa002…f4f9` and `4f0627b2…90d8`. This carries the predecessor’s local 2,245 Python passes including 334 real PG selections, its separate default anonymous-volume teardown, F032 and F034, and the three-era 1,434 HTTP associations plus 21/23/44 documentary substitutions. These are prior executions. The earlier F034 timeouts remain unexplained. The local PG image was absent at inspection and restored at its exact locked linux/amd64 digest. The pushed-SHA equality and hosted receipt belong in the PR and handback.

**Correction review.** The mechanical review covered the actual call sites, locked compiler/linter, generated wire/index, original assertion conservation and cleanup. The design review traced one diagnostic from headers through sibling cancellation, notification, decode, visibility, publication and disposal. It found the reentrant poll callback issue and simplified close/dispose to a single teardown path. All 37 original Node cases are byte-identical. Excluding the new visibility observation, served digest logging and their imports reconstructs the entire prior browser test. The earlier AC, parent deliverable, requirement, invariant and operating-rule tables continue to apply. AC6 gains the scoped evidence above and AC7 gains mounted/direct fixture parity. AC1–5 have unchanged implementation and corrected-tree evidence. No new higher-layer evidence or grant.

Development attempts retained in the handback include Node’s rejection of a TypeScript constructor parameter property, an initial output matcher that missed the multi-line disposal assertion, and an early truncated packet read completed by paging the missing text. ADR-044 records this ordinary frontend decision. The original pre-fix and guard-removal receipts covered by B51 remain UNVERIFIED. D-REPAIR01D-1 and F037 stay open. Root owns fresh affected recheck, full-ticket review, whole-repair audit, separate blind whole-A1 audit, F036 disposition and final integration before CODEORG01.

## Shared registration delivery · 2026-11-20T00:14:08Z

Correction base `5fc4db6a2ea9baa2dc39afa6e0d56d67a57ee851`, tree `d6b975513b27e8bd8d0658edd549db9161cb9f99`. Harness `codex-cli/gpt-6.2-astra/headless`, high requested and locally reported. The effective window is 828,400, the ceiling 700,000 and the revised admission 671,497. Server identity and effort are independently unverified. The original contract, parent dispositions, requirements and operating-rule tables above apply.

| Affected obligation | Planned decisive comparison |
|---|---|
| AC6, registration delivery | Run the two frozen observers on one physical refusal. Replace the session in the first callback, check the second diagnostic at presentation and drive a subsequent regular observation. Check a successful registration across the same callback boundary, a current refusal, and explicit disposal. |
| AC6, retained Problem | Consume a nested operation and change a field error in a direct caller. Check the full original diagnostic, status and delay in coalesced and later consumers of one decoded body. |
| AC7, mounted observation | Identify the first genuine mounted 503 and count requests from that request onward, including the second visibility event. Keep the passive preceding 200, the direct 503, the rendered state, the open and closed peer cases, and the complete renewed 200/200 bodies. |

### Correction evidence · 2026-11-20T00:32:34Z

Fresh baseline clean detached lint, 42 Node tests and four Chromium journeys passed. The frozen delivery probe failed both independent comparisons at the original public client. The scheduled Chromium variant counted two requests while the UI showed OPS01, direct HTTP returned 503 and the peer stayed open.

On verified product/test snapshot `be10ba6d32d84776e6a3793a8b7c1e6c4365ccfd`, clean detached `make lint` passed Ruff, formatting, strict mypy, generated wire, TypeScript and ESLint. The original checkout passed 46 Node tests and all four Chromium journeys with zero skips or retries. The three frozen independent Node programs passed all 11 cases. Node loaded `file:///Users/stevenvitali/Enargeia/frontend/src/client.ts`. Pinned Chromium served the locally rebuilt 281,141-byte JS, SHA-256 `c04b95bfb95c5c7356366ecc09f72b9cbcb8ace8a247e2ca5ae87843360e0858`. Maximum measured compressed HTML/JS/CSS was 88,616 bytes against 153,600. The same-browser journey covered a genuine account reset and sign-in, full renewed 200/200 JSON equality, immediate display clearance, direct 503 and actual pagehide peer closure. Keyboard, axe, CSSOM readiness, 44-pixel targets, 320-pixel reflow and doubled text ran in the full suite.

| Fixture comparison | Exact outcome |
|---|---|
| Two queued polls, initial 200 or 503 | On the predecessor the second callback saw the old state or old 503. Now the first callback alone sees that result, the second sees local 409 and both observe the replacement at the next normal two-second poll. There were three physical requests including the independent successful read started by the first callback. |
| Private diagnostic | A direct reader shifted the action and modified a nested field error. A coalesced direct reader and later poll received the complete original Problem, 503 and 23,000 ms from one physical request. The predecessor returned the altered fields. |
| Delayed source and projection | The separate source and projection each yield. Ownership survives a scalar-only projection. A source returning a page retired before projection got as far as the projector in an intermediate implementation. The final check refused that delivery and the subsequent valid registration succeeded. |
| Isolated removal controls | Five copies of the final client, using the same Node binary and final tests, independently exposed the retired page to the projector, leaked mutated diagnostic fields, presented the prior 503, presented the prior success, or lost the replacement after a synchronous callback. Each exited 1 at its named comparison. The intact copy passed all four new cases. The baseline comparison composed the identical source and projection through the predecessor’s existing callback signature. |
| Mounted counting | The reviewer’s passive ordinary 200 checkpoint, both visible events and all original expectations were retained. On the final build the matched 503 request and all subsequent requests totalled one, with OPS01, direct 503 and the peer open. Removing only the request-position subtraction in the isolated journey produced two and failed the count, with the same UI, HTTP and peer observations. |

**Proof carried forward.** The checked Git range is `5fc4db6a2ea9baa2dc39afa6e0d56d67a57ee851..be10ba6d32d84776e6a3793a8b7c1e6c4365ccfd` for this exact product/test snapshot. The handback also checks the pushed SHA. Whole `engine/`, `tests/`, `tools/`, `.github/`, `docs/{design,research,planning,tickets,adr}/`, `docs/build/{planning,reports}/`, BUILD_INDEX, canonical v0.9.1, AGENTS, Makefile, pyproject, both version pins and locks, frontend package/configuration, generated wire and CSS were compared. The new ADR/index and frozen r3 additions are documentary outputs. The changed Shell, client and two frontend tests were exercised freshly. The Shell is outside the Python, PG, teardown and documentary oracle inputs. Four comparison helpers, four source receipts and six earlier Python/PG/teardown/timing receipts retain their recorded hashes. All 1,355 pinned project paths and 842 historical inventory rows matched Git. The canonical and packet hashes are `9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9` and `4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8`.

This carries the 2,245 Python passes including 334 PG selections, observed anonymous-volume teardown and F032/F034 execution from `76b7423ddf13a0faf2bce3322889965a4e1541e4`, and the three-era 1,434 associations and 21/23/44 source substitutions from `ea131ff36825393202f08e246c732694947ad29b`. Those checks were previously executed. The pinned linux/amd64 PG image was restored by digest after its local absence was observed. This run created zero PG containers or volumes. The owned detached worktree was removed and the original editable import resolved to `/Users/stevenvitali/Enargeia/engine/__init__.py`.

**Self-review and gap disposition.** Mechanical review checked exact call sites, locked toolchain, cleanup, source equality and original assertion conservation. The 42 prior Node tests are a byte-identical prefix. Reversing only the listener data collection and measured interval reconstructs the exact previous Chromium file. An explicit one-type-argument caller exposed TS2558 during mechanical review. Defaulting the new page type preserves this earlier call signature. Design review identified the asynchronous projection boundary and its pre-projection delivery gap. ADR-045 records the explicit source/project input and the measured interval. The earlier AC, parent, requirement and manifest tables continue to apply. AC6 gains the affected fixture evidence above and AC7 gains current mounted/direct parity under injected control. AC1–5 retain their existing corrected-tree evidence. F037, D-REPAIR01D-1, the original B51-withheld demonstrations, full-ticket independent review, whole-repair and blind whole-A1 audits, F036, integration and CODEORG01 remain held. The original `ea131ff3` trailer exception remains recorded. The operator retains merge authority.

## Poll ownership and mounted refusal timing · 2026-11-20T02:45:24Z

The fourth affected review on `9dd7f7d33e28ebf1006d77b8dbbf93d6c6ca3a0e` returned two major and three moderate findings despite passing CI 44647595340. ADR-046 records the internal caller migration. The client binds exact requests across awaits, freezes shared typed success data, and captures polling decisions before calling observers. A private pipe holds the real refusal body until Chromium has observed the second visible event.

| Affected check | Fixture evidence on product snapshot `445975b3a28a5c9d212156c913417863ebbdb8b5` |
|---|---|
| Projected success and original entry | Both a function returning scalar state and a wrapped object source delivered the valid first epoch without replacement. A completed manual refresh caused both to report 409. The frozen exact-source control also reported 409. A missing binding to any client read gave local 502. |
| Ordinary and terminal failures | A delayed 429 and transport TypeError yielded 409 after a valid newer read. A current 429 retained its complete Problem and 67 s wait. After its first observer refreshed, both observers saw the replacement at the regular tick. Supplying a missing catalog binding in the 503 callback resumed polling. All four terminal registration statuses retained typed Problem/backoff in pending and settled observers. |
| Shared data and cadence | Direct consumers shared the same native promise and physical GET. Nested capability sort and registration-array mutation could not alter another consumer’s result. Callback mutation and reentrant visibility honored the full 67 s. Stale startup, replacement from a property accessor, fresh capability GET and two same-client contributing requests were exercised separately. |
| Browser ordering, parity and disposal | A browser listener observed the visible event during “Checking current access…”. The server acknowledged a still-pending refusal before releasing its genuine response. The interval held one physical GET and ended with OPS01. Same-session direct HTTP returned 503. The renewed mounted/direct 200 bodies matched in full. A separate pagehide during notification closed the actual peer before fixture release. |

**Fresh verification.** At the predecessor, clean detached lint, 46 Node and four Chromium tests passed. On the corrected snapshot, clean detached `make lint`, 59 Node tests and all four mounted Chromium tests passed with zero skips or retries. The mounted bundle SHA-256 was `a8a6a13173531024f2a8bfe9401ef858d487f4e2587f7f6b6afd7ca195e73753`. Maximum initial HTML/JS/CSS was 89,260 compressed bytes. The journeys exercised keyboard, axe, 320 CSS px reflow, doubled computed text and layout, 44 px targets and delayed stylesheet readiness. All 203 original Node and 75 original browser assertion expressions remain in order.

The frozen observer program passed 16/16 with only its three client-independent counter callbacks marked `standalone` in a local copy. Their function bodies, clocks, callbacks and assertions were preserved. The original function and wrapped client forms ran as written. Current-code isolated controls observed 502 in place of 503 when the binding was omitted, 409 in place of the first current 429 when the registration failure lost its own version advance, changed peer ordering without page freezing, an immediate second read without the retry deadline, and a missed bound tick when the old failure stopped the replacement. Removing capability refresh yielded one GET where two were required. Retiring twice within a compound visible read delivered 409 where the successful pair was required. Ordinary predecessor controls independently observed the superseded epochs, changed peer order and premature reads.

With a prior legitimate 200, the mounted interval still counted one refusal. Removing the anchor counted two. Releasing the body and waiting for the terminal banner before dispatch failed the event-time status comparison. Omitting the second event failed the visible-event comparison. All four control runs used the same served bundle and zero retries. Each adverse variant failed the intended assertion.

**Proof carried forward.** Compared the predecessor above with the tested snapshot, and compared the original execution commits directly over `engine/`, `tests/` excluding only `tests/engine/admin/admin01a1/browser_fixture.py`, `tools/`, `.github/`, Makefile, AGENTS, Python/Node version pins, pyproject, uv.lock, frontend package and npm lock, TypeScript/ESLint/Playwright configuration, generated wire and CSS, canonical v0.9.1, `docs/build/planning/`, `docs/design/`, `docs/research/`, `docs/planning/` and the original ADMIN01A1-r4/r6 evidence trees. The Python fixture is launched only by `frontend/tests/shell.spec.ts`. Its modified code was linted and run by the real mounted suite. Four comparison helper hashes, four source receipts, six execution receipts, 1,355 pinned paths and all 842 historical inventory rows were verified. Canonical SHA-256 `9d8fa00277f173fce8c932d139186621389322c80ba4451ea633bd8c3f1bf4f9` and packet SHA-256 `4f0627b217831959a007f9f55f02cc97fbf19429c2375535c94ac0dbdd5e90d8`.

The 2,245 local Python passes including 334 PG selections, F032/F034 and the real default anonymous-volume teardown are earlier executions at `76b7423ddf13a0faf2bce3322889965a4e1541e4`. The 1,434 three-era associations and 21/23/44 source substitutions were executed at `ea131ff36825393202f08e246c732694947ad29b`. Local pytest collection still found 2,245 tests. No local PG resources were created this round.

**Self-review and limitations.** Used immutable implement-spec and self-review at `e981ec57d487a2c41d416672483b5a4df15b1233`. Harness `codex-cli/gpt-6.2-astra/headless` reported high effort, effective window 828,400, ceiling 700,000 and admission 670,430. Server identity and effort are independently unverified. The pre-edit lifecycle table covered start/join, invalidation, fulfillment/rejection, projection, every delivery, scheduling and mounted release. Both review passes checked the real callers, five final product/test files, the complete ticket and verification, the checked-in requirement and operating-clause tables, and the actual documentary delta. The coordinator authorized mechanical custody checks for unchanged historical prefixes and frozen evidence. Design review moved fresh retirement into the shared read path and limited it to once per client per invocation. The affected suite and controls were rerun on the final snapshot.

The initial provenance reconstruction missed the documented newline separator. Large tool outputs were repaged. An initial detached npm install selected the wrong executable and was repeated with the exact pinned Node/npm before testing. Development runs caught a readonly return typing error, a capability validation brace error and test annotation errors. Three original standalone probe calls failed until their producer was explicitly declared. One diagnostic control reached a later undefined-value exception before the desired comparison, so a separate early first-status assertion was run on both intact and isolated code. Two evidence helpers required correction to their assertion-diff parser and Node subprocess options. None of those attempts supplied a passing receipt.

The existing gap rows remain authoritative for AC1–5, parent deliverables, all requirement contributions and manifest operating clauses. AC6/R6-04 gains the scoped fixture evidence above. AC7 and parent AC3 remain met-engineered with D-ADMIN01A1-1 for composed proof. D-ADMIN01A1-2 retains H105. D-REPAIR01D-1 and F037 remain open. The B51-withheld original demonstrations remain UNVERIFIED. Fresh affected recheck, full-ticket review, whole-repair and blind whole-A1 audits, F036 and integration remain pending. CODEORG01 stays held.


## Compound polling and shared visibility · 2026-11-20T03:44:39Z

The frozen R5 review at `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58` returned two major findings and one moderate. On that exact predecessor the frozen public probes again had five poll assertion failures and one transport assertion failure. Seven poll controls and the unmodified-message control passed. Its clean lint, 59 Node, four Chromium and hosted run 44663479110 are baseline receipts. Rebuilding the predecessor reproduced its served JavaScript digest. ADR-047 records this correction.

| Contract case | Result at the implemented entry |
|---|---|
| One or multiple reads and observers | 192 established-epoch cases passed. The matrix crossed one, serial and parallel reads with one or two subscribers, initial or visible refresh, immediate or delayed completion, and eight outcomes (success, transport failure, four registration refusals, 429 and resource 404). It checked each delivery and physical GET count. A resource 404 preserved the next legitimate registration. For concurrent first-epoch adoption, the displaced composite returned 409 and the next visible read succeeded. |
| Same-client retirement versus replacement | Both compound observers received complete 401/403/404/503 Problems with 13,000 ms after an earlier successful capability read. An ordinary registration 429 also retained its Problem and delay. The 20-cell streamed regression crossed those five statuses with completion, pending replacement, settled replacement and disposal. It checked cancellation counts and a valid replacement. A projection already holding a successful page received its sibling’s current 503. A genuinely replaced contributing client yielded 409 with zero delay. |
| Shared visible refresh and observer-owned errors | Both current subscribers received the same successful fresh result through one GET. Two asynchronous consumers of registration and capabilities issued one GET per resource, including when one began after the other had received its bytes. Re-dispatching the same event object started a new refresh. Manual replacement superseded the earlier projection. Different observer deadlines and repeated visibility honored the later wait. Direct native promise identity survived. A direct consumer and two polling consumers could inspect or annotate their TypeError and nested cause independently. |
| Mounted parity and disposal | The ordinary holder completed signup, verification, password setup, sign-in, reset and renewed sign-in. The first renewed mounted and direct 200 bodies matched completely. The second visibility event occurred while the genuine 503 body was pending. The same session returned a direct 503. The settled-visibility probe then crossed 2.15 seconds, kept the OPS01 banner, displayed zero timestamps and issued zero new GETs. Pagehide during notification closed the live peer before fixture release. |

**Verification.** Detached product/test snapshot `0f9df78a766d10a45910ebc5f190835b509fe515` passed clean `make lint`, 66 Node tests and four Chromium journeys, plus the supplemental settled-visibility journey. Zero skips and zero retries. All 14 frozen R5 cases and the previously declared 16 R4 observer cases passed on the original public module. The four regular browser cases measured at most 90,014 compressed bytes for mounted HTML/JS/CSS. The supplemental case measured 90,017 bytes. The served bundle SHA-256 was `829cad8ae738ba4a909e29a82f250b198b6200b74a37172624c8179fecd3251a`. Keyboard, axe, 320 CSS px, doubled computed text and layout, 44 px targets, stylesheet readiness and real loopback cleanup retained their existing assertions.

Six of the seven added checks failed at the predecessor. The manual-refresh supersession check passed there and remains an explicit preservation control. In disposable copies, omitting the reporting owner discarded the code and 13 s delay in all four frozen cases. Splitting one visible dispatch or losing its settled share caused a peer 409. Reusing one mutable polling diagnostic changed the peer’s message. Omitting the settled sibling association yielded 401 in place of 503. Charging a visible refresh against a peer’s backoff caused an early observation. Dropping the compound deadline caused two 429 deliveries before the original deadline. The earlier canonical-order and deadline controls also failed at their exact value comparisons. Every such comparison used an isolated client copy with intact account and server protections. Guarded local receipts and the 192-case program are in the coordinator’s R6 control under `diagnostics/`.

**Proof reuse.** Compared the predecessor above with the tested snapshot and the final ticket tree. Equal inputs cover `engine/`, `tests/` including the actual browser fixture, `tools/`, `.github/`, Makefile, AGENTS, Python/Node versions, both manifests and locks, generated wire, CSS, TypeScript/ESLint/Playwright configs, mounted shell and browser spec, canonical spec, build planning, design, research and planning trees, the historical R4/R6 source-oracle archives and 115d. The original Node test source is an exact prefix. Python/PG, F032/F034 and real default anonymous-volume teardown were executed at `76b7423ddf13a0faf2bce3322889965a4e1541e4` (2,245 Python including 334 PG). The 1,434 three-era associations and 21/23/44 source substitutions were executed at `ea131ff36825393202f08e246c732694947ad29b`. Historical comparisons exclude only the earlier browser-only fixture change. This round exercised that fixture in Chromium and created zero local PG resources. Four tool identities, four source receipts, six Python receipts, 1,355 source pins and 842 historical inventory rows were checked mechanically. The exact Git pathspecs and both ends of each comparison are in the local `proof-<sha>.json` receipts.

**Self-review and attempts.** Both passes used the immutable implement-spec and self-review at `e981ec57d487a2c41d416672483b5a4df15b1233` and the general checklist. Reviewed final files and callers, typed statuses, data and error ownership, reentry, disposal, retry deadlines and supported compound sources against the original contract. Review separated observer backoff from peer visibility retirement. The first detached lint exited 2 on a new test callback signature. The corrected final lint passed. Two local provenance attempts treated the mutable ledger header as an append-only prefix and the historical served bundle label as a repository path. Verification used the predecessor ledger object and its served-bundle receipt. A paging helper initially rejected a leading-zero JavaScript literal and truncated reads were repaged. These attempts supplied no passing evidence. The detached checkout and disposable module copies were removed and the original editable import was verified. Local CLI telemetry reported Astra/high and an effective 828,400-token window, admission 570,247, upper bound 700,000. Independent server model and effort remain unverified.

**Gap disposition.** The existing per-AC, parent-deliverable, requirement and operating-clause tables above retain their original layers. AC6/R6-04 and 115a deliverable 4 gain the fixture evidence above. AC7 contributes mounted/direct evidence under D-ADMIN01A1-1. AC1–5 and their original B51 gaps retain their existing dispositions. F037 and D-REPAIR01D-1 remain OPEN, including the UNVERIFIED original authentication pre-fix and guard-removal receipts. Root owns the fresh affected recheck, full-ticket independent review, whole-repair and blind whole-A1 audits, F036 disposition and final integration. CODEORG01 stays held.

## Retry deadlines across peer reads · 2026-11-20T04:20:45Z

The confirmed R6 scheduling defect prevented the server’s 19-second wait from surviving a peer read. At `7f826f47ce23c4b9a084702bfe2928aadf963846`, the two frozen probe programs reproduced all five original failed comparisons and seven passing neighbors. Clean detached lint, the 66 original Node tests and four mounted Chromium journeys passed locally on that head. Hosted check 44670015466 belongs to that predecessor.

On the tested product and test snapshot `9caedfd967d6c3ee834aeab7e8515fe37ca6f659`, registration re-establishment and peer failures preserve the deadline. One GET at clock 100 ms remained the only GET through 19,099 ms. The fresh request at 19,100 ms returned a current 200. A different validated epoch and a replacement session each allowed immediate refresh at 100 ms. Capability 200 and 429 waits both survived failed and explicitly refreshed registration in a compound poll. [ADR-048](../../adr/ADR-048-retry-deadlines-and-poll-value-ownership.md)

| Frozen observation | Corrective author disposition and evidence |
|---|---|
| 1. Peer read releases Retry-After | Fixed in both directions. The seven new Node cases yielded four failing comparisons and three passing controls on the exact predecessor. All seven pass on the corrected tree. |
| 2. Mutable memoized projection | The frozen mutation still changes the second callback’s label and delay. The producer owns its projected value. The public API now documents separate mutable state per delivery or shared read-only data. Two observers of one GET consumed independent private class fields. Substituting a structured clone at delivery lost the class method. |
| 3. Settled terminal subscriber | Both subscribers received current values. The second subscriber reached the read after the first GET settled and its last observer stopped. The public contract coalesces overlapping reads. A settled result can be reused while it has an observer tracking freshness. |
| 4. Plain-object rejection | A direct consumer can mutate the shared adapter-defined rejection. The original adapter object remained intact. Treat the shared value as read-only, or use a native Error with ordinary cloneable cause. Native TypeError and nested typed Problem tests pass. |

The unchanged frozen R6 scripts now report nine passing and three failing comparisons. The three failures are observations 2–4 above. Their evidence, original expectations and reviewer severities are preserved. [Frozen review](../reports/reviews/REPAIR01D-r6/findings.md)

**Verification.** Clean detached `make lint`, including generated wire, TypeScript and ESLint, passed. All 73 Node tests and four Chromium journeys passed with zero skips or browser retries. After genuine reset and renewed sign-in, the first mounted registration body matched the direct HTTP 200 body. The new visibility check observed the prior search clear on receipt of the resumed epoch. Two visible events following a settled 503 caused zero registration GETs through a subsequent completed same-origin fetch. The existing pending-503 path verified the peer was still pending at release, and the separate pagehide case observed its physical closure before fixture teardown. Maximum combined gzip size was 90,170 bytes. Served JavaScript SHA-256 was `f98d3e2022fadda194b9aa102d7d8c01efc9f77bdf5733cc6c57ea99b905ae62`.

Nine isolated single-decision controls of the corrected frontend each exited 1 at its intended comparison. Treating the same or first epoch as a replacement retried early. Releasing capability backoff on registration failure retried early for both 200 and 429. Suppressing a real epoch or session clock change delayed its replacement. Ignoring manual registration refresh retained the old 429 wait. Discarding a surviving successful read’s delay or attributing the 429 to every component released the capability wait early. Cloning the class projection lost its method. Intact counterparts passed. Module URLs, exact changes, test digests, logs and exits are in the local R7 control under `diagnostics/control-*/`. All Node execution used v26.13.0/npm 11.20.0.

The 30 earlier supported public-client cases and 192 established-epoch combinations passed afresh. Cold concurrent adoption reported 409 followed by the valid combined value. The separate-client control reported the original 503/5,000 ms and the replaced 409/0. The initial development baseline exposed an unintended second offline refusal in one test setup, corrected before collecting the four baseline comparisons. First corrected-tree lint failed on two TypeScript diagnostics in the class test. Specifying the observer type and handling an unknown failure fixed both. Replaying the raw R4 observer program also produced three unbound-source 502s. Its existing ADR-046 adapter changes exactly three standalone source declarations. All assertions were preserved on the supported rerun.

**Proof reused.** Input comparisons bind the tested snapshot to both the predecessor above and `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58`. Local Python (2,245 including 334 PG), F032/F034 and default anonymous-volume teardown receipts originate at `76b7423ddf13a0faf2bce3322889965a4e1541e4`. The three-era comparisons and 21/23/44 source substitutions originate at `ea131ff36825393202f08e246c732694947ad29b`. Compared engine, tests, tools, CI, Makefile, AGENTS, both runtime pins and locks, Python/frontend configuration, generated wire, stylesheet, canonical, design/research/planning and the source-oracle archives. The historical comparison excludes the browser-only Python fixture at the two origin SHAs. That fixture is identical to the exact predecessor and ran in the new mounted suite. Verified the original 4 source tools, 4 receipts and 6 predecessor receipts, 1,355 pinned paths, 842 historical entries and 37 frozen review artifacts. Both edited test files retain every original line. The exact path sets and final commit comparison are in the local custody receipt. The reused results are prior executions.

**Self-review and gap disposition.** Reviewed the final client, both frontend callers/tests, browser fixture, ADR/index, complete 115d and verification contract. Checked the original per-AC, parent deliverable, requirement and operating-rule tables above against this change. AC6/R6-04 and 115a D4 gain the scheduling and ownership evidence above. AC7/115a D1, D2 and D5 gain the mounted read observations at fixture level. AC1/R6-01, AC2/R6-02, AC3/R6-05, AC4/R6-06, AC5/R6-03, parent registration and B35 retain their scoped prior evidence. No new deferral trigger applies. B51’s original pre-fix and guard-removal receipts remain UNVERIFIED. Root owns the fresh affected recheck, full-ticket review, whole-repair and blind whole-A1 audits, F036 and final integration. F037, D-REPAIR01D-1 and CODEORG01 remain held. Local harness codex-cli/gpt-6.2-astra/headless, high effort, effective window 828,400. Server identity and effort remain independently unverified.

## Resource deadlines during compound reads and projection · 2026-11-20T05:02:31Z

From `c66b90dec9e6d9f553bc34ca52e178f32c2f0ae8`, the R7 six-case program again produced four passing neighbors and the two frozen failures. The 37-second capability GET repeated at 5,100 ms, and the 31-second registration GET repeated at 100 ms while projection was pending. Clean baseline lint, 73 Node tests and four Chromium tests passed on that head. Hosted run 44674010987 belongs to that baseline. [Frozen R7 review](../reports/reviews/REPAIR01D-r7/findings.md)

The shared client now binds each validated HTTP wait to its actual resource and session/epoch. The scheduler checks known contributors at delivery, visibility and timer wake, and checks the actual path before starting a poll GET. The independent error contract, direct read entry points, and ADR-048 producer and adapter ownership apply. The product/test snapshot was `6bfd48161beafe697fb99734065537255fbb9a72`. [ADR-049](../../adr/ADR-049-resource-retry-deadlines.md)

| Interleaving | Observed at the public entry points |
|---|---|
| Successful 37-second GET followed by a five-second 429, either resource first | Physical GETs at 100 and 37,100 ms. The observer received 429, the complete capacity Problem and 5,000 ms both times. The three-second capability neighbor repeated at 5,100 ms. |
| Visible during a pending 31-second projection | The first projection completed at 30,100 ms. The fresh GET started at 31,100 ms. A still-unvalidated 200 body instead cancelled once and admitted its fresh replacement. |
| Parallel sibling completes after rejection | Both GETs started at 100 ms. The later successful body completed at 3,100 ms and extended the queued fresh pair to 40,100 ms. |
| Delayed 429 with seconds or an HTTP date | With headers at 1,000 ms, body at 9,000 ms and failure callback at 15,000 ms, both diagnostics retained 20,000 ms. The physical repeats were at 29,000 ms for seconds and 21,000 ms for the absolute date. |
| Peers, visibility and replacement | Reordered parameters honored the same deadline, another cursor ran immediately, and a direct same-query read retained the earlier wait for subsequent polls. A stopped subscriber received no delivery. A hidden subscriber kept its queued fresh GET. Staggered timer callbacks shared one current visible GET. A genuine epoch replacement released the old wait. |

**Verification.** All six frozen cases, 84 Node tests, 30 earlier supported public-client cases, 192 established-epoch combinations and the cold-adoption/separate-client neighbors passed. Clean detached `make lint` passed. Four mounted Chromium cases passed at zero retries, including same-session renewed mounted/direct 200 body equality, a pending and settled 503, visibility refresh, physical pagehide peer closure, keyboard, axe, 320 CSS px, measured 200% enlargement and 44 px controls. Largest mounted HTML/JS/CSS gzip sum was 90,747 bytes. Served JavaScript SHA-256 `132ad73d9abcc844f3e30e31d3b9a1ab162ae074683eb636810f70c173b32d1d`. Node v26.13.0, npm 11.20.0, Chromium 156.0.8078.4, revision 1248.

On the baseline, nine of eleven new tests failed their behavioral comparisons and two positive neighbors passed. All eleven passed intact. Twelve separate single-decision changes failed the intended request-times, received-values or freshness assertions. They covered receipt of each HTTP outcome, aggregate timing, restarting an interval at projection, the pending fresh wake, exact-query admission and scope, peer delivery, hidden cadence, epoch release, premature header admission and the frozen surviving-capability control. Each receipt identifies the loaded module or its resolved test import, test bytes, single edit and exit. The local control is `/tmp/enargeia-repair01d-r8-20261120T043614Z`.

**Attempts and self-review.** Initial final-tree lint stopped in TypeScript on overly narrow failure callbacks and inferred projector argument types in the new tests. Correcting those test types produced the verified snapshot above. A separate preliminary frontend-only lint ran in the original checkout. The qualifying lint result is the subsequent complete detached run. Some startup and document reads preceded explicit toolchain selection. All execution evidence cited above used the pinned Node and npm. One control-preparation run stopped before the epoch case because its selected text occurred twice. The remaining cases used an unambiguous selection and each failed its intended behavioral assertion. Both self-review passes covered the final source, tests, caller, fixture, complete adopted contract and verification. During design review the timing checks were placed before application notification and at physical request admission, and the two-subscriber stagger and hidden freshness received explicit controls. Every pre-existing client-test byte remains as a prefix.

**Reused proof.** The product snapshot and immediate predecessor match `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58` on engine, Python tests and fixtures, tools, CI, Makefile, AGENTS, runtime pins, both locks, Python/frontend configuration, wire, CSS, Shell, canonical, planning, design/research and the original R4/R6 oracle archives. The full path sets and actual-head comparison are retained in the local proof receipt. Prior local 2,245 Python tests including 334 PostgreSQL tests, F032/F034 and real default container/anonymous-volume teardown come from `76b7423ddf13a0faf2bce3322889965a4e1541e4`. Three-era source comparisons and 21/23/44 substitutions come from `ea131ff36825393202f08e246c732694947ad29b`. The browser-only fixture is excluded at those two origins and byte-equal to the immediate predecessor used here. The source tools and underlying receipts, 1,355 pinned paths, 842 historical entries and 31 frozen R7 evidence hashes were checked mechanically. These local Python/PG/source results are prior executions.

**Gap disposition.** The existing per-AC, parent-deliverable, requirement, invariant and operating-rule tables above apply. AC6/R6-04 and 115a deliverable 4 gain the timed public-client fixture evidence. AC7 and 115a deliverables 1, 2 and 5 gain the mounted synthetic journey. AC1–5, registration generation, B35 and the two parent staging/human rows keep their existing evidence and owners. No deferral was unblocked. F037, D-REPAIR01D-1 and the B51 authentication demonstrations remain UNVERIFIED/open as recorded. Root owns the fresh affected recheck, independent full-ticket review, whole-repair primitive audit, separate blind whole-A1 audit, F036 disposition and final integration. CODEORG01 remains held. Harness codex-cli/gpt-6.2-astra/headless, high effort locally reported, effective window 828,400, ceiling 700,000. Server model and effort independently unverified.

Two archive staging preflights stopped before adding files. The two-byte exit receipts had packet aliases into the baseline client and its tests. Rechecking both original parent blobs against their admitted SHA-256 and exact byte ranges verified all receipt bytes.

## 2026-11-20T05:46:00Z — Shared visibility and first-bind correction

Both frozen R8 observations were reproduced at `be1034e3d4b8abfd248e106b39a8ada2aa72c423`. Clean baseline lint, 84 Node tests and four mounted Chromium cases passed. The independent eight-case program failed exactly the peer-cancellation and late-delivery comparisons. Native Chromium disconnected A before its response ended and delivered 409 when B became eligible. The zero-delay neighbor succeeded. [Frozen findings, controls and coverage](../reports/reviews/REPAIR01D-r8/findings.md)

**AC6 / R6-04 and 115a deliverable 4.** The finite read states and transitions are in ADR-050. The clean verified product/test snapshot was `88e2d991d04679306718cca211e9ddf88f933d13`. In the native loopback replay A stayed connected through B’s delayed GET and both observers received their two successful results, with exactly two GETs per cursor. The one-second and zero-delay runs passed. In the controlled seven-second case the physical GETs were at 1,000 and 8,000 ms. Both peers started projection at 8,000 ms while the first projection remained open. The three-cursor case sent B and C at 8,000 and 12,000 ms. A later event physically cancelled obsolete A and preserved its replacement. When a newer observer had already released its result the older, delayed source issued its own GET. Reentrant transport startup retained the replacement’s native promise.

**Final verification.** Clean detached `make lint`, all 93 Node tests, four mounted Chromium journeys with zero retries/skips, all eight frozen R8 Node probes, six R7 probes, 30 earlier supported cases and 192 single/compound/parallel combinations passed. Cold epoch adoption and separate-client replacement controls passed. The actual mounted account journey retained same-session complete 200 body equality, pending/settled 503 behavior, pagehide peer closure, keyboard/axe, reflow, doubled text and target sizing. Maximum gzip sum was 90,848 bytes against 153,600. Mounted JS SHA-256 `d28930cc6a9f22ff24cfb1368e1a110828bee0e83fd4122070a34468e0ad245f`. The separate native peer bundle was `bfccb53f6bd0b1e8707c168028427cd4ea25ee70a561255b653ffe35122f556b`. Node 26.13.0, npm 11.20.0, Chromium 156.0.8078.4. The real refusal transport retained 503, its complete Problem and 17,000 ms. Disposal and reset closed the pending peer before completion and yielded 401. Reset admitted the replacement’s 200.

**Regression controls.** Six of the nine appended cases failed their intended assertions on the predecessor. Last-peer release, transport reentry and the original diagnostic classification passed there. On the final source, eight separate scheduling or delivery substitutions each failed a specific observable comparison. Removing URL scoping aborted A when B came due. Removing event freshness left obsolete A live. Charging a shareable result against renewed HTTP timing delayed the older observer. Omitting an observed result lost delivery, retaining it past release suppressed the fourth GET, and comparing event IDs only for equality displaced a newer peer. Reserving after transport startup left the obsolete signal live. Dropping the diagnostic-generation check made a displaced observer wait for the unrelated, still-pending Problem. The intact pending comparison reported 401 before that body ended. The logs, module identities, chosen selectors, substitutions and exits are in local control `/tmp/enargeia-repair01d-r9-20261120T052048Z` (`compare-timing.py`, `pending-peer.mjs`, `diagnostics/qualified-*` and `diagnostics/pending-peer-*`).

**Proof reuse.** The six origin/target and path comparisons in `proof-88e2d991.json` cover the Python product/tests/fixtures, tools, CI, locks/configuration, canonical and design inputs and original oracles. They include immediate predecessor `be1034e3d4b8abfd248e106b39a8ada2aa72c423` and common predecessor `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58`. Prior local 2,245 Python / 334 PostgreSQL, F032/F034 and actual default anonymous-volume teardown results come from `76b7423ddf13a0faf2bce3322889965a4e1541e4`. Documentary original/O207/O208 and 21/23/44 substitutions come from `ea131ff36825393202f08e246c732694947ad29b`. These are carried results. The separately excluded browser-only fixture at those origins matches the immediate predecessor and ran in the mounted suite. Source and receipt comparisons verified 1,355 pins, 842 historical entries, 36 frozen review receipts and all 41 R8 archive paths. The physical GET, browser and poll observations above are new executions.

**Self-review and attempts.** Mechanical review corrected one test declaration rejected by ESLint. Design review found an epoch change could temporarily clear the shareable result, and an already displaced observer could inherit the replacement’s 503. The final implementation announces read availability and distinguishes ordinary projection supersession from fresh-read retirement. The new 401/503 test and a pending-body neighbor verify that distinction. A timer-only removal initially passed because the waiter had already joined a pending GET. A delayed source arriving during active projection exercised the renewed delay. A settled-body control also survived one diagnostic removal. Holding the body open exposed its incorrect wait. Three raw R4 standalone producers returned the documented unbound 502. Their existing ADR-046 adapter changes the three producer declarations, preserves their assertions and passes. Startup metadata commands preceded the pinned wrapper, two inspection formatters failed, and an empty shell budget array prevented the first standalone probes from launching. The guarded runs above used the pinned versions. Initial archive verification treated a nested directory as a receipt, then encountered root’s post-admission release entry. Recursive frozen identities and the exact pre-release ledger prefix plus that single dated addition were checked. These earlier failures stand separately.

**Gap disposition.** The existing per-AC, parent-deliverable, requirement, invariant and operating-rule rows continue to govern. AC1–4 (R6-01/02/05/06) and AC5 (R6-03) retain their prior qualified evidence. AC6 gains the actual client/transport observations above. AC7 and parent deliverables 1, 2 and 5 gain mounted fixture evidence. Deliverables 3 and 6 retain the source and teardown proof scoped above. Injected parity remains engineered under D-ADMIN01A1-1. Human/AT remains with H105 under D-ADMIN01A1-2. No debt was unblocked. Full current contract, verification, final client/tests and ordinary mounted caller/fixture were reread during the two-pass self-review. F037 and D-REPAIR01D-1 stay open. B51 authentication pre-fix/removal evidence remains UNVERIFIED. Root owns fresh affected recheck, full-ticket independent review, whole-repair primitive audit, separate blind whole-A1 audit, F036 disposition and final integration before CODEORG01. Harness codex-cli/gpt-6.2-astra/headless, high effort requested and locally reported, effective window 828,400, active ceiling 700,000. Server identity and effort independently unverified.

## 2026-11-20T06:21:35Z — Equivalent capability queries

**AC6 / R6-04, parent 115a deliverable 4.** At `0dd9d7b58f67c7d97b6b4c6a4d4dada7428a5d96` the frozen probe gave 409 for the same insertion order, stale page-2 for reversed order, and a valid page-2 for a different cursor. The baseline detached lint, 93 Node tests and four mounted cases passed. The final public client in Node and native Chromium delivered page-3 and then 409 for both equivalent orders. Only the other cursor delivered page-2. Chromium’s loopback server saw the caller’s original query order in all three cases. The normalized key now follows the read through availability, pending reservation, observed retention/release, request-start notification, deadline checks and exact query-cache removal. [R9 finding](../reports/reviews/REPAIR01D-r9/findings.md) · [ADR-051](../../adr/ADR-051-capability-query-identity.md)

**Verification.** Clean product/test snapshot `1991cb6ddfc8e29dce648f168a49bd94211b07cd` passed `make lint`, all 101 Node tests and four mounted Chromium journeys, zero skips or retries. The eight appended cases cover native promise identity, distinct supplied fields and values, pending cancellation, a delayed projection, early direct reads and peers sharing a due result. All 49 supported earlier/frozen Node cases and 192 delivery combinations passed. In native Chromium, staggered and zero-delay cursor A/B reads each finished twice with A’s peer still open at release. The mounted shell verified renewed sign-in and complete same-session direct/body equality, visibility while a 503 body was pending, the settled refusal, and pagehide closing the peer. Keyboard, axe, 320 CSS px, measured doubled text and 44 px controls passed. Maximum mounted HTML/JS/CSS gzip sum was 90,905 bytes. Served JS SHA-256 `99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609`. Node 26.13.0, npm 11.20.0, Chromium 156.0.8078.4 revision 1248.

**Self-review and controls.** The original client failed four of the first six added cases and passed both different-cursor controls. The first correction passed all five frozen cases but failed the existing 19,100 ms deadline assertion, with 1,200 ms observed. A new visible-poll test also received the early direct result. Capturing a boolean at GET startup corrected that case, but a direct GET still pending at its deadline could then make a second observer wait again. The overlap probe observed no second delivery. Capturing the actual deadline permits that peer to receive page 2 immediately and both peers to receive page 3 at 14,100 ms. Six isolated single-decision changes on the final client each failed the selected comparison for promise equality, 409 supersession, physical abort, retained delivery, early direct delivery or expiry during the GET. No authentication comparison was performed. The two self-review passes covered the current source/tests, mounted client/fixture, contract and verification. The complete previous test file is an exact prefix. No public API or original assertion changed.

**Proof reuse and limits.** Local `proof-1991cb6d.json` records all seven exact origin/target path sets. These cover engine, Python tests/fixtures, harness, CI, Makefile, locks/configuration, wire, original planning/design/research inputs and R4/R6 oracles. Common predecessor `6f093e68cf23d5aff16fa8e5dc01bf212a4a1c58` and immediate predecessor `0dd9d7b58f67c7d97b6b4c6a4d4dada7428a5d96` were compared. Prior 2,245 Python tests including 334 PG, F032/F034 and the actual default anonymous-volume teardown come from `76b7423ddf13a0faf2bce3322889965a4e1541e4`. Three-era source comparisons and the 21/23/44 substitutions come from `ea131ff36825393202f08e246c732694947ad29b`. The earlier browser-fixture exclusion at these origins is covered by fresh mounted runs. Original tool/receipt hashes, 1,355 pins, 842 historical rows and 17 frozen R9 files were verified. The first local provenance script compared a receipt-catalog hash with an author-proof digest and stopped. It was corrected to verify the named author proof and underlying receipts separately. Startup location/document reads preceded explicit Node selection. All test and comparison runs used the pinned toolchain. Local receipts are under `/tmp/enargeia-repair01d-r10-20261120T055747Z`, including `diagnostics/reviewed-controls/results.json` and `diagnostics/reviewed-chromium/query.log`.

**Gap disposition.** The per-AC, parent deliverable, requirement contribution, invariant and operating-rule rows above continue to apply. AC1–5 and parent deliverables 3/6 retain their qualified proofs. AC6 adds the fixture evidence above. AC7 and deliverables 1/2/5 gain the mounted run. Actual composed and human parity remain at D-ADMIN01A1-1/-2. F037 and D-REPAIR01D-1 stay open. B51 authentication pre-fix and removal evidence remains UNVERIFIED. Root owns the fresh affected recheck, full-ticket review, whole-repair audit, separate blind whole-A1 audit, F036 disposition and final integration before CODEORG01. Harness `codex-cli/gpt-6.2-astra/headless`, high effort requested and locally reported, effective window 828,400, active ceiling 700,000. Server identity and effort independently unverified.

## 2026-11-20T07:35:46Z — full independent review corrections at 405cfd63

The full review reconciled three findings on the existing draft PR 37. The tested predecessor and the local branch both identify 405cfd63f584b6ff3e2205afa651eecdf77d898d and tree cbfd6d100808a8d4efde6227af3488100e37cfd5. Baseline evidence is reused at that identical commit for every tracked product, test, fixture, configuration and tool input. The independent receipts in reports/reviews/REPAIR01D-full-r1 retain the 2 GiB fixture failure and the passing 6 GiB rerun. Installed skills e981ec57d487a2c41d416672483b5a4df15b1233. Local telemetry reports the requested gpt-6.2-astra/high, effective window 828400, with a 700000 retained-context ceiling. Server identity and effort are independently unverified.

| Finding and layer | Planned change and decisive observations |
|---|---|
| AC5/AC7, fixture | Map timeout and connection loss at the injected witness and discovery calls. Verify the existing safe Problem before headers and normal iterator exhaustion at the first and later chunks. Check valid, absent and programming-error neighbors. |
| Parent 115a D2, fixture | Map the exact DATA00F0 conversion exception on signup. Exercise the protected form, error summary, retained safe fields and delivery, including matching, mismatching and unavailable terms. |
| AC3, fixture | Use FUND03's exact nonnegative-integer predicate on both supplied generations. Exercise stale conflicts and their returned records, verify unchanged account stores, and run genuine replacement/replay on intact code. |

Each adverse control runs against the predecessor and a separate isolated copy with only the new classification decision removed. The original B51 withheld demonstrations stay UNVERIFIED. The final clean detached suite, real default PG teardown, original source controls, self-review, gap readback and exact-head CI are due.

### Correction controls and author review

The correction has six product/test paths. The clean detached verification snapshot is a21294a80f929f3613f996dcc881d7d8bb5485e4. The four original frozen assertions pass there. The 24 new repository cases yielded 21 intended failures and three passing neighbors on 405cfd63, then 24 passes on the correction. The removal runner verified the imported Python module in each isolated copy and checked each failure against its expected assertion. No earlier authentication proof or release guard was removed.

| Isolated change | Observed failure | Intact evidence |
|---|---|---|
| Propagate the provider transport exception at the new translation site | Ten pre-header 500s in place of the prescribed 503, across the witness and four discovery methods. The first and later chunk comparisons both failed normal exhaustion. | All 12 pass. Both ordinary None stream cases and the programming-error neighbor pass on both trees. The no-store Problem equals the ordinary unavailable response after checking the per-request ID. |
| Omit InstanceError from the signup exception tuple | HTTP 500 at the 400 form-status assertion. | The protected form returned 400 with a request ID and an actionable target, preserved email and retry key, and cleared the password field. A different valid reference returned 403, missing configuration returned 503, and configured terms produced one delivery with 202. |
| Omit only the tenant-generation type check | On four deliberately stale calls the returned conflict record contained the invalid caller value, instead of 400 invalid_request. | All four refused before an account transition. An integer conflict preserved both inputs. |
| Omit only the principal-generation type check | The same four output/error comparisons failed with a deliberately stale integer tenant generation. | All four refused. The tests compared all account effect stores, including actions, principals, challenges, credentials and indexes, on both outcomes. |

Direct calls supplied 13 additional comparisons. Three provider methods were exercised at prepare, response, first chunk and later chunk, with a permitted stream as the neighbor. The thirteenth drove the terms converter directly. On the predecessor the six pre-header timeouts escaped, the six chunk boundaries failed normal exhaustion, and the conversion exception escaped. The two classification-only copies restored their respective 12 and one failures. The intact tree passed all 13. Each copy loaded through its own PYTHONPATH, with actual origins and assertions in the local handback. The Django form and restricted call have no JavaScript dependency.

**Self-review.** Pass 1 used the installed general checklist, with separate sweeps for diff hygiene, secrets, generated files, error handling, resource cleanup, consistency and test completeness. The repository has no extra checklist directory. The derived checks are Ruff, format, strict mypy, generated wire equality, TypeScript, ESLint and the locked suites. One launcher defect surfaced. Its noncanonical macOS PYTHONPATH made the existing FUND02 ownership test see its own package as a different path. The first full run ended with 2,268 passes and one failure before Node or Chromium ran. Comparing both import spellings confirmed the cause. The unchanged assertion passed with the physical path. No product exception, test edit or expected-value change was needed.

Pass 2 reread the final product changes, complete touched tests, account view, owner ports, affected callers, the 115d contract and shared verification. The generation check runs inside the inherited lock and before record construction. It does not coerce input or add a writer. The error adapter catches the declared converter exception. Provider lookups are the only new transport exception boundary. Subject lookup still follows exact permission, and the pre-header filter only drops a denied row. Installed identity, time, grants and permission ordering precede payload release. The shared client already handles the typed refusal and incomplete streamed body. The design review found no additional correction to those paths.

### Gap readback on the correction

| Local AC | Exercised behavior and remaining obligation |
|---|---|
| AC1 / R6-01 | Pending owner, both redemption paths and the post-hash recheck are covered by the intact account suite. B51 pre-fix and removal receipts remain UNVERIFIED. |
| AC2 / R6-02 | Original clocks, purpose ceilings, inclusive issuance, exclusive expiry and historical mailbox reliance retain intact fixture tests. Both B51 receipts remain UNVERIFIED. |
| AC3 / R6-05 | Finding 3 corrected at the returned-record boundary. The restricted replay and replacement seam used an actual stepped-up owner. The historical preparation/first-write proof pair remains UNVERIFIED. |
| AC4 / R6-06 | Exact proof, public and restricted diagnostics, and current disclosure on replay retain their intact fixtures. The B51 proof/receipt pair remains UNVERIFIED. |
| AC5 / R6-03 | Finding 1 corrected at the provider port and before every chunk. Ordinary denied operations still reach their exact three original 403 guards. Historical authorization-removal and pre-fix receipts remain UNVERIFIED. |
| AC6 / R6-04 | Fresh Node lifetime, retry, reordered query and native peer cases supplement the full browser run. The complete historic item-2 pair for every original check remains UNVERIFIED. |
| AC7 | Genuine restricted replacement, safe replay, stale prepared/mounted 401 and fresh 200 equality exercised. Ordinary reset has its own browser path. Positive current control is injected. Final independent dispositions and actual composed evidence are owed. |
| Universal | Same draft PR 37. Root owns the affected recheck, whole-repair and blind whole-A1 audits, F036/F037 and final integration. D-REPAIR01D-1 holds readiness, stacking and CODEORG01. |

| Original deliverable | Disposition on this tree |
|---|---|
| 115 D1 / 115a D1 | The same process, server and React shell retain six module routes and the unavailable-state navigation. |
| 115 D2 | The shell supplies shared read/appearance hooks. A2 owns full common inspection, graph/table, history and accessibility. |
| 115a D2 | Finding 2 corrected at the original signup form. All seven source wire bindings were checked, along with actual step-up, original key/field handling and restricted replacement. D-FUND03-2 remains PARTIAL through ADMIN02. |
| 115a D3 | All 1,434 complete HTTP associations across original, O207 and O208 matched. Each era retained 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 duties. Valid neighbors and the three original operation refusals passed. |
| 115a D4 | Client code and outgoing URL order preserved. Native stalled-body disposal, deadline and equivalent-query checks ran against the actual library. Domain activation and storage/receipt parity remain with their owners. |
| 115a D5 | Locked toolchain and generated binding checked. Mounted keyboard, focus, axe, reflow, computed enlargement and compressed size are fixture observations. H105 and G103/PROOF04 remain owed. |
| 115a D6 | The separate default fixture observed its new anonymous volume live and confirmed exact container and volume absence. The external-DSN and command-removal controls passed their respective comparisons. Both original F032 child programs and F034's standalone and in-suite five-second oracle were preserved. Earlier F034 timeouts remain unexplained. |

The original parent AC1 engineering contribution includes the corrected server errors. AC2 remains partial at the fixture layer under B51. AC3 is met-engineered(D-ADMIN01A1-1), pending actual OPS01/FUND06/OPS02 control, transaction, budget and effect evidence. AC4 retains H101/H105 and D-ADMIN01A1-2 for actual people, representative devices and assistive technology. AC5 remains partial through the independent sequence and parent hold.

| Requirement contribution | Current evidence and owner |
|---|---|
| REQ-P2-EPI-0001 | Each maturity dimension varied independently through the reader. Runtime and quality claims require the producer. |
| REQ-P2-EPI-0005 | Typed unavailable discovery and the shell’s unavailable navigation exercised. A2 and later handlers own the remaining workflows. |
| REQ-P2-ELE-0007 | Complete producer/action join plus failure/recovery on the registration slice. Operational evidence remains scoped to each handler. |
| REQ-P2-ONT-0008 | Source/registration associations conserved. FUND05 owns the operational ontology GET and mounted registry parity. |
| REQ-P2-ADMIN-0001 | Identical actor/scope/version parity at the real registration entry. Per-operation controls remain with each handler. |
| REQ-P2-ADMIN-0002 | Immutable original and both overlay readouts matched the independent source comparison. |
| REQ-P2-ADMIN-0004 | One authenticated shell and read client, with the form and reader owning their distinct diagnostics. |
| REQ-P2-ADMIN-0021 | Early shell and registry preserved. Actual command, receipt and inspection panels remain B/A2 contributions. |
| REQ-UX-0500 | A1 contributes the actionable field error and keyboard-safe reset. A2/H105 retain complete process and human proof. |
| REQ-UX-0501 | Mounted payload and bounded byte/physical read checks. Representative performance remains unmeasured. |
| REQ-P2-ADMIN-0020 | A1 contributes two replacement variants. A2/PROOF04 retain the wider 43-step and three-workflow acceptance. |
| REQ-SEC-0001 | FUND03 owns generations, proof, revocation and replay. D-FUND03-1/-2/-3 retain the real environment, durable and privileged legs. |
| REQ-SEC-0002 | FUND03 remains the authority for isolation. B22/F018/AM-04 keep the writer/runtime decisions at their existing triggers. |

The 14 rows under **Manifest operating clauses** above also apply to this correction. Clock uses date -u. CI is recorded on the pushed head. Status is fixture or engineered at the stated boundaries. Gates remain with the operator. Production mutations are absent. Tests preserve every predecessor assertion. The harness recorded here is the fresh correction author. History batches the authorized coordinator records with the substantive fix. Full deferral review found no newly unblocked row. Reporting preserves both failed attempts and attained evidence. The checkout follows B24’s read boundary. The noncompacting run uses B43’s ceiling. The full tail stays at its existing gates. This correction required no extension of product scope. All nine invariants retain their stated owners and layers.

### Verification results

Clean detached lint passed, including all 81 mypy source files, the generated wire equality, TypeScript and ESLint. The successful complete make test ran on the locked checkout with PostgreSQL 18.6, linux/amd64 PostGIS image 4a43e3c3…, 6 GiB tmpfs, Python 3.13.18, Node 26.13.0/npm 11.20.0 and Chromium 156.0.8078.4 revision 1248. All 2,269 Python tests passed, including 334 PG, followed by 101 Node and four Chromium passes. No suite skips or browser retries. Browser observation ranged from 90,902 to 90,906 compressed bytes for mounted HTML, JavaScript and CSS, under 153,600. The served JavaScript SHA-256 was 99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609. The mounted pagehide-only control failed specifically at live peer closure, observed its modified served bundle and restored the intact digest.

The pre-existing source utilities, independent three-era product comparator and the exact 21/23/44 substitutions passed their specific expected comparisons. All 1,355 fixed design, packet, research, SQL/JSON and lock paths matched. The 842-row historical inventory matched its recorded checks, including nine originally different rows. All prior bytes of the three extended Python test files matched the predecessor. Both F032 original programs, call paths and exact output assertions matched their historical sources. The read-ahead control distinguished zero captured bytes with the original reader from both correct outputs. All six timeout/reap and output checks passed. F034 passed at depths 8 and 128 standalone and inside the full suite, preserving its original five-second assertion. All 135 original frontend assert occurrences and 50 browser expect expressions were present.

The four new single-decision controls and first-attempt failures are retained locally under /tmp/enargeia-repair01d-r11-20261120T071610Z/diagnostics. Startup’s system Python lacked the tokenizer. The cached interpreter executed the original source selectors. The initially empty Docker image store required restoring the exact pinned digest. One cleanup command using forced removal was rejected before execution. The generated bytecode file was moved into owned scratch and the empty cache directory was removed. Neither failure changes a test result. The previous review’s 2 GiB failure remains in its archive. The original auth pre-fix and guard-removal receipts remain UNVERIFIED under B51. Exact final SHA, external CI, resource cleanup and command results belong to the local handback and the same PR.

## R11 correction of registration and account errors

Author baseline `4514775beb1dfe29df7263a91812ab7c9a666fd5`. Tested detached product `aef701dd2a3e08963d1e9c4816db2d5ac4b1474e`. The three frozen findings are in `docs/build/reports/reviews/REPAIR01D-r11/findings.md`. ADR-053 records the decisions and the sole authorized change to an original assertion. Harness codex-cli/gpt-6.2-astra/headless, requested and locally reported high effort, effective window 828,400 and active ceiling 700,000. Server identity and effort independently unverified. Implement-spec and self-review used installed revision e981ec57d487a2c41d416672483b5a4df15b1233.

| Finding | Change | Normal-entry evidence |
|---|---|---|
| R11-1, AC5/7 | The existing FUND03 decision distinguishes typed unreadable authority from an invalid or expired identity. The snapshot lookup uses the existing narrow dependency wrapper. | Valid session and 200 neighbor, readable revoked 401, unreadable including stale revoked detail 503, timeout and connection error 503. At response construction the same closed no-store Problem is returned. After headers the first or next chunk ends normally with no further bytes. Direct expiry precedes typed unreadability. A programming error propagates. |
| R11-2, 115a D2 | After the original declaration-status checks, the adapter narrows FUND02 VersionRef to the pinned activation ArtifactRef enum and 1–256-character limits. | Protected POST /signup rejects all frozen malformed requests with 400. Includes missing and extra members, integer, exact fractional and inexact numbers, digest alphabet and lengths. Valid alternate references return 403, unavailable configuration 503 and a match 202 with one delivery. A direct comparison exercised every declared kind at both bounds. |
| R11-3, AC3 | FUND03 checks the key and closed action domain before replay indexing or record construction. | Stale conflicts at valid key bounds, all three known unsupported actions refused, malformed inputs return invalid_request 400. All eleven compared account stores preserved. Actual one-character and 256-character keys each committed once and replayed without another grant. **Original assertion exception:** in test_identity.py only the grant_admin case changes from a refused record to an exact 400 invalid_request error plus eleven-store equality. Its original actor/key/generation arguments are preserved. |

### Decisive checks and author review

The final selection covered 65 new cases and the adjusted original case. On the actual predecessor modules 45 failed and 21 passed. On intact corrected modules all 66 passed. The five primary isolated changes affected only snapshot exception classification, unreadable result classification, submitted-reference validation, stale-key validation or unknown-action validation. Ten selected assertions failed across these five copies. The unavailable fake returned only an unavailable value or threw a dependency exception. Stale keys reached at most conflict, and the unknown action reached the original refused-record branch. The detailed reference-kind, id-limit, version-limit, key-upper-bound and key-scalar removals each failed their selected comparison. Exact changed expressions, selections, actual resolved module paths and expected assertions are in the local handback. Raw predecessor exceptions for unhashable inputs document the old behavior. The decisive key and action comparisons use the bounded no-effect cases. All 49 intact frozen R11 probes passed, including the 17 previously failing comparisons.

The mechanical pass checked the general checklist, Ruff, formatting, strict mypy, generated wire, TypeScript, ESLint, controlled resources and the staged path set. There is no repo-specific checklist directory. Design readback followed the form, proof checker, snapshot owner, current-release checks, iterator, mounted error view and client status branches. It separated the reference predicate from declaration equality so the original comparison and its order are explicit. The original step-up, replay, generation, commit and unsupported-action decisions remain present. No frontend, route, dependency, registry, grant, canonical source or original fixture changed. Ancillary packet pages were finished during verification after the substantive patch. The admitted inventory, exact provenance and aliases were mechanically verified before release.

### Acceptance and parent gap dispositions

| Item | Achieved evidence and remaining duty |
|---|---|
| AC1 / R6-01 | Intact pending-owner, cross-browser activation and post-hash checks pass at fixture layer. Historic B51 pair UNVERIFIED. |
| AC2 / R6-02 | Verification, change-email and ordinary reset clock and reliance tests pass on intact code. Historic B51 pair UNVERIFIED. |
| AC3 / R6-05 | Restricted replacement, first-write preparation, valid conflict and actor-bound replay exercised. R11 input decisions separately verified. Historic B51 pair UNVERIFIED. |
| AC4 / R6-06 | Exact proof, purpose-specific response and historical acknowledgement regressions pass. Historic B51 pair UNVERIFIED. |
| AC5 / R6-03 | Mounted and direct snapshot errors plus the three original operation denials and permitted neighbors pass. Historic B51 pair UNVERIFIED. |
| AC6 / R6-04 | Unmodified Node and physical-browser suite exercises shared read lifetime, visibility, deadlines, response disposal and live peer closure. Historic verification and independent audit obligations stay as recorded. |
| AC7 | Restricted replacement/replay and the mounted ordinary-reset flow retire stale reads and permit a new authorized read on the same fixture principal. Independent final integration remains due. |
| 115 D1 and 115a D1 | Django bootstrap, six-module shell and safe navigation exercised by mount and Chromium tests. |
| 115 D2 | The existing mounts and shared read interface support the parent contribution. A2 owns full common inspection and accessible components. |
| 115a D2 | Seven account bindings, signup, verification, signin, step-up, logout, reset and restricted replacement checked. Durable identity remains with ADMIN02. |
| 115a D3 | Three source eras, all 1,434 HTTP associations, 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 duties per era checked. Original owner, permission, alias, binary/JSON, study, milestone and maturity distinctions preserved. |
| 115a D4 | Shared reader retains URL order, strict decoding, independent Retry-After timing, scope loss and replacement. Snapshot classification now reaches the matching shell status. |
| 115a D5 | Locked Node/npm/Chromium, keyboard, axe, reflow, measured text doubling, 44-pixel targets, delayed stylesheet and served bytes verified in the existing suite. |
| 115a D6 | Separate default fixture observed the new anonymous volume live and confirmed exact container/volume absence. Finalizer-command removal and external-DSN controls pass their intended comparisons. |
| 115 / 115a AC1 | Engineered shell and owner interfaces. Domain activation and A2/B contributions keep their named owners. |
| 115 / 115a AC2 | Actual fixture and error controls above. Original verification item 2 remains partial under D-REPAIR01D-1. |
| 115 / 115a AC3 | MET-ENGINEERED against injected current control. OPS01, FUND06, OPS02, A2/B and PROOF04 owe composed service/storage/job/receipt and staging proof. |
| 115 / 115a AC4 | Local browser evidence only. H101 runtime and H105 actual human/AT evidence remain open. |
| 115 / 115a AC5 and universal | This is correction progress on the same draft. The coordinator owns fresh recheck, both whole-range audits, F036/F037 and final integration. CODEORG01 and stacking stay held. |

The per-ID gap rows under **Requirement contributions** remain the authoritative allocation. This pass checked the complete three-era catalog for REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 and REQ-P2-ADMIN-0001/0002, and the shared bootstrap and error boundary for REQ-P2-ADMIN-0004/0021. A1's contributions to REQ-UX-0500/0501 and REQ-P2-ADMIN-0020 received the mounted browser and transport checks. FUND03 owns REQ-SEC-0001/0002. The selected changes satisfy the fixture-layer error duties. Operational capabilities, independent human truth and representative performance retain their exact original gates.

| Manifest operating rule | This correction |
|---|---|
| Clock | UTC event times from date -u. |
| CI | Exact pushed branch, PR head, boundary and Actions run compared in the handback and live PR body. |
| Status | Local synthetic fixture evidence only. |
| Gates | Existing B22/B48/B50/B51 rulings preserved. |
| Production | All writes and test accounts isolated. |
| Tests | Original pins and assertions compared. ADR-053 names the single exception. |
| Harness | Requested and locally reported Astra/high separately recorded. |
| History | Append-only correction and original 115a landing preserved. |
| Deferrals | Full register read. No status flip or new trigger. |
| Reporting | Failed attempts and actual comparisons retained below and in the handback. |
| Read boundary | Operator's amended checkout rules and held-file restrictions applied. |
| Context | Launcher peak last-token occupancy tracked, no nested reviewer. |
| Full tail | CAP/GATE/REC/DOC sequence and current-state evidence still owed. |
| Extension | Bounded R11 correction under original owner contracts. |

The nine manifest invariants continue at their original layers. D-FUND03-1/-3, D-FUND02-1/-2 and D-ADMIN01A1-1/-2 keep their triggers. D-FUND03-2 remains PARTIAL until ADMIN02. D-REPAIR01D-1 remains OPEN. H101–H107, source/OBS/RC and commercial/public duties remain with their original owners.

### Final local evidence

Clean detached make lint and make test passed on the tested product snapshot. Python 3.13.18 passed 2,334 tests including all 334 PG cases against PG18.6 and the exact pinned linux/amd64 PostGIS image on an owned 6 GiB tmpfs. Node 26.13.0/npm 11.20.0 passed 101 cases. Chromium 156.0.8078.4 revision 1248 passed four with zero retries. Mounted HTML, JS and CSS totaled 90,902–90,905 gzip bytes with served JS digest 99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609. Both F032 programs and timeout/reap checks ran. F034 passed standalone and in-suite at its original five-second bound. Earlier unexplained F034 timeouts remain recorded.

The original reconstruction, specific 21 account, 23 envelope and 44 projection substitutions passed. All 1,355 fixed design/research/packet/SQL/JSON/lock paths and the 842-row historical inventory matched their pinned expectations. Prior baseline tests were reused from a21294a80f929f3613f996dcc881d7d8bb5485e4 through 4514775beb1dfe29df7263a91812ab7c9a666fd5 only after verifying every non-documentary path and external oracle. Historical F032/F034 source and frontend assertion conservation were reused on their exact path sets and both heads. Final executions were fresh.

The first startup image inspection and first suite launch found the pinned image missing. Both failures were retained. The final suite used the restored exact digest under an owned local tag. An additional long-parameter control initially selected an uncollected pytest node. The corrected collected node produced the intended failure. The first archive comparison found five pytest-generated bytecode files from running the frozen probes. The author moved only those files to owned scratch and compared all 46 archived files with the original freeze. A subsequent comparison had sought an external historical verifier in a detached Git snapshot where it was not yet tracked. Verification against the prior pinned external verifier bytes and the current tracked copy passed. The earlier independent 2 GiB fixture failure is preserved in its original record.
Recorded 2026-11-20T08:46:30Z.

## R12 correction of registration and signup errors

Started 2026-11-20T09:17:05Z on 66e62a1667bef6902201013467338d0d6d81a3f6, same draft PR 37. The full deferrals ledger has no newly unblocked obligation. D-REPAIR01D-1 remains open. The correction consumes the existing FUND03 decision and activation ArtifactRef comparison.

| Boundary | Expected outcome and test |
|---|---|
| Same installation, live or expired minted session, snapshot unreadable, timed out or disconnected | Test the initial lookup, pre-serialization recheck, response construction and first/later chunk. Before headers expect the closed private 503 for live identity and 401 for expiry. After headers expect no further bytes. Programming errors remain diagnostic. |
| Missing terms, or present terms with malformed input bytes | Missing declaration wins with 503. With a present declaration the original parse/conversion failure wins with 400. |
| Convertible submission, unusable declaration | Require 503 and empty signup, principal, challenge and delivery stores. Exercise tuple shape, kind, scalar ID and version, length and digest. Submit both valid independent input and the actually rendered form. |
| Valid declaration | A malformed reference gives 400, a different valid reference gives 403, and an exact match including a 256-character astral value gives 202. |

### Review and gap against the original contract

The author re-read the final server modules, the new regression file, the request and release callers, the 115d contract, shared verification and the admitted readback packet. The mechanical pass found an unsorted import and two lint diagnostics on the test clock loop. Corrected both sites and reran clean detached lint. The design pass traced form rendering through POST, the identity snapshot through FUND03, and the buffered and streaming consumers through the shell. It found no further product defect in the assigned classifications. Valid declarations use one check for both GET and POST. Installation continuity still precedes the live identity check, and only the two supported transport exceptions become an unreadable snapshot. ADR-054 records the representation change and its frozen-probe qualification.

| Criterion | Achieved fixture evidence and remaining duty |
|---|---|
| AC1 / R6-01 | Existing activation and owner tests cover pending ownership and single-effect redemption. Original proof pair remains unverified under B51. |
| AC2 / R6-02 | Existing challenge and mailbox tests cover the original issuance, expiry and historical evidence bounds. B51 holds the original proof pair. |
| AC3 / R6-05 | Restricted replacement, stale credential rejection and legitimate replay ran through the owner and mounted read. The original B51 proof remains owed. |
| AC4 / R6-06 | Existing public and restricted receipt and proof tests cover original fields, purposes and error precedence. B51 holds the original proof pair. |
| AC5 / R6-03 | Live/expired × three snapshot signals × five release stages. Initial, pre-serialization and response errors use the closed Problem. A stream gives only its already-authorized prefix. The original three 403 cases reached their named denials. New classification controls are specific to this correction. |
| AC6 / R6-04 | The shared client and shell keep their existing lifetime, disposal and replacement interfaces. The full Node and mounted suites exercise these paths. The original proof disposition stays under B51. |
| AC7 | Actual restricted replacement uses default 503, authorized matching direct/mounted reads, stale 401 and a fresh authorized read. The Chromium journey covers ordinary reset and reauthentication. All positive control-provider observations are engineered. Root owns the independent final integration. |
| Parent D1 / AC1 | The fixed shell, six modules and account forms consume the same session and read routes. A2 owns common panels. |
| Parent D2 / AC1–2 | Seven wire/form associations compared. The real signup form and direct adapter both recognize an unusable declaration. On refusal the account and delivery stores stay empty. |
| Parent D3 / AC1–3 | Original, O207 and O208 joins matched all 1,434 operation associations, 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 duties per era. Maturity, original operations, permission and kind guards retain their existing tests. |
| Parent D4 / AC1–3 | The filtered read reaches the existing 401 sign-in and 503 unavailability handling. Current actor, scope and version match through the integrated replacement test. |
| Parent D5 / AC1–2,4 | Locked Node build and mounted keyboard, axe, narrow layout, enlarged text, action targets and served-size checks. H105 owns real people and AT. |
| Parent D6 / AC2,5 | Separate default-harness session observed the newly created anonymous volume and confirmed it and the container absent. External-DSN and explicit cleanup command controls ran. Both F032 programs and F034 ran with their original time limits. |
| Parent 115 / 115a AC3–5 and universal | Actual service, storage, budget, receipt and current-control parity remain with OPS01/FUND06/OPS02, A2/B and PROOF04. H101/H105, source and human claims remain gated. This is correction progress on draft 37. F036/F037, independent recheck and whole audits remain open. |

The individual **Requirement contributions** rows earlier in this ledger apply to these same paths. Source comparisons and maturity tests cover REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 and REQ-P2-ADMIN-0001/0002. The shell/error and integration tests cover REQ-P2-ADMIN-0004/0021 and A1's contributions to REQ-UX-0500/0501 and REQ-P2-ADMIN-0020. FUND03 owns REQ-SEC-0001/0002. Each keeps its original operational and human acceptance layers.

| Operating rule | Application to this correction |
|---|---|
| Clock | UTC clock supplies records and receipts. |
| CI | Compare pushed, PR, boundary and Actions heads before handing back the draft. |
| Status | Server evidence is fixture-level. Injected positive authority is engineered. |
| Gates | B22, B48, B50 and B51 apply. Existing human decisions keep their triggers. |
| Production | Only isolated synthetic sessions and ephemeral PostgreSQL fixtures used. |
| Tests | Five isolated copy comparisons distinguish wrong safe errors. Source, fixture and original maintained assertions conserved. |
| Harness | Headless Codex requested and locally reported gpt-6.2-astra/high. Server identity independently unverified. |
| History | Batch records on the substantive branch. Preserve the original A1 landing and exact R12 review archive. |
| Deferrals | Full ledger read. D-REPAIR01D-1 stays open. ADMIN02 owns durable identity. First-writer grants stay with their existing owners. |
| Reporting | Failed runs and stale receipts are identified in the handback. |
| Read boundary | Original checkout and isolated test tree used under the dated override. Held contents excluded. |
| Context | Peak retained usage measured by the launcher against 700,000 and the 828,400 effective window. |
| Full tail | CAP.1, CAP.2, CAP.3, GATE-ACCEPT, REC.1–3 and DOC.1–2 retain their sequence and gates. |
| Extension | Both corrections follow existing 115d/115a scope. |

The nine cross-cutting invariants retain their prior gap dispositions. In particular, the source identity and complete catalog remain pinned, FUND03 retains the authentication and effect decision, and the shell consumes the same permitted read. Source authority, actual independent human truth, live performance and cost retain their existing gates.

### Classification proof

On 66e62a16 the preliminary selection had 10 failures and 33 passes. The expanded selection had 21 failures and 48 passes. The maintained corrected selection passed all 69. On physical-path, import-verified copies, replacing only the new snapshot representation gave 503 for expired identity. Relaxing the declaration container or scalar checks gave 403, omitting the arity decision exposed 500, and restoring the old form rendering gave 400. Across these five copies, ten comparisons failed as intended and six unaffected neighbors passed. The arity result uses the mounted HTTP comparison. The earlier direct unpacking exceptions are retained separately. Every copy case exercised an existing refusal.

The original frozen R12 scripts passed 40 of 41. The non-scalar unedited-form probe indexes the invalid ID before it can submit, and stops because the form now carries JSON null. Both lone-surrogate cases in the maintained rendered-form tests reach POST and return the private 503 with empty stores. The frozen script and its result are preserved. D-REPAIR01D-1 and B51/F037 remain UNVERIFIED.

### Final local verification

Clean detached product/test snapshot `5805a4907ee609f6a24bf8b1588b412e40bc90dc` passed full lint and make test. Python 3.13.18 passed 2,403 cases including 334 PostgreSQL cases, with zero skips. The server was PostgreSQL 18.6 on the pinned PostGIS image with a 6 GiB tmpfs. Node 26.13.0/npm 11.20.0 passed 101 tests, and Chromium 156.0.8078.4 revision 1248 passed four with zero retries. Mounted HTML, JS and CSS totaled 90,901–90,911 gzip bytes. Served JavaScript SHA-256 was `99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609`. A separate default session confirmed live observation and subsequent absence of its container and anonymous volume. The full-suite container was also removed.

The original packet utilities, 21 account substitutions, 23 envelope substitutions, 44 projection substitutions, three-era owner joins and generated wire check ran afresh. Both F032 child programs and the original timeout/reap controls passed. F034 passed standalone and in the full suite. All 1,355 source/configuration pins and the 842-entry historical inventory matched. No prior test file changed from 66e62a16. Historical original-program and frontend-assertion comparisons were reused across 66e62a16 and 5805a490 only on the exact path sets in the handback. The predecessor's full baseline was reused across aef701dd and 66e62a16 after confirming the 52 documentary differences and 36 external tool/oracle pins.

The first startup command lacked tiktoken, and the first baseline wrapper stopped on an empty Bash array. Both are retained with the successful offline checks. The pinned image was absent on first lookup and its exact digest was restored. The initial lint, both predecessor selections, deliberate copy comparisons, historical cleanup-command control and the pre-POST frozen-probe failure are retained. The older 2 GiB exhaustion, alias-path failure, F033 stale CI readings and F034 timing failures remain in their original evidence. The local handback is `/tmp/enargeia-repair01d-r13-20261120T090410Z/handback.json`.

## Second whole-repair audit correction · 2026-11-20T11:20:59Z

Baseline and audit head `26bddcbc9f731087457c54de1e1451f6e0a708dc`. Clean detached product/test head `6f7f75befd58c596904dc09f2d70cd3c3aed7afd`. The audit finished normally. The baseline reuses its lint, 2,403 Python, 101 Node, four Chromium and real default teardown results at the identical tracked tree. Its two findings and evidence limits apply. The before-phase admission covered 167 inputs, 22 original range selections and nine aliases. The author finished those reads before editing. The 11 repeat inputs, final changed product/test files, both skills, general checklist and affected callers informed the final gap review.

### Changes and decisive comparisons

FUND03 checks Unicode scalar text where the public request ID is already checked under the owner lock. Direct and mounted verification and password reset reject unrenderable IDs on fresh and historical public replies. A 256-character ID with valid neighbors on both sides of the surrogate range, an escaped ampersand and astral characters round-trips through the success template. The predecessor auditor observed the predicate decision and actual Django encoding failure. A preceding effect is inferred from the call order. The malformed record has no demonstrated external injection path or observed predecessor account effect.

The signup form resolves the declared reference once. Its existing body is available under the pinned fixture digest, including a different ID or version. Missing content produces a visible explanation and disabled submit. The server independently enforces availability. The exact kind, ID, version and digest still bind every accepted submission. ADR-055 contains the GET/POST decision table. Mounted Chromium confirmed the disclosure appears above the enabled button for the supported new version and the unavailability message appears above the disabled button for an unknown digest.

| Decision in the actual owner | Assertion that failed on 26bddcbc and on the separate single-decision copy |
|---|---|
| Public ID text | Predicate accepted an ID containing a lone surrogate. ASCII, maximum-length astral and scalar-edge IDs remained valid. |
| Disclosure for a nondefault version | Fixture text was absent from the rendered paragraph for the new version. |
| Availability of declared content | The configuration decision accepted a submitted match for an unknown digest. |
| Unavailability message | The rendered form lacked the visible explanation. |
| Unavailable submit | The rendered signup button was enabled. |

Five predecessor comparisons and five copied comparisons exited 1 at their intended assertions. Each checked positive and negative neighbors first. All five intact comparisons passed. The imported owner and template paths and hashes are in the local receipt. Copied and predecessor checks used only a predicate, template or configuration decision. The nine maintained tests reached actual Django responses on the intact tree.

The frozen terms probe passed unchanged. The frozen ID probe's evaluator admits only three builtins and stopped at a NameError on the corrected predicate. Its verbatim run supplies no corrected result. With the two ordinary builtins used by the new comparison available to its evaluator, its original inputs, predicate, template and assertions passed. The ordinary ID was accepted and rendered. The lone surrogate was refused by the predicate and still failed the isolated raw renderer, as expected.

### Author review and gap

The mechanical pass covered Ruff lint and formatting, strict mypy, generated wire parity, TypeScript and ESLint, the full suite, diff hygiene, generated-file ownership, secrets, resources, names and failure paths. The new test file was formatted before the clean snapshot. The design pass traced the public verify/replay and reset paths, both sides of password preparation, form rerendering and fresh declaration comparison. One fixture content binding covers version changes without a second registry or an extra wire field. The original four-field reference determines consent on POST. Neither the restricted redemption contract nor the shared read client needed an edit. The author found no further correction within these findings. Independent affected recheck is pending.

| 115d criterion | Fixture result and remaining proof |
|---|---|
| AC1 / R6-01 | Both activation modes and the post-hash owner check passed intact. B51 predecessor and removed-guard receipts remain UNVERIFIED. |
| AC2 / R6-02 | Fresh and historical event windows, purpose ceilings and legitimate later reliance passed intact. Original B51 pair UNVERIFIED. |
| AC3 / R6-05 | Restricted replacement, failed preparation, safe replay and old/new read behavior passed intact. Original B51 pair UNVERIFIED. |
| AC4 / R6-06 | Fresh and historical public text refusals and valid rendered IDs passed for both purposes. The new data-only proof covers scalar text. Original proof, generation, eligibility and replay pairs stay UNVERIFIED. |
| AC5 / R6-03 | Initial, buffered and per-chunk releases, mixed precedence, operation-specific denials and allowed neighbors passed. Original B51 authorization pairs UNVERIFIED. |
| AC6 / R6-04 | Current Node and Chromium suites exercised disposal, replacement, retry, visibility and peer closure. Earlier scoped controls are historical. Complete individual decision-pair coverage remains partial. |
| AC7 | Chromium drove ordinary reset through stale registration and a new login. A separate restricted replacement began with 503, then 200 under the fixture grant, delivered one 64-byte chunk, stopped the stream, rejected the old credential and permitted the same registration after sign-in. Independent recheck, blind whole-A1 audit and root integration are owed. |

| Original 115/115a duty | Current disposition |
|---|---|
| D1 and parent D1 | One structural shell, six modules, no-JS navigation and fixed routes. Fixture-tested. |
| D2 and parent D2 contribution | Seven source-bound account operations. Corrected public acknowledgement and visible signup disclosure. A2 owns common inspection and B owns commands. Durable identity stays at ADMIN02. |
| D3 | All three source eras, 478 distinct operations, 84 descriptors, 70 resources, 772 memberships and 28 duties per era. FUND05 owns the operational capability GET. |
| D4 | Browser/direct reads use the same actor, version and scope. Default unavailable and injected permitted paths remain distinct. |
| D5 | Pinned toolchain and mounted keyboard, axe, 320px reflow, 200% text, 44px controls and served bundle measurement. H105 owns human/AT and representative performance. |
| D6 | Real default anonymous-volume teardown and command/external-DSN controls passed. F032 and F034 were verified separately. |
| Parent AC1 | Engineered account and shell contribution present with named unavailable owners. |
| Parent AC2 | Fresh fixture positives and negatives pass. Original proof and parent acceptance partial under D-REPAIR01D-1. |
| Parent AC3 | MET-ENGINEERED(D-ADMIN01A1-1). Actual current-control, service/storage, budget/job/receipt and staging proof await the existing owners. |
| Parent AC4 | MET-ENGINEERED(D-ADMIN01A1-2). Actual human, source, public and commercial evidence retains its own gate. |
| Parent AC5 / universal | Author verification complete at the fixture layer. B51, F036/F037 and root's quality sequence hold readiness and chain advance. |

The per-ID rows in this run's **Requirement contributions** table retain their assigned owners. REQ-P2-EPI-0001/0005, ELE-0007, ONT-0008 and ADMIN-0001/0002/0004/0021 retain the A1 registration and shell contribution. REQ-UX-0500 gains the visible disclosure and safe unavailability check. REQ-UX-0501 retains bounded rendering, and REQ-P2-ADMIN-0020 retains browser/API fixture parity at A1, with A2 accountable for those three IDs. REQ-SEC-0001/0002 retain FUND03 ownership. The nine manifest invariants were reviewed against source identity, single writers, distinct evidence, mounted parity, study denominators, retained duties, current authority, original evidence layers and mandatory interpreted inputs. No operational activation is claimed.

| Manifest operating rule | Application |
|---|---|
| Clock | New dates use the UTC clock. |
| CI | The exact pushed, PR, boundary and Actions heads are recorded externally after the substantive push. |
| Status | Local account behavior is fixture-verified. The positive registration witness is injected and remains engineered. |
| Gates | B22/B48/B50/B51 and existing human/source gates govern. |
| Production | Isolated, synthetic runtime only. |
| Tests | Original maintained tests and the terms bytes/digest are conserved. Five isolated data/render comparisons have corresponding intact neighbors. |
| Harness | Headless Codex, locally requested/reported gpt-6.2-astra at high effort. Server identity independently unverified. |
| History | One substantive update to draft PR 37, with root's enumerated archive and dated contract/ledger changes preserved. |
| Deferrals | No new closure trigger. D-FUND03-1/-2/-3 and D-ADMIN01A1-1/-2 retain their owners. D-REPAIR01D-1 stays OPEN. |
| Reporting | Local handback records exact checks, failed expectations, tooling qualification, resources and final CI. |
| Read boundary | Authorized checkout and disposable isolated dependencies. Held contents excluded. |
| Context | Launcher effective window 828,400, retained ceiling 700,000. Actual peak recorded at handback. |
| Tail | CAP.1–3, GATE-ACCEPT, REC.1–3 and DOC.1–2 remain due in order. |
| Extension | Existing 115d/115a scope and REPAIR01D PR. |

### Verification evidence

Clean detached `make lint` and `make test` passed. Python 3.13.18 ran **2,412 tests**, including all 334 marked PostgreSQL tests, with zero skips. PostgreSQL 18.6 used the exact pinned amd64 PostGIS image and a 6 GiB tmpfs. Node 26.13.0/npm 11.20.0 ran **101 tests**. Pinned Chromium 156.0.8078.4 revision 1248 ran **four tests** with zero retries. The three mounted pages used 90,899–90,906 gzip bytes for HTML/JS/CSS, below 153,600. Served JS SHA-256 was `99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609`. The separately invoked default teardown observed its new container and anonymous volume alive and confirmed exact Docker absence afterward. The main tmpfs container was also removed.

Fresh source checks covered the original utilities and **21 account, 23 envelope and 44 projection substitutions**, their specific failed comparisons and unchanged positives, and all 1,434 source-to-product operation associations. All 1,355 source/configuration pins and 842 historical inventory entries matched. All pre-existing test files were byte-identical to the correction baseline. F032 preserved both original child programs and the readiness/output/exit/kill/reap assertions. F034 passed both its standalone and in-suite original five-second depth-128 check. The earlier unexplained timeouts, 2 GiB fixture exhaustion and prior ADR-053 assertion adjustment remain in their historical receipts.

The pinned image was absent on the first local inspection and was restored by digest before either PostgreSQL run. Failed deliberate comparisons and the frozen evaluator's NameError remain in the local handback at `/tmp/enargeia-repair01d-r14-20261120T104545Z/handback.json`. The baseline reused only the exact audit tree. The final full suite and original source/control checks above ran afresh.


## 2026-11-20T12:47:45Z — Grouped correction of the five original-assignment findings

Harness: codex-cli/gpt-6.2-astra/headless. Requested and locally reported gpt-6.2-astra, high effort. Effective window 828400, retained ceiling 700000. Server identity independently unverified. Same branch and draft PR 37. ADR-056 records the decisions.

Baseline and reuse. Both independent reviews exited normally at `52d1128498cb6748feb27ace747888e1ca0704fd`. The correction started from that exact commit and tree `5a0c022bf5677d350c1b86fd17712356cc526a3f`. Verified frozen reports, source hashes, late evidence and the credited canonical npm installation, lint, full suite and teardown logs. Reused the blind auditor's clean baseline for that identical tracked tree, including every product, test, config, fixture, tool and oracle path. Only the coordinator ledger and dated ticket note differed in the original working directory. The first audit install omitted ignore-scripts and receives no baseline credit. The before-phase packet and actual findings, probes and qualifications were read before product edits.

| Frozen finding | Corrected behavior at the normal entry | Decisive comparison and intact neighbors |
|---|---|---|
| Password truncated at 64 of 90 code points | Signup, reset, sign-in and step-up use native password entry with a character-count pattern from FUND03. The real holder completed reset, sign-in, a subsequent reset, renewed registration and step-up. | Old JS and template reproduced truncation. Separate restored limits on the shared field and reset field failed only their cases. The intact fields retained 170 UTF-16 units for the valid 90-character value. Chromium also checked 14/15 and 128/129 with ASCII and supplementary text. |
| Transport denial presented as denied permission | Only the exact FUND03 JSON 403 fallback code selects supported-browser instructions. Genuine denied registration permission retains the restricted message. | Prior display lacked the instruction. Separate copies lost the fallback code or its presentation. Other status, media, malformed shape, duplicate member, foreign code and extra detail stayed generic. Independent status/media/shape substitutions each failed their expected comparison. |
| Session loss had no sign-in action | After another context reset the password and after a sibling tab signed out, the old page cleared rows and observation time. The holder followed the displayed action, supplied credentials and returned to the same permitted module. | Baseline had zero actions. Copies losing the CSRF classification, session message, action or return parameter failed the corresponding comparisons. The original direct 200 and complete renewed-registration body equality still ran. |
| Decimal generation could fail response construction | Public verify/reset check their prospective counter before the effect and the stored counter on a historical reply. Existing classifier ordering and restricted result semantics continue. | Inert predecessor accepted a 4,301-digit reply and the overflowing successor. Separate copies accepting failed decimal conversion, checking the predecessor only, or selecting the current generation for replay failed their named assertions. Actual 4,300-digit rendering and restricted neighbors passed. |
| CR and NUL changed in a public request ID | Public classification refuses those values before issuing an acknowledgement. Native Chromium parsed the actual Django markup. | Baseline accepted both. Two single-predicate copies failed CR and NUL separately. LF, escaped punctuation, ordinary issuer IDs and the 256-code-point supplementary neighbor survived exactly. No receipt lookup, bad account effect, external reachability or injection impact was demonstrated. |

The dedicated controls use physical Python imports, native JS module URLs and independently built and served bundles. On `52d11284` the mounted JS SHA-256 was `99183ec202e8254a5d796662e37bbbbd38ee8d53d151d918211789333cd80609`. On the tested product snapshot `14655ccc78868d372c45813979d16ab61e0173e1` it was `b464f02d3335914a3fa04c565e3915441b07d0cb7d4d1f798c2648aa3d238f45`. The intact UI passed all 30 comparisons. Each of eight changed UI copies exited 1 with its exact failed set and intact neighbors. Five inert acknowledgement copies and three additional client decoding copies each exited 1 at the intended comparisons. Their intact panels passed 13 and eight cases respectively. No authentication or authorization guard was removed.

### Acceptance readback

| 115d criterion | Author disposition at the fixture layer |
|---|---|
| AC1 / R6-01 | Pending ownership, post-hash recheck, original no-preclaim and valid single consumption passed the intact suite. The original protected before/removal pair is UNVERIFIED. |
| AC2 / R6-02 | Fresh event and retained mailbox checks passed the intact interval, owner and purpose cases. The original protected pair is UNVERIFIED. |
| AC3 / R6-05 | Restricted replacement, old-session refusal, new session and fresh registration passed a separate account-to-registration integration. The original protected pair is UNVERIFIED. |
| AC4 / R6-06 | Existing proof ordering, safe account errors, exact original ID and historical generation passed. The five data-only representation copies establish only their stated comparisons. The original protected pair is UNVERIFIED. |
| AC5 / R6-03 | All three original authorization denials reached their actual 403 guards with permitted neighbors. Prepared and live evidence, buffered release, first/later chunks and mixed 401/404/503 precedence passed. The original protected pair is UNVERIFIED. |
| AC6 / R6-04 | Shared client suite and mounted teardown passed. Original 041/057 ran again on aaeb1491, a single stopped-close copy and the intact tested client. Close left the predecessor/copied reader and socket open. On intact close both settled before fixture cleanup. Reset succeeded on all three. Individual proof across all AC6 decisions remains partial. |
| AC7 | Real browser and direct GET agreed after renewed holder sign-in. Restricted replacement integration verified the old session lost registration, the new session could read, and a fresh mounted login could read the same result. The shipped witness gave 503. Positive fixture provider evidence is engineered. Independent affected recheck and final coordinator integration are owed. |

| Parent deliverable or criterion | Evidence and remaining leg |
|---|---|
| 115 D1, 115a D1 | Fixed shell and six authenticated module routes, current-control banner and no-JS links exercised. A2/B and future handler mounts retain their work. |
| 115 D2, 115a D2 | Seven fixed account bindings match original sources. Holder verification, separate reset, explicit login, reauth, logout and the two recovery actions were exercised. A2 owns common history/inspection. ADMIN02 owns durable identity. |
| 115a D3 | Fresh original/O207/O208 joins covered 1,434 HTTP associations, 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 manual duties per era. The tested fixture varied each maturity dimension. |
| 115a D4 | Existing client owns all bounded reads, coalescing, epoch changes, 2/10/30-second polling, Retry-After and disposal. The new transport signal survived poll delivery without exposing arbitrary response fields. |
| 115a D5 | Locked Python and npm setup, pinned headless Chromium, keyboard, axe, 44 px targets, stylesheet readiness, narrow reflow and measured text enlargement passed. Compressed mounted totals were 91,237–91,240 bytes against 153,600. The inherited 375 px document at combined 320 px/doubled text remains a separately qualified observation. |
| 115a D6 | Separate real default pytest session observed its exact container and anonymous volume live and absent after teardown. The removal-command copy failed its original flag assertion and the external-DSN control passed. |
| 115/115a AC1 | Implemented boundaries and honest unavailable owners verified on the isolated tree. |
| 115/115a AC2 | Intact suites passed. Original protected pairs and full individual AC6 coverage remain owed at D-REPAIR01D-1. |
| 115/115a AC3 | Same-session direct/mounted parity verified with injected control. Actual service, storage, budgets, jobs and receipts await OPS01/FUND06/OPS02, A2/B and PROOF04 under D-ADMIN01A1-1. |
| 115/115a AC4 | H105 actual human/AT tasks, H101 runtime and source gates remain with the original owners. D-ADMIN01A1-2 is open. |
| 115/115a AC5 and 115d universal gate | Author checks complete at the stated layer. B51 holds provisional landing, readiness and stacking. Both whole audits are performed. Root retains the affected recheck, F036/F037 disposition and final integration. |

The requirement-by-requirement dispositions in the blind audit's coverage table apply at their original layers. Fresh three-era and mounted checks support EPI-0001 maturity, EPI-0005 inspection paths, ELE-0007 operation/owner bindings, ONT-0008 producer trace, ADMIN-0001 shared operation parity, ADMIN-0002 denominator, ADMIN-0004 shell/HTTP boundary and ADMIN-0021 early workbench. A1 contributes fixture keyboard/reflow to UX-0500, measured bytes to UX-0501, and same-session adverse and recovery paths to ADMIN-0020. A2 owns those three requirements. SEC-0001/0002 remain with FUND03.

| Manifest invariant | Current disposition |
|---|---|
| 1 | Three-era joins and exact browser output preserve typed identity. |
| 2 | FUND03 retains all effects, generations and replay decisions. |
| 3 | Browser status, effect history and delivery remain distinct. |
| 4 | Tested controls use the shared HTTP read and existing account forms. |
| 5 | Synthetic cases carry no independent truth, population or cost claim. |
| 6 | The 28 duties, I2/J1/I4 and CAP.2 composed rehearsals keep their owners. |
| 7 | Only isolated synthetic data and the pinned test dependency were used. |
| 8 | Engineered, fixture, staging and human legs retain their original distinctions. |
| 9 | Original sources, guards, complete admitted bodies and decisive comparisons were checked. |

| Operating rule | Current disposition |
|---|---|
| Clock | UTC clock supplied all new dates. |
| CI | The pushed PR head, printed stack boundary and Actions headSha are reconciled in the local handback and on PR 37. |
| Status | Achieved engineering/fixture behavior and remaining layers are explicit above. |
| Gates | B22/B35/B43/B47–51 stand. Root owns gate decisions. |
| Production | Isolated local account, browser and PG fixtures only. |
| Tests | Source comparisons and behavioral regressions use stable expectations. |
| Harness | Requested and locally reported model/effort are recorded separately from server identity. |
| History | Existing ADRs, contracts, deferral history and parent landing are preserved. |
| Deferrals | Read all 46 rows and appended history. No new trigger closed an open obligation. |
| Reporting | Missing protected receipts, scoped successes and rejected attempts are recorded. |
| Read boundary | B24 permits this checkout. Held contents stayed outside the work. |
| Context | Fresh author under B43's retained ceiling. No nested reviewers. |
| Full tail | CAP.1–3, GATE-ACCEPT, REC.1–3 and DOC.1–2 remain with the program. |
| Extension | The dated 115d routing governs these five corrections on the same PR. |

### Verification and author self-review

Fresh clean detached lint and full make test passed 2,419 Python tests including 334 PG, 102 Node tests and six Chromium tests. Zero skipped. Python 3.13.18, Node 26.13.0, npm 11.20.0 and Chromium 156.0.8078.4 revision 1248. The pinned PostGIS image ran with a verified 6 GiB tmpfs. The default teardown fixture confirmed the absence of container `15fda235ddf978b6d51371171dcd9036da44a373b7865fbe1d3b5ff3d56142f8` and volume `f06812de1f976ba8e3b5274b524ebd7574dc6c0eb2f8f1f70c5ac78dd556d9c5`. Source checks ran the original 21/23 documentary substitutions, 44 historical substitutions with 46 intact checks, 25 independent comparison controls and the distinct 33 planning checks. Conservation covered 1,355 current paths and 842 historical entries. F032 preserved both original child programs and assertions against 97cb4401 and 3f15f864. The 5.02 s stall was killed and reaped. F034 passed standalone in a 0.42 s pytest run and in the full suite with its original five-second bound. Earlier timeouts retain their recorded uncertainty.

Pass 1 applied diff hygiene, safety, correctness, consistency and completeness to the changes, with Ruff/format, strict mypy, generated-wire equality, TypeScript and ESLint. Pass 2 reread the complete changed product/tests and the actual callers, including both reset lock entries, retained versus fresh inputs, middleware refusal before the operation, failure copying and polling, shell cleanup and both safe-return checks. The copyable error uses ordinary TypeScript fields compatible with the native Node test runner. No existing assertion required an exception. All 81 original mounted assertion statements are present in order. The maintained no-preclaim, terms bytes/digest, SQL, schema, locks and comparator oracles retain their bindings.

Diagnostic setup failures were excluded. The first full-suite wrapper restored the missing pinned image, then expected a Docker inspection shape inconsistent with its mount syntax. It removed its exact container before any test. The successful wrapper established the live filesystem type and size. The first copied browser build lacked the JSX compiler configuration and timed out before a current registration. A second comparison saw a stale detached bundle before the full suite rebuilt it. The credited copies use the actual tsconfig and verified served hashes. The first assertion-inventory invocation passed a string where Node required an options object. Its corrected comparison established continuity. Local control receipts retain these failures and their subsequent results. No failed attempt supplies passing evidence.


## 2026-11-20T12:59:55Z — Definitive verification after author readback

The final test suite retains all three original ASCII journeys and adds the 90-code-point holder as a fourth account journey. The test fixture response type now describes its Boolean observations. The product implementation is byte-identical to the preceding snapshot. At `8255b00e17a3296ebb55db666db3c3d6ce38db81` fresh clean lint and full make test passed **2,419 Python including 334 PostgreSQL, 102 Node and seven Chromium tests**, with zero skips and browser retries. The four mounted measurements ranged from 91,237 to 91,241 compressed bytes. All 81 prior mounted assertion statements remain in order. The single-process fixture remains the evidence layer.

A previous run of the seven-case browser suite printed passing tests and confirmed its exact container absent, but the outer wrapper exited 2 after an in-place edit disrupted its final accounting. That attempt supplies no overall pass. The credited complete rerun used a separately named read-only wrapper and a fresh 6 GiB tmpfs. The resource guard and wrapper both returned zero. Earlier read-only Git/Python diagnostics inherited a detached environment setting in the original working directory. They invoked no uv command there. The wrapper now unsets the setting in that directory and the original frozen engine import was verified.

Validator history and hosted CI are verified against the final published SHA in the local handback and on the same draft PR. The tree validator's 18 requirement-index warnings and whitespace in five frozen coordinator archive paths are preserved. The complete before/after path comparisons identify both tested heads and the explicitly reused scope of each result. Both whole audits remain performed. The independent affected recheck and final integration belong to root.

## 2026-11-20T14:18:18Z — Session recovery and password-field correction

Baseline `071489fbb8002f6e433c18f0195fb787ca8228c0`. Final detached product/test snapshot `dff2834babdbc780af9e569fab266715c6c283f8`. Same draft PR 37. The startup verified 194 before-phase inputs, 37 source ranges, nine aliases and eight readback inputs. The later original-source reconstruction matched all 40 derived views and all nine aliases. The complete admitted before-phase texts were read before editing. Earlier truncated displays were paged. Both installed skills were read at e981ec57d487a2c41d416672483b5a4df15b1233.

| Frozen R15 finding | Author result on the final tree |
|---|---|
| 1. Sibling step-up | Fixture-verified. The sibling already had the module open when the holder confirmed the password. Its registration read returned the genuine transport 403. Reloading the module restored the same permitted destination and a current registration without another credential POST. Actual reset/401 and sibling logout still completed sign-in and returned to the module. |
| 2. CR/LF entry | **Partial.** Observable multiline paste, drop and insertion are refused on the enhanced native fields. Exact URL-encoded POSTs still complete signup, reset, sign-in and step-up. On the frozen direct-assignment test, 12 of 40 comparisons still lose characters across the four fields. The 28 neighbors retained their values. The UTF-8 text-insertion fixture separately observed space substitution with scripts disabled. See ADR-057 for the two representation choices requiring root disposition. |
| 3. Registration 404 | Fixture-verified. A real expired grant returned the closed 404 absent Problem, cleared the previous observation and displayed inaccessible-or-absent. A malformed 404 had a generic verification message. A real fetch abort displayed connection loss. After restoration the same holder obtained a new current read. |
| 4. Signup Show | Fixture-verified. Signup was masked on arrival. Tab, Space and Enter revealed and hid the same field, retained the value and focus, and left submission to the original form. The separate ASCII and supplementary holder journeys completed. |

**Verification.** Clean detached `make lint` and `make test` passed on Python 3.13.18 with 2,425 Python tests including 334 PG, 102 Node and nine Chromium tests, zero skipped. The suite used the exact pinned PostGIS image and a measured 6 GiB tmpfs. Node 26.13.0, npm 11.20.0 and Chromium 156.0.8078.4 revision 1248 ran with locked offline dependencies. Mounted shell size was 91,343–91,351 compressed bytes. The distinct 320 CSS-pixel and doubled-text checks passed. The historical combined stress observation retains its earlier qualification. Separate real default teardown, observed live and after exit: confirmed absent after session: container 9cceaef0583ad49b4f751f40efac58d6a6694d3e31f2dc26218856c319d95e8a; confirmed absent after session: volume d4835cbd73c325d1135458f9ead3d2d73cbc7d60976a89e907ce597337883131.

**Adverse evidence.** The predecessor failed 16 of the 21 detailed browser comparisons. The intact build passed all 21. Twelve independent presentation-only substitutions separately changed the module destination, absent-message decision, malformed-404 decision, native input/paste/drop handling, noncancelable input handling, reveal visibility, help text, live notice, validity, or reveal toggle. Each produced its intended failure with intact neighboring checks. Each run checked physical Python import roots, the JavaScript source path and the hash of each served JS/CSS file. Source files were rehashed after the copies. The frozen direct-assignment experiment has its own exit 1 and remains a product gap. Already-correct behavior supplies positive or characterization evidence. The original 15–128 character policy, local password check and public acknowledgement decisions are still in FUND03.

**Source and integration.** Ran the 21 account and 23 envelope documentary controls, 44 historical projection substitutions with 46 intact runs, the separate independent 25 substitutions and the 33 planning controls. The three-era comparison checked 1,434 HTTP associations, original stage and owner metadata, 84 descriptors, 70 resources, 772 memberships, 478 operations and 28 manual duties per era. Conservation checked 1,355 current pinned paths and 842 historical entries. Both F032 child programs and their exact results, setup delay, timed kill/reap, F034's depth-128 five-second test, and the B35 command/DSN negatives passed. The standalone replacement integration passed against the genuine account and registration owners. The original inert acknowledgement predicates and native renderer were compared without attempting any withheld transaction.

**Baseline evidence.** The preceding author's 77 hash receipts and 56 outcomes matched. Use the prior full-suite exit 0 from the immutable wrapper on 8255b00e17a3296ebb55db666db3c3d6ce38db81 for baseline only. A complete Git comparison to 071489fbb8002f6e433c18f0195fb787ca8228c0 differs only at docs/build/runs/REPAIR01D.md and docs/build/pr/REPAIR01D.md. The earlier outer-wrapper status 2 supplies no passing evidence. The separate original default teardown on 14655ccc78868d372c45813979d16ab61e0173e1 has identical harness, Makefile, Python configuration/lock and owner inputs to 071489fbb8002f6e433c18f0195fb787ca8228c0. New final runs and their exits are separate. For the two ordinary AC6 physical-close witnesses on the first correction snapshot 1e7010e99e363bf4ba37d003b27798964bd3f3e7, the full tracked tree to dff2834babdbc780af9e569fab266715c6c283f8 differs only in account.ts, password_entry_help.html and shell.spec.ts. Those witnesses execute their own byte-identical scripts and use frontend/src/client.ts, wire.generated.ts, the same frontend manifests/lock, installed dependencies and Node. They leave original AC6 per-decision coverage partial.

**Author review.** Pass 1 covered diff hygiene, secret-free output, the unchanged locks/generated wire, Ruff, format, mypy, TypeScript, ESLint, the full suite and the applicable general checklist. Pass 2 followed the native controls through the fixed form adapters, owner password and session handling, registration retirement and shell bootstrap against the original sources. The first browser run exposed a test that looked for signup's reveal button on sign-in. The corrected run passed. The design pass removed an attempted confirmation control because it could not recover missing characters and added friction for ordinary password managers. A refused cancelable edit now preserves the earlier field value and makes the field invalid. All changed product and test files and all eight final readback inputs were reread. The earlier and final detached suites and their resources have distinct receipts.

**Flag for root.** The sibling-logout test's navigation locator now follows the explicit module reload before the original sign-in assertions. All 103 assertion expressions from the immediate predecessor and all 81 from the preceding blind-audit head survive in order among the final 128. ADR-057 enumerates the navigation adjustment. No existing expected value, fixture digest or authentication rule changed.

| 115d gap | Achieved layer and remaining obligation |
|---|---|
| AC1 / R6-01 | Intact pending-owner and recheck-after-hash fixture tests passed. Original protected pre-fix/removal pair UNVERIFIED. |
| AC2 / R6-02 | Intact redemption and historical time-boundary fixture tests passed. Original protected pair UNVERIFIED. |
| AC3 / R6-05 | Intact replacement, atomicity, replay and registration integration passed. Original protected pair UNVERIFIED. |
| AC4 / R6-06 | Corrected-tree proof/refusal and inert public representation tests passed. Original protected pair UNVERIFIED. |
| AC5 / R6-03 | Guard ordering, closed HTTP response and stream withholding passed. Original protected pair UNVERIFIED. |
| AC6 / R6-04 | Ordinary lifetime and copied physical-close evidence plus current Node, mounted peer and status tests. Per-decision proof remains partial. |
| AC7 / universal gate | Genuine reset, restricted replacement, reauthentication, renewed reads and direct/browser equality passed at fixture layer. Finding 2 remains partial. Fresh affected recheck, F036/F037 disposition and final integration belong to root. Both whole audits were performed. |

| Parent deliverable and acceptance | Correction disposition |
|---|---|
| 115 D1, 115a D1 / AC1 | Existing bootstrap and six-module read surface verified. The new static asset is a first-party build output. |
| 115a D2 / AC1–2 | Seven original operations use the fixed owner and closed form shapes. Native CR/LF representation remains outstanding under finding 2. D-FUND03-1/-2/-3 retain their original layers. |
| 115a D3 / AC1–3 | Source joins, maturity distinctions, original authorization denials, filtering and current grants verified at fixture level. |
| 115a D4 / AC1–3 | Shared read client, status classification, resets, reentry and retry lifetimes exercised. OPS01/FUND06/OPS02 and PROOF04 own composed proof under D-ADMIN01A1-1. |
| 115 D2, 115a D5 / AC4 | Keyboard, accessible labels, focus, target size, axe and distinct layouts exercised. A2 owns common inspection. H105/G103 retain actual human and representative-device evidence under D-ADMIN01A1-2. |
| 115a D6, 115/115a AC5 | Full locked tooling and default container/volume teardown verified. Parent readiness stays held. |
| 115 AC1–4, 115a AC1–4 | Current product/fixture evidence above. Required staging, independent people, source and commercial evidence retain their original gates. |

| Requirement contribution | Current scope |
|---|---|
| REQ-P2-EPI-0001, REQ-P2-ADMIN-0002 | Three-era registry, maturity and fixed denominator. |
| REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008 | Current inspection, unavailable owners and failure/recovery through the shared reader. |
| REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021 | Existing Django authority and shared module routes, controlled browser interaction and parity. |
| REQ-UX-0500, REQ-UX-0501, REQ-P2-ADMIN-0020 | A1 contributes accessible recovery, keyboard/reflow, bounded shell and mounted tests to A2's ownership. |
| REQ-SEC-0001, REQ-SEC-0002 | FUND03 retains both. Fixed guarded POSTs and current-authorized reads exercised. |

| Current manifest rule | This run |
|---|---|
| Clock | UTC clock for new records. |
| CI | Exact pushed branch, PR and Actions SHA required for the external stack receipt. |
| Status | Engineered and fixture results identified separately from outstanding proof. |
| Gates | Root retains existing decisions, findings and return pass. |
| Production | Isolated local synthetic tests only. |
| Tests | Existing assertions, original sources, pins, and the failing native oracle preserved. |
| Harness | Requested and locally reported gpt-6.2-astra/high. Effective window 828,400, ceiling 700,000. Server identity independently unverified. |
| History | Batched append-only records on the existing ticket PR. |
| Deferrals | Read full ledger. D-REPAIR01D-1 remains open. Finding 2 stays active in this ticket. |
| Reporting | Test failures, superseded attempts and the native representation counterexample retained. |
| Read boundary | B24 and the held-content prohibition observed. |
| Context | Fresh noncompacted author, no nested reviewer. |
| Full tail | CAP/GATE/REC/DOC, human and actual-source obligations retain their routes. |
| Extension | No new ticket or ownership change. |

All nine cross-cutting invariants retain the preceding per-invariant dispositions. (1) Source identity, type and provenance checked. (2) Sole writers and replay guards retained. (3) Observation, action and effect remain distinct. (4) Shared HTTP and usable workbench inspected, with the specific browser gap open. (5) No synthetic quality or economic generalization. (6) Full I2/J1/I4, manual and capstone duties retain their owners. (7) No new source, human or runtime authority. (8) Original evidence layers preserved. (9) Original contracts, selectors and oracles checked, with the same frozen failed comparison. B22/F018/AM-04 and FUND02, DATA00J0/DATA00F0, FUND04, SEM00F and DATA00F1 ownership continue.

## 2026-11-20T18:28:34Z — R16 account and registration correction

Harness: codex-cli/gpt-6.2-astra/headless. Requested and locally reported Astra/high, effective window 828400, ceiling 700000, server identity independently unverified. Skills e981ec57. Same draft PR 37, baseline e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd. Definitive clean product/test snapshot 118a235a97e4b320cc9c3dcf2da4c480096f82df.

| R16 finding | Product and evidence |
|---|---|
| 1 · password replacement | On signup, reset, sign-in and reauthentication, each of CR/LF/CRLF exposed by the final input event refused submission. Both direct event data and plain-text transfer were exercised. Ordinary single-line replacement and deletion, paste, keyboard reveal, exact scalar credentials and script-free signup retained their positive cases. The original 12 opaque native-field mismatches and prior failing oracle remain open. |
| 2 · return destination | Each form carries its own allowlisted next module through submission and retry. Two pending forms in a shared session returned the legitimate holder to the submitting tab’s module. Invalid, duplicated and external selections returned to the root. The seven command shapes and server checks retain their original owners. |
| 3 · diagnostic presentation | A genuine middleware origin rejection and unrecognized/wrong-media 403 got neutral verification text. Only a validated forbidden Problem reported permission denial. An invalid completed 200, including invalid UTF-8, produced a verification message. An actual absent 404, an interrupted fetch, current-authority 503 and a typed dependency 503 had their respective outcomes. ADR-058 enumerates the one original assertion correction. |
| 5 · empty permitted frame | A legitimate holder with bootstrap permission and narrowed provider visibility received HTTP 200 with zero items. The mounted panel reported no operations in this registration and retained its observation time. Loss cleared that time and the display. A subsequent permitted read recovered. |
| 4 · combined layout stress | The independent 375px width observation at simultaneous 320px viewport and doubled text retains its earlier disposition. The contracted separate viewport and enlargement checks passed. |

**Local verification.** Clean detached lint passed. Full make test passed 2,430 Python tests, including all 334 PG cases, 102 Node tests and nine Chromium journeys, zero skips. Python 3.13.18, Node 26.13.0, npm 11.20.0 and Chromium 156.0.8078.4 revision 1248. The suite used one digest-pinned PG18/PostGIS container with a verified 6 GiB tmpfs. Its exact ID was confirmed absent. Separate make test-pg-teardown observed and confirmed absence of container f3294bc01491f8958c726830ab154f8adb5e2226bf7877e12e16b231b617e56c and volume 7278c53b9563af71094e01f9eaed9b7431570d44bc0147b8a8f908c3067406a0. Both guard exits were zero.

**Decision comparisons.** A 53-observation matrix ran against actual served bundles and physical Python modules. The predecessor failed 38 predicates and retained 15 positive neighbors. The corrected copy passed all 53. Eleven separate single-decision copies each failed precisely the designated comparisons. Each kept the original server proof, authorization and allowlist guards. Registration diagnostic inputs in those copies were data-only. The maintained mounted journey separately observed the actual middleware 403 and permitted empty 200. The first comparison wrapper stopped after three completed variants when its transfer-text source anchor matched twice. An immutable successor selected the helper’s unique line and completed the remaining ten variants. The failed wrapper is retained, excluded from passing evidence. Startup image inspection failed and the exact pinned image was restored. A subsequent absence was resolved by a fresh pinned pull and inspection at use. An initial paging helper stopped on an empty package initializer, then handled it explicitly.

**Source and original evidence.** The two requirement projections reconstruct. The original 21 account and 23 envelope substitutions, historical 44 with 46 intact runs, separate independent 25 and planning check_repair.py 33 ran on the tested snapshot. The original three-era joins cover 1,434 associations. Conservation checked 1,355 fixed paths and the 842-row historical inventory. F032’s two preserved programs, delayed readiness and post-ready kill/reap ran. F034 passed standalone and in the full suite at its original five-second bound. Earlier unexplained failures retain their historical dispositions. The data-only HTML/acknowledgement matrix and restricted replacement-to-current-registration integration ran. Original ASCII and supplementary-character journeys ran. The 81, 103 and 128 prior mounted assertions occur in order with the single ADR-058 substitution. The earlier ADR-053 exception and ADR-057 navigation decision retain their own scopes.

The baseline full suite and default teardown were attributed from dff2834babdbc780af9e569fab266715c6c283f8 to e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd after verifying 294 original receipt hashes and exactly 72 documentary changed paths. The earlier F032 capture-copy and B35 command/DSN controls are attributed only to their tested heads. For those controls the Python environment pins, Makefile, CI, engine data/foundation/semantics, DATA00F0 and harness tests, fixtures, design/research/packet sources and timed oracle all match between those two heads and 118a235a97e4b320cc9c3dcf2da4c480096f82df. The local handback retains the complete path set and original driver/output digests.

### Author review and contract readback

Pass 1 applied the installed general checklist and the Python, TS, Django-template and generated-asset checks. Ruff/format, strict mypy, generated wire, TypeScript and ESLint passed. Pass 2 read the changed files in full, walked fixed route → middleware → form → authority and bounded read → poll → mounted display. It checked ownership, failure ordering, retries, range limits, stale observations, cleanup, names, test intent and scope. Two presentation details were corrected before final verification: the witness owner wording and original text on the final event’s transfer object. The guarded matrix and complete suite ran against the resulting bytes. One author performed both passes. Independent affected recheck belongs to root.

| 115d criterion | Required fixture evidence and current disposition |
|---|---|
| AC1 pending ownership | Corrected-tree locked activation tests passed. Original pre-fix and removal pair UNVERIFIED under B51. |
| AC2 event time | Corrected-tree fresh/retained verification and change-email intervals passed. Original pair UNVERIFIED. |
| AC3 replacement | Real intact restricted replacement, generations, old session retirement and fresh read passed. Original pair UNVERIFIED. |
| AC4 exact proof and acknowledgement | Full owner suite and data-only native representation controls passed at their respective layers. Original pair UNVERIFIED. Opaque password-field equality remains partial. |
| AC5 release | Installed reader ordering, guarded release, permitted remainder, empty 200, origin 403 and dependency handling passed. Original protected pair UNVERIFIED. |
| AC6 physical lifetime | Polling, retirement at headers, cancellation, peer closure, stale and renewed observations passed on the corrected tree. Individual original per-decision evidence remains PARTIAL. |
| AC7 integration | Authenticated browser plus same-session direct GET, password reset, restricted replacement, stale read refusal and renewed current read passed in the fixture. Root owns independent affected recheck, F036/F037 disposition and final integration. |

| Parent 115a deliverable and parent AC | Layer reached and remaining duty |
|---|---|
| D1 · 115/115a AC1 | Engineered fixed shell and six modules exercised. A2 inspection/B command surfaces retain their owners. |
| D2 · AC1/2 | Seven bindings, mounted account creation through logout, eligible replacement and form-local retry fixture-tested. ADMIN02 durable identity and H101 remain owed. |
| D3 · AC1–3 | Three-era registries and local current-guard outcomes verified. FUND05 operational capability GET and composed rights remain owed. |
| D4 · AC1–3 | One shared read client, bounded representation, observations and recovery exercised. Injected parity MET-ENGINEERED under D-ADMIN01A1-1. |
| D5 · AC1/2/4 | Locked build, mounted keyboard, axe, reflow, actual font doubling and served payload target passed. Actual H105 people/AT and representative performance remain owed under D-ADMIN01A1-2. |
| D6 · AC2/5 | Default PG lifecycle and cleanup verified. H101 runtime and restore remain owed. |
| 115/115a AC3, AC4 and universal AC5 | Staging, human and commercial evidence retain their original gates. Universal verification remains held for the original proof and independent sequence. |

| Requirement contribution | Readback |
|---|---|
| REQ-P2-EPI-0001/0005 | Versioned maturity, supported/blocked/empty observations, inspection and recovery remain scoped to actual evidence. |
| REQ-P2-ELE-0007, REQ-P2-ONT-0008 | API/UI, owner and evidence links retain complete source associations and downstream handler duties. |
| REQ-P2-ADMIN-0001/0002 | Fixed denominator, unavailable rows, epochs and source versions checked across all three stages. |
| REQ-P2-ADMIN-0004/0021 | Same-origin bootstrap and single read client precede domain activation. |
| REQ-UX-0500/0501, REQ-P2-ADMIN-0020 | A1 contributes measured shell accessibility, bounded response/payload and same-principal parity to A2. H105, representative runtime, live performance and composed proof stay owed. |
| REQ-SEC-0001/0002 | FUND03 retains identity, transport and isolation. Original proof hold, B22, F018 and AM-04 retain their existing scopes. |

| Manifest operating rule | Disposition |
|---|---|
| Clock | UTC records use date -u. |
| CI | Exact pushed SHA, PR head and Actions run checked at publication in the local handback and PR body. |
| Status | Author results have engineered and synthetic fixture scope. |
| Gates | The operator and root retain outstanding rulings. |
| Production | All tests used disposable fixtures and loopback services. |
| Tests | Original sources and oracles conserved. ADR-058 names the single changed assertion. |
| Harness | Local Astra/high and effective window recorded. Independent server identity is unverified. |
| History | Same ticket, append-only records, regenerated ADR index and original history validators. |
| Deferrals | Full DEFERRALS read. D-REPAIR01D-1, durable identity and human/composed duties retain existing owners. |
| Reporting | Failed attempts and missing original receipts retained in handback. |
| Read boundary | Held payloads stayed outside all reads and commits. |
| Context | Local launcher enforces retained peak below 700000 without compaction. |
| Full tail | CAP.1→CAP.2→CAP.3→GATE-ACCEPT→REC.1→REC.2→REC.3→DOC.1→DOC.2 retains all gates. |
| Extension | Existing four findings on the same draft and branch. |

The nine invariant checks covered (1) identity, version and source equality, (2) sole writers and current authorization, (3) distinct observations and effects, (4) typed accessible failure/empty/recovery, (5) complete experimental and cost denominators, (6) original compound duties and downstream rehearsals, (7) current rights and source holds, (8) achieved versus required evidence layers and (9) complete interpreted inputs and earlier-owner interfaces. F036/F037, D-REPAIR01D-1 and root integration remain open. Both whole audits have been performed.

Final readback also matched each browser comparison bundle byte-for-byte to an independent local build with an input manifest identifying its actual source module URLs. Data-only Django rendering of the retry form failed the intended destination assertion on the predecessor and the single form-action copy. The intact template carried both module selections. The maintained test separately exercised an actual 401 followed by legitimate sign-in. The eight whitespace diagnostics from the whole staged patch belong exclusively to byte-identical frozen reviewer logs. An initial classifier expected only blank final lines and missed two build-log trailing spaces. The corrected check compared all 67 archived files to the reviewer originals and passed the patch check over every other staged path.

## 2026-11-20T19:13:57Z — R17 account error reflow

At predecessor 82107e0dcf4aa80e6e19ef0a9df07b98b498f6cc, real failed sign-ins widened three 320-pixel documents to 345, 348 and 340 pixels. A browser-only wrapping control returned each to 320. The new maintained journey failed at 355 pixels. In an independently built copy of the corrected stylesheet, removing just the new declaration failed at 363 pixels. Both failures identified exactly the retry document width and the request text extending beyond the summary. Neutral and successful pages, the separate doubled-text configuration, focus and safe module return remained intact in both comparisons.

ADR-059 applies one inherited CSS declaration to the common account error summary. At the tested product revision e24193ed323fa86c53e21168d7e2a1327b2f0eb6, the real form, failed response and successful retry fit at 320/16 and 800/32. Chromium matched the displayed request ID to the original POST response, measured the actual text rectangles, followed the focused error link to the form, retried and opened the originating tab's Meaning module despite a second pending Evaluation sign-in. The subsequent permitted registration and the separate restricted password replacement integration passed. The independent R17 probe on the corrected build returned 16 state/size observations with zero layout, target or axe issues.

Clean detached make lint and make test passed with 2,430 Python tests including all 334 PG cases, 102 Node tests and nine Chromium journeys, zero skips. The suite used a single pinned PostGIS container with a verified 6 GiB tmpfs. Container 98169d9c259cbc8a032c27e7df6b473267260f6baa06f839e5d5c75b31334fc0 was confirmed absent. Separate make test-pg-teardown observed container 388ef6421850c1724798cd0c6fa74fda8169bc21bfaa613cb550b77ab7a365f9 and new anonymous volume 238a92d65e3158fb4026541e03b3f2946445098bedf6d61a07dd360de1d26a9e live and confirmed both absent. Full and teardown resource guards exited zero. The linked CSS and both JS bundles matched the independent intact build. The two served JS hashes were identical across the intact and removed styles.

The baseline full-suite and teardown evidence is **reused** from 118a235a97e4b320cc9c3dcf2da4c480096f82df at 82107e0dcf4aa80e6e19ef0a9df07b98b498f6cc. All 276 original receipt hashes, 63 recorded attempt exits and the complete 73-path documentary delta matched. The predecessor's CI run 44794442806 attempt 1 failed obtaining a 404 body before its existing assertion. Attempt 2 at the same head passed in job 136493771448. Both results retain their original attribution. The new suite preserves that assertion and all 1,118 predecessor browser-test lines in order.

Fresh checks covered 21 account and 23 envelope substitutions, 1,434 original/O207/O208 associations, the distinct 25 independent product controls and 33 planning comparisons. F032's two original child programs, delayed readiness and bounded kill/reap passed. F034's original five-second check passed standalone and in-suite. The historical 44 projection substitutions with 46 intact comparisons and the nine inert acknowledgement representations are **reused** from 118a235a through 82107e0d to the tested snapshot. The complete relevant source, product, tests, tools, fixture, configuration and oracle paths and original receipts are recorded in qualified-product.log. F032 capture-copy and B35 command/DSN controls retain their separately verified dff2834b proof. Conservation checked 1,355 fixed source/configuration paths, all 842 historical inventory rows and the original 81/103/128 assertion sequences. The ADR-058 message remains the sole substitution in the last comparison. This correction changes zero prior assertions.

**Author self-review.** Pass 1 covered diff hygiene, secrets and generated assets, correctness, consistency and completeness, plus strict TypeScript, ESLint and the pinned build commands. Pass 2 read the complete final stylesheet, mounted suite, layout helper, shared account template, ticket and verification contract from disk. All six fixed account routes use the same focused summary. The layout rule inherits into its text, preserving source identity, body size, form action and focus. The test explicitly reaches the existing two-tab success path after the geometric checks. Zero product defects found in either pass. Two diagnostic copy builds stopped at the intact JavaScript equality check before a comparison because the copy lacked first the TS compiler settings, then the package module declaration. The third copied both and verified byte equality before testing. The default 10 GiB guard refused the initial snapshot command before execution. B50's explicit strictly-greater-than-4,000,000,000-byte floor governed its separately recorded successor. All failed attempts retain their own status.

### Correction readback

| 115d criterion | Fixture evidence and remaining duty |
|---|---|
| AC1, R6-01 | The corrected-tree activation suite covers pending owner and mailbox continuity. The original protected pre-fix and removal pair remains UNVERIFIED. |
| AC2, R6-02 | The corrected-tree interval and retained-evidence cases cover issue, expiry and consumption. The original protected pair remains UNVERIFIED. |
| AC3, R6-05 | The restricted replacement integration observes a committed replacement, stale-session 401 and a newly permitted read. The original protected pair remains UNVERIFIED. |
| AC4, R6-06 | Current owner tests and inert acknowledgement parsing retain their original bounds. The original protected pair remains UNVERIFIED. Twelve opaque native password-entry mismatches retain their separate disposition. |
| AC5, R6-03 | The registration fixture exercises preparation, current checks, buffered and chunked release and the permitted empty frame. The original protected pair remains UNVERIFIED. |
| AC6, R6-04 | Node and mounted fixtures exercise invalidation, actual cancellation, peer closure and recovery. Individual original decision evidence remains PARTIAL. |
| AC7 | Real account setup, sign-in, initial unavailable and injected permitted registration, password replacement/reset, stale reads and renewed same-principal direct/mounted registration run through their existing owners. R17 adds a 401 with focused help, the server-issued identifier and a keyboard retry to the originating module. Independent affected recheck and final integration belong to root. |

| Original parent deliverable or AC | Disposition |
|---|---|
| 115 D1 / 115a D1 | Engineered Django/React shell, six fixed modules, permitted navigation and unavailable owners exercised through the mounted suite. |
| 115a D2 | Seven fixed account operations, shared summary, form-local destination, rotation and logout retain fixture evidence. D-FUND03-1/-2/-3 retain their runtime, durable and privileged-factor duties. |
| 115a D3 | Original/O207/O208 registrations checked against their full owner/method/path/body/guard joins. FUND05 owns the operational GET. |
| 115a D4 | Same-session API and browser results, stale-read retirement and renewed registration exercised. Actual service, storage, job, root and receipt parity remains D-ADMIN01A1-1. |
| 115 D2 / 115a D5 | Mounted accessibility and presentation contribute to the common workbench. The failed sign-in fits at 320/16 and 800/32 with the full identifier, focus and action intact. A2 owns common inspection, B owns commands, H105 owns actual human/AT evidence. |
| 115a D6 | Real default PostgreSQL teardown and physical absence checks, F032 capture and F034 five-second validator checks have separate evidence. H101 retains actual runtime/recovery. |
| 115/115a AC1 | Engineered session, shared read interface and shell ownership exercised. |
| 115/115a AC2 | Corrected-tree positive/adverse fixtures and R17 rendering controls pass. D-REPAIR01D-1 continues to withhold the original proof. |
| 115/115a AC3 | Injected same-scope parity is MET-ENGINEERED under D-ADMIN01A1-1. Staging is owed at OPS01/FUND06/OPS02 and PROOF04. |
| 115/115a AC4 | Accessibility evidence is automated and fixture-scoped. Actual representative process, AT, device and performance layers remain D-ADMIN01A1-2 / H105 and their original gates. |
| 115/115a AC5 | Universal quality remains held for B51, AC6, F036/F037, affected recheck and final integration. Original 115a landing and chain position retained. |

| Requirement contribution | Scope at this head |
|---|---|
| REQ-P2-EPI-0001 / 0005 | Version-bound maturity, current/unknown status, inspection and recovery fixture coverage. |
| REQ-P2-ELE-0007 / REQ-P2-ONT-0008 | Complete producer/handler associations and their workbench registration. Domain owners retain activation. |
| REQ-P2-ADMIN-0001 / 0002 | Versioned operation denominator and complete three-era source comparison. |
| REQ-P2-ADMIN-0004 / 0021 | Existing same-origin shell, one read client, route and session binding. |
| REQ-UX-0500 / 0501 / REQ-P2-ADMIN-0020 | A1 contributes responsive accessible retry, bounded mounted payload and parity to A2. H105, representative performance and real staged/live duties remain. |
| REQ-SEC-0001 / 0002 | FUND03 owns identity and transport. B22, F018 and AM-04 retain their original triggers. |

| Manifest operating rule | Disposition |
|---|---|
| Clock | New event dates come from UTC clock reads. |
| CI | Only a matching pushed head, PR head, boundary SHA and Actions head qualify. Final receipt accompanies this PR and the handback. |
| Status | Reported reflow measurements are engineered/fixture evidence. |
| Gates | B50 and B51 continue at their recorded scope. Root retains founder and quality decisions. |
| Production | Isolated loopback accounts and disposable PG only. |
| Tests | Real minted ID, text geometry, no document-wide scrolling, predecessor and copied-declaration failures. Every prior mounted assertion retained. |
| Harness | Codex CLI headless, Astra/high requested and locally reported, effective window 828,400. Server identity independently unverified. |
| History | Same ticket and branch, one substantive push, immutable ADR and appended evidence. |
| Deferrals | Full current ledger reviewed. No row changes status. D-REPAIR01D-1 and the existing human/composed duties remain open. |
| Reporting | Handback identifies fresh/reused evidence, failed attempts, both checkpoint heads and remaining duties. |
| Read boundary | Only ordinary engineering and scoped documentary reads. Held contents excluded. |
| Context | Fresh author with a 700,000 retained-token ceiling and monitored peak. |
| Full tail | CAP.1 → CAP.2 → CAP.3 → GATE-ACCEPT → REC.1 → REC.2 → REC.3 → DOC.1 → DOC.2. |
| Extension | The existing R17 finding fits this ticket. Root owns the affected recheck and final integration. |

The nine manifest invariants retain their operative scope. (1) Exact ID characters, source versions and hashes survive rendering. (2) The same authenticated owner decides each retry and release. (3) A displayed request identifier remains distinct from an effect or receipt. (4) The shared UI exposes an accessible error and safe keyboard return. (5) Attempt denominators include refusal, successful retry and negative controls. (6) Original compound duties and CAP rehearsals retain their owners. (7) Current source, human and runtime authority remains at each original gate. (8) Fixture results carry only their achieved layer. (9) Actual original inputs, current callers and final changed code were read, and unchanged proof is attributed to its tested heads.

### 2026-11-20T20:17:09Z — Lossless HTML password entry, author plan

Correction base ca356c24888b9083f2207c934fd5178151dcb18b, same REPAIR01D branch and draft PR 37. Harness codex-cli/gpt-6.2-astra/headless, high requested and reported, effective window 828400, server identity independently unverified. Installed skills e981ec57. Full current deferrals retain their named owners. Baseline equality and 191 receipt digests rechecked against the prior author manifest.

| Requirement | Implementation and verification target |
|---|---|
| Exact credential in four fixed forms, including without script | Separate masked JSON-string field selected by a local GET, strictly bounded server decode by FUND02. Compare all twelve original values at the form transport and exercise real holder signup, separate reset, sign-in and step-up. |
| Distinct inputs, safe failure and recovery | Exercise ordinary JSON-looking passwords, quotes, backslashes, scalar limits, duplicate/mixed fields and malformed or non-string representations. Check blank secret fields, accessible retry and originating local destination. |
| Accessible choice and ordinary supported behavior | Preserve raw autocomplete, Show, event refusal and ASCII journeys. Measure 320px/default and separate enlarged text and run keyboard and axe checks. |
| Integration and evidence | Keep the native comparisons, compare presentation/transport on predecessor and separate single-decision copies, exercise actual registration and restricted rotation on the intact corrected tree. Full detached lint, real PG, Node, Chromium and independent default teardown. Reconcile unchanged controls, original source pins and individual receipt limits. |

115d AC1–5 retain B51's missing original pairs. AC6 individual accounting and independent affected recheck and integration belong to root. Keep the ticket open.

#### Author readback and gap analysis

The changed template exposes one password field per form. The view builds switch and submission URLs from the fixed route and allowlisted return. The adapter validates the closed field set, strips the transport name and decodes the selected representation once through FUND02. I traced the four calls in `accounts.act` into the existing FUND03 owner, including the separate signed recovery intent. The ordinary field has the same autocomplete, pattern, Show and observable-edit behavior. No predecessor test line, expectation, fixture or digest required an exception. See [ADR-060](../../adr/ADR-060-lossless-html-password-entry.md).

Mechanical review covered diff hygiene, safety, correctness, consistency and completeness. The repository supplies Ruff, strict mypy, generated-wire comparison, TypeScript and ESLint. No additional stack checklist exists in the three designated directories. Design review covered ownership, naming, duplication, error handling, extension, compatibility and test quality. I strengthened the new tests at three points. The four actual dispatches compare each original value directly, malformed-field cases have independently valid neighboring carriers, and failure diagnostics retain boolean observations instead of entered credentials. Confirmed native loss stays in its frozen observer. The new browser regression asserts success on the supported entry path.

| 115d criterion | Achieved layer and outstanding duty |
|---|---|
| AC1 / R6-01 | Fixture behavior and token-only activation retained. Both original pending-owner proof receipts remain UNVERIFIED under B51. |
| AC2 / R6-02 | Fresh and historical event semantics retain the prior independent scope. Both original timing proof receipts remain UNVERIFIED. |
| AC3 / R6-05 | A legitimate stepped-up holder replaced the credential. Old stream and session retired. Both original preparation and first-write proof receipts remain UNVERIFIED. |
| AC4 / R6-06 | The four form operations receive the decoded string. Terms, original proof checks, current eligibility and safe acknowledgement stay with their owners. Both original proof-resolution receipts remain UNVERIFIED. |
| AC5 / R6-03 | Default 503, injected 200, a 401 after replacement, and renewed allowed reads exercised. Both original release-decision proof receipts remain UNVERIFIED. |
| AC6 / R6-04 | Existing client and disposal semantics retained. Individual original before/removal accounting remains partial with root. |
| AC7 | Author fixture verification through ordinary and escaped browser flows and restricted rotation. Root owns the independent changed-flow integration on the published head. |
| Universal phase gate | Keep PR 37 draft and D-REPAIR01D-1 open. Root owns fresh affected review, integration and acceptance. F036’s ordering remedy was performed. |

| Parent deliverable or AC | Correction disposition |
|---|---|
| 115 D1, 115a D1 | One bootstrap, six modules, fixed navigation and same-origin reads retained. A2 and B keep inspection and command duties. |
| 115 D2 | A1’s form, error and navigation contribution is exercised. A2 keeps the common state, history and evidence components. |
| 115a D2 | Four credential-entry paths support the complete owner domain in a synthetic realm. The other three account operations retain their closed shapes. ADMIN02 retains durable identity. |
| 115a D3 | Original, O207 and O208 association checks and original catalog controls retain their independent scopes. FUND05 retains the operational GET. |
| 115a D4 | Scoped renewed mounted and direct replies agree. OPS01/FUND06/OPS02 and PROOF04 retain real service and current-control evidence. |
| 115a D5 | Locked tools, keyboard entry, accessible retry, separate narrow and enlarged layouts. H105 and G103 retain representative-device, AT and human evidence. |
| 115a D6 | B35’s real default teardown, F032’s child capture and F034’s depth bound retain distinct verification. H101 retains actual runtime proof. |
| Parent AC1 | The lossless account UI is implemented and fixture-exercised. A2 retains the parent’s common-component contribution. |
| Parent AC2 | Ordinary positive and negative fixtures and pure new-decision controls have individual outcomes. B51/F037 retains the original protected proof hold. |
| Parent AC3 | MET-ENGINEERED(D-ADMIN01A1-1). Actual storage, control, budgets, jobs, effects and receipts remain at the composed gate. |
| Parent AC4 | Evidence layers and associated H101/H105, source, human, public and commercial owners preserved. D-ADMIN01A1-2 remains open. |
| Parent AC5 | Parent quality held. No done/index entry, successor admission or ready action. |

The [baseline acceptance matrix](../reports/reviews/ADMIN01A1-final-integration/coverage.md) preserves the detailed prior dispositions and exact limits. The current contribution and its downstream owner follow.

| Requirement | Current evidence and remaining layer |
|---|---|
| REQ-P2-EPI-0001 | The same catalog version and separate maturity facts survive the renewed read. Actual quality belongs to F201 and each producer. |
| REQ-P2-EPI-0005 | Six workbench modules and safe unavailable states retained. A2 and domain owners owe operational inspection and history. |
| REQ-P2-ELE-0007 | Three-era comparison preserves the backend-to-UI associations. Actual operator exercises remain owed. |
| REQ-P2-ONT-0008 | Original producer bindings preserved. FUND05 and later producers own operational ontology and composed journeys. |
| REQ-P2-ADMIN-0001 | Renewed direct and mounted registration match for the same actor and scope. Producers retain task-specific effects and parity. |
| REQ-P2-ADMIN-0002 | Full versioned registration denominator conserved across original/O207/O208. PROOF04 owns composed qualification. |
| REQ-P2-ADMIN-0004 | Fixed HTML bootstrap now provides the lossless option on all four forms. One authenticated shared read client serves the workbench. |
| REQ-P2-ADMIN-0021 | The correction lands on the A1 repair before further feature work. A2 and B retain panels and receipts. |
| REQ-UX-0500 | Explicit selection, masking, keyboard Show and focused retry exercised on the four forms. Actual assisted processes remain at H105. |
| REQ-UX-0501 | Served assets and compressed shell measured. Device/network and live service evidence remain gated. |
| REQ-P2-ADMIN-0020 | Browser and API holder flow plus old-session refusal exercised. A2 and later owners retain full adverse workflows and human evidence. |
| REQ-SEC-0001 | One FUND03 owner handles actual password verification and rotation. ADMIN02 retains persistence and H101 retains runtime proof. |
| REQ-SEC-0002 | Session, CSRF, owner and release checks retained. Actual role/proxy/runtime qualification remains with H101/OPS04. |

| Manifest invariant | Disposition on this correction |
|---|---|
| 1 | Original catalog/source identities and both overlays checked. Form transport has no effect on their interpretation. |
| 2 | Sole identity writer, fresh current session and generation checks remain. B22, F018 and AM-04 keep their original grant triggers. |
| 3 | A decoded password, a successful account effect and a registration receipt are separate. Signup discards its password. |
| 4 | Direct and mounted read compared after reauthentication. Full operational UI remains with each producer. |
| 5 | No study outcome or truth label inferred. Original study and milestone bindings checked. |
| 6 | All 28 manual duties and CAP.2 counterexamples/rehearsals retain their definitions and layers. |
| 7 | Isolated synthetic principals only. No current source, human or external authority inferred. |
| 8 | Author, independent, fixture, hosted and real evidence distinguished. H101–H107 and OBS/RC remain at their triggers. |
| 9 | Admitted sources read before edits. Final changed code/tests and their callers reread. Sole codec, registry, validator, evaluator and fixture owners retained. |

| Manifest operating rule | Disposition |
|---|---|
| BM-CLOCK-01 | New record times from UTC host clock. |
| BM-CI-01 | The PR body and local handback carry the boundary and independent provider head identities after publication. |
| BM-STATUS-01 | Per-AC achieved and owed layers above. |
| BM-GATE-05–09 | B51 applies. No appointment, exception or gate answer inferred. |
| BM-PROD-01 | No production mutation. |
| BM-TEST-01 | Exact holder values, representation refusals and scoped controls. No predecessor assertion adjustment. |
| BM-HARNESS-01 | Local CLI identity and qualified effort recorded. Root owns the ledger harness. |
| BM-HIST-01 | Unmodified tree, staged history and actual commit ranges checked at publication. Historical records preserved. |
| BM-DEFER-01 | Full current ledger read. No status flip or newly activated deferred leg. |
| BM-DIGEST-01 | Below and in handback, results and actual failed attempts retain separate dispositions. |
| Read boundary | B24 engineering reads, held-file contents excluded. |
| Context | One fresh author and the launcher’s peak retained-context metric. No nested reviewer. |
| Full tail | CAP.1, CAP.2, CAP.3, GATE-ACCEPT, REC.1, REC.2, REC.3, DOC.1 and DOC.2 retain their original order. |
| Extension | Same 115d branch and draft. Both whole audits performed, affected recheck and changed-flow integration assigned to root. |

#### 2026-11-20T21:04:56Z — Final correction verification

- Clean detached product/test snapshot `af78d65f5fa86cc71c6ec0061b776104a539d58f` passed full lint and `make test`. Python 2461 passed in 1083.43 seconds, including all 334 PostgreSQL cases, Node 102 passed and Chromium 15 passed. No skips. The separate default teardown observed its own new container and anonymous volume and verified both absent. The full run used the exact pinned PG 18.6/PostGIS 3.6.4 image on one owned six-GiB tmpfs. The separate 128-depth check passed under the original limit. Both F032 child sources, output and post-ready kill/reap controls passed.
- An earlier detached snapshot `c44ee0f8e51657dd107eddbfdfd890abe35209f3` passed 2,459 Python, 102 Node and 15 Chromium tests. The final snapshot changed the two maintained test files after that run started. It received its own complete suite. Production files, the frozen integration probe, inputs to the separate pure comparisons, and their oracle/fixture/configuration dependencies are byte-identical between these two snapshots. The independent accepted baseline remains ca356c24888b9083f2207c934fd5178151dcb18b.
- All twelve escaped transits equal the original credentials across the four real form operations. All six browser journeys passed with scripts on/off. A separate inactive native form and transport comparison retained all twelve predecessor mismatches, including distinct CR and LF, and four successful scalar neighbors. An independent copied field-name decision reproduced those same twelve mismatches. A copied decoder passthrough failed all 16 exact-value comparisons. All 16 succeeded intact. No account operation ran in those copied comparisons.
- The real holder’s escaped reset/sign-in/step-up flow observed default 503, injected permitted 200, stale 401, cleared rows/time and matching renewed mounted/direct bodies at the same version. A separate restricted replacement after step-up stopped the prepared stream after one authorized 64-byte chunk. Fixture-process Python origins and the three served bundle hashes matched the detached checkout and build outputs. All four escaped forms passed the separate 320/16 and 800/32 layout, font and minimum control-target checks. The original renewal observer’s failed first attempt and its later successful observation remain attributed to the baseline.
- The inert transport observer classified 42 comparisons. On the predecessor 33 failed and nine held. Individual copies separately changed the field, decoding, explicit mode choice, switch, mixed-carrier choice, repeated new carrier and pre-parse size check. All 42 passed intact. The three safe-return choices and invalid-field indicator also failed in the predecessor, failed at the corresponding single-decision copies, and passed intact. Four ordinary fields and literal ordinary input are positive neighbors. Refusal of an unselected, mixed or repeated new carrier, and no parse for an oversize representation, already held on the predecessor. Those four have no individual fail-before receipt. Their copied-decision failures and intact passes are recorded separately. No receipt here substitutes for B51/F037.
- Seven fixed account rows, 21 account and 23 envelope substitutions, 1,434 three-era associations, 25 supplemental product substitutions and 33 planning controls were checked. The original 44 catalog substitutions/46 intact comparisons retain scoped evidence from 118a235a97e4b320cc9c3dcf2da4c480096f82df. The F032/B35 copied controls retain their separate dff2834babdbc780af9e569fab266715c6c283f8 source. Exact relevant path sets, both heads, historical scripts, original receipts and equality checks are in `proof-reuse-final.json` at the receipt root. Nine inert acknowledgement cases were rerun with the changed template. All 1,355 fixed inputs and the 842-row historical inventory retained their original qualified comparisons. All 1,157 predecessor browser-test lines form an exact byte prefix. Earlier 81/103/128 assertion sequences retain only ADR-058’s historical substitution. No new assertion exception.
- The offline npm install failed ENOTCACHED. The private copy matched all 113 installed locked packages and 4,262 independent file/directory/link entries. This establishes installed byte, metadata and link equality. Hosted CI performs its locked install. Initial path screening misclassified macOS `/private/tmp` as held research. Its failed attempt remains at the receipt root’s sibling `author-startup`; corrected screening passed. The first focused browser selector selected no tests and exited 1. The corrected selector ran all six. The missing pinned Docker image was restored by exact digest. Locale warnings from extracting owned isolated source copies remain in the receipts.
- Receipt root `/private/tmp/enargeia-repair01d-r19-20261120T200528Z/diagnostics/author`. The completed handback gives branch and published-head equality, exact Actions run/job, guard exits and sizes, final cleanup and original editable-import verification. B51/F037 and individual AC6 proof remain held. No ticket or successor advance.

## 2026-11-20T22:09:48Z — Browser response observation and physical read lifetime

Harness: codex-cli/gpt-6.2-astra/headless

ADR-061 records seven assertion adaptations. The tests capture the original finite response at headers, retain its bytes and continue the same browser request. They compare the original empty items, refusal codes, request identifiers and compressed HTML budget. Each of the HTTP 200 and 403 observer omissions failed at its intended caller in an isolated copy. The intact suite exercised the original recovery and same-session parity paths.

Against aaeb1491, new tests isolate disposal after a refused response reaches the query but before reader attachment, plus unread successful responses with unexpected status or media. Frozen and copied client modules also distinguish fetch-signal cancellation, a late response, an attached reader, unused media, subscriber close, subsequent physical disposal and reentrant replacement. On pinned Chromium the original frontend and a copy changing only Shell disposal back to close both left the peer open. The intact pagehide case and a separately instrumented real React unmount observed closure before releasing the stalled response or ending the fixture.

Final detached lint, 104 Node tests, all 15 mounted cases and four extra zero-retry runs of the two previously intermittent journeys passed. The served workbench bundle was `2e2a5360973e1236efae099be6e6dd78284ffcd3752f412d6ff03c5391f6b868`. Offline npm installation failed ENOTCACHED. A private copy matched 113 installed package records and 4,262 paths, with separate inodes. This verifies installed bytes only. The earlier 2,461 Python tests including 334 PG, separate default teardown and original source comparisons remain attributed to the verified R19 inputs and receipts.

AC6 has additional individual fixture evidence. Some later poll ownership, diagnostic and presentation decisions still lack complete before/copy attribution. The scoped matrix and receipt hashes are in the coordinator handback at `enargeia-repair01d-ac6-proof-20261120T201936Z`. The earlier hosted attempt 1 failure and attempt 2 cancellation at f1893806 both stand. The current correction needs its own hosted result and affected recheck. B51/F037, D-REPAIR01D-1 and the parent hold continue.

## 2026-11-20T22:59:52Z — Require the selected browser request to finish

The finite-response observer now waits for successful completion of the exact Playwright request before returning Chromium’s captured bytes. All seven original mounted comparisons retain their expected values. On loopback, the predecessor and a copy removing only the terminal comparison returned complete-looking JSON from a 403 GET and request-ID HTML from a 401 POST when each transfer ended 23 bytes short. The intact helper rejected both transfers and returned both complete neighbors. ADR-062 records the observation change.

Two AC6 presentation checks now isolate the decisions identified by R20. Removing only the typed authority selector changed that banner to the generic message while its dependency and untyped neighbors stayed correct. The historical Shell gave all three replies one OPS01 banner. Removing only the JSON object check threw on null while a supported 403 object kept its code. The historical client already handled null but lost the supported code. The intact client passed both cases.

Fresh isolated verification passed full lint, all 104 Node tests, all 17 Chromium cases (15 original and two finite-transfer regressions), and 596 intact Python account and registration tests. The stock mounted JS SHA-256 was 2e2a5360973e1236efae099be6e6dd78284ffcd3752f412d6ff03c5391f6b868. Physical closure checks ran outside the observer. Offline npm installation missed a tarball. The private installed copy matched the lock, 113 installed package records, file contents, modes and links, with separate inodes. Historical full PG, default teardown and source studies retain their prior attribution only. No fresh run of those checks is claimed.

The same-thread preflight limitation is recorded in reports/REPAIR01D-account-proof-preflight.md. AC1–5 historical pre-fix and protected-removal receipts remain UNVERIFIED. D-REPAIR01D-1, the parent quality hold and the block on successor stacking continue. Fresh affected review and exact-head CI are pending at this commit. Harness codex-cli/gpt-6.2-astra/high, server identity independently unverified.

## 2026-11-20T23:47:30Z — R21 request-correlation repair

At 9529f822 the unchanged reload-abort probe recorded an earlier aborted GET, a finished second GET, a rendered empty array and a false observer rejection. The one-request neighbor passed. The hosted log identifies the failed comparison but lacks the event identities. The repair records terminal state per Request, joins the selected response to its unique delivered and paused representation, and preserves the primary error through detach. Failure diagnostics report document and request order without account material. ADR-063 records the exact old/new assertions. The seven real callers, finite fixture producers, expected values and physical stream tests are unchanged.

Clean lint and generated-wire verification, all 104 Node tests and all 25 mounted Chromium tests passed. The original stock same-browser flow and a separate full journey with a controlled earlier aborted GET passed. All eight new regressions failed at their intended before comparison. Seven distinct verified copies covering those cases selected the first or last terminal globally, counted a candidate without headers, returned earlier bytes, ignored ambiguous provenance, omitted the selected request from the ambiguity diagnostic, or let detach replace the cause. Each failed its expected comparison. The original already rejected ambiguous peers and short transfers; their new diagnostics identify the reason and selected request. Intact complete JSON/form neighbors and both previously proved short cases passed. Full matrix and attempts are in the bounded role's handback. The first wrapper falsely matched a runner stack frame as a timeout. The corrected parser verified the assertion output. A trace-omission copy survived the initial wording-only ambiguity check. The final oracle requires the second finish, first finish and selected request in order; that copy fails it.

Both author passes used the general checklist, locked TypeScript/ESLint configuration, complete helper/spec, caller and lifecycle readback. The independent role belongs to root. The design pass replaced a slow cached overlap with independent no-store finite exchanges. A pre-header failure remains visible alongside the selecting action's timeout. Finite prebuffering changes timing, and the null-Origin route remains presentation plus forwarded middleware. Offline npm missed yocto-queue. The private installed copy checked 113 installed packages, 25 inapplicable optional packages and 4,262 byte/mode/link entries, with independent inodes and confined links. Actual Node 26.13.0, npm 11.20.0, Chromium 156.0.8078.4 revision 1248. Python used the isolated locked offline environment.

AC1–5 historical pairs remain UNVERIFIED. AC6 and earlier physical controls retain R21's accepted fixture scope. AC7 has current mounted evidence pending affected review. Existing higher-layer, owner and deferral assignments from 115/115a/115d remain. Earlier 2,461 Python/334 PG, default teardown, source, F032/B35 and intact account/reader results are historical attribution through exact input equality and original receipts. D-REPAIR01D-1 stays OPEN. The coordinator owns exact-head hosted disposition and the independent recheck. Harness codex-cli/gpt-6.2-astra/high, server identity and effort independently unverified.

## 2026-11-24T19:50:49Z — native reload response selection

Base 50b055d8, same DRAFT PR #37. Codex child, requested gpt-6.2-astra/high, serving identity and effort unverified. The new test matrix covers a completed old-document middleware 403 followed by an invalid new-document 200 during native reload, a genuine new-document 403, the measured shell reload and both nearby reload/status comparisons. The generic body observer’s earlier-request, transfer and ambiguity controls remain applicable. The exact-base same-browser fixture passed in a detached checkout with its own offline locked Python environment (1 test). The full deferral ledger introduces no newly unblocked row. AC1–5 historical receipts remain UNVERIFIED under D-REPAIR01D-1. Root owns final evidence attribution, independent recheck, shared state and CI.

The AC7 affected fixture check now binds the registration request to the new main document at request start. The unchanged 403 assertion rejected its actual malformed 200. Both the pre-fix caller and a copy with only the request-start condition removed accepted the old 403 and failed the new regression. All seven original body comparisons and two adjacent reload/status comparisons were inspected. The intact same-browser flow, remaining mounted cases, all 104 Node tests, all 25 Chromium tests and clean detached lint passed. The R22 handback is fixture-level and awaits root’s independent review. The existing parent gap table, operating-rule rows and requirement contributions still apply. Historical AC1–5 pairs remain individually UNVERIFIED, AC6 retains its accepted proof, and D-REPAIR01D-1 stays OPEN. See [ADR-064](../../adr/ADR-064-bind-registration-checks-to-the-reloaded-document.md) and the [local execution record](../reports/REPAIR01D-reload-selection/README.md).

## 2026-11-25T20:32:16Z — Claude Code coordinator round: F-038/F-039 and the original AC1–5 proof

Coordinator claude-code/claude-opus-5-5/coordinator (B54 resume, B55 objective, B56 proof disposition). Fresh Claude Opus 5.5 subagents in isolated worktrees: two authors (frontend; proof), one bounded proof continuation, and four independent reviews. None declined any item, and no service flag occurred.

**F-038 (hosted CI, pause head 5f5ab3b5).** The failing `supplementary-character holder credential` expiry capture had selected a cadence GET. The visibility refresh correctly retired that GET and cancelled its body. Reproduced 28/28 with an in-page trigger; 0/20+ after the fix. The test-only fix (registration-quiescence.ts; ADR-065) quiesces cadence reads before visibility refusal captures and asserts exactly one GET. The same treatment applies to the stale-token step and the held-transport search-clearing step (3/3 fail before; 10/10 after). The ADR-063 observer is unchanged.

**F-039 (password-reset race).** A superseded read's authority-loss 401 was discarded after the server had flushed the session and rotated CSRF. The replacement GET then got 403 `csrf_rejected`, and the UI showed "Reload this page…" instead of "Session ended. Sign in again." client.ts now closes the session on that 401 when no reset has advanced the session since the read began. Unit mutations: dropping the branch fails the race test; dropping the session guard fails the reset neighbours; dropping the status check fails the 200/403 neighbour plus 7 supersession tests. Forced and unforced browser race tests pin the sign-in outcome; the forced test fails without the fix 2/2. Residual: an abort before headers can still miss the 401 (recoverable, no leak). Deferred to ADMIN01B as D-REPAIR01D-F039.

**AC1–5 proof** (verification.md item 2; docs/build/reports/REPAIR01D-ac1-5-proof/). Predecessor aaeb1491; `engine/` and `tests/` are identical at 28c5fdad, c4855885 and 3a0ef1d9. Each removal runs on an isolated copy of the corrected tree, with the copy's realpath recorded per run. New focused tests: tests/engine/foundation/fund03/test_repair01d_decisions.py (80 cases) and test_reader.py `test_release_needs_the_prepared_grant_unchanged_even_when_still_valid` (15). The receipts file records each verdict class per AC. The first independent review found five untested checks (public principal binding, the old-mailbox owner check that guards a cross-account index deletion, the `verified_mailbox` principal-ID check, the change-email UTC clock and the action input guards) plus minor gaps. All were closed. A recheck then found the `_wire_challenge` replay UTC-clock check untested; it is now closed. The coordinator verified that removal itself: the copy was imported and 8 cases failed with DID NOT RAISE; intact 15/15 pass. Remaining qualifications are listed in the PR body. No product defect was found. Refusing a same-instant +01:00 clock matches the contract's "comparable UTC" (independently confirmed).

**Verification.** Authors and reviewers ran clean `make lint`. Frontend unit: 108/108. Full `make test-browser`: 27/27 at default timeouts. Affected journeys and race tests: ≥5 repeats each. Non-PG fund03+admin01a1: 898 passed. Full `make test` by the second proof reviewer on 92952239: run 1 had 2,544 Python passed (PostgreSQL run, 0 skipped), 104 Node and 25 Chromium. Run 2 overlapped run 1 and had two 5 s timing timeouts under load average ~40 (F-034 family); they passed standalone. The host load (~30–65 from other sessions) made local timing tests noisy, and hosted CI on the combined head is authoritative. The combined head merges both worker branches; only docs/adr/README.md conflicted, and it was regenerated with adr-index.sh.

ci: pending (recorded at the done entry).

## 2026-11-26T00:03:31Z — F-038 caller sweep, F-041 capture repair and close

Hosted CI failed twice at the registration-presentation capture: runs 45696250309 (f2b9379a) and 45702461522 (d90e0882). The caller sweep (cadd74e6, ADR-067) quiesced every exposed outgoing document; its independent recheck found no major issue. Neither change explained the hosted trace. F-041 was reproduced only in the pinned Playwright Linux image limited to 4 CPUs like the hosted runner (7/30 journeys failed). There, Chromium reports a fully read fetch (the page's stream ended `done=true`) as `loadingFailed net::ERR_ABORTED canceled=true`. This happened even with the capture disabled (3/30). The client never cancels these bodies; it is not a product defect. Repair (94b0f20c, e1b0adfd, ADR-068): fetch captures stream instead of pausing the response. A Chromium-cancelled selected fetch is accepted only with complete uncompressed JSON, a matching declared length if present, and cancellation after streaming started. `withReloadedRegistration` binds by loaderId, and the read tracker clears on navigation. New loopback controls: a complete body passes; a prefix, an over-long declared length and a reset each fail. In the container: 40/40 journeys and the full suite 31/31. Locally: full suite 31/31, lint, unit 108/108.

An independent review of ADR-068 found no major issue. The rule is sound for current single-object JSON callers, and no registration chunk-boundary prefix parses. Its minors (broader-than-needed acceptance, pre-existing close-delimited framing, four conditions without controls, positional loaderId pairing, no streamed byte count) are deferred as D-REPAIR01D-2.

ci: pass #37@dc3fa14 (check 45723553325): Python 2,556 passed (PostgreSQL 18 service), Node 0 skipped, Chromium 31 passed; build-memory tree and history validators 0 violations.

Close: AC1–AC7 and the universal phase-gate AC are met at the fixture layer, with the qualifications recorded in the PR body and D-REPAIR01D-1. The parent ADMIN01A1 quality hold is released. Next: CODEORG01 (115c).

