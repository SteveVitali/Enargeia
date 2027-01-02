"""What accepted assertions say together (09 §4.3; REQ-P2-RES-0012, REQ-P2-EPI-0002)."""

from __future__ import annotations

import itertools
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.reconciliation import judgement as module
from engine.reconciliation.judgement import REASONS, Beside
from engine.reconciliation.policy import ScopedAuthority
from engine.reconciliation.records import PredicateFacts
from tests.support.canonical_commits import d202_scenario
from tests.support.reconciliation import (
    MANY,
    ONE,
    UNDATED,
    YEAR,
    at,
    copied,
    decimal,
    judged,
    names,
    period,
    question,
    said,
    statement,
    text,
)

UNKNOWN = PredicateFacts("unknown", "literal", "Permit")
OPEN = {"independence_unknown", "dependence_not_assessed"}


def test_the_design_scenario_r17_keeps_both_values_and_elects_no_majority() -> None:
    """The scenario states neither a time nor a multiplicity: the known year and the one value are
    this test's, and so is the evidence of the copy. Without a known time it is unknown."""
    given, expected = (d202_scenario(16)[k] for k in ("input", "expected"))
    ends = [copied(a, b) for a, b in given["dependence"]]
    found = judged(
        *(statement(a["id"], decimal(str(a["value"]))) for a in given["assertions"]),
        assignments=ends, policy=given["policy"],
    )  # fmt: skip
    assert [names(g) for g in found.groups] == expected["support_groups"]
    assert found.state == expected["resolved"]
    assert [int(v) for v in said(found)] == expected["values"]
    # no member of the answer can hold a winner or an identity
    assert expected["majority_winner"] is None and expected["identity_edges"] == []
    assert set(found.__slots__) == {
        "state", "alternatives", "denied", "groups", "reasons", "policy", "dissent",
    }  # fmt: skip
    assert said(found) == {"10": (["A", "B"], ["C"]), "12": (["C"], ["A", "B"])}
    undated = judged(*(statement(a["id"], decimal(str(a["value"])), valid_extent=UNDATED)
                       for a in given["assertions"]), assignments=ends)  # fmt: skip
    assert undated.state == "unknown" and said(undated) == said(found)


def test_neither_count_nor_order_nor_arrival_changes_the_answer() -> None:
    many = [statement(f"m{i}", text("open")) for i in range(5)]
    one = statement("z", text("closed"))
    answers = {repr(judged(*p)) for p in itertools.permutations([*many[:3], one])}
    assert len(answers) == 1
    assert judged(*many, one).state == "conflict"


def test_one_value_is_supported_and_a_multi_valued_predicate_answers_with_the_set() -> None:
    a, b, c = (statement(n, text(v)) for n, v in (("a", "x"), ("b", "x"), ("c", "y")))
    assert judged(a, b).state == "supported_single"
    found = judged(a, b, c, facts=MANY)
    assert found.state == "supported_set"
    assert said(found) == {"x": (["a", "b"], []), "y": (["c"], [])}
    assert judged(a, b, facts=MANY).state == "supported_set"
    assert set(found.reasons) <= OPEN


@pytest.mark.parametrize("facts", [ONE, MANY, UNKNOWN])
def test_a_value_asserted_and_denied_is_a_conflict(facts: PredicateFacts) -> None:
    denial = statement("d", text("x"), polarity="denies")
    found = judged(statement("a", text("x")), denial, facts=facts)
    assert (found.state, names(found.denied)) == ("conflict", ["d"])
    assert "value_denied" in found.reasons and said(found) == {"x": (["a"], ["d"])}
    apart = judged(statement("a", text("y")), denial, facts=facts)
    assert apart.state == ("supported_set" if facts is MANY else "supported_single")


@pytest.mark.parametrize(
    ("members", "reason"),
    [
        ({"polarity": "unknown"}, "polarity_unknown"),
        ({"polarity": "denies"}, "nothing_asserted"),
        ({"operation": "retract"}, "retraction_not_applied"),
        ({"conflict_group": "g"}, "conflict_stated"),
        ({"contrary": [{"selector": "/x"}]}, "contrary_evidence_undecided"),
    ],
)
def test_what_is_undecided_is_unknown_and_says_why(members: dict[str, Any], reason: str) -> None:
    found = judged(statement("a", text("x"), **members))
    assert (found.state, found.reasons[0]) == ("unknown", reason)


