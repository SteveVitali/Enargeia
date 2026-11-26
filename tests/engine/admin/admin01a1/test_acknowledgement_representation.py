"""Public account result representation, checked without applying any malformed transaction."""

import sys

import pytest
from django.template.loader import render_to_string

from engine.foundation.fund03.identity import SafeFailure, _public_result_supported

from .test_mount import MAILBOX


@pytest.mark.parametrize("purpose", ["verify_email", "reset_password"])
@pytest.mark.parametrize("historical", [False, True])
def test_wire_classifier_checks_the_generation_it_will_acknowledge(mount, purpose, historical):
    owner = mount.identity
    now = mount.now()
    message = owner.begin_signup(MAILBOX, now, "fixture")
    if purpose == "reset_password":
        owner.verify_mailbox_token(message.code, "first", now)
        message = owner.request_password_reset(MAILBOX, now, "fixture")
    if historical:
        if purpose == "verify_email":
            owner.verify_mailbox_token(message.code, "receipt", now)
        else:
            owner.reset_password_token(message.code, "holder selected password", "receipt", now)
    with owner._lock:
        row = owner._proof_row(message.code, purpose)
        principal = owner._principals[row.principal_id]
        limit = sys.get_int_max_str_digits()
        assert limit > 0
        largest = 10**limit - 1
        for result in (largest - 1, largest, largest + 1):
            if historical:
                row.committed_generation = result
            else:
                row.expected_principal_generation = principal.security_generation = result - 1
            if result > largest:
                with pytest.raises(SafeFailure) as refused:
                    owner._wire_challenge(message.code, purpose, "receipt", now)
                assert (refused.value.code, refused.value.status) == ("proof_required", 403)
            else:
                assert owner._wire_challenge(message.code, purpose, "receipt", now) is row
                html = render_to_string(
                    "account.html",
                    {"done": True, "request_id": row.public_request_id, "generation": result},
                )
                assert f'data-generation="{result}"' in html
            # The private caller consumes its own result shape.
            assert owner._wire_challenge(message.code, purpose, "receipt", now, public=False) is row


@pytest.mark.parametrize("request_id", ["req_A\rB", "req_A\0B"])
def test_browser_unrepresentable_ids_are_refused_on_public_checks(mount, request_id):
    owner = mount.identity
    now = mount.now()
    message = owner.begin_signup(MAILBOX, now, "fixture")
    with owner._lock:
        row = owner._proof_row(message.code, "verify_email")
        ordinary = row.public_request_id
        for historical in (False, True):
            if historical:
                owner.verify_mailbox_token(message.code, "receipt", now)
            row.public_request_id = request_id
            with pytest.raises(SafeFailure) as refused:
                owner._wire_challenge(message.code, "verify_email", "receipt", now)
            assert (refused.value.code, refused.value.status) == ("proof_required", 403)
            assert (
                owner._wire_challenge(message.code, "verify_email", "receipt", now, public=False)
                is row
            )
            row.public_request_id = ordinary


def test_public_result_keeps_exact_generation_type():
    assert _public_result_supported("req_example", 0)
    for value in (None, -1, False, 0.0):
        assert not _public_result_supported("req_example", value)
