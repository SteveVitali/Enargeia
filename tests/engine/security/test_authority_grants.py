"""The scoped authority grant book (``engine.security.AuthorityGrants``, ADR-212 §2)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest

from engine.security import (
    GRANT_SECONDS_MAX,
    Approval,
    AuthorityGrants,
    GrantRefusal,
    GrantRequest,
)

T0 = datetime(2026, 12, 1, tzinfo=UTC)
PERMISSION_OF = {
    "e201_filters_read": "engine.catalog.read",
    "e201_filters_create": "engine.catalog.write",
    "e201_access_1": "engine.access.read",
}
PURPOSE_OF = {
    "e201_filters_read": "catalog filters",
    "e201_filters_create": "catalog filters",
    "e201_access_1": "access administration",
}
PROOF = {"schema_uri": "urn:test", "kind": "RecentAuthentication", "id": "p-1"}
_APPROVALS = count(1)


def approval_ref() -> dict[str, str]:
    """A new approval reference (an approval backs one grant only)."""
    return {"schema_uri": "urn:test", "kind": "AccessApproval", "id": f"a-{next(_APPROVALS)}"}


class Generations:
    """A fake identity reader: the subject's current membership generation, counted per read."""

    def __init__(self, generation: int | None = 0) -> None:
        self.generation, self.reads = generation, 0

    def __call__(self, principal_id: str, tenant_id: str) -> int | None:
        self.reads += 1
        return self.generation if (principal_id, tenant_id) == ("subject", "tenant") else None


def new_book(generations: Generations | None = None) -> AuthorityGrants:
    return AuthorityGrants(
        PERMISSION_OF, purpose_of=PURPOSE_OF, membership_generation=generations or Generations()
    )


def request(**changes):
    base = GrantRequest(
        principal_id="subject",
        role_ids=(),
        operation_ids=("e201_filters_read",),
        tenant_id="tenant",
        realm="synthetic",
        purpose="catalog filters",
        scope_refs=(),
        expires_at=T0 + timedelta(days=1),
        approval_refs=(approval_ref(),),
        expected_membership_generation=0,
    )
    return replace(base, **changes)


def approval(req: GrantRequest, approver: str = "approver", index: int = 0, **changes) -> Approval:
    """The recorded approval ``req``'s ``index``-th reference names, approving exactly ``req``
    (``changes`` make it approve something else). Its identity is the reference's ``id``."""
    base = Approval(
        approval_id=req.approval_refs[index]["id"],
        approver_id=approver,
        principal_id=req.principal_id,
        tenant_id="tenant",
        realm=req.realm,
        purpose=req.purpose,
        operation_ids=frozenset(req.operation_ids),
    )
    return replace(base, **changes)


def issue(book, req=None, *, approvers=None, **changes):
    """Issue ``req`` (by ``issuer``, who holds its operations); ``approvers`` names who made
    each of its approvals (``None``: unrecorded), each approving exactly ``req``."""
    req = req or request()
    named = ["approver"] * len(req.approval_refs) if approvers is None else approvers
    arguments = dict(
        tenant_id="tenant", realm="synthetic", issuer_id="issuer",
        issuer_operations=frozenset(req.operation_ids),
        approvals=[None if a is None else approval(req, a, i) for i, a in enumerate(named)],
        membership_generation=0, control_generation=2, proof_ref=PROOF, command_id="c-1", now=T0,
    )  # fmt: skip
    return book.issue(req, **(arguments | changes))


def refused(call):
    with pytest.raises(GrantRefusal) as caught:
        call()
    return caught.value.kind, caught.value.code


def test_a_grant_holds_exactly_its_operations_permissions_until_it_expires():
    book = new_book()
    state = issue(book)
    head = state.head
    assert head.permissions == ("engine.catalog.read",) and head.version == 1
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) == head
    later = T0 + timedelta(days=2)
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", later) is None
    assert book.active_for("synthetic", "tenant", "subject", "access administration", T0) is None
    assert book.active_for("synthetic", "other", "subject", "catalog filters", T0) is None


