"""The current mailbox is supported by retained, consumed owner evidence."""

from datetime import timedelta

import pytest

from engine.foundation.fund03 import identity

from .conftest import T0


@pytest.mark.parametrize(
    "fault",
    [
        "method_absent",
        "method_wrong",
        "challenge_ref_absent",
        "challenge_ref_type",
        "challenge_unresolved",
        "request_id",
        "purpose",
        "state",
        "principal_id",
        "mailbox_ref",
        "proof_kind",
        "proof_ref",
        "consumed_at",
        "verifier_index",
        "verifier_type",
        "missing_proof_purpose",
        "malformed_time",
        "proof_record_type",
    ],
)
def test_mailbox_resolver_checks_proof_without_redeeming(authority, owner, fault):
    a = authority
    p = a._principals[owner.principal_id]
    evidence = a._mailbox_evidence[p.verified_email_ref]
    proof = a._challenges[evidence["challenge_id"]]
    assert a.verified_mailbox(p.principal_id) == owner.mailbox
    if fault == "method_absent":
        del evidence["method"]
    elif fault == "method_wrong":
        evidence["method"] = "other"
    elif fault == "challenge_ref_absent":
        del evidence["challenge_id"]
    elif fault == "challenge_ref_type":
        evidence["challenge_id"] = []
    elif fault == "challenge_unresolved":
        del a._challenges[proof.request_id]
    elif fault == "verifier_type":
        proof.verifier = []
    elif fault == "missing_proof_purpose":
        del proof.purpose
    elif fault == "malformed_time":
        proof.consumed_at = "unknown"
    elif fault == "proof_record_type":
        a._challenges[proof.request_id] = {}
    elif fault == "verifier_index":
        del a._challenge_by_verifier[proof.verifier]
    else:
        wrong = {
            "request_id": "other",
            "purpose": "reset_password",
            "state": "pending",
            "principal_id": "other",
            "mailbox_ref": "other",
            "proof_kind": "other",
            "proof_ref": "other",
            "consumed_at": None,
        }
        setattr(proof, fault, wrong[fault])
    assert a.verified_mailbox(p.principal_id) is None
    assert a._eligible_owner(p) is None


def test_consumed_change_proof_survives_password_changes_and_expiry(authority, owner):
    a = authority
    actor = a.authenticate_session(owner.reauth_session, T0)
    mailbox = "replacement@example.invalid"
    message = a.request_email_change(actor, mailbox, T0, "fixture")
    a.complete_email_change(message.code, "change", T0)
    later = T0 + timedelta(days=2)
    assert a.verified_mailbox(owner.principal_id) == mailbox
    reset = a.request_password_reset(mailbox, later, "fixture")
    result = a.reset_password_token(reset.code, owner.password, "reset", later)
    assert (
        a.reset_password_token(reset.code, owner.password, "reset", later + timedelta(days=1))
        == result
    )
    assert (
        a.login(mailbox, owner.password, later, "fixture").metadata["principal_id"]
        == owner.principal_id
    )


def test_unverified_mailbox_stops_initiation_fresh_reset_and_acknowledgement(
    authority, owner, monkeypatch
):
    a = authority
    first = a.request_password_reset(owner.mailbox, T0, "fixture")
    a.reset_password_token(first.code, owner.password, "first", T0)
    fresh = a.request_password_reset(owner.mailbox, T0, "fixture")
    p = a._principals[owner.principal_id]
    del a._mailbox_evidence[p.verified_email_ref]["method"]

    def stop(*_):
        pytest.fail("mailbox evidence lost before protected effect")

    monkeypatch.setattr(a, "_challenge", stop)
    monkeypatch.setattr(a, "_consume", stop)
    monkeypatch.setattr(identity, "_hash", stop)
    assert a.request_ordinary_reset(owner.mailbox, T0, "other-client")[1] is None
    with pytest.raises(identity.SafeFailure):
        a.complete_password_reset(fresh.code, owner.password, "fresh", T0)
    with pytest.raises(identity.SafeFailure):
        a.reset_password_token(first.code, owner.password, "first", T0)
