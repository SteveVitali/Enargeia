"""The exact fixture read passes through the mounted session and current disclosure guard."""

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.admin.admin01a1.catalog import catalog
from engine.admin.admin01a1.reader import (
    Evidence,
    GrantScope,
    ReadFailure,
    Subject,
    require_operation,
)

from .conftest import ORIGIN, T0
from .test_mount import Fields, active


class Witness:
    def __init__(self, allowed=True):
        self.allowed = allowed

    def available(self, tenant_id, now):
        return self.allowed


class Scoped:
    def __init__(self, scope):
        self.scope = scope
        self.second = None
        self.calls = 0
        self.visits = []
        self.subjects = {}
        self.proof = Evidence(
            "ARCH-C01", "O208", catalog().version, True, False, None, True, None, None
        )

    def current(self, context, realm, now):
        self.calls += 1
        return self.second if self.calls > 1 and self.second else self.scope

    def visible_capabilities(self, scope):
        self.visits.append("list")
        return frozenset({"ARCH-C01"})

    def subject(self, scope, key):
        return self.subjects.get(key, Subject())

    def evidence(self, scope, cap):
        return self.proof


@pytest.fixture
def reader(mount, client):
    active(mount, client)
    token = Fields(client.get("/workbench").content).csrf
    scope = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
    provider = Scoped(
        GrantScope(
            scope.principal_id,
            scope.tenant_id,
            scope.principal_scope_ref,
            mount.realm,
            "workbench_registration",
            frozenset({"arch_c01_4"}),
            frozenset({"engine.operations.read"}),
            "fixture-epoch",
            T0 + timedelta(minutes=1),
            True,
            True,
            True,
        )
    )
    mount.identity.control = Witness()
    mount.provider = provider

    def get():
        return client.get("/workbench/registration", HTTP_ORIGIN=ORIGIN, HTTP_X_CSRF_TOKEN=token)

    return provider, get


@pytest.mark.parametrize(
    ("field", "value", "status"),
    [
        ("realm", "other", 404),
        ("tenant_id", "other", 404),
        ("principal_id", "other", 404),
        ("principal_scope_ref", "other", 404),
        ("purpose", "other", 404),
        ("operations", frozenset(), 403),
        ("permissions", frozenset({"engine.operations.lookup"}), 403),
        ("policy_epoch", "", 404),
        ("policy_permits", False, 503),
        ("retention_permits", False, 503),
        ("lineage_complete", False, 503),
        ("expires_at", T0, 404),
    ],
)
def test_refusal_precedes_even_metadata_lookup(reader, field, value, status):
    p, get = reader
    p.scope = replace(p.scope, **{field: value})
    reply = get()
    assert reply.status_code == status and p.visits == []
    body = reply.json()
    assert "items" not in body and "ARCH-C01" not in str(body) and "next_cursor" not in body
    assert body["next_operation_ids"] == []


def test_no_provider_no_control_and_release_recheck(reader, mount):
    p, get = reader
    mount.provider = None
    assert get().status_code == 503
    mount.provider = p
    mount.identity.control = Witness(False)
    assert get().status_code == 503 and not p.visits
    mount.identity.control = Witness()
    p.second = replace(p.scope, policy_epoch="changed")
    reply = get()
    assert p.visits and reply.status_code == 503 and b"ARCH-C01" not in reply.content


def test_reports_only_individually_permitted_rows_and_maturity(reader):
    p, get = reader
    for field in (
        "designed",
        "implemented",
        "bound",
        "fixture_tested",
        "runtime_verified",
        "quality_demonstrated",
    ):
        p.proof = replace(p.proof, **{field: True})
        body = get().json()
        assert len(body["items"]) == 1
        row = body["items"][0]
        assert row["capability_id"] == "ARCH-C01" and row["evidence"][field] is True
        assert row["operations"] == [
            {
                "operation_id": "arch_c01_4",
                "handler_owner": "FUND05",
                "state": "unsupported",
                "reason_code": "handler_unavailable",
            }
        ]
        p.proof = replace(p.proof, **{field: False})
        assert get().json()["items"][0]["evidence"][field] is False
    p.proof = replace(p.proof, version="previous-same-stage")
    assert get().status_code == 503
    p.proof = replace(p.proof, stage="original", version=catalog().version)
    assert get().status_code == 503


def test_original_negative_cases_reach_their_declared_guard(reader):
    p, _ = reader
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


def test_stored_kind_grants_are_conjunctive(reader):
    p, _ = reader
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


def test_typed_metadata_release_rejects_malformed_proof_and_lost_visibility(reader):
    p, get = reader
    original = p.scope
    for change in (
        {"permissions": "engine.operations.read"},
        {"operations": ["arch_c01_4"]},
        {"policy_permits": "denied"},
        {"lineage_complete": 1},
        {"retention_permits": "unknown"},
    ):
        p.scope = replace(original, **change)
        assert get().status_code == 503
    p.scope = original
    p.proof = replace(p.proof, quality_demonstrated="private-sentinel")
    refused = get()
    assert refused.status_code == 503 and b"private-sentinel" not in refused.content
    p.proof = None
    p.visible_capabilities = lambda _: "ARCH-C01"
    assert get().status_code == 503
    visibility = iter([frozenset({"ARCH-C01"}), frozenset()])
    p.visible_capabilities = lambda _: next(visibility)
    refused = get()
    assert refused.status_code == 503 and b"ARCH-C01" not in refused.content