def test_a_denial_nobody_can_compare_leaves_the_value_unknown() -> None:
    a = statement("a", decimal("10", unit="m"))
    denial = statement("d", decimal("10", unit="ft"), polarity="denies")
    found = judged(a, denial)
    assert (found.state, found.reasons[0]) == ("unknown", "values_not_comparable")


def test_a_retraction_states_no_value() -> None:
    a, b = statement("a", text("x")), statement("b", text("y"), operation="retract")
    found = judged(a, b)
    assert (found.state, found.reasons[0]) == ("unknown", "retraction_not_applied")
    assert said(found) == {"x": (["a"], [])}


def test_nothing_said_is_unknown() -> None:
    assert (judged().state, judged().reasons[0]) == ("unknown", "nothing_asserted")


def _native(state: str) -> dict[str, Any]:
    value = statement("n").body["value"]
    cell = value["value"]["cell"] | {"state": state, "native_value": None}
    return {**value, "value": {**value["value"], "cell": cell}}


@pytest.mark.parametrize(
    ("state", "answer", "reason"),
    [
        ("explicit_null", "supported_single", "source_without_value"),
        ("source_omitted", "supported_single", "source_without_value"),
        ("unavailable", "unknown", "value_unknown"),
        ("policy_omitted", "unknown", "value_unknown"),
    ],
)
def test_a_missing_native_value_is_no_value_and_no_denial(
    state: str, answer: str, reason: str
) -> None:
    found = judged(statement("a", text("x")), statement("b", _native(state)))
    assert found.state == answer and reason in found.reasons
    assert said(found) == {"x": (["a"], [])}


def test_a_missing_assertion_never_makes_the_others_look_sure() -> None:
    a, b = statement("a", text("x")), statement("b", text("y"))
    assert judged(a, b, missing=True).state == "conflict"
    for told in ((a,), (b,), ()):
        found = judged(*told, missing=True)
        assert (found.state, found.reasons[0]) == ("unavailable", "evidence_unavailable")
    assert judged(a, facts=MANY, missing=True).state == "unavailable"


def test_values_at_an_unknown_time_are_kept_and_not_called_a_conflict() -> None:
    a, b = (statement(n, text(n), valid_extent=UNDATED) for n in "ab")
    found = judged(a, b)
    assert (found.state, found.reasons[0]) == ("unknown", "valid_time_unknown")
    assert set(said(found)) == {"a", "b"}
    assert judged(a, statement("c", text("a"), valid_extent=UNDATED)).state == "supported_single"
    for extent in (YEAR | {"shape": "change_window"}, period("2026-01-01", None), at("2026"),
                   at("2026-05-01")):  # fmt: skip
        found = judged(*(statement(n, text(n), valid_extent=extent) for n in "ab"))
        assert (found.state, found.reasons[0]) == ("unknown", "valid_time_unknown")
    moment = at("2026-05-01T12:00:00Z")
    assert judged(*(statement(n, text(n), valid_extent=moment) for n in "ab")).state == "conflict"


def test_an_unregistered_multiplicity_and_an_identity_predicate_are_not_decided_here() -> None:
    a, b = statement("a", text("x")), statement("b", text("y"))
    assert judged(a, b, facts=UNKNOWN).reasons[0] == "multiplicity_unknown"
    assert judged(a, facts=UNKNOWN).state == "supported_single"
    for kind in ("identity", "candidate"):
        found = judged(a, facts=PredicateFacts("one", kind, "Permit"))
        assert (found.state, found.reasons[0]) == ("unknown", "identity_not_decided_here")