def test_revocation_appends_an_inactive_version_of_the_exact_head():
    book = new_book()
    head = issue(book).head
    arguments = dict(actor_id="issuer", control_generation=3, command_id="c-2", now=T0)
    stale = refused(lambda: book.revoke(
        "synthetic", "tenant", head.grant_id, expected_version="1", expected_digest="0" * 64,
        **arguments,
    ))  # fmt: skip
    assert stale == ("stale", "grant_head_changed")
    state = book.revoke(
        "synthetic", "tenant", head.grant_id, expected_version="1", expected_digest=head.digest,
        **arguments,
    )  # fmt: skip
    assert [v.active for v in state.versions] == [True, False]
    assert state.head.digest != head.digest and state.versions[0] == head
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) is None
    again = refused(lambda: book.revoke(
        "synthetic", "tenant", head.grant_id, expected_version="2",
        expected_digest=state.head.digest, **arguments,
    ))  # fmt: skip
    assert again == ("conflict", "grant_revoked")
    absent = refused(lambda: book.revoke(
        "synthetic", "other", head.grant_id, expected_version="2",
        expected_digest=state.head.digest, **arguments,
    ))  # fmt: skip
    assert absent == ("absent", "grant_absent")


@pytest.mark.parametrize(
    ("req", "changes", "expected"),
    [
        (request(principal_id="issuer"), {}, ("forbidden", "self_grant")),
        (request(tenant_id="other"), {}, ("forbidden", "tenant_differs")),
        (request(realm="production"), {}, ("forbidden", "realm_differs")),
        (request(role_ids=("tenant_owner",)), {}, ("invalid", "role_unregistered")),
        (request(operation_ids=()), {}, ("invalid", "operations_required")),
        (request(operation_ids=("e201_filters_read",) * 2), {}, ("invalid", "operations_repeated")),
        (request(operation_ids=("e201_access_4",)), {}, ("invalid", "operation_unregistered")),
        (request(expires_at=T0), {}, ("invalid", "expiry_not_future")),
        (request(approval_refs=()), {"approvers": []}, ("forbidden", "approval_required")),
        (request(operation_ids=("e201_access_1",)), {}, ("invalid", "operation_outside_purpose")),
        (
            request(operation_ids=("e201_filters_read", "e201_filters_create")),
            {"issuer_operations": frozenset({"e201_filters_read"})},
            ("forbidden", "issuer_lacks_operation"),
        ),
        (
            request(expires_at=T0 + timedelta(seconds=GRANT_SECONDS_MAX + 1)),
            {},
            ("invalid", "expiry_too_far"),
        ),
        (
            request(scope_refs=({"schema_uri": "urn:s", "kind": "Source", "id": "s\x00x"},)),
            {},
            ("invalid", "nul_character"),
        ),
        (request(), {"approvers": [None]}, ("forbidden", "approval_unrecorded")),
        (request(), {"approvers": ["issuer"]}, ("forbidden", "approval_not_independent")),
        (request(), {"approvers": ["subject"]}, ("forbidden", "approval_not_independent")),
        (request(), {"membership_generation": None}, ("forbidden", "principal_not_member")),
        (request(), {"membership_generation": 1}, ("stale", "membership_generation_changed")),
    ],
)
def test_every_issue_refusal_changes_nothing(req, changes, expected):
    book = new_book()
    assert refused(lambda: issue(book, req, **changes)) == expected
    assert book.grants("synthetic", "tenant") == ()


def test_grants_never_union_one_active_grant_per_subject_and_purpose():
    book = new_book()
    issue(book)
    wider = request(operation_ids=("e201_filters_read", "e201_filters_create"))
    assert refused(lambda: issue(book, wider)) == ("conflict", "active_grant_exists")
    other = request(purpose="access administration", operation_ids=("e201_access_1",))
    other_purpose = issue(book, other)
    assert other_purpose.head.purpose == "access administration"
    assert len(book.grants("synthetic", "tenant")) == 2


def test_the_book_needs_the_identity_reader():
    with pytest.raises(TypeError):
        AuthorityGrants(PERMISSION_OF, purpose_of=PURPOSE_OF)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        AuthorityGrants(
            PERMISSION_OF,
            purpose_of=PURPOSE_OF,
            membership_generation=0,  # type: ignore[arg-type]
        )
    with pytest.raises(ValueError, match="owning purpose"):
        AuthorityGrants(PERMISSION_OF, purpose_of={}, membership_generation=Generations())


def test_every_use_rereads_the_membership_generation():
    generations = Generations()
    book = new_book(generations)
    head = issue(book).head
    before = generations.reads
    for _ in range(3):
        assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) == head
    assert generations.reads == before + 3


