"""Admission ETags: short-lived, bound to every current dependency, never a wildcard, and for a
resource action bound to the target's current head (E201 x-precondition-protocol)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from engine.security import DigestKey
from engine.workbench.commands import (
    ADMISSION_LIFETIME,
    AdmissionBinding,
    AdmissionBook,
    CommandRefusal,
    PathParameter,
    TargetHead,
)
from tests.engine.workbench.commands.support import target

NOW = datetime(2026, 1, 1, tzinfo=UTC)  # future-ok: synthetic: fixed test clock
BINDING = AdmissionBinding("p", "t", "synthetic", "purpose", "op", (), "d" * 64, "3", 3, None, ())


def test_an_issued_admission_verifies_only_within_its_lifetime():
    """The ETag admits until at most 300 seconds after issue, then it is stale."""
    book = AdmissionBook(DigestKey.generate())
    admission = book.issue(BINDING, NOW)
    assert (
        admission.expires_at - admission.issued_at == ADMISSION_LIFETIME <= timedelta(seconds=300)
    )
    assert book.verify(admission.etag, BINDING, NOW + timedelta(seconds=299), "k") == admission
    with pytest.raises(CommandRefusal) as stale:
        book.verify(admission.etag, BINDING, NOW + ADMISSION_LIFETIME, "k")
    assert stale.value.status == 412


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"policy_epoch": "4"}, id="policy-epoch"),
        pytest.param({"control_generation": 4}, id="control-generation"),
        pytest.param({"target_etag": '"v2"'}, id="target-head"),
        pytest.param({"principal_id": "q"}, id="principal"),
        pytest.param({"path_parameters": (PathParameter("id", "x"),)}, id="path"),
        pytest.param({"schema_digest": "e" * 64}, id="schema"),
    ],
)
def test_any_changed_dependency_makes_the_admission_stale(change):
    """The token is bound to the whole binding: any change is 412."""
    book = AdmissionBook(DigestKey.generate())
    admission = book.issue(BINDING, NOW)
    with pytest.raises(CommandRefusal) as stale:
        book.verify(admission.etag, replace(BINDING, **change), NOW, "k")
    assert (stale.value.status, stale.value.code) == (412, "stale_version")


def test_a_restarted_book_knows_no_earlier_token():
    """Another book (a restarted process, another key) never admits a token it did not issue."""
    admission = AdmissionBook(DigestKey.generate()).issue(BINDING, NOW)
    with pytest.raises(CommandRefusal):
        AdmissionBook(DigestKey.generate()).verify(admission.etag, BINDING, NOW, "k")


def test_a_full_book_refuses_rather_than_forgetting():
    """Capacity full of unexpired tokens gives 429; expired ones make room."""
    book = AdmissionBook(DigestKey.generate(), capacity=1)
    book.issue(BINDING, NOW)
    with pytest.raises(CommandRefusal) as full:
        book.issue(replace(BINDING, purpose="other"), NOW)
    assert full.value.status == 429
    book.issue(replace(BINDING, purpose="other"), NOW + ADMISSION_LIFETIME)


@pytest.fixture
def suspend_world(command_world, workbench_mount):
    """The journey's resource action ``sem_c10_5`` with a fake owner installed."""
    session, world, _owner = command_world
    workbench_mount.command_registry = workbench_mount.command_registry.with_handler(
        "sem_c10_5", lambda invocation: pytest.fail("not submitted here")
    )
    world.scope = replace(
        world.scope,
        operations=world.scope.operations | {"sem_c10_5"},
        permissions=world.scope.permissions | {"engine.meaning.suspend"},
    )
    return session, world


def test_a_resource_action_binds_the_current_target_head(suspend_world, signed_in):
    """A resource precondition carries the target's current ETag and owner heads; before the
    target exists it is a 404, never invented target state."""
    session, world = suspend_world
    body = target(signed_in[1].tenant_id, "sem_c10_5", [("id", "activation-2")])
    absent = session.precondition(body)
    assert absent.status_code == 404
    world.heads[("sem_c10_5", (PathParameter("id", "activation-2"),))] = TargetHead('"v1"', ())
    present = session.precondition(body).json()
    assert present["rule"] == "resource_and_admission"
    assert present["target_exists"] is True and present["target_etag"] == '"v1"'


def test_precondition_path_bindings_must_be_the_declared_names(suspend_world, signed_in):
    """The path parameters are exactly the operation's declared names (400 otherwise)."""
    session, _world = suspend_world
    body = target(signed_in[1].tenant_id, "sem_c10_5", [("other", "x")])
    assert session.precondition(body).status_code == 400


def test_precondition_without_the_target_permission_is_forbidden(command_world, signed_in):
    """The bootstrap needs engine.commands.inspect and the target operation's permission."""
    session, world, _owner = command_world
    world.scope = replace(
        world.scope, permissions=world.scope.permissions - {"engine.commands.inspect"}
    )
    assert session.precondition(target(signed_in[1].tenant_id)).status_code == 403


def test_precondition_for_an_uninstalled_owner_is_unavailable(command_world, signed_in):
    """A mutation whose owner is not installed has no admission (typed 503)."""
    session, world, _owner = command_world
    world.scope = replace(
        world.scope,
        operations=world.scope.operations | {"e201_filters_create"},
        permissions=world.scope.permissions | {"engine.catalog.configure"},
    )
    response = session.precondition(target(signed_in[1].tenant_id, "e201_filters_create"))
    assert response.status_code == 503 and response.json()["code"] == "dependency_unavailable"


def test_one_admission_admits_one_key():
    """The first key that verifies takes the admission; another key with it is stale (412)."""
    book = AdmissionBook(DigestKey.generate())
    admission = book.issue(BINDING, NOW)
    book.verify(admission.etag, BINDING, NOW, "first")
    book.verify(admission.etag, BINDING, NOW, "first")
    with pytest.raises(CommandRefusal) as used:
        book.verify(admission.etag, BINDING, NOW, "second")
    assert (used.value.status, used.value.guard) == (412, "admission_used")


def test_one_principal_cannot_exhaust_the_book():
    """A principal holds at most its quota of unexpired admissions; others still get theirs."""
    from engine.workbench.commands.admission import ADMISSION_PER_PRINCIPAL

    book = AdmissionBook(DigestKey.generate())
    for n in range(ADMISSION_PER_PRINCIPAL):
        book.issue(replace(BINDING, purpose=f"p{n}"), NOW)
    with pytest.raises(CommandRefusal) as quota:
        book.issue(replace(BINDING, purpose="over"), NOW)
    assert quota.value.guard == "admission_quota"
    book.issue(replace(BINDING, principal_id="other"), NOW)
