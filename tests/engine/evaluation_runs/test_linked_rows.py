"""A readout, its lock and its reads over rows that are one independent group (ADR-263).

The two pinned studies and the binomial study link nothing: their metrics keep the exact bytes they
had before the rule changed.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest

from engine.evaluation_design import DesignRefusal, content_digest
from engine.evaluation_runs import Observation, RunRefusal
from tests.support.evaluation_design import (
    REALM,
    binomial_protocol,
    http_protocol,
    one_unit_protocol,
    over_sources,
    sharing,
)
from tests.support.evaluation_runs import (
    REVIEWER,
    RunWorld,
    claim,
    count_by_split_keys,
    run_world,
)

Doc = dict[str, Any]
BOTH = {"u1": "supported", "u2": "supported"}
OLD_COUNT = "readout_not_frozen:independent_group_count:accuracy"


def _metric(run: Any, index: int = 0) -> Doc:
    (metric,) = run.outcomes[index].readout.document()["document"]["metrics"]
    found: Doc = metric
    return found


def _planned(minimum: int, *member: str) -> Any:
    """The binomial study of one planned unit with this minimum; u1 and u2 share ``member``."""

    def protocol(refs: Any) -> Doc:
        body = one_unit_protocol(refs)
        body["interval_plans"][0]["minimum_independent_groups"] = minimum
        for name in member:
            sharing(body, name, "u1", "u2")
        return body

    return protocol


def _refuses(kind: str, code: str, act: Any) -> None:
    with pytest.raises(RunRefusal) as caught:
        act()
    assert (caught.value.kind, caught.value.code) == (kind, code)


# --- unlinked rows keep their bytes ---------------------------------------------------------------

EXPECTED: Doc = {
    "estimand_id": "accuracy",
    "analytic_role": "untouched_representative",
    "sampling_design_id": "sample",
    "estimator": "hajek_ipw_ratio",
    "opportunity_ids": ["u1", "u2"],
    "weighted_numerator": Decimal(1),
    "weighted_denominator": Decimal(11),
    "estimate": Decimal(1 / 11),
    "identification_lower": Decimal(1 / 11),
    "identification_upper": Decimal(1 / 11),
    "confidence_lower": None,
    "confidence_upper": None,
    "interval_plan_index": 0,
    "independent_group_count": 2,
    "unknown_outcome_ids": [],
    "disposition": "inconclusive",
    "reason_codes": ["insufficient_independent_groups", "missing_power"],
}
STUDIES: dict[str, tuple[Doc, Doc]] = {
    "A": ({}, {}),
    "B": ({}, {"weighted_numerator": Decimal(10)} | dict.fromkeys(
        ("estimate", "identification_lower", "identification_upper"), Decimal(10 / 11))),
    "binomial": (
        {"protocol": lambda refs: binomial_protocol(http_protocol(refs))},
        {
            "weighted_numerator": Decimal(2), "weighted_denominator": Decimal(2),
            "estimate": Decimal(1), "identification_lower": Decimal(1),
            "identification_upper": Decimal(1), "confidence_lower": Decimal("0.5"),
            "confidence_upper": Decimal(1), "disposition": "eligible_scoped",
            "reason_codes": ["none"],
        },
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", STUDIES)
def test_a_frame_with_no_links_keeps_its_readouts_byte_for_byte(name: str) -> None:
    """Written out by hand: 1/11 and 10/11 with no interval under a minimum of ten, and two
    independent units with no miss, whose lower bound at alpha 0.25 is 0.25 ** (1/2)."""
    changes, expected = STUDIES[name]
    world = run_world("B" if name == "B" else "A", **changes)
    run = world.completed(BOTH if name == "binomial" else None)
    for index in range(len(run.outcomes)):
        assert content_digest(_metric(run, index)) == content_digest(EXPECTED | expected)


# --- linked rows ----------------------------------------------------------------------------------

LINKS: dict[str, tuple[Doc, tuple[str, ...]]] = {
    "two declared copies": ({}, ("copy_cluster_id",)),
    "one entity": ({}, ("entity_cluster_id",)),
    "two revisions": ({}, ("revision_family_id",)),
    "a correction": ({}, ("correction_family_id",)),
    "one sampled unit": ({}, ("sampling_unit_id",)),
    "a publisher lineage the plan names": ({}, ("publisher_lineage_id",)),
    "a shared source": (over_sources(u1=("s-1",), u2=("s-1",)), ()),
    "a chain through the exposed row": (
        over_sources(u1=("s-1",), u2=("s-2",), challenge=("s-1", "s-2")), ()
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", LINKS)
def test_two_linked_rows_are_one_group_and_give_no_bound(name: str) -> None:
    """Two correct rows, one group, a minimum of one: the ratio is still 2 of 2, but two linked
    rows are no two Bernoulli units, and no outcome of their group is invented. The lock accepts
    exactly that readout."""
    frame, member = LINKS[name]
    world = run_world("A", protocol=_planned(1, *member), **frame)
    run = world.reviewed(BOTH)
    metric = _metric(run)
    assert (metric["weighted_numerator"], metric["estimate"]) == (2, 1)
    assert metric["independent_group_count"] == 1
    assert (metric["confidence_lower"], metric["confidence_upper"]) == (None, None)
    assert metric["disposition"] == "inconclusive"
    assert metric["reason_codes"] == ["invalid_sampling_design"]
    assert run.outcomes[0].readout.document()["document"]["current_eligibility"] == "inconclusive"  # type: ignore[union-attr]
    _, locked = world.lock(run)
    assert locked.lock is not None


def test_one_group_of_a_minimum_of_two_is_too_few() -> None:
    world = run_world("A", protocol=_planned(2, "copy_cluster_id"))
    metric = _metric(world.completed(BOTH))
    assert metric["independent_group_count"] == 1
    assert metric["reason_codes"] == ["insufficient_independent_groups"]


def test_a_lineage_the_plan_does_not_name_joins_nothing() -> None:
    """The plan groups by sampling unit alone, so the shared lineage is only stated."""

    def protocol(refs: Any) -> Doc:
        body: Doc = _planned(2, "publisher_lineage_id")(refs)
        body["interval_plans"][0]["grouping_dimensions"] = ["sampling_unit"]
        return body

    metric = _metric(run_world("A", protocol=protocol).completed(BOTH))
    assert (metric["independent_group_count"], metric["confidence_lower"]) == (2, Decimal("0.5"))


def test_a_grouped_bootstrap_counts_the_same_groups() -> None:
    """Two linked rows do not reach its minimum of two, so its missing procedure is not reached."""

    def protocol(refs: Any) -> Doc:
        body = sharing(http_protocol(refs), "copy_cluster_id", "u1", "u2")
        body["interval_plans"][0]["minimum_independent_groups"] = 2
        return body

    run = run_world("A", protocol=protocol).completed()
    assert run.outcomes[0].readout is not None
    assert "insufficient_independent_groups" in _metric(run)["reason_codes"]
    assert run.outcomes[0].readout.document()["omissions"] == []


# --- a readout counted by another rule --------------------------------------------------------------


@pytest.mark.parametrize("name", LINKS)
def test_a_readout_counted_by_split_keys_never_locks(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """It says two groups, a bound of 0.5 and ``eligible_scoped``. It keeps its bytes and is
    refused, never read again under the rule that is in force."""
    frame, member = LINKS[name]
    world = run_world("A", protocol=_planned(1, *member), **frame)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run = world.reviewed(BOTH)
    metric = _metric(run)
    assert (metric["independent_group_count"], metric["disposition"]) == (2, "eligible_scoped")
    _refuses("conflict", OLD_COUNT, lambda: world.lock(run))
    blocker = world.runs.lock_blocker(
        REALM, str(run.outcomes[0].binding.ref["id"]), tenant_id=world.design.tenant,
        actor=REVIEWER, now=world.design.tick(),
    )  # fmt: skip
    assert blocker == OLD_COUNT
    held = world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant)
    assert held is not None and held.outcomes == run.outcomes


@pytest.mark.parametrize("answer", ["none", "refusal"])
def test_without_the_groups_nothing_is_produced_or_locked(
    monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    """The design owner has no answer: that is unknown, never a count of rows."""

    def silent(self: Any, *args: Any, **kwargs: Any) -> None:
        if answer == "refusal":
            raise DesignRefusal("absent", "frame_unresolved")

    world = run_world("A")
    for opportunity, verdict in BOTH.items():
        world.label_truth(opportunity, verdict)
    pending = world.admit(world.charter())
    unknown = ("unavailable", "independent_groups_unavailable")
    with monkeypatch.context() as outage:
        outage.setattr(type(world.design.designs), "study_groups", silent)
        _refuses(*unknown, lambda: world.stage(pending))
    done = run_world("A")
    run = done.reviewed()
    monkeypatch.setattr(type(done.design.designs), "study_groups", silent)
    _refuses(*unknown, lambda: done.lock(run))


# --- what a producer did not say --------------------------------------------------------------------

UNDECLARED: dict[str, Any] = {
    "another status": Observation("emitting", claim("u1")),
    "a status that is no text": Observation(["emitted"], claim("u1")),  # type: ignore[arg-type]
    "a claim that is no reference": Observation("emitted", {"id": "claim-u1"}),
    "a claim that is a name": Observation("emitted", "claim-u1"),  # type: ignore[arg-type]
    "a harm stop that is a word": Observation("emitted", claim("u1"), harm_stop="no"),  # type: ignore[arg-type]
    "an instant with no offset": Observation(
        "emitted", claim("u1"), features_at=datetime(2026, 1, 1)
    ),
    "another object": "emitted",
}


@pytest.mark.parametrize("name", UNDECLARED)
def test_an_undeclared_report_is_unknown_when_produced_and_when_read(
    world: RunWorld, name: str
) -> None:
    for opportunity, verdict in BOTH.items():
        world.label_truth(opportunity, verdict)
    pending = world.admit(world.charter())
    key = (world.arms[0]["id"], "u1")
    world.observations.reports[key] = UNDECLARED[name]
    _refuses("unavailable", "observation_authority_unknown", lambda: world.stage(pending))
    world.observations.reports.clear()
    run = world.produce(pending)
    world.observations.reports[key] = UNDECLARED[name]
    _refuses("unavailable", "observation_authority_unknown", lambda: world.current(run))


def test_a_report_missing_for_a_moment_is_unknown_and_changes_nothing(world: RunWorld) -> None:
    run = world.completed()
    before = world.current(run)
    arm = world.arms[0]["id"]
    world.observations.reports[(arm, "u1")] = None
    _refuses("unavailable", f"observations_unreported:{arm}/u1", lambda: world.current(run))
    world.observations.reports[(arm, "u1")] = Observation("emitted")
    _refuses("unavailable", f"claim_missing:{arm}/u1", lambda: world.current(run))
    world.observations.reports.clear()
    assert world.current(run) == before


@pytest.mark.parametrize("status", ["abstained", "failed", "cancelled", "unexecuted"])
def test_a_producer_that_now_reports_no_output_invalidates(world: RunWorld, status: str) -> None:
    """A declared answer, and another one than the run counted, with or without its claim."""
    run = world.completed()
    for held in (None, claim("u1")):
        world.observations.reports[(world.arms[0]["id"], "u1")] = Observation(status, held)
        document, reasons = world.current(run)
        assert document["current_eligibility"] == "invalidated"
        assert "invalidated:observation_changed:u1" in reasons
