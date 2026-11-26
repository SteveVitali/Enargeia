# ADR-071 — Recheck fixes: the synthetic exception's names, a Django-free identity store, stronger landing gates and the CODEORG10 split

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG01 (115c), fixes after the independent recheck of the corrective contracts; amends ADR-070 (and through it ADR-069)
- **Requirement ids:** B45; CODEORG01 AC3, AC4, AC5 (no canonical REQ id changes owner)
- **Spec:** docs/build/planning/v09/code-organization/directive.md §2, §3, §6, §7; ADR-069; ADR-070
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The independent recheck admitted the eighteen corrective contracts with minor fixes. ADR-070 is
pushed, so four of those fixes need a new record:

1. ADR-070 §1 lets the DATA03B A3 adapter import exactly four names from `engine.synthetic.corpus`,
   among them `HistoricalScopeUnavailable`. That exception is raised only by
   `resolve_historical_scope_vector` (`engine/data/data00f1/a3.py:369-385` at `df428f29`), which is
   not one of the four names. The approved A3 clarification (`A3-OLD-SCOPE-AS-CURRENT`,
   `docs/build/planning/v09/packets/DATA03B/A3-approved-clarification.md:22`) owes, at DATA03B's
   trusted adapter boundary, that "asking to resolve its old history yields unavailable for the
   missing exact body". So the exception was allowed and its only source was not.
2. `check_review.py landed` could pass vacuously or nearly so. CODEORG03B's only rows deleted
   `tests/engine/codec/*` paths that exist only after CODEORG03A, so `landed --ticket CODEORG03B`
   passed on the unchanged tree. CODEORG05B, CODEORG11A, CODEORG11B and CODEORG12B had rows that a
   real landing would satisfy with little or no change. `retained_references` matched by directory
   prefix and ignored their `ticket` field. The checker's docstring and the migration plan said the
   simulation proves `landed` "able to pass and able to fail" without stating its textual limit.
3. CODEORG10 measured about 265k tokens, over the window it was planned for. Its sources are
   ≈ 225 KB, not the 150 KB it was costed at. The fixed-reading model also under-counted the
   implement-spec skill: it is 38.7 KB, not ≈ 25 KB.
4. CODEORG07's `engine/security/identity/__init__.py` re-exported `IdentityAuthority` eagerly.
   That class imports `engine.security.passwords`, which imports Django. ADR-070 §4 puts ADMIN02's
   PostgreSQL identity store in `engine/database/`, implementing `engine.security.identity.store`.
   Importing that interface would therefore have loaded Django in the database layer, against
   ADR-070 §3 and conventions rule 11.

## Decision

1. **The exception allows five names.** The fixed A3 fixture adapter that DATA03B creates may import
   exactly `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`,
   `resolve_historical_scope_vector` and `HistoricalScopeUnavailable` from
   `engine.synthetic.corpus`, and nothing else from `engine.synthetic`. The added function is the
   existing A3 resolver for the historical request owed by `A3-OLD-SCOPE-AS-CURRENT`. It returns
   nothing and always raises, and it refuses a corpus that did not pass, so no fixture data crosses
   the boundary through it. Dropping the exception name instead would leave the adapter unable to
   answer that request, or force it to write a second resolver, which conventions rule 14 forbids.
   The rest of ADR-070 §1 stands: one importer, recorded by DATA03B in `module-map.json`
   `import_exceptions` and in the dependency-rules test's exception table. CODEORG02 pins the exact
   names in that test. Its seeded controls fail on a second importer and on an extra name.
2. **Every `landed` check fails on the reviewed tree and observes removals.**
   - For delete, move and merge rows, `landed` also checks the path's names before earlier tickets
     moved it. A file a row deletes must be gone under its reviewed name too.
   - A new `absent` row kind names a regular expression that no scanned file under `scope` may
     contain after the ticket. Each row has an `ideal` text that the simulation writes over every
     match. That text is a model, not required code.
   - `check_review.py map` now also fails if a ticket's `landed` check passes on the reviewed tree,
     or if a retained reference names a file its ticket's ideal landing does not leave.
   - `retained_references` are exact `(file, literal)` pairs and apply only to their own ticket.
   - The thin tickets gain rows a real landing must change. CODEORG03B and CODEORG11A create their
     behaviour-named files. CODEORG11B creates its behaviour-named files on top of its deletes.
     CODEORG12B deletes `test_mount.py` and `test_reader.py` and forbids test-to-test imports in
     the workbench tests. CODEORG05B forbids the duplicated `Seed` builders, the private harness
     attributes and `SET ROLE` on shared connections. CODEORG11A forbids `signal.SIGALRM`.
     CODEORG07 forbids test-to-test imports in the security tests. CODEORG04 creates
     `tests/engine/database/test_installation_evidence.py`, the ADR-069 §5 refusal test.
   - The simulation's evidence is limited. It is textual and shows only that each ticket's
     `landed` check can pass on an *ideal* landing. It also shows that the check fails on the
     reviewed tree, before the ticket, and with any one change row left unlanded. It does not
     prove that a real landing is complete. Behaviour, test intent and unnamed code stay with each
     ticket's acceptance criteria, suites and review.
