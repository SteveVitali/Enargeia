2026-11-19T00:24:31Z

# ADMIN01A1 repair2 affected recheck

**FAIL. Two major and six moderate findings require disposition.** The normal local suite also failed the account-link size assertion on the unmodified product. The product reviewed was `2027ee24bc8181620d106de97370ee98964fe2c6`. The code commit was `04fca6ffeb9063e0d106669478f5ff8bacbea591`. The repair baseline was `3f15f864f819beaf3bb2ab1550e9f5165a8ac377`.

The major findings are R3-01, where ordinary reset reaches consumption before it knows all affected tenant generations can be advanced, and R3-06, where loss of registration scope clears cached observations but leaves a subscribed capability display intact. The current fixture store permits the former integrity condition to be simulated. No public route for manufacturing it is claimed. Moderate findings cover historical replay proof matching, malformed-owner error handling, exact idle expiry, unknown-policy status, client epoch/size bounds and the browser-test readiness race. All eight findings include exact source locations, evidence and bounded repairs in [original-findings.md](original-findings.md).

## Nine repair dispositions

The ratings below include each repair's assigned adjacent paths. The original review2 counterexamples remain recorded independently of the newer outcomes.

| Review2 item | Affected verdict | Independent result |
|---|---|---|
| R2-01 owner eligibility | **FAIL** | The original role and mailbox cases now refuse before effects. Four residual owner/replay/expiry findings remain, R3-01 through R3-04. |
| R2-02 current disclosure | **FAIL** | Typed predicates and per-chunk protection passed. A missing or malformed policy epoch returns 404/absent where current authority is unknown, R3-05. |
| R2-03 shared epoch | **FAIL** | Both response orders and cross-surface successes passed. One scope-loss path leaves a prior subscriber display, and the registration client accepts an overlong epoch, R3-06/-07. |
| R2-04 visibility refresh | **PASS** | A second physical read supplies the visible generation. The prior result is discarded. Ordinary coalescing and larger Retry-After controls passed. |
| R2-05 layout and targets | **FAIL for verification reliability** | The styled product passes the real long-ID, 320px, keyboard, 200% text and account target measurements. The normal browser assertion can measure the page before CSS loads, R3-08. |
| R2-06 PG teardown | **PASS** | Inspect and evidence-write faults trigger exact owned cleanup, the --volumes removal fails decisively, the external DSN touches no Docker resource, and the actual owned anonymous volume and container disappeared. |
| R2-07 account diagnostics | **PASS for adapter failures** | All seven operations, eight declared codes, seven HTTP statuses, present focus targets and request IDs checked. Transport errors remain distinct. Owner exceptions escaping the adapters are recorded separately under R3-03. |
| R2-08 Problem contract | **FAIL** | Wrong media cannot expose a typed Problem, and status must match. A malformed registration 404 converted to 502 and the poll retried, R3-06. |
| R2-09 subprocess reader | **PASS** | The actual sibling baseline lost buffered JSON. Both exact children and semantic oracles survived. Slow setup passed. A post-ready stall was killed and reaped in 5.02s. |

## Verification

