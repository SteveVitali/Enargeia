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
        ("policy_epoch", "", 503),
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


class TextSubclass(str):
    pass


@pytest.mark.parametrize("value", [None, True, 17, {}, TextSubclass("epoch"), "x" * 257])
def test_malformed_epoch_refuses_before_metadata_lookup(reader, monkeypatch, value):
    provider, get = reader
    provider.scope = replace(provider.scope, policy_epoch=value)
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    reply = get()
    assert reply.status_code == 503
    assert b'"items"' not in reply.content


@pytest.mark.parametrize("boundary", ["initial", "buffered", "first_chunk", "later_chunk"])
@pytest.mark.parametrize("value", [True, 17, {}, TextSubclass("independent"), "x" * 257])
def test_malformed_actor_at_each_metadata_boundary(reader, monkeypatch, boundary, value):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    key = "sem_c07_6"
    op = catalog().operation(key)
    provider.scope = replace(
        provider.scope,
        operations=provider.scope.operations | {key},
        permissions=provider.scope.permissions | {op.permission},
    )
    provider.visible_capabilities = lambda _: frozenset({"SEM-C07", "ARCH-C01"})
    provider.proof = None
    provider.subjects[key] = Subject(actor="independent")
    assert key.encode() in get().content
    predicate = production.require_operation

    def checked(scope, operation, stored):
        predicate(scope, operation, stored)
        if operation.id == key and provider.subjects[key].actor is value:
            pytest.fail("forbidden operation passed the release predicate")

    monkeypatch.setattr(production, "require_operation", checked)

    def invalidate():
        provider.subjects[key] = Subject(actor=value)

    if boundary == "initial":
        invalidate()
        response = get()
        assert response.status_code == 200 and key.encode() not in response.content
    elif boundary == "buffered":
        response_method = production.RegistrationRead.response

        def at_response(read):
            invalidate()
            return response_method(read)

        monkeypatch.setattr(production.RegistrationRead, "response", at_response)
        response = get()
        assert response.status_code == 403 and key.encode() not in response.content
    else:
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        chunks = iter(get().streaming_content)
        if boundary == "later_chunk":
            assert len(next(chunks)) == 64
        invalidate()
        assert next(chunks, None) is None


@pytest.mark.parametrize(
    "field",
    [
        "principal_id",
        "tenant_id",
        "principal_scope_ref",
        "purpose",
        "realm",
        "operations",
        "permissions",
    ],
)
def test_grant_fact_types_are_checked_before_metadata_lookup(reader, monkeypatch, field):
    provider, get = reader
    previous = getattr(provider.scope, field)
    bad = (
        frozenset(TextSubclass(v) for v in previous)
        if isinstance(previous, frozenset)
        else TextSubclass(previous)
    )
    provider.scope = replace(provider.scope, **{field: bad})
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("malformed grant reached lookup")
    )
    assert get().status_code in {403, 404, 503}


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
def test_stored_deciding_fact_must_have_its_declared_type(reader, key, member):
    from types import SimpleNamespace

    provider, _ = reader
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


@pytest.mark.parametrize("boundary", ["buffered", "first_chunk", "later_chunk"])
def test_epoch_rechecked_before_releasing_prepared_bytes(reader, monkeypatch, boundary):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    check = production.require_operation

    def before_operation(scope, op, subject):
        if type(scope.policy_epoch) is not str:
            pytest.fail("malformed epoch reached operation check")
        return check(scope, op, subject)

    monkeypatch.setattr(production, "require_operation", before_operation)

    def invalidate():
        provider.scope = replace(
            provider.scope, policy_epoch=TextSubclass(provider.scope.policy_epoch)
        )

    if boundary == "buffered":
        method = production.RegistrationRead.response

        def changed(read):
            invalidate()
            return method(read)

        monkeypatch.setattr(production.RegistrationRead, "response", changed)
        response = get()
        assert response.status_code == 503 and b'"items"' not in response.content
    else:
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        parts = iter(get().streaming_content)
        if boundary == "later_chunk":
            assert len(next(parts)) == 64
        invalidate()
        assert next(parts, None) is None


