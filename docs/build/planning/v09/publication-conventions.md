# Publication conventions review

The available guides support preserving a substantial research and design history in the repository. The reported 1,734-document / approximately 111 MB Enargeia candidate is not, by size alone, inconsistent with these conventions. Those counts are supplied context, not re-measured by this probe.

## Recommendation

**Apply the accepted-output authority:** Coordinator follow-up: the existing minimal review/decomposition allowlist covers 66 of 106 accepted primary outputs (82 original, excluding C16, plus 24 phase-2). Add the 40 missing accepted original primary documents using exact units.json output locators, plus accepted independent reviews identified by the registry/ledger. Retain the existing frozen review-input baselines and historical v0.4–v0.9 drafts. These are coordinator-supplied counts and proposed exact-path additions, not independently re-audited here; they implement the sibling repositories’ faithful-record convention without repeating research or discovering held payloads.

1. Publish the substantive allowlisted research/spec/decomposition/history package, including primary research notes, design rationale, accepted reviews and dispositions, superseded drafts that explain decisions, traceability, planning and all 99 ticket contracts. Do not exclude a document simply because it is old, labelled draft/archive, or contributes to the reported 111 MB total.

2. Keep the existing held payload/metadata exclusion boundary. Omit disposable scratch, incomplete downloads, raw captures, runtime stores, build caches, transient logs and credentials. A folder name alone does not determine whether its contents are evidence or disposable; document the allowlist decision rather than broaden this probe.

3. Make the full package navigable: root README -> documentation map -> canonical spec and source/amendment protocol; research and review index; decomposition handoff; ordered ticket manifest; ledger/current next action. State frozen/historical/append-only/living/generated modes and distinguish planned build from implemented or executed evidence.

4. Use one coherent research/spec/decomposition publication PR with a concise category inventory and review route. If useful for review, split commits by research/history, canonical spec/traceability, and decomposition/navigation without dropping any category. Subsequent implementation follows the 99-ticket chain with scoped PRs; these guides do not require one publication PR per research note.

5. Keep initial publication verification scoped to the documentation package and existing authorized checks: named entry-point/link resolution, canonical/manifest references, coverage and artifact inventory as applicable. Bootstrap application/toolchain/CI in the owning early ticket; do not claim a green application build before it exists or import mature sibling CI wholesale.

6. Preserve historical documents separately from deciding Git ancestry. A new publication commit parented to the inspected remote initial main can carry the complete allowlisted document tree while leaving the original local research branch untouched. Record this as an intentional publication snapshot, retaining source provenance references; it is not preservation of the complete original commit graph. If historical commits contain additional required document versions, inventory that separately before promising complete historical preservation. Do not push uninspected ancestry merely to preserve current research files.

## Evidence

- **Eleutheria** — `/Users/stevenvitali/Eleutheria/docs/README.md` (10-40): Generated/frozen/append-only/historical/living modes; retain research evidence, outline, traceability, spot checks, ADRs, tickets, per-ticket runs, PR bodies, reports. Build logs are ignored.
- **Eleutheria** — `/Users/stevenvitali/Eleutheria/README.md` (13-17,31-40): Explicitly introduces full specification and research base alongside the implementation; lists primary research and meta-review/traceability surfaces.
- **Eleutheria** — `/Users/stevenvitali/Eleutheria/.gitignore` (9-27): Ignores failed fetch fragments, scratch, build logs, tmp, environment files, and local live captures, not the research documentation tree.
- **Episteme-r2** — `/Users/stevenvitali/Episteme-r2/docs/README.md` (35-52,61-89): Retains numbered research/spec documents and research/design/archive as frozen/historical background; routes readers through current guides and canonical spec, manifest, ledger, build records.
- **Episteme-r2** — `/Users/stevenvitali/Episteme-r2/docs/build/README.md` (10-21): Runs, PR bodies, readouts, planning, reports, tools and fixtures are committed; logs are the ignored subtree.
- **Episteme-r2** — `/Users/stevenvitali/Episteme-r2/.gitignore` (41-66): Ignores environment files, crawl data/output, models, prior orchestrator scratch and live corpus text; explicitly contrasts raw analyst artifact with committed structural result.
- **MetaHarness-harnessharness** — `/Users/stevenvitali/MetaHarness-harnessharness/docs/README.md` (27-31,71-92,117-124): Indexes canonical spec/source sections, founding briefs, research ledgers, reviews, outline trace, decomposition handoffs, planning/coverage, frozen accepted notes and root research tree; preserving build history is deliberate.
- **MetaHarness-harnessharness** — `/Users/stevenvitali/MetaHarness-harnessharness/docs/research/CONVENTIONS.md` (3-7,21-24,75-93): Accepted notes frozen; corrections are dated follow-ups retaining original; preserve negative results, failed attempts and skips; review findings have explicit dispositions.
- **MetaHarness-harnessharness** — `/Users/stevenvitali/MetaHarness-harnessharness/.gitignore` (4-20): Agent scratch ignored; research/spec explicitly called durable memory; runtime store/build output/environment ignored.
- **Eleutheria** — `/Users/stevenvitali/Eleutheria/CONTRIBUTING.md` (59-80,118-122): Stacked ticket PRs; shared history append-only, no force-push/rewrite; one ticket/change per PR.
- **Eleutheria** — `/Users/stevenvitali/Eleutheria/docs/tickets/00_MANIFEST.md` (11-24,32-55,97): Ticket contracts cite canonical specification; durable contract/machine-state records; first skeleton ticket supplies monorepo/layout/CI.
- **Episteme-r2** — `/Users/stevenvitali/Episteme-r2/docs/tickets/00_MANIFEST.md` (3-34,80): Cite-not-copy amendment protocol, stacked ordered chain; early engineering-platform ticket owns CI/build/test tiers/fixtures.
- **MetaHarness-harnessharness** — `/Users/stevenvitali/MetaHarness-harnessharness/docs/tickets/00_MANIFEST.md` (5-28,86): One scope-item slice at one stage, stacked chain; first ticket owns repository layout, toolchain/codegen and CI.
- **MetaHarness-harnessharness** — `/Users/stevenvitali/MetaHarness-harnessharness/AGENTS.md` (Build & Test; Critical gotchas 11): Scoped checks; unavailable prerequisite is not a pass; docs/research fast-path CI has explicit gating rather than blanket no-check behavior.

## Limits

Read-only bounded comparison of named local guides, documentation maps, root ignore files, named contribution policies, and bounded manifest/ledger entry sections. No Git commands, history/diff/status scans, repository-wide discovery, research re-validation, or held/raw/private payload reads were performed. Local guides establish declared retention and workflow conventions; this probe does not verify which individual files are currently on remote main. No claim is made that every abandoned draft must be published, or that retaining research documents requires retaining every ancestor commit. Eleutheria explicitly prohibits rewriting shared history: the suggested separate publication snapshot must leave original branches untouched and must not rewrite a shared branch.

All requested exact Rhema locators were missing at `/Users/stevenvitali/Rhema/`: `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/README.md`, `docs/tickets/00_MANIFEST.md`, `docs/build/LEDGER.md`, `.gitignore`. Missing locators were reported to the coordinator before any possible discovery; no alternate path search was performed. This is a three-repository comparison with Rhema unavailable at the supplied path.

Coordinator subsequently confirmed the exact Rhema directory itself is absent.
