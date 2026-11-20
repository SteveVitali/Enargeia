"""Restricted record input is classified before it reaches the replay index."""

import pytest

from engine.foundation.fund03.identity import SafeFailure

from .conftest import T0
from .test_challenge_transitions import stores


@pytest.mark.parametrize(
    ("key", "action", "outcome"),
    [
        ("", "change_password", "invalid_request"),
        ("x" * 257, "change_password", "invalid_request"),
        ([], "change_password", "invalid_request"),
        (None, "change_password", "invalid_request"),
        ("\ud800", "change_password", "invalid_request"),
        ("x", "change_password", "conflict"),
        ("🌍" * 256, "change_password", "conflict"),
        ("x", "", "invalid_request"),
        ("x", "grant_admin", "invalid_request"),
        ("x", [], "invalid_request"),
        ("x", None, "invalid_request"),
        ("x", "change_mfa", "refused"),
        ("x", "change_membership", "refused"),
        ("x", "issue_key", "refused"),
    ],
)
def test_stale_account_action_inputs(authority, owner, key, action, outcome):
    actor = authority.authenticate_session(owner.reauth_session, T0)
    before = stores(authority)
    try:
        record, grant = authority.apply_account_action(
            actor,
            action,
            expected_auth_generation=actor.auth_generation + 1,
            expected_principal_generation=actor.principal_generation,
            idempotency_key=key,
            now=T0,
        )
    except SafeFailure as error:
        assert error.status == 400
        actual = error.code
    else:
        assert grant is None
        assert (record["action"], record["idempotency_key"]) == (action, key)
        actual = record["state"]
    assert stores(authority) == before
    assert actual == outcome