@pytest.mark.parametrize(
    "field",
    [
        "control",
        "expiry_type",
        "expiry_zone",
        "visibility",
        "late_visibility",
        "scope_type",
        "epoch_scalar",
        "empty_permission",
    ],
)
def test_malformed_current_proof_is_unavailable_before_protected_serialization(
    reader, mount, monkeypatch, field
):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    if field == "control":
        mount.identity.control = Witness(1)
    elif field.startswith("expiry"):
        provider.scope = replace(
            provider.scope,
            expires_at=("tomorrow" if field == "expiry_type" else T0.replace(tzinfo=None)),
        )
    elif field == "scope_type":

        class DerivedScope(GrantScope):
            pass

        from dataclasses import fields

        provider.scope = DerivedScope(
            **{f.name: getattr(provider.scope, f.name) for f in fields(GrantScope)}
        )
    elif field == "epoch_scalar":
        provider.scope = replace(provider.scope, policy_epoch=chr(0xD800))
    elif field == "empty_permission":
        provider.scope = replace(provider.scope, permissions=provider.scope.permissions | {""})
    else:
        good = frozenset({"ARCH-C01"})
        bad = frozenset({TextSubclass("ARCH-C01")})
        provider.visible_capabilities = lambda _: (
            bad if field == "visibility" or provider.calls > 1 else good
        )

    if field == "visibility":

        def no_row_lookup(*_):
            pytest.fail("malformed visibility reached row lookup")

        monkeypatch.setattr(provider, "subject", no_row_lookup)
    dumps = production.json.dumps

    def before_bytes(value, *args, **kwargs):
        if isinstance(value, dict) and "items" in value and "policy_epoch" in value:
            pytest.fail("malformed proof reached protected serialization")
        return dumps(value, *args, **kwargs)

    monkeypatch.setattr(production.json, "dumps", before_bytes)
    response = get()
    assert response.status_code in {404, 503} and b'"items"' not in response.content


def test_unknown_epoch_cannot_disclose_an_inaccessible_subject(reader, monkeypatch):
    provider, get = reader
    provider.scope = replace(provider.scope, realm="elsewhere", policy_epoch=None)
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    response = get()
    assert response.status_code == 404 and response.json()["code"] == "absent"


def test_missing_policy_epoch_is_unavailable_after_exact_binding(reader, monkeypatch):
    provider, get = reader
    provider.scope = replace(provider.scope, policy_epoch="😀" * 256)
    assert get().status_code == 200
    object.__delattr__(provider.scope, "policy_epoch")
    monkeypatch.setattr(
        provider, "visible_capabilities", lambda *_: pytest.fail("metadata lookup reached")
    )
    response = get()
    assert response.status_code == 503 and response.json()["code"] == "current_authority_unknown"


@pytest.mark.parametrize("field", ["policy_permits", "lineage_complete", "retention_permits"])
@pytest.mark.parametrize(
    "boundary", ["initial", "other_realm", "buffered", "first_chunk", "later_chunk"]
)
def test_missing_policy_fact_refuses_before_lookup_or_release(reader, monkeypatch, field, boundary):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    if boundary == "other_realm":
        provider.scope = replace(provider.scope, realm="unrelated")

    def lose_fact():
        object.__delattr__(provider.scope, field)
        monkeypatch.setattr(
            provider, "visible_capabilities", lambda *_: pytest.fail("lookup reached")
        )

    if boundary in ("first_chunk", "later_chunk"):
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        chunks = iter(get().streaming_content)
        if boundary == "later_chunk":
            assert len(next(chunks)) == 64
        lose_fact()
        assert next(chunks, None) is None
        return
    if boundary == "buffered":
        response = production.RegistrationRead.response

        def before_response(read):
            lose_fact()
            return response(read)

        monkeypatch.setattr(production.RegistrationRead, "response", before_response)
    else:
        lose_fact()
    refused = get()
    expected = (404, "absent") if boundary == "other_realm" else (503, "current_authority_unknown")
    assert (refused.status_code, refused.json()["code"]) == expected
    assert (
        refused.headers["Content-Type"] == "application/problem+json"
        and "items" not in refused.json()
    )


@pytest.mark.parametrize("field", tuple(GrantScope.__dataclass_fields__))
def test_absent_grant_member_fails_before_metadata_or_bytes(reader, field):
    provider, get = reader
    good = provider.scope
    assert get().status_code == 200
    provider.scope = replace(good)
    object.__delattr__(provider.scope, field)
    provider.visits.clear()
    reply = get()
    assert (reply.status_code, reply.json()["code"]) == (503, "current_authority_unknown")
    assert reply.json()["status"] == 503 and not provider.visits
    assert "no-store" in reply.headers["Cache-Control"] and b'"items"' not in reply.content


