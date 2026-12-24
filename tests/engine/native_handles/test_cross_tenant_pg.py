"""Cross-tenant effects on the shared native identity (ADR-168 §5).

A native handle is a shared record (``tenant_private=false``) and the occurrence registry holds one
identity per native tuple, so a second tenant registering the same source row attaches its own
observation to the existing identity (never a fork, never a first-tenant lock-out, D-DISC01B-10).
What each tenant reads stays its own: the creating tenant's view lists only the attachments its own
registrations made, and the other tenant reads no handle it did not create. Synthetic fixture
state only.
"""

from __future__ import annotations

import pytest

from engine.canonical_commits import CommitRefusal
from engine.native_handles import read_handle
from tests.support.canonical_commits import TENANT
from tests.support.native_handles import SECOND_TENANT, NativeWorld, SecondTenant, accept

pytestmark = pytest.mark.pg

PERMIT = "source-record-permit-0007"


def test_a_second_tenant_attaches_its_observation_to_the_shared_identity(
    native_world: NativeWorld,
) -> None:
    accept(native_world)
    t2 = SecondTenant.seed(native_world)
    registered = t2.accept(t2.proposal(SecondTenant.permit_seed(PERMIT), "t2-attach", new=False))
    assert registered.handles == ((PERMIT, "C", 2, "attached"),)
    assert native_world.value(
        "SELECT count(*) FROM g2_contract.native_occurrence WHERE source_record_id = %s", PERMIT
    ) == 1  # fmt: skip
    assert native_world.value(
        "SELECT source_record_id FROM engine_p2.observation_subject"
        " WHERE observation_id = 'native-v2-t2'"
    ) == PERMIT  # fmt: skip


def test_each_tenant_reads_only_what_its_own_registrations_made(
    native_world: NativeWorld,
) -> None:
    accept(native_world)
    t2 = SecondTenant.seed(native_world)
    t2.accept(t2.proposal(SecondTenant.permit_seed(PERMIT), "t2-attach", new=False))
    view = read_handle(native_world.conn, TENANT, PERMIT)
    assert view is not None
    assert [(a.scope_id, a.observation_id, a.batch_id) for a in view.attachments] == [
        ("A", "native-v2-1", "native-batch-v2-1")
    ]
    assert read_handle(native_world.conn, SECOND_TENANT, PERMIT) is None


def test_a_second_identity_for_a_held_tuple_is_a_conflict_naming_no_other_tenant(
    native_world: NativeWorld,
) -> None:
    """The one registry answers a held tuple as held (an inherent existence answer of the global
    registry, ADR-168 §5); the refusal names neither the holder nor its tenant, scope or batch."""
    accept(native_world)
    t2 = SecondTenant.seed(native_world)
    body = t2.proposal(SecondTenant.permit_seed("t2-own-id"), "t2-fork", new=True)
    before = native_world.native_counts()
    with pytest.raises(CommitRefusal) as error:
        t2.accept(body)
    assert error.value.code == "tuple_collision"
    text = repr(error.value) + str(error.value)
    for hint in (PERMIT, TENANT, "native-batch-v2-1", "native-v2-1", '"A"'):
        assert hint not in text
    assert native_world.native_counts() == before