| Check | Result |
|---|---|
| Worktree / setup | Detached, initially clean. Private environment established with locked offline uv sync. Offline make setup used Node 26.13.0, npm 11.20.0 and the pinned browser. The original checkout's isolated interpreter resolved its own editable engine import again at close. |
| make lint | Passed Ruff lint and formatting for 179 files, strict mypy for 81 sources, generated wire equality, TypeScript and ESLint. |
| make test | **Failed, exit 2.** 1,940 Python tests passed in 1,070.20s, including all 334 PostgreSQL cases. All 25 Node tests passed. All three Chromium journeys ran. Two passed and “holder changes browser” failed at shell.spec.ts line 71, called from line 154, with an 18px account action against a minimum of 44px. Zero skips. |
| Unmodified browser-only rerun | **Failed again.** Two of three passed. This time “same browser account lifecycle” hit the 18px assertion and “holder changes browser” passed. The diagnostic copy that awaited the actual stylesheet passed. All five account links went from 18px unstyled to 44px styled, then 64px under actual double-size text. The keyboard palette went from 44px to 66px. |
| Browser / assets | Actual headless Chromium 156.0.8078.4, revision 1248. Same-origin mounted GET and no-store CSP, keyboard, axe and reflow exercised. Document/viewport widths 320/320. The two completed journeys in the normal run measured 87,560 and 87,555 gzip bytes of HTML, JS and CSS against 153,600. |
| PG environment | The first no-pull attempt found no exact image and exited 125 before creating a resource. The specified image digest was installed, and the owned linux/amd64 service was verified to have an 8 GiB tmpfs at /var/lib/postgresql via HostConfig.Tmpfs. The runner enforced the 5,000,000,000-byte disk floor, removed its exact container, and a separate Docker check confirmed absence. |
| make test-pg-teardown | Passed in its own real default session. The fixture's captured container 936c7fb34ef8ab2f7b31e8b5fe49a571e46039af1538733fac4b8f7667408e7d and volume 702e092334c23f00acdab273b13ac00e044195503ef9c82fb7987036681f42bc both disappeared. The pre-specified exact Docker diagnostic distinguishes absence from daemon error. |
| Original sources and dependencies | Full three-stage source replay, 1,434 HTTP associations, all 44 deliberate substitutions detected. Unchanged prior work separately identified in coverage.md and frozen-check.log. All 138 lock entries had cached release dates at least 16 days old. The 14 direct packages matched installed versions and licenses. The unchanged setup-node commit, release date and license retain the prior independent verification. |
| Independent removals / fail-before | Controls verified copied imports. Sign-in, reset initiation/hash/commit, replay, session and step-up reached pre-effect sentinels on baseline or removed guards. Actor/epoch guards ran at buffer and chunk boundaries. The three original source authorization cases each failed at a pre-serialization sentinel after precise check removal. Independently measured UI, form, client transport, subprocess and Docker controls are enumerated in coverage.md, original-findings.md and the adjacent logs. |
| Product and build memory | All 19 frozen product hashes agree at code, reviewed close and record head. Tree 0 violations, 11 known parent-115 warnings. Full c1b73fba..2027ee24 and 97cb4401..2027ee24 histories 0/0. Repair-baseline and PR-base histories also passed. The pinned checkout remained clean. |
| Hosted check and merge | Product run 44422415854 succeeded on exact 2027ee24. Final ci-boundary --pr 25 --stack at 2026-11-19T00:23:34Z returned **ci: pass #25@7160dd7 (check 44425623639)**. The stack entry is MERGED, with no open ancestor. GitHub attributes the merge to SteveVitali. All 105 paths between the two heads are coordinator records under docs/build. |

The early browser-copy fixture invocation lacked its venv metadata. Two exploratory copy runs also overlapped on CSS. They provide no comparison evidence. The decisive CSS controls used a dedicated copy with positively verified imports, a passing fixed run, and separate failures at the correct height and width assertions. The later unmodified full-suite failure and independent stylesheet-readiness observations establish the distinct test timing finding.

## Assurance and custody

The original-first record SHA-256 is `e25c2069ed7de896c57677f7fdda999956ad47c34258f3a5eb9da1827681b6ff`. [Coverage](coverage.md) maps the ticket, all eight owned IDs, three contributions and gated layers. [Reconciliation](reconciliation.md) assesses the author records after the freeze. All 99 author custody entries were verified, including the exact freeze and distinct final and interrupted runs.

Requested and reported model gpt-6.2-astra, configured effort high, observed effective window 828,400, run ceiling 700,000. Server-side reasoning effort and billed token usage are independently unverified. The telemetry snapshot in reviewer-runtime.json records the observed pre-handback peak and compaction state. The authoritative eventual handback usage remains in the coordinator's runtime monitor.

Only synthetic account effects, engineered injected-provider results and local automated fixtures were exercised. H101 runtime/proxy/TLS/role/recovery, H105 representative human/AT work, actual source and downstream composed claims remain owed. Root owns repair and a separate fresh whole-diff audit. No next ticket was stacked.