@pytest.mark.parametrize(
    ("missing", "changed", "value", "status"),
    [
        ("operations", "realm", "different", 503),
        ("permissions", "realm", "different", 503),
        ("expires_at", "realm", "different", 503),
        ("tenant_id", "realm", "different", 404),
        ("purpose", "expires_at", T0, 404),
        ("principal_scope_ref", "policy_epoch", None, 503),
        ("policy_permits", "realm", "different", 404),
    ],
)
def test_mixed_grant_evidence_preserves_classification_order(
    reader, missing, changed, value, status
):
    p, get = reader
    p.scope = replace(p.scope, **{changed: value})
    object.__delattr__(p.scope, missing)
    reply = get()
    assert (reply.status_code, reply.json()["code"]) == (
        status,
        "absent" if status == 404 else "current_authority_unknown",
    )
    assert not p.visits and b'"items"' not in reply.content


@pytest.mark.parametrize("side", ["prepared", "live"])
@pytest.mark.parametrize("field", tuple(GrantScope.__dataclass_fields__))
@pytest.mark.parametrize("release", ["buffer", "first", "next"])
def test_incomplete_grant_stops_prepared_read_at_its_release_boundary(
    reader, monkeypatch, side, field, release
):
    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    provider.second = replace(provider.scope)
    damaged = provider.scope if side == "prepared" else provider.second
    if release == "buffer":
        respond = production.RegistrationRead.response

        def response(read):
            object.__delattr__(damaged, field)
            return respond(read)

        monkeypatch.setattr(production.RegistrationRead, "response", response)
        reply = get()
        assert (reply.status_code, reply.json()["code"]) == (503, "current_authority_unknown")
        assert b'"items"' not in reply.content
    else:
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        parts = iter(get().streaming_content)
        if release == "next":
            assert len(next(parts)) == 64
        object.__delattr__(damaged, field)
        assert list(parts) == []


@pytest.mark.parametrize("replacement,expected", [(False, 401), (True, 503)])
def test_installation_continuity_precedes_expired_identity(
    reader, mount, monkeypatch, replacement, expected
):
    from engine.admin.admin01a1 import reader as production

    p, get = reader
    assert get().status_code == 200
    respond = production.RegistrationRead.response
    clock = T0
    monkeypatch.setattr(mount, "now", lambda: clock)

    def at_release(read):
        nonlocal clock
        clock += timedelta(days=2)
        if replacement:
            mount.provider = Scoped(replace(p.scope))
        return respond(read)

    monkeypatch.setattr(production.RegistrationRead, "response", at_release)
    reply = get()
    assert (
        reply.status_code == reply.json()["status"] == expected and b'"items"' not in reply.content
    )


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
def test_only_required_stored_subject_members_decide(reader, op_id, field):
    p, _ = reader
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


@pytest.mark.parametrize("field", tuple(Evidence.__dataclass_fields__))
def test_supplied_incomplete_maturity_refuses_whole_result(reader, field):
    p, get = reader
    assert get().status_code == 200
    object.__delattr__(p.proof, field)
    reply = get()
    assert reply.status_code == 503 and reply.json()["code"] == "current_authority_unknown"
    assert b"ARCH-C01" not in reply.content


@pytest.mark.parametrize(
    "method", ["available", "current", "visible_capabilities", "subject", "evidence"]
)
@pytest.mark.parametrize("error", [TimeoutError, ConnectionError])
def test_dependency_failure_uses_the_unavailable_problem(
    reader, mount, client, monkeypatch, method, error
):
    provider, get = reader
    assert get().status_code == 200
    with monkeypatch.context() as unavailable:
        unavailable.setattr(provider, "current", lambda *_: None)
        absent = get().json()
    assert (absent["status"], absent["code"]) == (503, "current_authority_unknown")

    def offline(*_):
        raise error("fixture dependency unavailable")

    target = mount.identity.control if method == "available" else provider
    monkeypatch.setattr(target, method, offline)
    client.raise_request_exception = False
    response = get()
    assert response.status_code == 503
    assert response.headers["Content-Type"] == "application/problem+json"
    assert "no-store" in response.headers["Cache-Control"]
    problem = response.json()
    assert problem.pop("request_id").startswith("req_")
    assert absent.pop("request_id").startswith("req_")
    assert problem == absent


