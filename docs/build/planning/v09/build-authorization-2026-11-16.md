# Build authorization — 2026-11-16 (verbatim operator record)

Received in a Claude Code session on 2026-11-16; first clock read in that session 2026-11-16T17:02:28Z.
The operator's own message, followed by the resume prompt the operator pasted as their instruction.
Recorded verbatim; the recorder's readings live in `docs/build/LEDGER.md` GATE DECISIONS B1–B4.

## Operator's own words

> I want to begin the Enargeia build from scratch. Note that I want the bulk of this build to be done in Devin with their cheap SWE-2 High 256k context model (fine-tuned kimi k3, I believe from Cognition). But since it's a brand new repo, I want to do the first ticket or few with Claude Opus 5.5 1M on high effort to ensure we get the build and basic repo structure and stuff off to a good and robust start. Here is the initial resume prompt my other session gave me:

## Pasted resume prompt (operator-supplied instruction)

> Begin the Enargeia implementation drive using the installed orchestrate-build skill.
>
> AUTHORIZATION AND CHECKOUT
>
> I explicitly authorize SETUP and implementation of the accepted v0.9.1 build plan, including local development, isolated test environments, required verification, commits, branch pushes and stacked GitHub pull requests. This supersedes the earlier planning-only/no-implementation restrictions for this new phase.
>
> PR #2 is merged:
> https://github.com/SteveVitali/Enargeia/pull/2
>
> Expected main commit:
> 8dc9d694e060a2031e3e330ce6895392a10b14c8
>
> Use this clean checkout as the source repository for this build:
> /var/folders/0r/9hmb0nh57nv2tqxgh71hd92m0000gn/T/Enargeia-main-handoff-dd3i0l13/main-ready
>
> The recovery pointer is /tmp/enargeia-main-handoff-current.json. If the clean checkout has disappeared, clone https://github.com/SteveVitali/Enargeia.git into a new, unused directory. Do not reset, clean, switch, broadly scan or modify the original /Users/stevenvitali/Enargeia checkout; its historical local state was deliberately preserved. Do not use /Users/stevenvitali/CommercialEventsGraph.
>
> Verify the remote, checkout and origin/main. If main has advanced beyond the expected commit, reconcile the actual changes against the accepted handoff before selecting and recording the build base. Do not silently use stale or changed authority.
>
> At SETUP, create a new dedicated build worktree and branch from the verified main base. Record the actual paths and this authorization in build-local recovery records. This explicitly authorizes using the new checkout/worktree despite historical documents naming the original canonical checkout.
>
> RECOVERY AND AUTHORITY
>
> Before repository discovery, read AGENTS.md and follow its current recovery instructions using exact named paths. Then recover:
> - docs/planning/RESUME.md
> - docs/build/planning/v09/HANDOFF.md
> - docs/build/planning/v09/state.json
> - docs/build/planning/v09/worker-context.md
> - docs/build/planning/v09/CONTEXT.md
> - docs/tickets/DEFERRALS.md
> - docs/tickets/00_MANIFEST.md
> - The current bounded state of docs/build/LEDGER.md
>
> Verify the exact canonical specification and packet identities recorded in the handoff:
> - docs/2_canonical_design_spec_v0.9.1.md
> - docs/design/engine-phase2/packet-index-v0.9.1-canonical.json
>
> The accepted plan contains 99 engineering tickets and 133 total chain rows. The old 34-ticket plan is inactive history. Research, design adoption, the approved A3 clarification and decomposition review are complete. Reuse accepted assurance where unchanged; do not restart research, resynthesize the specification or redecompose the whole plan.
>
> EXECUTION
>
> Read and apply:
> /Users/stevenvitali/agent-skills/skills/orchestrate-build/SKILL.md
>
> Use:
> - ledger: docs/build/LEDGER.md
> - dispatch: subagent
> - autonomy: auto
> - parallel: false
> - mergePolicy: OPERATOR
>
> Begin at SETUP if the verified ledger still says NOT_STARTED/SETUP. If a build has already begun, recover its actual worktree and chain state rather than starting another build.
>
> One coordinator owns sequencing and shared state. Dispatch each engineering ticket to a genuinely fresh worker context for the complete installed implement-spec workflow, including required planning, implementation, testing, self-review, independent review, corrections, PR/CI checks and durable closeout. Coordinate prescribed worker record updates without concurrent conflicting writes. Do not implement successive tickets in one accumulating worker context.
>
> Use GPT-6 Astra High for substantive coordination and independent review. Follow the repository’s implementation allocation recommendation: GPT-6.1 Sol Medium for routine well-specified work, High where warranted. Use Astra Extra High only for a specific consequential unresolved issue with a recorded reason. Do not use Ultra routinely. Record actual available models, effort and harness honestly; do not assume a model switch occurred.
>
> Preserve the reviewed fresh, noncompacted 256k sizing contract. Before each dispatch, assess the actual complete-run budget, including instructions, skills, mandatory sources, code, tools, tests, review, repairs and closeout. Reviewed estimates are not measured runtime guarantees. If growth makes a ticket unsafe, use a bounded, independently reviewed scoped extension before execution; never solve overflow by omitting obligations or relying on compaction.
>
> BOUNDARIES AND GATES
>
> Establish and record the authorized isolated read/validation boundary before scanners, validators, CI or history checks. Preserve all held-data and metadata restrictions.
>
> This authorizes code and isolated testing, not source acquisition, held-data access, permission renewal, new paid services/model calls, deployment, product publication, production mutations or external messaging beyond the authorized GitHub PR workflow.
>
> Keep mergePolicy OPERATOR: do not automatically merge implementation PRs. The earlier merge approval applied to the documentary PR.
>
> Schedule HUMAN markers at their exact triggers and preserve every withheld claim and required deferral. Continue independent code work only where the contracts explicitly permit it. Never infer human appointments, source authority, truth labels, budgets, observations or acceptance from this build authorization. Present concrete readouts when actual decisions are needed; do not ask for generic permission to start already-authorized work.
>
> Preserve every requirement, acceptance layer, source restriction, deferred duty, OBS/RC obligation and exclusion. Synthetic success cannot substitute for real-source, runtime, human, commercial or production evidence.
>
> COMPLETION AND CONTINUITY
>
> Run the prescribed validators and check current pushed-head CI plus every open stack ancestor at each required boundary. Distinguish locally passing checks from absent hosted CI; do not claim hosted success where no checks exist.
>
> Keep build memory current, append-only history intact, and actual dates clock-derived. Every worker must read the full current DEFERRALS as required by this repository.
>
> Execute the complete mandatory tail:
> CAP.1 → CAP.2 → CAP.3 → GATE-ACCEPT → REC.1 → REC.2 → REC.3 → DOC.1 → DOC.2
>
> Preserve its current-state evidence duties. Never mark the build complete merely because engineering tickets are finished.
>
> Proceed autonomously through ready work. Give meaningful progress updates and intervene when work stalls without resolving a concrete duty. At a genuine gate or blocker, save an exact recovery digest and present the evidence, remaining obligation and specific decision needed. Avoid redundant audits and process-only work.
>
> Start recovery and SETUP now.

## Later operator answers in the same session

- Hosted CI: "Add CI in FUND01.1 (Recommended)"
- Opus scope: "FUND01.1 + FUND01.2 (Recommended)"
