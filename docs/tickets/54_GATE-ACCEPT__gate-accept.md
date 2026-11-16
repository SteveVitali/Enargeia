<!--
  Template: tail marker GATE-ACCEPT. Filled by: decompose-spec at seed/extend (in every tail,
  minimal included). This is a GATE marker, NOT an implement-spec input — orchestrate-build
  executes it, never guessed past. Placeholders filled on instantiation.
-->
# GATE-ACCEPT — GATE-ACCEPT

> **Milestone gate — NOT an `implement-spec` input.** The chain STOPS here after CAP.3 until
> the operator dispositions the list for signature. Never guessed past. An operator or
> authorized human record supplies the decision; an agent must not sign or assume silence is
> approval.

- **Kind:** gate · **Phase:** capstone
- **Depends on:** CAP.3
- **Blocks:** `projectStatus: DONE` (BM-TAIL-03), the docs row(s), and REC.1–REC.3 (full tail) that assume signed deviations.

## Criterion (verbatim)
The operator has reviewed the list for signature in `docs/build/CAPSTONE_CLOSURE.md` (from
CAP.3) — (a) accepted deviations, (b) scoped-out owed legs, (c) waivers requested — and signed
each row as accepted, or sent a row back to closure. A build of 34 tickets against
`docs/2_canonical_design_spec.md` is not DONE while any proposed row is unsigned. A scoped acceptance authorizes
action; it never raises a verdict (`accepted_scope` set ⇒ verdict ≤ MET-ENGINEERED).

## Readout
`docs/build/readouts/GATE-ACCEPT.md`, from `templates/READOUT.md` — append-only: the list
presented (agent-drafted, with its sha256), the two sums and the highest layer reached, the
operator's per-row disposition (ACCEPTED / SEND-BACK + what would accept it) in their own words,
`Status:` PASSED | NOT-PASSABLE | SKIPPED-BY-OPERATOR, and the Signature block appended at
signing. `orchestrate-build` records the operator's words verbatim in `LEDGER.md § GATE
DECISIONS` and commits on the chain tip; it never signs, ticks or attests for the operator.

## Pre-registered thresholds
Every row in the CAP.3 list for signature is signed (accepted) or returned to closure; no
proposed row is left unsigned; every waiver names an ADR quoting the operator.

## Deferrals rule
This gate refuses to pass while any `OPEN` row in `docs/tickets/DEFERRALS.md` scoped to the
capstone phase remains (`DEFERRALS.md` rule 4).

## Disposition
Recorded only from the operator's own words (READOUT shape + GATE DECISIONS `kind: decision`).
- [ ] *(live-read)* The readout cites the live state it describes: the CI read of every open PR
      in the stack (`ci-boundary.sh --stack --no-wait` output with its `read_at` — BM-CI-01); where the build has a production surface, a probe-run record (id,
      `date -u`, result, sha256) no older than 24 h at the commit. A statement about production
      state with no such citation is removed, not written.

## Project-specific bounded coverage and authority
All112 requirements,552 OL objects,6 AC-A2 duties,9 current OBS and RC1–4 remain at exact indexed originals in `docs/build/planning/requirement-routing.json` and `obligation-routing.json`; these indices are locator/conservation data, never substitute proof. Source/held metadata restrictions remain in force. No repository-wide git/status/file traversal, historical capture replay, external source/provider/customer act or production mutation is authorized by a tail contract.

Every original required layer remains separate. Apply engineering-closed versus requirement-satisfied sums. Future study/payment/renewal/public/launch/expansion gates may remain owned RETURN PASS/D-rows; they are not prerequisite success for an initial safe study or for honestly scoped engineering closeout. Q5/O6 are already accepted and not rerun.

BM-TAIL-04 remains binding: read every actual open stack PR's current CI; if a production surface actually exists and is described, cite an authorized probe id/date/result/SHA no older than24h at commit. If no permitted current probe exists, remove unsupported production claims and retain gate pending; do not invent absent production, infer CI success, or access a held source to satisfy a generic live-read clause.
