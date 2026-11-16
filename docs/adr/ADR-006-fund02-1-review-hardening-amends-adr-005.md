# ADR-006: FUND02.1 review hardening (amends ADR-005's verification and two of its statements)

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND02.1
- **Requirement ids:** none (contributor only)
- **Spec:** ticket 107 AC1, AC2; ADR-005

## Context
The independent review of FUND02.1 showed that ADR-005's verification proved less than ADR-005
claimed:
- it checked one owner but not that owner's attributes or role membership. A role granted
  membership in the owner, or the owner made BYPASSRLS, still verified complete, although
  `engine_p2` has no RLS and every member would read and write it;
- the definition snapshot (FUND01.2's queries) does not deparse rewrite rules, non-default column
  collations or storage, relation options, persistence, replica identity or extended statistics,
  so `DO INSTEAD NOTHING` rules or a nondeterministic collation went unnoticed;
- the preflight's scan for stray objects covered relations, functions, types, schemas, extensions
  and event triggers, but not operators, collations, casts, conversions, operator classes and
  families, text-search objects or statistics. ADR-005's "built-ins always win" was overstated:
  an exact-match `public` operator on a J1 domain type can be chosen ahead of `pg_catalog`'s.

ADR-005 also marked as decided two things that need the operator: installing the uncompilable
`check_page_tokens` body (D-FUND02.1-2), and ADR-003's transactional reading of "rollback".
ADR-005 cannot be edited once committed, so this ADR records the amendments.

## Decision
- Preflight refuses an owner role that has members. Verification requires the single owner of the
  J1 and storage objects to be NOSUPERUSER NOBYPASSRLS with no members.
- Verification reports any rewrite rule (other than view `_RETURN`), relation options, non-permanent
  persistence, non-default replica identity, column collation or storage different from the
  column type's default, or extended statistics on any J1 or storage relation. Neither SQL
  artifact declares any of these, so the pinned digests are unchanged.
- The preflight's stray-object scan also covers operators, collations, conversions, operator
  classes and families, the four text-search catalogs, extended statistics and user casts (an
  extension's members are still allowed).
- Evidence records the J1 definition digest measured before any SQL ran (not a constant), and
  `verify_installation_evidence` also checks the PostgreSQL major, the PostGIS minor and the
  migration lock key. `dry_run` takes the migration lock before its post-rollback checks.
- **Corrected wording of ADR-005.** "Built-ins win" holds only for names absent from `public`. The
  protection is the refusal of every non-extension object in `public` plus the pinned digests.
  Status: the deferred-body handling (D-FUND02.1-2) and the "rollback" reading inherited from
  ADR-003 both stay **pending operator confirmation**. The code installs exact bytes and fails
  closed, but neither is an operator decision until the operator says so.

## Consequences
More drift is detected, at the cost of a few catalog queries. Preflight now catches more of the
ways a dirty target can hide an object. An owner granted to a runtime role is now a verification
failure, matching AC2. Drift classes still outside every check, such as comments on columns or a
changed `pg_proc` attribute that does not alter `pg_get_functiondef`, stay unverified.
FUND01.2's own verifier keeps its narrower coverage. FUND03 decides runtime roles.

## Alternatives considered
- **Extend FUND01.2's `_DEFINITION_QUERIES`**: it covers J1 too, but risks changing FUND01.2's pinned
  digest and its landed behaviour. The separate "must be absent" check covers both schema sets
  without re-pinning anything.
- **Leave the gaps to a deferral**: the fixes are small, local and testable now.

## Revisit trigger
A canonical artifact starts declaring one of these properties; FUND03 introduces runtime roles
that must be members of a group role; the operator rules on D-FUND02.1-2 or on ADR-003's rollback
reading.
