"""The proof that arms were measured on the same frame (11 §4: identical frozen opportunities).

``frame_identity`` states what one arm was measured on. Its own recorded evidence says so for the
study protocol, frame and split (its readout document), the oracle (its C202 binding), the truth
basis and the exact opportunities it accounts for (its accounting), with their dependence groups,
analysis weights and units. The rubric, the metric policy and the production its truth was resolved
in are the run's own, the same for every arm of one run: they separate the arms of two runs, never
those of one (ADR-261 §5). A feature cutoff is compared only as part of the study protocol, and no
evidence view is recorded, so none is compared. ``binding_problems`` checks that an arm's binding
names exactly its run's charter, oracle, input manifest and truth basis.
``frame_differences`` names every member two arms disagree on.
Equal outcome counts are never equal evidence: the two pinned studies hold the same outcomes and
estimate 1/11 and 10/11. ``accounting_problems`` checks that an arm accounts for exactly the frozen
included opportunities, each once.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from typing import Any

from engine.evaluation_runs import BUCKETS, ArmOutcome, RunState, artifact_ref, ref_key


@dataclass(frozen=True, slots=True)
class FrameIdentity:
    frame: tuple[str, ...]
    split: tuple[str, ...]
    rubric: tuple[str, ...]
    metric_policy: tuple[str, ...]
    study_protocol: tuple[str, ...] | None
    oracle: tuple[str, ...]
    truth_basis: str
    truth_production: tuple[str, ...]
    opportunities: tuple[str, ...]
    dependence_groups: tuple[tuple[str, str, str], ...]
    units: tuple[tuple[str, str], ...]


def frame_identity(
    run: RunState, outcome: ArmOutcome, charter: Mapping[str, Any], frozen: Mapping[str, Any]
) -> FrameIdentity:
    """What ``outcome`` was measured on (module docstring). An arm with no study readout has the
    frame and split of its run."""
    head = outcome.head_readout
    cited: Mapping[str, Any] = run.request.body
    protocol: tuple[str, ...] | None = None
    groups: tuple[tuple[str, str, str], ...] = ()
    units: tuple[tuple[str, str], ...] = ()
    if head is not None:
        document = head.body["document"]
        cited, body = document, document["protocol"]
        protocol = ref_key(document["study_protocol_ref"])
        groups = tuple(
            (str(o["opportunity_id"]), str(o["dependence_group_id"]), str(o["analysis_weight"]))
            for o in body["opportunities"]
        )
        units = tuple((str(e["estimand_id"]), str(e["outcome_coding"])) for e in body["estimands"])
    return FrameIdentity(
        frame=ref_key(cited["frame_ref"]),
        split=ref_key(cited["split_manifest_ref"]),
        rubric=ref_key(frozen["rubric_ref"]),
        metric_policy=ref_key(charter["metric_policy_ref"]),
        study_protocol=protocol,
        oracle=tuple(f"{k}:{v}" for k, v in sorted(outcome.binding.body["oracle_ref"].items())),
        truth_basis=str(outcome.accounting["truth_basis"]),
        truth_production=ref_key(run.request.ref),
        opportunities=tuple(sorted(str(r["opportunity_id"]) for r in outcome.accounting["rows"])),
        dependence_groups=groups,
        units=units,
    )


def frame_differences(left: FrameIdentity, right: FrameIdentity) -> tuple[str, ...]:
    """The members on which two arms were not measured alike (empty: the same frame, proved)."""
    names = (f.name for f in fields(FrameIdentity))
    return tuple(name for name in names if getattr(left, name) != getattr(right, name))


def binding_problems(
    run: RunState, outcome: ArmOutcome, charter: Mapping[str, Any]
) -> tuple[str, ...]:
    """The members of an arm's C202 binding that name another charter, oracle, input manifest or
    truth basis than its run's: such an arm was not measured as this run was."""
    body = outcome.binding.body
    asked = run.request.body
    problems = [
        member
        for member, stored in (
            ("charter_ref", run.charter_ref),
            ("oracle_ref", asked["oracle_ref"]),
            ("input_manifest_ref", asked["artifact_manifest_ref"]),
        )
        if dict(body[member]) != artifact_ref(stored)
    ]
    if body["truth_basis"] != charter["truth_basis"]:
        problems.append("truth_basis")
    return tuple(problems)


def accounting_problems(accounting: Mapping[str, Any], included: Sequence[str]) -> tuple[str, ...]:
    """Where one arm's accounting is not exactly the frozen included opportunities, each once in
    one bucket (failed, cancelled, abstained and unknown ones included)."""
    rows, counts = accounting["rows"], accounting["buckets"]
    problems = []
    if sorted(str(row["opportunity_id"]) for row in rows) != sorted(included):
        problems.append("opportunities")
    if counts != {name: sum(row["bucket"] == name for row in rows) for name in BUCKETS}:
        problems.append("outcome_counts")
    if accounting["opportunity_count"] != len(included) or sum(counts.values()) != len(included):
        problems.append("opportunity_count")
    return tuple(problems)
