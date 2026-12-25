"""AC2: the per-pair guard refuses each shortcut by name; a contract never makes a pair true."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.semantic_proposals import PAIR_TRUTH, KeyValue, PairCandidate, judge_pair
from tests.support.semantic_proposals import CONTRACT_INDEX, journey_instance


def _contract() -> dict[str, Any]:
    return journey_instance(CONTRACT_INDEX)


def _key(contract: dict[str, Any], value: str | None = "P-0007") -> KeyValue:
    spec = contract["key_pairs"][0]
    return KeyValue(value, spec["namespace"], spec["issuer"])


def _pair(contract: dict[str, Any], **changes: Any) -> PairCandidate:
    base = PairCandidate(
        (_key(contract),), (_key(contract),),
        contract["allowed_subject_types"][0], contract["allowed_target_types"][0],
        "same_snapshot", 1, 1,
    )  # fmt: skip
    return replace(base, **changes)


def test_an_admissible_pair_is_never_established_truth() -> None:
    contract = _contract()
    judged = judge_pair(contract, _pair(contract))
    assert judged.admissible and judged.refusals == ()
    assert judged.notes == (PAIR_TRUTH,)


@pytest.mark.parametrize("side", ["left_keys", "right_keys", "both"])
def test_a_null_key_never_equals_anything(side: str) -> None:
    contract = _contract()
    null = (_key(contract, None),)
    changes = {"left_keys": null, "right_keys": null} if side == "both" else {side: null}
    judged = judge_pair(contract, _pair(contract, **changes))
    assert not judged.admissible and "null_key_equality" in judged.refusals


def test_ambiguity_is_never_resolved_by_first_match() -> None:
    contract = dict(_contract(), cardinality="one_one")
    assert judge_pair(contract, _pair(contract, rights_for_left=2)).refusals == (
        "ambiguous_candidates",
    )


def test_a_fan_out_beyond_the_cardinality_is_refused() -> None:
    contract = dict(_contract(), cardinality="one_many")
    assert judge_pair(contract, _pair(contract, rights_for_left=3)).admissible
    assert judge_pair(contract, _pair(contract, lefts_for_right=2)).refusals == (
        "cardinality_exceeded",
    )


def test_unknown_time_abstains() -> None:
    contract = _contract()
    assert judge_pair(contract, _pair(contract, temporal="unknown")).refusals == ("time_unknown",)


def test_another_key_authority_is_refused() -> None:
    contract = _contract()
    foreign = KeyValue("P-0007", "other-namespace", "other-issuer")
    judged = judge_pair(contract, _pair(contract, right_keys=(foreign,)))
    assert judged.refusals == ("key_authority_differs",)


def test_an_endpoint_type_outside_the_contract_is_refused() -> None:
    contract = _contract()
    for changes in ({"left_type": "Vehicle"}, {"right_type": "Vehicle"}):
        judged = judge_pair(contract, _pair(contract, **changes))
        assert judged.refusals == ("endpoint_type_not_allowed",)


def test_a_key_arity_differing_from_the_contract_is_refused() -> None:
    contract = _contract()
    judged = judge_pair(contract, _pair(contract, left_keys=()))
    assert "key_arity_differs" in judged.refusals
