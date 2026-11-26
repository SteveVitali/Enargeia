# CODEORG01 slice audit — common brief

You are one of four fresh, read-only slice auditors for ticket CODEORG01 (115c) of the Enargeia v0.9.1 build.
The operator's words (B45, verbatim): "I've been reviewing the Enargeia codebase so far, and I'm a bit concerned
by the codebase file/directory organization, in particular the cryptic naming of the directories, for example the
subdirectories of engine/foundation but also many others. These are not human-readable or in accordance with the
standards of a serious technology company with high standards for the beauty/elegance of their codebases. I want
you to insert a ticket to come directly after whatever ticket is currently in progress to do a strict codebase
review, specifically focusing on the elegance of the code organization, with the aim of bringing the Enargeia
codebase up to par with leading engineering orgs in terms of readability, code style, and all the rest".

Your slice report is evidence for ONE later integration worker, who alone decides the single target layout,
conventions and corrective tickets. Do not design a competing whole architecture; do give concrete, evidence-backed
findings and naming observations for your slice.

## Rules
- Read-only. Review commit ffbaf5a6 in the shared detached worktree `/Users/stevenvitali/Enargeia-wt/codeorg-base`
  (do not modify it, do not run git commands that change it). Do not edit /Users/stevenvitali/Enargeia. No commits,
  pushes, PRs. You may run read-only analysis (grep, python -c AST/import-graph scripts in a scratch dir under
  /Users/stevenvitali/Enargeia-wt/codeorg-audit/scratch-<slice>/, deleted at the end). No test runs are required.
- Never read docs/research/C11_artifacts/**/private/ or docs/research/D2_artifacts/private/.
- Write exactly one report: `/Users/stevenvitali/Enargeia-wt/codeorg-audit/<slice>.md` (Markdown; concise; no pasted
  source beyond short quoted lines).
- Stop and hand back before your context fills; never compact. If your slice cannot be read in full within your
  context, cover what you can in full, list exactly what you did not read, and hand back — never skim and claim coverage.

## Read first
`/Users/stevenvitali/Enargeia-wt/codeorg-base/AGENTS.md` (engineering commands and the current owner map — note it
describes many packages by ticket ID), `docs/build/planning/v09/code-organization/directive.md` (the review
dimensions), `docs/tickets/115c_CODEORG01__code-organization-readability-and-engineering-quality-review.md`
(deliverables/ACs). ADRs under docs/adr/ explain intent when you need it (read only the ones relevant to your slice).

## Read in full
Every handwritten file in your slice (listed in your prompt). Pinned/generated resources (byte-pinned SQL, pinned JSON
contract/fixture bytes, generated wire bindings): classify them and check their loaders/generators/pins, but do not
review their business content for style.

## Report format
1. **Coverage table** — every tracked file in your slice: path · classification (handwritten production / handwritten
   test / test support-fixture / tool / config / generated / pinned resource / other) · read in full? (yes / excluded:
   reason) · bytes.
2. **Responsibility map** — per package/module: what it actually owns in domain terms (one or two lines), its public
   symbols that other packages import (with the importing packages), its imports from other engine packages, dynamic
   imports / resource reads / repository-relative paths, and whether it works from an installed wheel or only from the
   checkout. This is what lets the integrator build an exact old→new map without rereading your files.
3. **Naming** — for each ticket-coded name in your slice (directories, modules, public symbols, test files, fixture
   names): the real responsibility and 1–3 candidate domain names, with a short rationale. Note any legitimate domain
   term that only looks cryptic.
4. **Findings register** — id `<SLICE>-NN`; severity (major = materially harms navigation/maintainability/correctness of
   change, or blocks the semantic layout; minor = local quality); dimension (naming, cohesion, depth, dependency
   direction/cycles, API boundary, sole-owner reuse/duplication, domain vs transport/storage separation, mutable
   state/side effects, error handling, types, large mixed-responsibility files, frontend structure, test
   readability/isolation, tooling consistency, documentation); exact path:line evidence; concrete maintainability
   consequence; proposed correction direction; consumers affected; observation vs judgment clearly marked. No
   abstract scores, no "looks clean" without evidence, no file-size quotas as findings by themselves.
5. **Navigation exercises relevant to your slice** — e.g. "where is session revocation", "where is the digest
   profile for X", "where is schema validation", "where is the fixture factory", "where is the workbench transport",
   "find the matching test": current path, how long/what knowledge it takes today.
6. **Invariants a move must preserve** — byte pins and their verification code, sole owners and identity-sensitive
   objects (caches, sentinels, seal authorities, classes compared by identity), dynamic import strings, resource paths,
   generator outputs, CI/Makefile/test discovery hooks.
7. **What you could not verify / did not read**.

Hand back (≤ 25 lines): the report path, file counts read/excluded, number of major/minor findings, the top 5
findings in one line each, and anything unread.
