# ADR-213: `Invocation.security`: the minted context on the shared command protocol, for per-act rechecks

- **Status:** Accepted
- **Date:** 2026-12-26
- **Ticket:** ADMIN02 (140)
- **Requirement ids:** REQ-P2-ADMIN-0015 (per-member authority), through ADR-212 §§3-4
- **Spec:** ADR-104 (the shared HTTP command protocol, ADMIN01B), amended here in two points. The protocol is
  otherwise unchanged. ADR-212 §3 is the bulk owner that needs it.

## Context

ADR-104 hands an owner's handler an `Invocation` that carries:

- the operation, the command identity and the phase;
- the principal, tenant, realm and purpose;
- the path parameters and the decoded context;
- the raw input;
- the checked `GrantScope` of the command's own operation;
- the time.

Two ADMIN02 owners need more than that one scope.

- The **bulk owner** (`e201_bulk_1/2`) dispatches each member to another operation's handler. It must re-derive
  that member's own current scope at the member's own act: its own purpose, its own permission and its original
  root. Reusing the bulk command's scope would union the members' authority under the bulk purpose, which G3 and
  E201-BULK forbid.
- The **access owner** (`e201_access_4`) must prove the issuer's own recent step-up. Only the minted context knows
  when the issuer last reauthenticated.

`submit` already holds the minted `SecurityContext` it authenticated the command with. The members' rechecks also
need the protocol's root check, which was the private `_require_budget_root`.

## Decision

1. **`Invocation` gains `security: SecurityContext | None`** (default `None`, excluded from `repr`). `submit` sets
   it to the exact minted context it authenticated and checked the command under. No other code sets it, except
   the bulk owner, which passes the same context on to each member's handler.
2. **Who may read it.** Two owners read it, and only for these purposes:
   - the bulk owner, to call `CommandService.scope_for(context, member_purpose, member_operation, now)` (the same
     current-scope path every read and command uses) and `control_generation`, and to pass it unchanged to the
     member's handler;
   - the access owner, to call `recent_reauthentication(context, now)` and build the server's step-up proof
     reference (`proof_ref`).

   Any other owner that reads it needs its own ADR. Nothing may build, replace or widen a context from it: a
   `dataclasses.replace`d context is unminted and every check refuses it (FUND03).
3. **Why it is safe.**
   - The context is the server's own minted value, never client input.
   - It carries identifiers and generations (principal, tenant, membership, credential ID, generations, role,
     scopes, timestamps), and no secret, token or password.
   - Every use re-derives authority through the existing current-scope path, so a revocation, an expired session,
     an advanced generation, an unavailable control witness or a changed policy epoch refuses there, exactly as
     it would for a fresh command.
   - A handler that gets `None` (a caller other than `submit`) refuses: `member_context_unavailable` 503 or
     `reauthentication_required` 403. It never assumes authority.
4. **`require_budget_root` is public** (was `_require_budget_root`) and exported from `engine.workbench.commands`,
   so each bulk member's original root is checked by the one protocol function. Its behaviour is unchanged:
   - `admitted` passes;
   - `exhausted` is 429 unless the member operation declared `accepts_exhausted_root`;
   - `absent` is 422;
   - anything else is 503.
5. `Guard` and `Scope` are exported too. The bulk owner builds each member's `CommandContext` from the plan's
   recorded root and the member's current epoch and control generation.

## Consequences

- Per-member authority is real: each member is authorized as if it were its own command, by the same function.
- ADR-104's `Invocation` contract has one more field. Existing handlers ignore it, and their tests are unchanged.
- An owner could in principle misuse the context. The rule in point 2 and review are the control; no type stops
  it.

## Alternatives considered

- **Pass only a `scope_for` callable.** This hides the context, but the access owner still needs the step-up
  time, and a closure over the context is the same capability with less clarity. Rejected.
- **Re-authenticate inside each member.** The owner has no credential to authenticate with, by design. Rejected.
- **Check members under the bulk scope.** This would union authority. Rejected.

## Revisit trigger

Reopen when any of these happens:

- a third owner needs the minted context;
- `SecurityContext` gains any secret-bearing field;
- the protocol gains a per-act authority primitive that would make this field unnecessary.