@pytest.mark.parametrize(
    ("beside", "facts", "answer"),
    [
        ({"value": text("x")}, ONE, "supported_single"),
        ({"value": text("y")}, ONE, "unknown"),
        ({"value": text("y")}, MANY, "supported_set"),
        ({"value": text("x"), "polarity": "denies"}, MANY, "unknown"),
        ({"value": text("y"), "polarity": "denies"}, ONE, "supported_single"),
        ({"value": text("y")}, UNKNOWN, "unknown"),
        ({"value": _native("present"), "polarity": "denies"}, MANY, "unknown"),
        ({"value": text("x"), "polarity": "unknown"}, ONE, "unknown"),
        ({"value": text("y"), "operation": "retract"}, ONE, "supported_single"),
        ({"value": _native("explicit_null")}, ONE, "supported_single"),
        ({"value": _native("unavailable")}, ONE, "unknown"),
    ],
)
def test_another_extent_is_not_counted_and_leaves_doubt_where_it_could_contradict(
    beside: dict[str, Any], facts: PredicateFacts, answer: str
) -> None:
    other = statement("o", valid_extent=period("2026-01-01", "2028-01-01"), **beside)
    found = judged(statement("a", text("x")), facts=facts, beside=Beside((other,)))
    assert found.state == answer and "o" not in repr(names(found.alternatives[0].support))
    assert ("other_valid_extent_undecided" in found.reasons) == (answer == "unknown")


def test_every_different_statement_over_other_times_is_looked_at() -> None:
    a = statement("a", text("x"))
    others = [statement(f"o{i}", text(v), valid_extent=period("2026-01-01", f"{2028 + i}-01-01"))
              for i, v in enumerate("xxxy")]  # fmt: skip
    assert judged(a, beside=Beside(tuple(others[:3]))).state == "supported_single"
    assert judged(a, beside=Beside(tuple(others))).state == "unknown"


def test_two_values_nobody_can_compare_leave_the_answer_unknown() -> None:
    a = statement("a")
    other = a.body["mapping_ref"] | {"version": "2"}
    found = judged(a, statement("b", mapping_ref=other))
    assert (found.state, found.reasons[0]) == ("unknown", "values_not_comparable")
    assert len(found.alternatives) == 2
    assert judged(a, statement("b", mapping_ref=other), facts=MANY).state == "supported_set"


def test_another_predicate_version_is_said() -> None:
    found = judged(statement("a", text("x")), beside=Beside((), other_version=True))
    assert found.state == "supported_single" and "other_predicate_version" in found.reasons


def _authority(**members: Any) -> ScopedAuthority:
    stated: dict[str, Any] = {
        "ref": VersionRef("ReconciliationPolicy", "p", "1", "f" * 64),
        "predicate": (question().predicate["id"], "1"), "subject_type": "Permit",
        "valid_extent": YEAR, "resources": frozenset({"registry"}),
        "evidence": (VersionRef("Evidence", "e", "1", "e" * 64),), "known": ("A", 1),
    }  # fmt: skip
    return ScopedAuthority(**stated | members)


def test_an_unknown_strategy_is_refused_and_never_the_default() -> None:
    for name in ("majority_vote", "authoritative_scoped", ""):
        with pytest.raises(CommitRefusal, match="reconciliation_policy_unsupported"):
            judged(statement("a", text("x")), policy=name)


def test_a_scoped_authority_answers_and_the_dissent_stays_in_view() -> None:
    a = statement("a", text("x"), resource="registry")
    b, c = (statement(n, text("y"), resource="mirror") for n in "bc")
    found = judged(a, b, c, policy=_authority())
    assert (found.state, found.policy) == ("supported_single", "authoritative_scoped")
    assert said(found) == {"x": (["a"], ["b", "c"])} and "dissent_kept" in found.reasons
    assert [names(d.support) for d in found.dissent] == [["b", "c"]]
    twice = judged(a, statement("e", text("z"), resource="registry"), policy=_authority())
    assert twice.state == "conflict"


@pytest.mark.parametrize(
    ("members", "said_so", "contrary"),
    [
        ({"value": text("y")}, "support", ["b"]),
        ({"value": text("x")}, "support", []),
        ({"value": text("x"), "polarity": "denies"}, "contrary", ["b"]),
        ({"value": text("y"), "polarity": "denies"}, "contrary", []),
        ({"value": text("x"), "polarity": "unknown"}, "undecided", []),
        ({"value": text("x"), "operation": "retract"}, "undecided", []),
        ({"value": _native("explicit_null")}, "undecided", []),
    ],
)
def test_whatever_another_source_says_stays_beside_the_authority(
    members: dict[str, Any], said_so: str, contrary: list[str]
) -> None:
    a = statement("a", text("x"), resource="registry")
    found = judged(a, statement("b", resource="mirror", **members), policy=_authority())
    assert found.state == "supported_single" and "dissent_kept" in found.reasons
    (one,) = found.dissent
    parts = {k: "b" in names(getattr(one, k)) for k in ("support", "contrary", "undecided")}
    assert [k for k, named in parts.items() if named] == [said_so]
    assert said(found) == {"x": (["a"], contrary)}