@pytest.mark.parametrize("key", ["e201_ops_2", "e201_precondition_read"])
def test_original_operation_read_posts_need_the_actual_stored_target_scope(reader, key):
    p, _ = reader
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
    ("key", "target", "guard"),
    [
        ("sem_c07_6", None, "exact_permission_denied"),
        ("sem_c07_6", None, "independent_actor_required"),
        ("e201_ops_2", "sem_c10_5", "original_operation_current_permission_denied"),
    ],
)
def test_original_cases_traverse_the_mounted_filter(reader, monkeypatch, key, target, guard):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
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


def test_large_authorized_registration_rechecks_before_every_chunk(reader):
    import json

    from engine.foundation.fund03.catalog import LIMITS

    p, get = reader
    c = catalog()
    p.scope = replace(
        p.scope,
        operations=frozenset(c.operation_ids),
        permissions=frozenset(c.operation(k).permission for k in c.operation_ids),
    )
    p.visible_capabilities = lambda _: frozenset(d["id"] for d in c.manifest()["capabilities"])
    p.proof = None
    positive = get()
    assert positive.status_code == 200 and positive.streaming
    pieces = list(positive.streaming_content)
    assert len(pieces) > 1 and all(0 < len(chunk) <= LIMITS.release_chunk_bytes for chunk in pieces)
    assert json.loads(b"".join(pieces))["version"] == c.version
    interrupted = get()
    content = iter(interrupted.streaming_content)
    first = next(content)
    assert first == pieces[0]
    p.scope = replace(p.scope, retention_permits=False)
    assert list(content) == []
    assert get().status_code == 503


def test_retiring_provider_during_large_read_stops_the_bound_stream(reader, mount):
    p, get = reader
    c = catalog()
    p.scope = replace(
        p.scope,
        operations=frozenset(c.operation_ids),
        permissions=frozenset(c.operation(k).permission for k in c.operation_ids),
    )
    p.visible_capabilities = lambda _: frozenset(d["id"] for d in c.manifest()["capabilities"])
    p.proof = None
    response = get()
    parts = iter(response.streaming_content)
    assert next(parts)
    mount.provider = None
    assert list(parts) == []


def test_registration_uses_fund03_kind_authority_and_opaque_owning_command_grants_nothing(
    reader, monkeypatch
):
    from engine.admin.admin01a1 import reader as production
    from engine.foundation.fund03.catalog import OWNING_COMMAND

    provider, _ = reader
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
    # independent FUND03/documentary agreement must itself refuse a changed grant.
    with pytest.raises(ReadFailure, match="forbidden"):
        require_operation(scope, op, Subject(kind="MilestoneProtocolV1"))


@pytest.mark.parametrize(
    ("key", "change", "guard"),
    [
        ("sem_c07_6", "actor", "independent_actor_required"),
        ("e201_authoring_create", "kind", "kind_permission_denied"),
        ("e201_authoring_read", "kind", "kind_permission_denied"),
        ("e201_ops_2", "scope", "original_subject_scope_denied"),
        ("e201_ops_2", "operation", "original_operation_current_permission_denied"),
        ("e201_precondition_read", "scope", "original_subject_scope_denied"),
        ("e201_precondition_read", "operation", "original_operation_current_permission_denied"),
    ],
)
@pytest.mark.parametrize("boundary", ["buffered", "first_chunk", "later_chunk"])
def test_subject_eligibility_at_each_release(reader, key, change, guard, boundary, monkeypatch):
    from engine.admin.admin01a1 import reader as production

    provider, mounted_get = reader
    book = catalog()
    target = "arch_c01_4"
    scope = provider.scope = replace(
        provider.scope,
        operations=frozenset({target, key}),
        permissions=frozenset(
            {
                book.operation(key).permission,
                "engine.operations.read",
                "engine.meaning.author",
                "engine.meaning.read",
            }
        ),
    )
    visible = frozenset(d["id"] for d in book.manifest()["capabilities"])
    provider.visible_capabilities = lambda _: visible
    provider.proof = None
    allowed = Subject(
        actor="independent-fixture",
        kind="KnowledgeDefinition",
        selected_operation=target,
        selected_scope=(scope.principal_id, scope.tenant_id, scope.realm, scope.purpose),
    )
    revoked = {
        "actor": replace(allowed, actor=scope.principal_id),
        "kind": replace(allowed, kind="StrataPolicy"),
        "scope": replace(
            allowed, selected_scope=(scope.principal_id, "other", scope.realm, scope.purpose)
        ),
        "operation": replace(allowed, selected_operation="sem_c10_5"),
    }[change]
    provider.subjects[key] = allowed
    if boundary == "buffered":
        positive = mounted_get()
        assert not positive.streaming and key.encode() in positive.content
        response = production.RegistrationRead.response

        def change_before_release(pending):
            provider.subjects[key] = revoked
            try:
                return response(pending)
            except ReadFailure as failure:
                assert failure.guard == guard
                raise

        monkeypatch.setattr(production.RegistrationRead, "response", change_before_release)
        refused = mounted_get()
        assert refused.status_code == 403
        assert "items" not in refused.json() and key.encode() not in refused.content
    else:
        # The real release iterator, with shorter fixture chunks to exercise multiple boundaries.
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        positive = list(mounted_get().streaming_content)
        assert len(positive) > 2 and key.encode() in b"".join(positive)
        parts = iter(mounted_get().streaming_content)
        if boundary == "later_chunk":
            assert next(parts) == positive[0]
        provider.subjects[key] = revoked
        released = next(parts, None) is not None
        assert not released
