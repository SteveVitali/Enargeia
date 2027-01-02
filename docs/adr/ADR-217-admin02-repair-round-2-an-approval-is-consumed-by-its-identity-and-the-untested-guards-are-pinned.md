# ADR-217: ADMIN02 repair round 2: an approval is consumed by its own identity, and the untested guards are pinned

- **Status:** Accepted
- **Date:** 2026-12-28
- **Ticket:** ADMIN02 (140), repair round 2 (focused re-review of PR #85 at 876d43f1: READY WITH MINORS, m1-m4;
  coordinator round-1 mutants: 42 of 43 killed, B11 survived)
- **Amends:** ADR-212 §5 (one sentence, superseded below), ADR-216 §8 (approval keying). Both are pushed, so
  neither is edited.
- **Requirement ids:** REQ-P2-ADMIN-0015, REQ-P2-ADMIN-0019 (layers unchanged)
- **Spec:** E201-ACCESS (prose §17.6, 10_admin_api §6), G3 `/proposed_limits`, ADR-212, ADR-216

## Context

The re-review found four minors. First, the grant book consumed an approval by the *form* of the client's
reference (the frozenset of its members), not by the approval. `Approval` had no identity of its own. The same
approval, cited after a revocation with `version` and `digest` added, therefore backed a second grant (202), and
two forms of one approval in one request counted as two approvals (m1). Second, the 90-day grant cap is a reading,
but no operator row routes it (m2). Third, ADR-212 still says that the gated duties' "handlers are retained", and
nobody owns the source that would map a duty to its handlers (m3). Fourth, three guards had no test on any
backend (m4). One of them was the bulk owner's head-type check. The coordinator's removal mutant B11 survived
there because the round-1 test's lookalike head read a `refs` member that `TargetHead` does not have. Its owner
raised before the type check was reached, and the refusal looked the same.

## Decision

1. **An approval has its own identity, and consumption is keyed by it (m1).**
   - `engine.security.grants.Approval` gains a first field, `approval_id: str`. This is the source's identifier of
     the approval itself. Every reference that resolves to the approval answers the same identifier. This is the
     contract a production `Approvals` source meets (D-ADMIN02-6).
   - `AuthorityGrants.issue` keys both `approval_repeated` and `approval_consumed` by
     `(realm, tenant, approval_id)`. The approval identity is checked as text (`text`: 1-256 characters, no NUL).
   - Each reference is still checked for NULs (`nul_character`). The `approval_unrecorded` check now runs before
     the repeat check, because the identity comes from the resolved approval. An unrecorded reference that is
     repeated is therefore answered `approval_unrecorded`, not `approval_repeated`. Both are refusals before any
     change.
   - Tests:
     - `test_authority_grants.py::test_a_consumed_approval_cited_in_another_form_is_still_consumed`;
     - `::test_one_approval_cited_in_two_forms_counts_once`;
     - the route case added to `test_access_grant_bindings.py::test_an_approval_is_bound_to_its_grant_and_backs_only_one`
       (the re-review's probe P1: 403 `approval_consumed`, where it was 202).
2. **The 90-day cap is routed to the operator (m2).** `GRANT_SECONDS_MAX` is G3's `api_key_default_seconds`, a
   *default* API-key lifetime, taken by analogy. G3 states no grant maximum. New row D-ADMIN02-14 (Kind P, owner
   the operator) asks the operator to confirm the value or set another. The code is unchanged.
3. **The untested guards are pinned (m4, B11).**
   - The stored path of `IdentityStore.membership_generation`: another writer closes the tenant in
     `g2_contract.tenant`. The in-process tenant is still active, and the reader answers `None`. Test:
     `test_identity_records_pg.py::test_a_tenant_another_writer_closed_answers_no_membership_generation`.
   - The credential compare-and-set's `metadata_id` comparison: another writer points the credential at another
     credential's own `G3.CredentialMetadata` document. The logout is refused (503), and the stored credential
     stays active. Test: the new `metadata_id` leg of
     `test_a_compare_and_set_compares_every_column_it_writes`.
   - The bulk owner's `type(head) is not TargetHead`: the test's lookalike now carries every `TargetHead`
     member (`etag`, `owner_head_refs`), so only its type differs. The test also checks the preview: a plan
     frozen while the lookalike answers shows its member `blocked`.
4. **The duty register's records (m3).** This supersedes ADR-212 §5's sentence that the later customer-service
   duties' "handlers are retained". The register retains no handler of its own. A row's
   `required_handler_operation_ids` is derived only from that duty's current work items (each item's
   `handler_operation_id`). A duty with no work therefore shows an empty list, and the gated duties show
   none. The emptiness comes from a missing source that maps each duty to its handlers. It is not a limit of
   the E201 schema, which has the field. New row D-ADMIN02-15 (Kind P) names the owner of that source: the
   operator with the E201 design owner, before D-ADMIN02-5's mounted panel and at the latest REC.1 (228).
5. **Interfaces.** `Approval(approval_id=..., ...)` is the one interface change. Every constructor in the tree is
   in tests (`tests/engine/security/test_authority_grants.py`, `tests/engine/workbench/operator_surfaces/support.py`).
   No production source exists yet (D-ADMIN02-6). AGENTS.md gets a dated note.

## Consequences

- An approval backs exactly one grant, however it is cited. A source that answers two different `approval_id`s
  for one approval would defeat this. The D-ADMIN02-6 note states the contract a source must meet.
- The removal mutants are verified on an isolated copy (run ledger, round 2), with `engine.__file__` checked
  to be in the copy. The re-review's suggested mutants 4, 5 and 6, and the m1 key-by-reference-form mutant, are
  offline. Mutants 2, 3 and 10 are PostgreSQL mutants and run through the guarded runner.
- The re-review's nits (the bulk module docstring's "never dispatched" wording, the phantom `finally` version,
  the freeze path's `_checked`, the duplicate `has_nul`, and the D-ADMIN02-3 generalization) are not changed in
  this small round. They are listed in the run ledger for a later round.

## Alternatives considered

- **Canonicalizing the reference key to `(schema_uri, kind, id)`.** This was rejected. It still trusts the
  reference's form. A source could resolve two IDs (an alias and a current-version ID) to one approval.
- **Leaving the 90-day cap as an ADR revisit trigger only.** This was rejected. A reading where the contract is
  silent is routed to the operator, as D-ADMIN02-11 and -12 are.

## Revisit trigger

A production `Approvals` source (D-ADMIN02-6); the operator's D-ADMIN02-14 or -15 answer; or a G3 or packet
grant-lifetime value.