3. **CODEORG10 is split into CODEORG10A and CODEORG10B at its named seam.**
   - CODEORG10A covers the review journey and the contract cases and removes `engine/semantics`.
     It creates the `engine/synthetic` and `engine/synthetic/contract_cases` package roots, which
     no row had created before.
   - CODEORG10B covers the corpus and the generation inputs and removes `engine/data`.
   - The fixed reading is re-measured for every contract at 285 KB (it was modelled at 250 KB). It
     now counts the 38.7 KB implement-spec skill, the grown guides and this ADR. Every estimate is
     recomputed: CODEORG10A ≈ 215k and CODEORG10B ≈ 198k. Six unsplit tickets now sit at the
     ≈ 250k limit: CODEORG04 ≈ 252k, CODEORG09 ≈ 251k, CODEORG05A ≈ 250k, CODEORG06 ≈ 248k,
     CODEORG05B ≈ 247k and CODEORG11A ≈ 246k, with CODEORG07 ≈ 247k beside them. Their contracts
     say so. Each is admitted or split by the coordinator's measured preflight, with no seam
     pre-decided here except CODEORG07's.
   - The chain is CODEORG02, 03A, 03B, 04, 05A, 05B, 06, 07, 08, 09, 10A, 10B, 11A, 11B, 12A, 12B,
     13A, 13B, 14, then ADMIN01A2: nineteen corrective tickets.
4. **The identity store interface loads without Django.**
   - `engine/security/identity/__init__.py` imports nothing that imports
     `engine.security.passwords`. It declares `__all__` and resolves its public names lazily
     through a module-level `__getattr__` (PEP 562), as `engine/security/__init__.py` does.
   - The façade `IdentityAuthority` is defined in `engine/security/identity/authority.py`, composed
     from the flow modules.
   - `engine/security/identity/store.py` holds the store interface and the in-process store. It
     imports neither the flow modules nor `passwords` nor `middleware`. Password hashing stays in
     the flows, and the store keeps hashes as values.
   - So `import engine.security.identity.store` does not load Django, and neither will ADMIN02's
     database store. CODEORG07 extends CODEORG06's child-process test to import
     `engine.security.identity.store` and assert `"django" not in sys.modules`.
   - The public import path `engine.security.IdentityAuthority` is unchanged.

## Consequences

- DATA03B can satisfy `A3-OLD-SCOPE-AS-CURRENT` through the one existing resolver, and the
  exception table still names one importer and a closed set of names.
- Every corrective ticket's `landed` check fails on today's tree. A thin ticket can no longer close
  without changing the files its rows name. The documents now state what the simulation does not
  prove.
- There are nineteen corrective tickets instead of eighteen, and every estimate is recomputed from
  measured fixed reading. Seven tickets are at the ≈ 250k limit and depend on the measured
  preflight.
- ADMIN02 can implement the store in `engine/database/` without pulling Django below the workbench.

## Alternatives considered

- **Drop `HistoricalScopeUnavailable` from the allowed names.** Rejected: the adapter would then
  have no sanctioned way to answer the historical request owed by `A3-OLD-SCOPE-AS-CURRENT`.
- **Place the store interface outside the identity package** (`engine/security/identity_store.py`).
  This works too, but it splits one responsibility across two places. The lazy package root
  matches ADR-070 §3. Rejected for consistency.
- **Make `landed` require every earlier ticket's rows.** This is stronger, but a ticket could then
  fail on an earlier ticket's unrelated drift. Checking the earlier *names* of this ticket's own
  paths gives the same refusal on today's tree without coupling the tickets.
- **Keep CODEORG10 whole and rely on the preflight.** Rejected: it is measured over the window now.

## Revisit trigger

DATA03B chooses the structural-input alternative of ADR-070 (then the exception row is removed); a
second raiser of `HistoricalScopeUnavailable` appears; ADMIN02 places the store elsewhere; an
`absent` pattern matches code a ticket must keep; or a preflight measures any corrective ticket over
its admitted window.
