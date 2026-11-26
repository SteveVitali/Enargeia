# Enargeia documentation

## Start here

The v0.9.1 build is in progress. For the code and how to work on it, read:

- [README](../README.md): what the engine is, setup and the `make` commands.
- [Architecture](engineering/architecture.md): where code lives, what each package owns and which
  way dependencies point (kept current by every change that moves code).
- [Conventions](engineering/conventions.md): naming, module, dependency, test and documentation
  rules, and which of them the gates check.

Build state is in [build/LEDGER.md](build/LEDGER.md) and the ticket chain in
[tickets/00_MANIFEST.md](tickets/00_MANIFEST.md); decisions are in [adr/](adr/README.md).

## Research and specification program (history)

The index below is the record of the completed research and specification program. It is kept as
history and is not a current entry point.

Start with [the meta-plan](1_meta_plan.md), then [the research ledger](research-ledger.md). The first specification scope will be selected after deep source and alternative-market research. Florida and Chicago remain provisional candidates.

| File | Use |
|---|---|
| [0 Commercial event factory strategy](0_commercial_event_factory_strategy.md) | Original user-supplied strategy; preserved unchanged. |
| [1 Research and design meta-plan](1_meta_plan.md) | Research scope, phases, founder checkpoints, evidence and readiness standards. |
| [Research ledger](research-ledger.md) | Sole work status, next-unit pointer, operator-question index and change log. |
| [Work unit contracts](planning/WORK_UNITS.md) | Readable generated contract for each pass. |
| [Resume instructions](planning/RESUME.md) | Continue in this or a fresh session using the local skills. |
| [Founder decisions](planning/DECISIONS.md) | Exact user instructions and their labeled interpretations. |
| [Outline trace](OUTLINE_TRACE.md) | Original obligations plus accepted A2 classification, evidence routes and downstream ownership. |
| [Research conventions](research/CONVENTIONS.md) | Evidence, note, acceptance, requirement and revision rules. |
| [Registers](planning/registers/README.md) | Evidence, findings, obligations, resource use and dispatch accounting. |
| [Latest completed pass](planning/digests/2026-10-15_C8-complete.md) | Accepted CA/WA contractor-source research with Q-9 depth deferral; next is C9 Texas UCC and comparator research. |
| [Current continuation](planning/digests/2026-10-15_C9-continuation.md) | Resume interrupted C9 in a fresh chat with a fresh independent reviewer; C8/Q9 remain accepted. |
| [Initial setup digest](planning/digests/2026-10-14_meta-plan-setup.md) | Historical planning baseline and orientation. |
| [Independent meta-plan review](planning/reviews/META_PLAN_REVIEW.md) | Original findings, repairs and latest recheck. |

`planning/units.json` owns work-contract metadata; regenerate WORK_UNITS.md after editing it. It does not own execution status. The final `2_canonical_design_spec.md` and `decomposition-prompt.md` will be created only after the required research, design, review and founder decisions. Build tickets and the software build ledger belong to a later session.

The program has 67 contracted units, including the A3-activated corporate-registry probe C13. Accepted A2 classification preserves 73 original obligation IDs and adds 479 children, with independently reviewed source locators, dispositions, evidence criteria and ownership. The inventory remains extensible. Unit completion, canonical coverage and empirical validation are separate states; consult the current ledger.

Run structural checks from `/Users/stevenvitali/Enargeia`:

```sh
python3 docs/planning/tools/plan.py check
bash ~/agent-skills/skills/build-memory/scripts/check-build-memory.sh . --planning docs/research-ledger.md
```

Both checks are necessary accounting checks. Substantive evidence and review remain required.

## Current decomposition handoff

The historical orientation above records earlier research stages. Research/specification
is complete: 82 accepted units and the C16 current-round exclusion at `a0256760`.
The separately authorized decomposition is tracked below; build execution has not begun.

| Entry | Mode | Purpose |
|---|---|---|
| [Completion digest](planning/digests/2026-11-12_program-completion.md) | frozen | Accepted research and canonical identities. |
| [Decomposition handoff](build/planning/2026-11-12_decomposition-handoff.md) | historical | New-phase scope, review, validation and remaining prerequisites. |
| [Tickets](tickets/00_MANIFEST.md) | historical | Plan and contracts; executed contracts freeze; DEFERRALS is append-only. |
| [Build memory](build/README.md) | historical | State-only ledger, planning evidence and later execution records. |
| [ADRs](adr/README.md) | generated index / append-only records | Future decisions; regenerate the index. |

Run validators only within the safe allowlisted boundary described in the decomposition
handoff. The earlier broad validation commands do not override held-file metadata stops.

## Current adopted engine and build plan — 2026-11-16T08:47:21Z

The initial product is a U.S.-only, NYC-first reusable discovery, semantic interpretation, canonicalization/resolution and linked knowledge engine with complete shared HTTP/admin tools. Earlier research-stage navigation above is historical.

- [Adopted canonical design v0.9.1](2_canonical_design_spec_v0.9.1.md): original v0.9 plus exact approved A3 fixture clarification.
- [Reviewed decomposition handoff](build/planning/v09/HANDOFF.md), [whole-run context decisions](build/planning/v09/CONTEXT.md), [full ticket chain](tickets/00_MANIFEST.md).
- [Current build state](build/LEDGER.md): NOT_STARTED, next SETUP; no implementation or source/external action authorized by decomposition.

The new planning records are frozen/historical once executed; state and owed ledgers remain append-only. All source, human, runtime, observation and future signature gates survive.
