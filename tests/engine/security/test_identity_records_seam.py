"""The identity store's durable records seam without a database (ADR-215): a refused write
restores the act, an unknown write or read outcome fails the authority closed, and the stored rows
decide every check.

The backend here is a fake ``IdentityRecords`` that answers the authority's own in-process rows
unless a test changes one field, so each check below is decided by exactly that stored field.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from psycopg.pq import TransactionStatus

from engine.database.identity_records import IdentityRecordStore
from engine.security import (
    DigestKey,
    IdentityAuthority,
    IdentityChange,
    IdentityRecordsUnavailable,
    StoredIdentity,
)
from engine.security.identity.store import snapshot
from tests.engine.security.identity.support import make_owner, refused
from tests.engine.security.support import ORIGIN, T0, AlwaysAvailable

UNAVAILABLE = ("identity_store_unavailable", 503)


class FakeRecords:
    """A durable backend that stores nothing and answers the authority's own rows."""

    durable = True

    def __init__(self) -> None:
        self.authority: IdentityAuthority | None = None
        self.persisted: list[IdentityChange] = []
        self.write_failure: Exception | None = None
        self.read_failure: Exception | None = None
        self.changed: dict[str, Any] = {}

    def persist(self, change: IdentityChange) -> None:
        if self.write_failure is not None:
            raise self.write_failure
        self.persisted.append(change)

    def current(
        self,
        principal_id: str,
        tenant_id: str,
        *,
        membership_id: str | None = None,
        credential_id: str | None = None,
    ) -> StoredIdentity:
        if self.read_failure is not None:
            raise self.read_failure
        a = self.authority
        assert a is not None
        p, t = a._principals[principal_id], a._tenants[tenant_id]
        m = a._memberships.get(membership_id or "")
        c = a._credentials.get(credential_id or "")
        fields = {
            "principal_state": p.state,
            "principal_generation": p.security_generation,
            "tenant_state": t.state,
            "tenant_auth_generation": t.auth_generation,
            "membership_state": m.state if m else None,
            "membership_revision": m.scope_revision if m else None,
            "credential_state": c.state if c else None,
            "credential_principal_generation": c.principal_generation if c else None,
            "credential_tenant_generation": c.tenant_generation if c else None,
        }
        return StoredIdentity(**{**fields, **self.changed})


@pytest.fixture
def records() -> FakeRecords:
    return FakeRecords()


@pytest.fixture
def durable(records: FakeRecords) -> IdentityAuthority:
    a = IdentityAuthority(
        DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable(), store=records
    )
    records.authority = a
    return a


def test_each_act_hands_the_backend_its_changes(durable: IdentityAuthority, records: FakeRecords):
    make_owner(durable)
    kinds = {change.kind for act in records.persisted for change in act.changes}
    assert {"tenant", "principal", "membership", "credential", "mailbox_verification"} <= kinds


def test_a_refused_write_restores_the_act_and_keeps_serving(
    durable: IdentityAuthority, records: FakeRecords
) -> None:
    owner = make_owner(durable)
    records.write_failure = IdentityRecordsUnavailable("refused", unknown=False)
    before = snapshot(durable)
    failure = refused(durable.logout, owner.session, T0)
    assert (failure.code, failure.status) == UNAVAILABLE
    assert snapshot(durable) == before
    assert durable._records_broken is False
    records.write_failure = None
    durable.logout(owner.session, T0)
    assert refused(durable.authenticate_session, owner.session, T0).status == 401


def test_an_unknown_write_outcome_fails_the_authority_closed(
    durable: IdentityAuthority, records: FakeRecords
) -> None:
    owner = make_owner(durable)
    records.write_failure = IdentityRecordsUnavailable("lost", unknown=True)
    assert (refused(durable.logout, owner.session, T0).code) == UNAVAILABLE[0]
    records.write_failure = None
    failure = refused(durable.authenticate_session, owner.reauth_session, T0)
    assert (failure.code, failure.status) == UNAVAILABLE


def test_an_unknown_read_outcome_fails_the_authority_closed(
    durable: IdentityAuthority, records: FakeRecords
) -> None:
    owner = make_owner(durable)
    records.read_failure = IdentityRecordsUnavailable("lost", unknown=True)
    assert refused(durable.authenticate_session, owner.session, T0).code == UNAVAILABLE[0]
    records.read_failure = None
    failure = refused(durable.authenticate_session, owner.session, T0)
    assert (failure.code, failure.status) == UNAVAILABLE


def test_a_refused_read_is_unavailable_but_not_closed(
    durable: IdentityAuthority, records: FakeRecords
) -> None:
    owner = make_owner(durable)
    records.read_failure = IdentityRecordsUnavailable("refused", unknown=False)
    assert refused(durable.authenticate_session, owner.session, T0).code == UNAVAILABLE[0]
    records.read_failure = None
    assert durable.authenticate_session(owner.session, T0).principal_id == owner.principal_id


def test_the_stored_credential_decides_authentication_and_current_authority(
    durable: IdentityAuthority, records: FakeRecords
) -> None:
    owner = make_owner(durable)
    context = durable.authenticate_session(owner.session, T0)
    records.changed = {"credential_state": "revoked"}
    assert refused(durable.authenticate_session, owner.session, T0).status == 401
    assert durable.current_authority(context).credential_state is None
    records.changed = {}
    assert durable.current_authority(context).credential_state == "active"


@pytest.mark.parametrize(
    "changed",
    [
        {"membership_state": "revoked"},
        {"principal_state": "suspended"},
        {"membership_revision": 99},
    ],
)
def test_the_stored_membership_decides_the_membership_generation(
    durable: IdentityAuthority, records: FakeRecords, changed: dict[str, Any]
) -> None:
    owner = make_owner(durable)
    revision = durable.membership_generation(owner.principal_id, owner.tenant_id)
    assert type(revision) is int
    records.changed = changed
    assert durable.membership_generation(owner.principal_id, owner.tenant_id) is None


class _Connection:
    def __init__(self, status: TransactionStatus) -> None:
        self.info = SimpleNamespace(transaction_status=status)

    def transaction(self) -> Any:
        raise AssertionError("no transaction may be opened")

    def execute(self, *args: object) -> Any:
        raise AssertionError("no statement may run")


@pytest.mark.parametrize(
    ("nested", "status", "word"),
    [(True, TransactionStatus.IDLE, "idle"), (False, TransactionStatus.INTRANS, "inside")],
)
def test_the_record_store_refuses_a_connection_in_the_wrong_state(
    nested: bool, status: TransactionStatus, word: str
) -> None:
    """An idle-connection store never writes inside a caller's transaction, and a nested store
    never commits on its own (the ADR-132 rule)."""
    store = IdentityRecordStore(
        _Connection(status),  # type: ignore[arg-type]
        policy_binding_id="vr-policy", retention_disposition_id="vr-retention", nested=nested,
    )  # fmt: skip
    with pytest.raises(IdentityRecordsUnavailable, match=word) as refusal:
        store.current("prn_any", "tnt_any")
    assert refusal.value.unknown is False
