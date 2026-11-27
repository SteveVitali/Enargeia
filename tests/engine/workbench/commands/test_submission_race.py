"""A key whose original is released between "known key?" and "reserve" is checked like a new key.

The interleaving is forced through a ledger seam: command A holds the key (reserved, its owner
running); command B reads the ledger and, right after that read, A's owner refuses and releases
the key. B must never be admitted without its own admission ``If-Match``, guard and budget root
(ADR-105 §1): before the repair B was admitted with the smuggled body and ran its owner.
"""

from __future__ import annotations

import pytest

from engine.workbench.commands import CommandLedger, Namespace, command_fingerprint
from engine.workbench.commands.wire import read_body
from tests.engine.workbench.commands.support import authoring_body, encoded, target
from tests.engine.workbench.support import T0


class InterleavedLedger(CommandLedger):
    """A ledger that runs ``hook`` once, right after the first read a submission makes."""

    def __init__(self, hook):
        super().__init__(T0)
        self._hook = hook

    def _fire(self):
        hook, self._hook = self._hook, None
        if hook is not None:
            hook()

    def outcome(self, namespace, now):
        try:
            return super().outcome(namespace, now)
        finally:
            self._fire()

    def reserve(self, *args, create=True, **kwargs):
        try:
            return super().reserve(*args, create=create, **kwargs)
        finally:
            if not create:
                self._fire()


def _namespace(context, key):
    return Namespace(
        context.principal_id,
        context.tenant_id,
        "synthetic",
        "e201_authoring_create",
        (),
        key,
    )


@pytest.mark.parametrize("variant", ["another-body", "same-command"])
def test_a_key_released_between_lookup_and_reserve_runs_every_new_key_check(
    command_world, signed_in, workbench_mount, variant
):
    """Same key, A in flight then released by its owner's refusal: B (another body with a forged
    If-Match, or A's exact command under a moved control generation) on an exhausted budget is
    refused and its owner never runs."""
    session, world, owner = command_world
    context = signed_in[1]
    tenant = context.tenant_id
    key = "key-race"
    etag = session.precondition(target(tenant)).json()["admission_etag"]
    body = authoring_body(tenant)
    if_match = etag
    if variant == "another-body":
        body["input"]["body"]["name"] = "smuggled definition"
        if_match = '"admit-forged"'
        a_fingerprint = "0" * 64  # A is another command under the same key
    else:
        a_fingerprint = command_fingerprint(
            principal_id=context.principal_id,
            tenant_id=tenant,
            realm="synthetic",
            method="POST",
            operation_id="e201_authoring_create",
            path_parameters=(),
            if_match=etag,
            input_body=read_body(encoded(body)).exact,
        )
    namespace = _namespace(context, key)
    ledger = InterleavedLedger(lambda: ledger.release(namespace))
    workbench_mount.command_state.ledger = ledger
    ledger.reserve(namespace, a_fingerprint, "p", "cmd-A", T0)  # A: owner running
    world.generation = 9
    world.roots = {"fixture-root": "exhausted"}

    response = session.author(body, key, if_match)

    assert response.status_code != 202, response.content
    assert response.status_code in (409, 412, 429, 503)
    assert owner.invocations == []
    assert ledger.outcome(namespace, T0) is None  # B recorded nothing


def test_a_released_key_is_created_only_after_its_new_key_checks(
    command_world, signed_in, workbench_mount
):
    """When A is released before B reads, B is a new key: its forged If-Match is 412 and the
    ledger records nothing."""
    session, _world, owner = command_world
    context = signed_in[1]
    namespace = _namespace(context, "key-free")
    ledger = InterleavedLedger(None)
    workbench_mount.command_state.ledger = ledger
    ledger.reserve(namespace, "0" * 64, "p", "cmd-A", T0)
    ledger.release(namespace)
    response = session.author(authoring_body(context.tenant_id), "key-free", '"admit-forged"')
    assert response.status_code == 412
    assert owner.invocations == [] and ledger.outcome(namespace, T0) is None