@pytest.mark.parametrize("released", [0, 1])
@pytest.mark.parametrize("signal", ["timeout", "none"])
def test_current_dependency_loss_ends_the_mounted_stream(reader, monkeypatch, released, signal):
    from contextlib import closing

    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    monkeypatch.setattr(production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64))
    with closing(get()) as valid:
        chunks = list(valid.streaming_content)
    assert len(chunks) > released and valid.status_code == 200

    def unavailable(*_):
        if signal == "timeout":
            raise TimeoutError("fixture dependency unavailable")
        return None

    with closing(get()) as response:
        stream = iter(response.streaming_content)
        for index in range(released):
            assert next(stream) == chunks[index]
        monkeypatch.setattr(provider, "current", unavailable)
        try:
            stopped = next(stream, None) is None
        except TimeoutError:
            stopped = False
        assert stopped, "provider loss must end iteration normally at the next chunk"


def test_provider_programming_error_remains_diagnostic(reader, monkeypatch):
    provider, get = reader

    def broken(*_):
        raise TypeError("fixture provider implementation error")

    monkeypatch.setattr(provider, "current", broken)
    with pytest.raises(TypeError, match="fixture provider implementation error"):
        get()


@pytest.mark.parametrize(
    "member",
    ["intact", "operations", "permissions", "policy_epoch", "expires_at"],
)
@pytest.mark.parametrize("release", ["buffer", "first", "next"])
def test_release_needs_the_prepared_grant_unchanged_even_when_still_valid(
    reader, monkeypatch, release, member
):
    """REPAIR01D deliverable 5 row 8: the grant the result was prepared from must still equal the
    prepared copy at release. Here it changes in place to another individually valid grant while
    the provider's live answer is a distinct object equal to the prepared copy, so only that
    comparison decides; ``intact`` writes back an equal value and releases normally."""
    import json

    from engine.admin.admin01a1 import reader as production

    provider, get = reader
    provider.scope = replace(
        provider.scope,
        operations=frozenset({"arch_c01_4", "arch_c01_1", "c201_ui01_1"}),
        permissions=frozenset({"engine.operations.read", "engine.catalog.read"}),
    )
    provider.second = replace(provider.scope)
    held = provider.scope
    name, value = {
        "intact": ("operations", frozenset(held.operations)),
        "operations": ("operations", frozenset({"arch_c01_4", "c201_ui01_1"})),
        "permissions": ("permissions", frozenset({"engine.operations.read"})),
        "policy_epoch": ("policy_epoch", "fixture-epoch-2"),
        "expires_at": ("expires_at", T0 + timedelta(seconds=30)),
    }[member]
    expected = get()
    assert expected.status_code == 200 and b'"arch_c01_1"' in expected.content
    full = expected.content
    provider.calls = 0  # The next read is prepared from ``held``; its live answers are ``second``.
    answers = []
    answer = provider.current

    def current(context, realm, now):
        answers.append(answer(context, realm, now))
        return answers[-1]

    monkeypatch.setattr(provider, "current", current)

    def change():
        object.__setattr__(held, name, value)

    if release == "buffer":
        respond = production.RegistrationRead.response

        def response(read):
            change()
            return respond(read)

        monkeypatch.setattr(production.RegistrationRead, "response", response)
        reply = get()
        assert set(reply.headers["Cache-Control"].split(", ")) == {"private", "no-store"}
        if member == "intact":
            assert reply.status_code == 200 and reply.content == full
        else:
            problem = (503, "application/problem+json")
            assert (reply.status_code, reply.headers["Content-Type"]) == problem
            assert reply.json()["code"] == "current_authority_unknown"
            assert b'"items"' not in reply.content and b"arch_c01_1" not in reply.content
    else:
        monkeypatch.setattr(
            production, "LIMITS", replace(production.LIMITS, release_chunk_bytes=64)
        )
        streamed = get()
        assert streamed.status_code == 200 and streamed.streaming
        parts = iter(streamed.streaming_content)
        released = [next(parts)] if release == "next" else []
        assert all(len(chunk) == 64 for chunk in released)
        change()
        rest = list(parts)
        if member == "intact":
            assert b"".join(released + rest) == full
        else:
            assert rest == []
    # Only the prepared operand changed: the read was prepared from ``held`` and every live answer
    # was the distinct copy equal to the prepared grant.
    assert answers[0] is held and len(answers) > 2
    assert all(live is provider.second for live in answers[1:])
    # Each grant is individually valid: a fresh read prepared and released from the changed grant
    # alone succeeds and discloses exactly what that grant permits.
    provider.second, provider.calls = None, 0
    again = get()
    body = b"".join(again.streaming_content) if again.streaming else again.content
    assert again.status_code == 200 and json.loads(body)["policy_epoch"] == held.policy_epoch
    assert (b'"arch_c01_1"' in body) == (member != "operations")
