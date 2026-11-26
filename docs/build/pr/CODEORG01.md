## CODEORG01 — code organization, readability and engineering-quality review (B45)

Spec: `docs/tickets/115c_CODEORG01__code-organization-readability-and-engineering-quality-review.md`.
Requirement ids stamped: **B45**, local **AC1–AC6**. No canonical REQ id changes owner.
Base: `stevenvitali/enargeia-v09-repair01d` (PR #37, ready, unmerged). No runtime package change:
`git diff df428f29 -- engine tests tools frontend Makefile pyproject.toml .github` is empty.

### Summary

A strict review of the whole tracked engineering surface, with one target layout and the
conventions for it, an exact current-to-target map, and an admitted chain of 19 corrective
tickets that land every accepted major finding before ADMIN01A2. Production packages named after
tickets (`engine/foundation/fund0x`, `data00j0/f0/f1`, `sem00f`, `admin01a1`) move to packages named
by responsibility: `engine.codec`, `control`, `checkout`, `database` (`core_contract`, `storage`,
`isolation`, `row_security`), `security`, `use_policy`, `schemas` (JSON Schema only), `synthetic`,
`workbench`.

### What changed

- `docs/engineering/`: `code-organization-review.md`, `architecture.md`, `conventions.md`,
  `migration-plan.md`; `review/` holds the commit-bound inventory, the findings register (107
  findings), `module-map.json`, the measured support modes, `check_review.py` (inventory, map,
  landed, discover) and its removal-sensitive self-test.
- ADR-069 (layout, dependency rules, `artifact_path` re-pin, lock-key preimage, no aliases),
  ADR-070–072 (review repairs: the single DATA03B synthetic import exception and its five names,
  "schema" = JSON Schema only, landing checks that fail on today's tree, `present`/`absent` rows).
- 19 corrective contracts `docs/tickets/115f…115r` (CODEORG02, 03A/B, 04, 05A/B, 06, 07, 08, 09,
  10A/B, 11A/B, 12A/B, 13A/B, 14), installed contiguously 115a→115d→115c→115f…115r→115b→116, with
  admission notes; plan extension and dated notes in 115b, AGENTS.md, worker-context and DEFERRALS.
- README links the guides. DEFERRALS: D-CODEORG01-2 and -3 opened; D-CODEORG01-1 closed.

### Acceptance criteria → evidence

| AC | Verdict | Evidence |
|---|---|---|
| AC1 coverage | met (engineered) | `check_review.py inventory` PASS over all 4,421 tracked paths (294 explicit entries plus 19 groups); omission controls for an engineering tool, an outside-root runtime resource, live tool and guide; union of four slice reports and integration reads, checked by the grouped reviewer |
| AC2 findings | met (engineered) | `review/findings.json`: 107 findings with evidence, consequence, severity, disposition, landing and validation; every ticket-coded package has a semantic target, kept contract-ID names justified and challenged |
| AC3 target | met (engineered) | `module-map.json` and `check_review.py map` PASS; dependency rules with no cycle; navigation exercises in architecture.md; ADR-069–072 |
| AC4 corrections | met (engineered) | 19 contracts, grouped Phase-4 review, repair, two rechecks (ADMIT), coordinator admission; `landed` fails for every ticket on today's tree; every accepted major finding has a landing before 115b |
| AC5 standard | met (engineered) | guides linked from README, ADR-069–072, dated AGENTS/worker-context/115b notes, independently reviewed |
| AC6 phase gate | met (engineered) | implement-spec with self-review and gap analysis; grouped independent review → repair → recheck → fixes → focused recheck → coordinator-verified fixes; full suites unchanged (2556 pytest incl. PostgreSQL, 108 node, 31 Chromium, teardown) on unchanged product code; ci: pass #38@4967c31 (check 45768440614) |

### Verification

Local (worktree `codeorg01`, unchanged product code): `make lint`, `make test` (2556 pytest
incl. PostgreSQL via Docker, 108/108 node unit, 31 Playwright), `make test-pg-teardown`; wheel built
and probed outside the checkout; build-memory validator tree and history; original-checkout
editable import resolves to `/Users/stevenvitali/Enargeia/engine/__init__.py`. Review checks
re-run at the close head (see the run ledger). Hosted: ci: pass #38@4967c31 (check 45768440614).

### Not claimed

Nothing has moved yet: every layout change is the corrective tickets' to implement. Naming
quality is reviewed judgment, not machine-proved. Unverified legs stay with their DEFERRALS owners.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
