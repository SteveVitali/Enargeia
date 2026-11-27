"""A prepared registration read rechecks current authority at every release boundary (the buffered
response, the first chunk and each later chunk): a lost subject eligibility, malformed actor or
epoch, incomplete or changed grant, retired provider, expired identity or lost dependency stops
the bytes at that boundary, and an intact read releases them all.
"""

from __future__ import annotations

import json
from contextlib import closing
from dataclasses import replace
from datetime import timedelta

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.registration import GrantScope, ReadFailure, Subject
from tests.engine.workbench.support import T0, ScopedProvider, TextSubclass


def test_large_authorized_registration_rechecks_before_every_chunk(registration_reader):

    from engine.security import LIMITS

    p, get = registration_reader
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


def test_retiring_provider_during_large_read_stops_the_bound_stream(
    registration_reader, workbench_mount
):
    p, get = registration_reader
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
    workbench_mount.provider = None
    assert list(parts) == []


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
def test_subject_eligibility_at_each_release(
    registration_reader, key, change, guard, boundary, monkeypatch
):
    from engine.workbench import registration as production

    provider, mounted_get = registration_reader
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
        response = production.RegistrationRead.release

        def change_before_release(pending):
            provider.subjects[key] = revoked
            try:
                return response(pending)
            except ReadFailure as failure:
                assert failure.guard == guard
                raise

        monkeypatch.setattr(production.RegistrationRead, "release", change_before_release)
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


@pytest.mark.parametrize("boundary", ["initial", "buffered", "first_chunk", "later_chunk"])
@pytest.mark.parametrize("value", [True, 17, {}, TextSubclass("independent"), "x" * 257])
def test_malformed_actor_at_each_metadata_boundary(
    registration_reader, monkeypatch, boundary, value
):
    from engine.workbench import registration as production

    provider, get = registration_reader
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
        response_method = production.RegistrationRead.release

        def at_response(read):
            invalidate()
            return response_method(read)

        monkeypatch.setattr(production.RegistrationRead, "release", at_response)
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


@pytest.mark.parametrize("boundary", ["buffered", "first_chunk", "later_chunk"])
def test_epoch_rechecked_before_releasing_prepared_bytes(
    registration_reader, monkeypatch, boundary
):
    from engine.workbench import registration as production

    provider, get = registration_reader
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
        method = production.RegistrationRead.release

        def changed(read):
            invalidate()
            return method(read)

        monkeypatch.setattr(production.RegistrationRead, "release", changed)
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


@pytest.mark.parametrize("side", ["prepared", "live"])
@pytest.mark.parametrize("field", tuple(GrantScope.__dataclass_fields__))
@pytest.mark.parametrize("release", ["buffer", "first", "next"])
def test_incomplete_grant_stops_prepared_read_at_its_release_boundary(
    registration_reader, monkeypatch, side, field, release
):
    from engine.workbench import registration as production

    provider, get = registration_reader
    provider.second = replace(provider.scope)
    damaged = provider.scope if side == "prepared" else provider.second
    if release == "buffer":
        respond = production.RegistrationRead.release

        def response(read):
            object.__delattr__(damaged, field)
            return respond(read)

        monkeypatch.setattr(production.RegistrationRead, "release", response)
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


@pytest.mark.parametrize(
    "member",
    ["intact", "operations", "permissions", "policy_epoch", "expires_at"],
)
@pytest.mark.parametrize("release", ["buffer", "first", "next"])
def test_release_needs_the_prepared_grant_unchanged_even_when_still_valid(
    registration_reader, monkeypatch, release, member
):
    """The grant the result was prepared from must still equal the prepared copy at release.
    Here it changes in place to another individually valid grant while the provider's live answer
    is a distinct object equal to the prepared copy, so only that comparison decides; ``intact``
    writes back an equal value and releases normally (REPAIR01D deliverable 5 row 8)."""

    from engine.workbench import registration as production

    provider, get = registration_reader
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
        respond = production.RegistrationRead.release

        def response(read):
            change()
            return respond(read)

        monkeypatch.setattr(production.RegistrationRead, "release", response)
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


@pytest.mark.parametrize("replacement,expected", [(False, 401), (True, 503)])
def test_installation_continuity_precedes_expired_identity(
    registration_reader, workbench_mount, monkeypatch, replacement, expected
):
    from engine.workbench import registration as production

    p, get = registration_reader
    assert get().status_code == 200
    respond = production.RegistrationRead.release
    clock = T0
    monkeypatch.setattr(workbench_mount, "now", lambda: clock)

    def at_release(read):
        nonlocal clock
        clock += timedelta(days=2)
        if replacement:
            workbench_mount.provider = ScopedProvider(replace(p.scope))
        return respond(read)

    monkeypatch.setattr(production.RegistrationRead, "release", at_release)
    reply = get()
    assert (
        reply.status_code == reply.json()["status"] == expected and b'"items"' not in reply.content
    )


@pytest.mark.parametrize("released", [0, 1])
@pytest.mark.parametrize("signal", ["timeout", "none"])
def test_current_dependency_loss_ends_the_mounted_stream(
    registration_reader, monkeypatch, released, signal
):

    from engine.workbench import registration as production

    provider, get = registration_reader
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
