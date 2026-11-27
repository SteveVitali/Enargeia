"""Each registered operation's guard over its stored subject: the exact permission, an independent
actor, the conjunctive kind grants from the security package's kind authority, the original
operation and its stored target scope; each deciding fact must be present and of its declared
type, and the guard is reached through the mounted filter.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.registration import ReadFailure, Subject, require_operation
from tests.engine.workbench.support import TextSubclass


def test_original_negative_cases_reach_their_declared_guard(registration_reader):
    p, _ = registration_reader
    book = catalog()
    lock = book.operation("sem_c07_6")
    check = replace(p.scope, operations=frozenset({lock.id}))
    with pytest.raises(ReadFailure) as denied:
        require_operation(check, lock, Subject(actor="different"))
    assert (denied.value.guard, denied.value.status) == ("exact_permission_denied", 403)
    allowed = replace(check, permissions=frozenset({lock.permission}))
    require_operation(allowed, lock, Subject(actor="different"))
    with pytest.raises(ReadFailure) as self_review:
        require_operation(allowed, lock, Subject(actor=allowed.principal_id))
    assert (self_review.value.guard, self_review.value.status) == (
        "independent_actor_required",
        403,
    )
    lookup = book.operation("e201_ops_2")
    prior = book.operation("sem_c10_5")
    targeted = replace(
        p.scope,
        operations=frozenset({lookup.id, prior.id}),
        permissions=frozenset({lookup.permission, prior.permission}),
    )
    require_operation(
        targeted,
        lookup,
        Subject(
            selected_operation=prior.id,
            selected_scope=(
                targeted.principal_id,
                targeted.tenant_id,
                targeted.realm,
                targeted.purpose,
            ),
        ),
    )
    with pytest.raises(ReadFailure) as revoked:
        require_operation(
            replace(targeted, permissions=frozenset({lookup.permission})),
            lookup,
            Subject(
                selected_operation=prior.id,
                selected_scope=(
                    targeted.principal_id,
                    targeted.tenant_id,
                    targeted.realm,
                    targeted.purpose,
                ),
            ),
        )
    assert (revoked.value.guard, revoked.value.status) == (
        "original_operation_current_permission_denied",
        403,
    )


def test_stored_kind_grants_are_conjunctive(registration_reader):
    p, _ = registration_reader
    for key, grant in (
        ("e201_authoring_read", "engine.meaning.read"),
        ("e201_authoring_create", "engine.meaning.author"),
    ):
        op = catalog().operation(key)
        scope = replace(
            p.scope, operations=frozenset({key}), permissions=frozenset({grant, op.permission})
        )
        require_operation(scope, op, Subject(kind="KnowledgeDefinition"))
        for kind in ("StrataPolicy", None):
            with pytest.raises(ReadFailure, match="forbidden"):
                require_operation(scope, op, Subject(kind=kind))


def test_registration_uses_the_security_kind_authority_and_opaque_owning_command_grants_nothing(
    registration_reader, monkeypatch
):
    from engine.security import OWNING_COMMAND
    from engine.workbench import registration as production

    provider, _ = registration_reader
    op = catalog().operation("e201_authoring_create")
    scope = replace(
        provider.scope,
        operations=frozenset({op.id}),
        permissions=frozenset(
            {op.permission, "engine.meaning.author", "unrelated", OWNING_COMMAND}
        ),
    )
    with pytest.raises(ReadFailure, match="forbidden"):
        require_operation(scope, op, Subject(kind="CatalogMigrationDraft"))
    monkeypatch.setattr(production, "authoring_permission", lambda *_: "unrelated")
    with pytest.raises(ReadFailure, match="forbidden"):
        require_operation(scope, op, Subject(kind="KnowledgeDefinition"))
    # The additive milestone kind is absent from the original HTTP kind map. The
    # independent security-package/documentary agreement must itself refuse a changed grant.
    with pytest.raises(ReadFailure, match="forbidden"):
        require_operation(scope, op, Subject(kind="MilestoneProtocolV1"))


@pytest.mark.parametrize("key", ["e201_ops_2", "e201_precondition_read"])
def test_original_operation_read_posts_need_the_actual_stored_target_scope(
    registration_reader, key
):
    p, _ = registration_reader
    op = catalog().operation(key)
    target = catalog().operation("sem_c10_5")
    scope = replace(
        p.scope,
        operations=frozenset({op.id, target.id}),
        permissions=frozenset({op.permission, target.permission}),
    )
    exact = [scope.principal_id, scope.tenant_id, scope.realm, scope.purpose]
    for i in range(4):
        changed = exact.copy()
        changed[i] = "other"
        with pytest.raises(ReadFailure) as refused:
            require_operation(
                scope, op, Subject(selected_operation=target.id, selected_scope=tuple(changed))
            )
        assert refused.value.guard == "original_subject_scope_denied"
    require_operation(scope, op, Subject(selected_operation=target.id, selected_scope=tuple(exact)))


@pytest.mark.parametrize(
    ("key", "member"),
    [
        ("e201_ops_2", "operation"),
        ("e201_precondition_read", "scope"),
        ("e201_precondition_read", "scope_tuple"),
        ("e201_authoring_read", "kind"),
        ("sem_c07_6", "subject"),
    ],
)
def test_stored_deciding_fact_must_have_its_declared_type(registration_reader, key, member):
    from types import SimpleNamespace

    provider, _ = registration_reader
    op = catalog().operation(key)
    scope = replace(
        provider.scope,
        operations=provider.scope.operations | {key},
        permissions=provider.scope.permissions | {op.permission, "engine.meaning.read"},
    )
    target_scope = (scope.principal_id, scope.tenant_id, scope.realm, scope.purpose)
    positive = Subject(
        actor="independent",
        selected_scope=target_scope,
        selected_operation="arch_c01_4",
        kind="KnowledgeDefinition",
    )
    require_operation(scope, op, positive)

    class ScopeTuple(tuple):
        pass

    invalid = {
        "scope_tuple": replace(positive, selected_scope=ScopeTuple(target_scope)),
        "operation": replace(positive, selected_operation=TextSubclass("arch_c01_4")),
        "scope": replace(
            positive, selected_scope=(TextSubclass(scope.principal_id), *target_scope[1:])
        ),
        "kind": replace(positive, kind=TextSubclass("KnowledgeDefinition")),
        "subject": SimpleNamespace(actor="independent"),
    }[member]
    with pytest.raises(ReadFailure):
        require_operation(scope, op, invalid)


@pytest.mark.parametrize(
    "op_id,field",
    [
        ("sem_c07_6", "actor"),
        ("e201_ops_2", "selected_operation"),
        ("e201_precondition_read", "selected_scope"),
        ("e201_authoring_read", "kind"),
        ("e201_authoring_create", "kind"),
    ],
)
def test_only_required_stored_subject_members_decide(registration_reader, op_id, field):
    p, _ = registration_reader
    op = catalog().operation(op_id)
    scope = replace(
        p.scope,
        operations=p.scope.operations | {op_id},
        permissions=p.scope.permissions
        | {
            op.permission,
            "engine.meaning.author",
            "engine.meaning.read",
        },
    )
    subject = Subject(
        actor="independent",
        selected_operation="arch_c01_4",
        kind="KnowledgeDefinition",
        selected_scope=(scope.principal_id, scope.tenant_id, scope.realm, scope.purpose),
    )
    require_operation(scope, op, subject)
    object.__delattr__(subject, field)
    with pytest.raises(ReadFailure) as refused:
        require_operation(scope, op, subject)
    assert refused.value.status == 403
    require_operation(scope, catalog().operation("arch_c01_4"), subject)


@pytest.mark.parametrize(
    ("key", "target", "guard"),
    [
        ("sem_c07_6", None, "exact_permission_denied"),
        ("sem_c07_6", None, "independent_actor_required"),
        ("e201_ops_2", "sem_c10_5", "original_operation_current_permission_denied"),
    ],
)
def test_original_cases_traverse_the_mounted_filter(
    registration_reader, monkeypatch, key, target, guard
):
    from engine.workbench import registration as production

    provider, get = registration_reader
    op = catalog().operation(key)
    ids = {"arch_c01_4", key}
    grants = {"engine.operations.read"}
    if guard != "exact_permission_denied":
        grants.add(op.permission)
    if target:
        ids.add(target)
    scope = replace(provider.scope, operations=frozenset(ids), permissions=frozenset(grants))
    provider.scope = scope
    provider.visible_capabilities = lambda _: frozenset({"SEM-C07", "E201-OPS", "ARCH-C01"})
    provider.proof = None
    provider.subjects[key] = Subject(
        scope.principal_id,
        target,
        selected_scope=(scope.principal_id, scope.tenant_id, scope.realm, scope.purpose),
    )
    reached = []
    original = production.require_operation

    def observe(grant, operation, stored):
        try:
            return original(grant, operation, stored)
        except ReadFailure as failure:
            if operation.id == key:
                reached.append((failure.guard, failure.status))
            raise

    monkeypatch.setattr(production, "require_operation", observe)
    response = get()
    assert response.status_code == 200
    assert reached and set(reached) == {(guard, 403)}
    assert key.encode() not in response.content
    assert b"arch_c01_4" in response.content