def test_more_dissent_than_is_compared_stays_in_view(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "ALTERNATIVES_MAX", 2)
    a = statement("a", text("x"), resource="registry")
    others = [statement(n, text(n), resource="mirror") for n in "bcd"]
    found = judged(a, *others, policy=_authority())
    assert found.state == "supported_single" and "too_many_values" in found.reasons
    assert [names(d.support) for d in found.dissent] == [["b"], ["c"], ["d"]]


def test_an_assertion_of_unread_sources_may_be_the_authoritys_own() -> None:
    """It is no dissent: the answer waits for it, and a conflict among what was read stays."""
    a, e = (statement(n, text(n), resource="registry") for n in "ae")
    unread = statement("b", text("y"), resource=None)
    found = judged(a, unread, policy=_authority())
    assert (found.state, found.reasons[0], found.dissent) == (
        "unavailable", "evidence_unavailable", (),
    )  # fmt: skip
    assert "b" not in repr([names(x.contrary) for x in found.alternatives])
    assert judged(a, e, unread, policy=_authority()).state == "conflict"
    alone = judged(unread, policy=_authority())
    assert (alone.state, "authority_silent" in alone.reasons) == ("unavailable", False)
    assert judged(a, unread).state == "conflict"  # without an authority its value counts
    assert judged(unread).state == "supported_single"


@pytest.mark.parametrize(
    "other",
    [
        {"predicate": ("predicate.other", "1")},
        {"predicate": (question().predicate["id"], "2")},
        {"subject_type": "Licence"},
        {"valid_extent": period("2026-01-01", "2028-01-01")},
    ],
)
def test_an_authority_for_another_field_domain_or_period_has_no_say(other: dict[str, Any]) -> None:
    a = statement("a", text("x"), resource="registry")
    b = statement("b", text("y"), resource="mirror")
    found = judged(a, b, policy=_authority(**other))
    assert (found.state, found.policy, found.dissent) == ("conflict", "preserve_assertions", ())


def test_a_silent_authority_an_unknown_source_and_an_unknown_policy_decide_nothing() -> None:
    a = statement("a", text("x"), resource="mirror")
    b = statement("b", text("y"), resource="another")
    silent = judged(a, b, policy=_authority())
    assert (silent.state, silent.reasons[0]) == ("unknown", "authority_silent")
    assert len(silent.dissent) == 2 and "dissent_kept" in silent.reasons
    unknown = judged(a, b, policy=None)
    assert (unknown.state, unknown.reasons[0]) == ("unknown", "policy_unknown")
    assert "values_differ" in unknown.reasons
    mixed = statement("c", text("x"))
    both = type(mixed)(mixed.ref, "A", 1, mixed.body, mixed.origins,
                       frozenset({"registry", "mirror"}))  # fmt: skip
    assert judged(both, policy=_authority()).state == "unknown"


def test_more_values_than_are_compared_is_said(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "ALTERNATIVES_MAX", 2)
    found = judged(*(statement(n, text(n)) for n in "abc"), facts=MANY)
    assert (found.state, found.reasons[0]) == ("unknown", "too_many_values")
    denials = [statement(n, text(n), polarity="denies") for n in "abc"]
    assert judged(statement("z", text("z")), *denials).reasons[0] == "too_many_values"


def test_every_reason_is_a_named_code() -> None:
    a, b = statement("a", text("x"), anomaly_codes=["odd"]), statement("b", text("y"))
    found = judged(a, b, missing=True, policy=None, beside=Beside((), other_version=True))
    assert set(found.reasons) <= set(REASONS) and "anomalies_stated" in found.reasons
    assert len(found.reasons) == len(set(found.reasons))
