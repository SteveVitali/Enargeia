"""The proof that arms were measured on the same frame (11 §4: identical frozen opportunities).

``frame_identity`` reads what one arm's own recorded evidence says it was measured on: the frame,
split, truth rubric, metric policy, study protocol, oracle and truth basis, the production its truth
was resolved in, the exact opportunities it accounts for with their dependence groups and analysis
weights, and the units measured. ``frame_differences`` names every member two arms disagree on.
Equal outcome counts are never equal evidence: the two pinned studies hold the same outcomes and
estimate 1/11 and 10/11. ``accounting_problems`` checks that an arm accounts for exactly the frozen
included opportunities, each once.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from typing import Any

from engine.evaluation_runs import BUCKETS, ArmOutcome, RunState, ref_key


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
    """What ``outcome`` was measured on. A protocol-bound arm is read from its own readout
    document (frame, split, protocol, rows and units), any other from its run and accounting."""
    head = outcome.head_readout
    cited: Mapping[str, Any] = run.request.body
    protocol: tuple[str, ...] | None = None
    groups: tuple[tuple[str, str, str], ...] = ()
    units: tuple[tuple[str, str], ...] = ()
    rubric = frozen["rubric_ref"]
    if head is not None:
        document = head.body["document"]
        cited, body = document, document["protocol"]
        protocol = ref_key(document["study_protocol_ref"])
        rubric = body["truth_rubric_ref"]
        groups = tuple(
            (str(o["opportunity_id"]), str(o["dependence_group_id"]), str(o["analysis_weight"]))
            for o in body["opportunities"]
        )
        units = tuple((str(e["estimand_id"]), str(e["outcome_coding"])) for e in body["estimands"])
    return FrameIdentity(
        frame=ref_key(cited["frame_ref"]),
        split=ref_key(cited["split_manifest_ref"]),
        rubric=ref_key(rubric),
        metric_policy=ref_key(charter["metric_policy_ref"]),
        study_protocol=protocol,
        oracle=ref_key(run.request.body["oracle_ref"]),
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
