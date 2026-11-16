## FUND04 — Exact intended-use authority and policy evaluation

This PR implements `docs/tickets/110_FUND04__exact-intended-use-authority-and-policy-evaluation.md`
(packet `docs/build/planning/v09/packets/FUND04/`). It stacks on #7 (FUND03).

**Requirement ids:** REQ-POL-0001, REQ-POL-0003, REQ-POL-0004, REQ-POL-0009 (FUND04 is the sole owner).

### Summary
`engine/foundation/fund04/` is the sole F1 UseEvaluation evaluator and the F6 all-input policy
composition. It is a library with tests only:
- no route, writer, job, message or provider is mounted;
- with FUND03's shipped witness `UNAVAILABLE_UNTIL_OPS01`, every evaluation is the exact F3
  `PolicyGateFailure`.

The modules:
- **`schemas`**
  - Lossless extraction of the F1/F2/F3/F6 P01 contract selectors. Each source's SHA-256 equals
    the J1 `schema_catalog` digest, and this is checked against both the SQL and a live PG18
    database.
  - A closed validator that refuses any keyword it does not implement. Numbers are exact; bool is
    never an integer; `-00:00` is rejected.
- **`records`**: typed F1 views, parsed only after validation. They enforce the F1 invariants
  (exactly 13 dimensions, an affirmative basis for every allowed dimension, KnownValue ownership,
  clock order) and are deeply read-only.
- **`registry`**: the append-only versioned `PolicyRegistry`.
  - Appointments are supplied, never inferred; the default registry records nothing.
  - Supersession is single-line and decisions are prospective. Every write advances the epoch,
    and a refused write leaves no state.
  - Lifecycle authority follows F1 §5: independent reviewer for qualification, an effective
    decision for activation, appointment-only transitions except quarantine.
  - Delegations are versioned, carry a rationale and an expiry, and cannot be re-delegated; the
    operator and reviewer roles cannot be delegated.
  - An agent cannot admit or promote a source it proposed.
  - Holds include protected holds that cannot be released.
  - Customer entitlements are refused when broader than upstream decisions.
- **`rules` / `entitlement`**: exact tuple matching with no wildcards, mandatory dimensions per
  act, U01-U06 guards, prohibitions and `blocked_act`, and the upstream-bounded entitlement
  comparison.
- **`evaluate`**
  - `evaluate_use` returns a sealed real `permit|deny|needs_review` evaluation or the exact F3
    failure.
  - Every contributing input is checked, whatever its dependency role.
  - Pre-sharing minimization covers excluded, internal-only, personal (needs contact permission),
    tenant-private, first-party-service and excluded-purpose fields.
  - Composition is deny > needs_review > permit, and the evaluation is valid only until the
    earliest contributing boundary.
  - `gate` reads the current epoch and witness itself and returns an F2 `PolicyBinding` or the F3
    failure.
  - `release_policy` adapts the result for FUND03 `ReleaseRequest.current_policy`.
  - It also provides the unversioned identity helpers (FUND02 `NativeRef`, F6 `ArtifactRef`,
    J1 storage key).

### Design decisions
ADR-009 (evaluator, registry and composition), amended by ADR-010 and ADR-011 (the independent
review's corrections). The declared readings are explicit and await operator confirmation in
D-FUND04-5: the act→mandatory-dimension map, U-guards, purpose classes, lifecycle-stage gating,
role and delegation rules, and correction notices evaluated over their own envelope.

### Verification
(see the run ledger `docs/build/runs/FUND04.md#evidence-log` for the exact commands and counts)
- `make lint` is clean (ruff check, format, mypy --strict).
- `make test` passes on PostgreSQL 18.6 (postgis/postgis:18-3.6 pinned digest).
- An independent fresh-context security review (Claude Opus 5.5, high effort) took three rounds:
  - round 1: 6 major and 10 minor/nit findings;
  - round 2: 1 new major, 4 new minor/nit, 2 partial fixes;
  - round 3: no regressions, 2 nits.

  All were fixed with regression tests (ADR-010, ADR-011, ADR-012).

### Acceptance criteria → evidence
| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 all inputs, no whitelist, unrelated unknown does not block | engineered+fixture | fixture-verified | met | `test_evaluate.py` composition/dimension tests |
| AC2 absent authority → F3 failure; F1 unversioned id; F2 binding | engineered+fixture | fixture-verified | met | `test_evaluate.py` deny-by-default, `test_gate.py`, `test_storage_seam_pg.py` |
| AC3 versioned delegation/rationale/expiry/history; no renewal; collectors cannot widen | engineered+fixture | fixture-verified | met | `test_registry.py` |
| AC4 minimization; U01-U06/holds; Toronto history not permission | engineered+fixture | fixture-verified | met | `test_evaluate.py`, `test_schemas.py` |
| AC-DISABLED | fixture | fixture-verified | met | library only; shipped witness denies |
| AC-LAYERS | agentic | agentic | met | D-FUND04-1..5 |
| staging/live/human layers of REQ-POL-0001/0003/0004/0009 | staging/live/human | — | met-engineered(D-FUND04-1, D-FUND04-3) | owed at H101/H102 and mounts |

### Deferrals
D-FUND04-1 to D-FUND04-5 are opened and none are closed. D-FUND01.1-2 stays OPEN: `date -u` is
still 2026-11-16 (F-005).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