@pytest.mark.parametrize(
    ("current", "meaning"),
    [(1, "scope change"), (None, "suspension, erasure or membership revocation"), (-1, "lower")],
)
def test_a_grant_issued_under_an_older_generation_is_not_in_force(current, meaning):
    generations = Generations()
    book = new_book(generations)
    head = issue(book).head
    generations.generation = current
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) is None, meaning
    assert not book.in_force(head, T0)
    assert book.grants("synthetic", "tenant")[0].head == head  # no new version is written


@pytest.mark.parametrize("answer", [True, 0.0, "0", object()])
def test_only_an_exact_integer_generation_keeps_a_grant_in_force(answer):
    generations = Generations()
    book = new_book(generations)
    issue(book)
    generations.generation = answer
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) is None


def test_a_stale_grant_no_longer_blocks_a_grant_under_the_current_generation():
    generations = Generations()
    book = new_book(generations)
    old = issue(book).head
    generations.generation = 1
    new = issue(book, request(expected_membership_generation=1), membership_generation=1).head
    assert book.active_for("synthetic", "tenant", "subject", "catalog filters", T0) == new
    assert not book.in_force(old, T0)


def test_a_grant_lives_at_most_the_bound_and_opens_exactly_its_operations():
    """ADR-216 §R3: the longest grant is ``GRANT_SECONDS_MAX`` (the G3 API-key lifetime), and a
    grant opens its named operations only, never another of the same permission."""
    assert GRANT_SECONDS_MAX == 7776000
    book = new_book()
    head = issue(book, request(expires_at=T0 + timedelta(seconds=GRANT_SECONDS_MAX))).head
    assert head.opens("e201_filters_read")
    assert not head.opens("e201_filters_create") and not head.opens("e201_access_1")


@pytest.mark.parametrize(
    "changes",
    [
        {"principal_id": "someone-else"},
        {"tenant_id": "other"},
        {"realm": "production"},
        {"purpose": "access administration"},
        {"operation_ids": frozenset({"e201_filters_read", "e201_filters_create"})},
        {"operation_ids": frozenset()},
    ],
    ids=["subject", "tenant", "realm", "purpose", "more_operations", "fewer_operations"],
)
def test_an_approval_backs_only_exactly_what_it_approves(changes):
    book = new_book()
    req = request()
    bound = approval(req, **changes)
    outcome = refused(lambda: issue(book, req, approvals=[bound]))
    assert outcome == ("forbidden", "approval_not_for_this_grant")
    assert book.grants("synthetic", "tenant") == ()


def test_an_approval_backs_one_grant_only_even_after_a_revocation():
    book = new_book()
    req = request()
    head = issue(book, req).head
    book.revoke(
        "synthetic", "tenant", head.grant_id, expected_version="1", expected_digest=head.digest,
        actor_id="issuer", control_generation=3, command_id="c-2", now=T0,
    )  # fmt: skip
    assert refused(lambda: issue(book, req)) == ("forbidden", "approval_consumed")
    twice = request(approval_refs=(req.approval_refs[0],) * 2)
    assert refused(lambda: issue(book, twice)) == ("invalid", "approval_repeated")
    assert len(book.grants("synthetic", "tenant")) == 1
    fresh = issue(book, request())  # a new approval backs a new grant
    assert fresh.head.grant_id != head.grant_id


def test_a_consumed_approval_cited_in_another_form_is_still_consumed():
    """Re-review m1 (ADR-217 §1): consumption is keyed by the approval's own identity, so the
    same approval cited with ``version`` and ``digest`` added after a revocation backs nothing."""
    book = new_book()
    req = request()
    head = issue(book, req).head
    book.revoke(
        "synthetic", "tenant", head.grant_id, expected_version="1", expected_digest=head.digest,
        actor_id="issuer", control_generation=3, command_id="c-2", now=T0,
    )  # fmt: skip
    variant = {**req.approval_refs[0], "version": "1", "digest": "a" * 64}
    again = request(approval_refs=(variant,))
    assert refused(lambda: issue(book, again)) == ("forbidden", "approval_consumed")
    assert len(book.grants("synthetic", "tenant")) == 1


def test_one_approval_cited_in_two_forms_counts_once():
    """Re-review m1 (ADR-217 §1): two references that resolve to one approval are one approval."""
    book = new_book()
    plain = approval_ref()
    twice = request(approval_refs=(plain, {**plain, "version": "1", "digest": "b" * 64}))
    assert refused(lambda: issue(book, twice)) == ("invalid", "approval_repeated")
    assert book.grants("synthetic", "tenant") == ()
