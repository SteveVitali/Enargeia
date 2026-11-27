"""The registration reader needs a callable current-control witness before it reads anything.

Moved from the security tests (FOUNDATION-TESTS-08): it exercises the workbench reader, so it
lives with the workbench. The authority and owner are built as the security tests build them: a
fixture witness that answers "available" and one verified synthetic owner with a session.
"""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from engine.security import DigestKey, IdentityAuthority

# Deliberate copies of the security tests' fixture values (tests/engine/security/conftest.py).
ORIGIN = "https://app.example.test"
T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
MAILBOX = "mbx_reader_control_witness"
PASSWORD = "synthetic-reader-control-witness-password"


class AlwaysAvailable:
    """Fixture current-control witness (positive control only)."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


@pytest.fixture
def authority():
    return IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable())


@pytest.fixture
def owner(authority):
    """One verified synthetic owner and an active session secret."""
    delivery = authority.begin_signup(MAILBOX, T0, client_key=f"ip-{MAILBOX}")
    authority.verify_mailbox(delivery.code, PASSWORD, f"rk-{MAILBOX}", T0)
    session = authority.login(MAILBOX, PASSWORD, T0, client_key=f"ip-{MAILBOX}").secret
    return SimpleNamespace(session=session)


@pytest.mark.parametrize("control", ["callable", "absent", "not_callable"])
def test_registration_reader_needs_a_callable_control_witness(authority, owner, control):
    from engine.workbench import registration

    a = authority
    context = a.authenticate_session(owner.session, T0)
    asked = []

    class Provider:
        def current(self, *args):
            asked.append(args)

    if control == "absent":
        a.control = object()
    elif control == "not_callable":
        a.control = SimpleNamespace(available=True)
    with pytest.raises(registration.ReadFailure) as refused:
        registration._current(a, context, "fixture-realm", Provider(), T0)
    if control == "callable":  # valid neighbor: the witness answers and the provider is asked
        assert asked and refused.value.guard == "scope"
        return
    failure = refused.value
    assert (failure.status, failure.code, failure.guard) == (
        503,
        "current_authority_unknown",
        "control",
    )
    assert asked == []
