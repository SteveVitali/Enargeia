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
