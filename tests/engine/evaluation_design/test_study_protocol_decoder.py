"""The closed ``StudyProtocolV1`` decoder agrees with the one validator (ADR-230 §1).

The fixture's two authored protocols and its three schema counterexamples are judged by both the
decoder and the one schema validator over a registry extended with the E201 closure (``oracle``);
each mutation below is refused by both. The decoder is stricter in one documented respect: it
asserts ``format: date-time`` (the validator treats ``format`` as an annotation).
"""

from __future__ import annotations

import copy
import json
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import JsonNumber
from engine.evaluation_design import E201, decode_study_protocol
from tests.engine.evaluation_design.support import oracle_valid, refusal
from tests.support import evaluation_design as s
from tests.support.paths import REPO_ROOT


def _plain() -> dict[str, Any]:
    document = json.loads((REPO_ROOT / s.STUDY_FIXTURES).read_bytes())
    body: dict[str, Any] = document["studies"][0]["author"]["input"]["body"]
    return body


def _cases() -> list[dict[str, Any]]:
    document = json.loads((REPO_ROOT / s.STUDY_FIXTURES).read_bytes())
    cases: list[dict[str, Any]] = document["schema_cases"]
    return cases


def _decimals(value: Any) -> Any:
    if type(value) is JsonNumber:
        return value.as_decimal()
    if isinstance(value, dict):
        return {k: _decimals(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_decimals(v) for v in value]
    return value


@pytest.mark.parametrize("study", ["A", "B"])
def test_each_fixture_protocol_decodes_exactly_and_is_schema_valid(study: str) -> None:
    exact = next(x for x in s.study_fixtures()["studies"] if x["id"] == study)
    body = exact["author"]["input"]["body"]
    decoded = decode_study_protocol(body)
    assert decoded == _decimals(body)
    assert list(decoded) == list(body)
    pis = [o["inclusion_probability"] for o in decoded["opportunities"]]
    weights = [o["analysis_weight"] for o in decoded["opportunities"]]
    expected = {"A": ([1, 1, 1, Decimal("0.1"), None], [1, 1, 1, 10, None]),
                "B": ([1, 1, Decimal("0.1"), 1, None], [1, 1, 10, 1, None])}  # fmt: skip
    assert (pis, weights) == expected[study]
    assert all(type(p) in (Decimal, type(None)) for p in pis)  # never a rounded float
    plain = json.loads(json.dumps(_decimals(body), default=float))
    assert oracle_valid(plain, "StudyProtocolV1")


@pytest.mark.parametrize("case", [c for c in _cases() if c["expected_valid"] is False])
def test_the_fixture_schema_counterexamples_are_refused_by_both(case: dict[str, Any]) -> None:
    assert not oracle_valid(case["instance"], "StudyProtocolV1")
    found = refusal(lambda: decode_study_protocol(copy.deepcopy(case["instance"])))
    assert found.kind == "invalid"


def _set(body: dict[str, Any], path: tuple[Any, ...], value: Any) -> dict[str, Any]:
    out = copy.deepcopy(body)
    target: Any = out
    for step in path[:-1]:
        target = target[step]
    if value is _DROP:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return out


_DROP = object()
_READOUT = {
    "schema_uri": E201,
    "kind": "StudyReadout",
    "id": "x",
    "version": "1",
    "digest": "a" * 64,
}
MUTATIONS: list[tuple[str, str, Any]] = [
    ("extra member", "opaque_method", {"anything": 1}),
    ("missing member", "unknown_policy", _DROP),
    ("pi zero", "opportunities/3/inclusion_probability", 0),
    ("pi above one", "opportunities/3/inclusion_probability", 1.5),
    ("weight zero", "opportunities/3/analysis_weight", 0),
    ("weight text", "opportunities/3/analysis_weight", "10"),
    ("unknown role", "opportunities/0/analytic_role", "exploratory"),
    ("unknown partition", "opportunities/0/physical_partition", "test"),
    ("opaque power method", "power/0", {"method": "opaque", "reason": "x"}),
    ("power branch mixed", "power/0/claim", "superiority"),
    ("one candidate", "candidate_artifact_refs", [{"schema_uri": "u", "kind": "k", "id": "i"}]),
    ("bad digest", "frame_ref/digest", "X" * 64),
    ("lowercase currency", "stopping/currency", "usd"),
    ("no looks", "stopping/looks", []),
    ("optional peeking", "stopping/optional_peeking", True),
    ("group disjointness off", "required_group_disjointness", False),
    ("challenge in untouched", "exposed_challenge_in_untouched_estimate", True),
    ("unknown policy", "unknown_policy", "drop_unknown"),
    ("unknown handling", "estimands/0/unknown_handling", "count_as_zero"),
    ("insufficient action", "interval_plans/0/insufficient_groups_action", "proceed"),
    ("selection after outcomes", "multiplicity/selection_before_outcomes", False),
    ("negative seed", "interval_plans/0/bootstrap_seed", -1),
    ("fractional resamples", "interval_plans/0/bootstrap_resamples", 1.5),
    ("alpha above one", "interval_plans/0/alpha", 2),
    ("expected previous kind", "expected_previous", _READOUT),
    ("too many roles", "sampling_designs/0/analytic_roles", ["development"] * 5),
    ("grouping dimension", "interval_plans/0/grouping_dimensions", ["publisher"]),
]  # fmt: skip


@pytest.mark.parametrize(("name", "path", "value"), MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_each_mutation_is_refused_by_both_at_its_pointer(name: str, path: str, value: Any) -> None:
    steps = tuple(int(p) if p.isdigit() else p for p in path.split("/"))
    body = _set(_plain(), steps, value)
    assert not oracle_valid(body, "StudyProtocolV1"), name
    found = refusal(lambda: decode_study_protocol(body))
    assert found.kind == "invalid" and found.pointer is not None
    assert found.pointer.startswith(f"/{path}"), (found.pointer, found.code)


@pytest.mark.parametrize("member", ["frozen_at", "label_cutoff", "first_outcome_exposure_at"])
def test_the_decoder_asserts_date_time_where_the_validator_only_annotates(member: str) -> None:
    body = _set(_plain(), (member,), "2026-13-45T99:00:00Z")
    assert oracle_valid(body, "StudyProtocolV1")  # format is an annotation there
    assert refusal(lambda: decode_study_protocol(body)).code == "format"
    local = _set(_plain(), (member,), "2026-01-02T00:00:00")  # no offset: not an instant
    assert refusal(lambda: decode_study_protocol(local)).code == "format"


def test_a_nul_in_any_text_is_refused() -> None:
    body = _set(_plain(), ("question",), "what\x00now")
    assert refusal(lambda: decode_study_protocol(body)).code == "nul_character"
