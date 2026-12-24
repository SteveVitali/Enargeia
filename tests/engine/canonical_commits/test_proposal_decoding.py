"""The CanonicalChangeProposal v2 decoder refuses before any lock or lookup (D201 §4.5)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, allocation_key, decode_proposal
from tests.support.canonical_commits import (
    accepted_proposal,
    d201_example,
    decoded,
    refingerprint,
)


def refused(body: Any) -> CommitRefusal:
    with pytest.raises(CommitRefusal) as caught:
        decode_proposal(body)
    return caught.value


def test_schema_example_21_duplicate_a_missing_b_is_refused_before_locks() -> None:
    """D201 schema example 21 (missing-B-participant) is schema-valid, yet two participants for
    scope A and none for B is not one job per owning scope: the decoder refuses it as a pure
    function, before any database statement could run."""
    example = d201_example(21)
    assert example["schema_valid"] is True
    refusal = refused(example["instance"])
    assert (refusal.code, refusal.disposition) == ("participant_set", "invalid")


def test_schema_example_23_decodes_with_its_stable_effect_identity() -> None:
    """D201 schema example 23 (refenced-same-effect) keeps the accepted effect's fingerprint: the
    refreshed attempt (fence 2, attempt-2) is outside ``canonical-change/2``."""
    proposal = decode_proposal(d201_example(23)["instance"])
    accepted = decode_proposal(accepted_proposal())
    assert (
        proposal.fingerprint == accepted.fingerprint == d201_example(21)["instance"]["fingerprint"]
    )
    assert [p.fence for p in proposal.participants] == [2, 2]
    assert proposal.attempt_id == "attempt-2"
    assert proposal.owning_scopes == ("A", "B")


def test_a_fingerprint_that_is_not_the_effects_digest_is_refused() -> None:
    """The fingerprint is verified before any lookup: a changed effect under the old fingerprint
    is refused."""
    body = accepted_proposal()
    body["effect"]["effect_key"] = "accept-AB-changed"
    assert refused(body).code == "fingerprint_mismatch"


def test_an_unordered_effect_is_refused_never_repaired() -> None:
    """Owning scopes out of ascending order are refused rather than sorted."""
    body = accepted_proposal()
    body["effect"]["owning_scope_ids"] = ["B", "A"]
    assert refused(body).code == "noncanonical_order"


def test_a_schema_invalid_body_names_its_failing_members() -> None:
    body = accepted_proposal()
    body["effect"]["impact_complete"] = False
    refusal = refused(body)
    assert refusal.code == "proposal_shape"
    assert "/effect/impact_complete" in refusal.pointers


def test_participants_out_of_scope_order_are_refused() -> None:
    body = accepted_proposal()
    body["attempt"]["participants"].reverse()
    assert refused(body).code == "participant_order"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda b: b["attempt"]["participants"].pop(), id="one-owner-has-no-job"),
        pytest.param(
            lambda b: b["attempt"]["participants"][1].update(job_id="job-A"), id="one-job-twice"
        ),
        pytest.param(
            lambda b: b["attempt"]["participants"][1].update(scope_id="C"), id="a-foreign-scope"
        ),
    ],
)
def test_the_participant_set_is_exactly_one_job_per_owning_scope(change: Any) -> None:
    body = accepted_proposal()
    change(body)
    assert refused(body).code == "participant_set"


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(
            lambda e: e["expected_heads"].append(dict(e["expected_heads"][0])), id="repeated"
        ),
        pytest.param(lambda e: e["expected_heads"][0].update(scope_id="C"), id="foreign-scope"),
        pytest.param(lambda e: e["expected_heads"][0].update(version=None), id="null-version"),
        pytest.param(lambda e: e["expected_heads"][0].update(revision=0), id="zero-revision"),
    ],
)
def test_expected_heads_are_unique_known_and_well_formed(change: Any) -> None:
    body = accepted_proposal()
    change(body["effect"])
    assert refused(refingerprint(body)).code == "expected_heads"


def test_the_input_vector_has_a_cut_for_every_owning_and_read_scope() -> None:
    body = accepted_proposal()
    body["effect"]["input_vector"] = [{"scope_id": "A", "sequence": 1}]
    assert refused(refingerprint(body)).code == "input_vector_scope"


def test_the_input_vector_has_no_cut_of_a_scope_the_change_neither_owns_nor_reads() -> None:
    """Audit F1: an extra cut used to be consumed without that scope's lock, control, barrier
    or read policy (ADR-164 §1)."""
    body = accepted_proposal()
    body["effect"]["input_vector"].append({"scope_id": "Z", "sequence": 1})
    refusal = refused(refingerprint(body))
    assert (refusal.code, refusal.pointers) == ("input_vector_scope", ("/effect/input_vector",))


@pytest.mark.parametrize(
    ("change", "pointer"),
    [
        pytest.param(lambda b: b["attempt"].update(attempt_id="attempt\x00"),
                     "/attempt/attempt_id", id="value"),
        pytest.param(lambda b: b["effect"].update(group_id="G\x002"), "/effect/group_id",
                     id="identifier"),
    ],
)  # fmt: skip
def test_text_holding_a_nul_is_refused(change: Any, pointer: str) -> None:
    """Audit F11: no stored text can hold a NUL; it was a 503 from the database driver."""
    body = accepted_proposal()
    change(body)
    refusal = refused(refingerprint(body))
    assert (refusal.code, refusal.pointers) == ("nul_character", (pointer,))


def test_derived_member_identities_never_collide() -> None:
    """Audit F8: ``X`` + ``A-B`` and ``X-A`` + ``B`` both derived ``X-A-B`` and ``outbox-X-A-B``."""
    from engine.canonical_commits.proposal import derived_identifiers

    pairs = [("X", "A-B"), ("X-A", "B"), ("X:A", "B"), ("X", "A:B"), ("X%2DA", "B"), ("G2", "A")]
    derived = [derived_identifiers(group, scope) for group, scope in pairs]
    flat = [identity for identities in derived for identity in identities]
    assert len(set(flat)) == len(flat)
    assert derived[-1] == ("G2:A", "G2-A", "outbox-G2-A", "canonical-commit:G2:A")


def test_a_group_id_whose_escaped_identities_are_too_long_is_refused() -> None:
    body = accepted_proposal()
    body["effect"]["group_id"] = "-" * 200  # 600 octets once escaped
    assert refused(refingerprint(body)).code == "identifier_too_long"


def test_a_group_id_too_long_for_its_member_identities_is_refused() -> None:
    body = accepted_proposal()
    body["effect"]["group_id"] = "g" * 511
    assert refused(refingerprint(body)).code == "identifier_too_long"


def test_the_allocation_key_is_the_engine_cjson_string_of_category_and_identity() -> None:
    """D202 x_required_semantic_checks/23: the key is the UTF-8 string, not a hash."""
    allocations = accepted_proposal()["effect"]  # the registry allocation names these keys
    assert allocations["allocation_manifest_ref"]["id"] == "allocation-AB"
    assert allocation_key("assertion_effects", "expected-status") == (
        '["assertion_effects","expected-status"]'
    )
    assert allocation_key("membership_plans", ["MembershipPlan", "p", "1"]) == (
        '["membership_plans",["MembershipPlan","p","1"]]'
    )


def test_the_written_member_identities_are_the_bounded_ones() -> None:
    """Re-review NIT-3: the identities decoding bounds are the ones the transaction writes."""
    from engine.canonical_commits.proposal import derived_identifiers

    body = accepted_proposal()
    body["effect"]["group_id"] = "G-2:x%"
    proposal = decoded(refingerprint(body))
    for scope in proposal.owning_scopes:
        assert derived_identifiers(proposal.group_id, scope) == (
            proposal.participant_effect_key(scope),
            proposal.change_set_id(scope),
            proposal.outbox_id(scope),
            proposal.commit_id(scope),
        )
    assert proposal.outbox_id("A") == "outbox-G%2D2%3Ax%25-A"
