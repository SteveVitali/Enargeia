# ADMIN01B — Shared HTTP command, admission, recovery and closed-kind dispatcher

Spec: docs/tickets/116_ADMIN01B__shared-http-command-admission-recovery-and-closed-kind-dispatcher.md (incl. the 2026-11-17 root notes, B42/B43 routing and the 2026-11-27T19:05:24Z dispatch note)
Base: b6e6f326 (stevenvitali/enargeia-v09-admin01b local tip = ADMIN01A2 repair head e0826ce2 + dispatch record)
Branch: admin01b-work (worktree /Users/stevenvitali/Enargeia-wt/admin01b); coordinator pushes as stevenvitali/enargeia-v09-admin01b
Config: full implement-spec, autonomous, all rigor toggles on. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-11-27T19:16:51Z
Closed: (open)
ci: pending (coordinator records at push)

## Deferrals read

Full DEFERRALS.md read at entry. Rows routed here or touched: D-REPAIR01D-F039 (owner ADMIN01B),
D-ADMIN01A1-1 (B contributes the command/receipt surfaces; stays OPEN for OPS01/FUND06/OPS02/PROOF04),
D-AMEND01-2 (grants only for a table this ticket's runtime role reads or writes), D-FUND02-2 (triggered if
the TypeScript client computes `request_fingerprint`), D-FUND04-4 and D-FUND03-1 (consumers; unchanged),
LEDGER F-018 (no access to job/outbox/evaluation_unit/origin_reference/effect_witness_binding/
reconciliation_unit), F-045 (no local Docker).

## Requirements

Owned: REQ-P2-ADMIN-0003 (one shared transport), REQ-P2-ADMIN-0005 (explicit route successors),
REQ-P2-ADMIN-0016 (durable uncertainty interaction), REQ-P2-ADMIN-0017 (version impact review).
Sole operation handlers: e201_ops_1, e201_ops_2, e201_authoring_create, e201_authoring_read,
e201_precondition_read.

## Plan

(seeded at start; see Progress)
