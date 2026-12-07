"""Every reference and link of a job answer fits its 256-character field, whatever the identifiers.

A job, root or cancellation scope may have a 256-character identifier; the documents recorded
about it and the status link are bounded, and a receipt the protocol could not represent is
refused before its act commits, never reported unknown after it.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.execution import Usage, claim, document_identity, register_job
from engine.workbench.jobs import owner as owner_module
from tests.engine.workbench.jobs.support import refusal_of
from tests.support.execution import plan

pytestmark = pytest.mark.pg


def _long(world, letter):
    return (letter + world.uid).ljust(250, letter)


def _admit(world, job, root):
    """Admit ``job`` under ``root``, every other identifier short."""
    made = plan("short", scope_id=world.scope_id, tenant_id=world.tenant_id, ledger_id=root,
                lease_key=f"lease-{world.uid}", effect_key=f"effect-{root[:99]}",
                cancellation=f"cancel-{root[:99]}")  # fmt: skip
    with world.admin() as conn:
        register_job(conn, replace(made, job_id=job), world.authority, world.context(conn))


def _cancelled(world, scope):
    return world.value(
        "SELECT cancelled FROM j1_contract.cancellation_scope WHERE cancellation_scope_id=%s", scope
    )


def test_cancelling_a_long_named_scope_is_answered_as_done(jobs_http):
    """The cancellation is committed and its receipt says so, with a bounded audit reference."""
    world = jobs_http.world
    scope, job = _long(world, "c"), f"job-lc-{world.uid}"
    world.admit(job, changes={"cancellation_scope_id": scope})
    response, _, _ = jobs_http.command(
        "arch_c11_6", jobs_http.target(job), job, budget_root=f"ledger-{job}"
    )
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert receipt["state"] == "cancelled" and len(receipt["audit_ref"]["id"]) <= 256
    history = jobs_http.json("arch_c11_3", job)["items"]
    assert receipt["audit_ref"]["id"] in {entry["after_ref"]["id"] for entry in history}


def _fields(value):
    """Every reference identifier, status link and link target in a served document."""
    if isinstance(value, dict):
        for name, member in value.items():
            if name in ("id", "status_url", "resource_id", "line_id"):
                yield member
            yield from _fields(member)
    elif isinstance(value, list):
        for member in value:
            yield from _fields(member)


def test_every_read_of_a_long_named_job_and_root_is_bounded(jobs_http):
    """The job, its history, attempts and effects, and its root's record and history all stay
    inside their fields after an attempt, so no view refuses the page."""
    world = jobs_http.world
    job, root = _long(world, "j"), _long(world, "r")
    _admit(world, job, root)
    with world.admin() as conn:
        claim(conn, job, "attempt-1", Usage.of(attempts=1), world.context(conn))
    reads = [(op, job) for op in ("arch_c11_2", "arch_c11_3", "arch_c11_9", "arch_c11_10")]
    reads += [(op, root) for op in ("arch_c12_2", "arch_c12_3")]
    reads += [("arch_c11_1", ""), ("arch_c12_1", "")]
    for operation_id, identifier in reads:
        found = list(_fields(jobs_http.json(operation_id, identifier)))
        assert found or operation_id == "arch_c11_9"  # an attempt has no reference
        assert all(type(f) is str and 1 <= len(f) <= 256 for f in found), operation_id


def test_the_status_link_is_an_encoded_path_or_its_pattern(jobs_http):
    """An identifier with reserved characters is percent-encoded; one too long for the field or
    with a slash is left to the route's pattern beside the operation's own ``job_id``."""
    world = jobs_http.world
    for job, link in (
        (f"job a?b#{world.uid}", f"/v1/engine/jobs/job%20a%3Fb%23{world.uid}"),
        (f"a/b{world.uid}", "/v1/engine/jobs/{id}"),  # no path segment routes a slash
        ("..", "/v1/engine/jobs/{id}"),  # a client resolves a dot segment
        (_long(world, "j"), "/v1/engine/jobs/{id}"),
    ):
        _admit(world, job, f"ledger-{len(job)}-{world.uid}")
        page = jobs_http.json("arch_c11_1")
        (operation,) = [i["operation"] for i in page["items"] if i["spec"]["job_id"] == job]
        assert (operation["status_url"], operation["job_id"]) == (link, job)


def test_a_receipt_that_cannot_be_represented_is_refused_before_the_commit(jobs_http, monkeypatch):
    """The act's receipt names a reference over its bound (declared fault-injection seam:
    ``owner.document_identity``): the command is refused and the scope is not cancelled."""
    world = jobs_http.world
    job = f"job-rr-{world.uid}"
    world.admit(job)
    monkeypatch.setattr(owner_module, "document_identity", lambda *parts: "x" * 257)
    body = jobs_http.target(job)
    refused = refusal_of(jobs_http, "arch_c11_6", body, job, budget_root=f"ledger-{job}")
    assert refused == (422, "receipt_unrepresentable")
    assert _cancelled(world, f"cancel-{job}") is False


def test_document_identities_are_bounded_and_never_meet():
    """Readable up to the bound, then a digest reference that differs for different parts and
    that no readable identity can equal."""
    assert document_identity("cancellation", "c", "1") == "cancellation:c:1"
    long = document_identity("cancellation", "c" * 250, "1")
    assert len(long) <= 256 and long.startswith("cancellation-sha256:")
    others = {document_identity("cancellation", "c" * 250, "2"),
              document_identity("cancellation", "c" * 249 + "d", "1")}  # fmt: skip
    assert len({long, *others}) == 3
    assert not document_identity("cancellation", long.split(":")[1], "1").startswith(
        "cancellation-sha256:"
    )
