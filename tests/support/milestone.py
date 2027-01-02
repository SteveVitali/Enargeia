"""Builders of the milestone protocol tests (PROOF03A, ADR-238; the decoder oracle is
``tests/engine/evaluation_design/support.py``).

``MilestoneWorld`` builds, in one ``DesignWorld``, the three role chains a protocol binds: for
each role a frame frozen by an appointed independent freezer with its metric policy (one gating
``precision`` entry, ratio, at least 0.5) and rubric, and study A's protocol over it. ``body``
is the O208 fixture protocol rebound to those chains with one threshold per role on its policy's
entry 0 (every non-integer number exactly a binary float, so the body also travels over HTTP);
``FixtureReferences`` confirms exactly the outside references it is told to (``unknown``:
``None``).
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from engine.evaluation_design import (
    MILESTONE_KIND,
    O207,
    EvaluationDesigns,
    RecordState,
)

from . import evaluation_design as s
from .paths import REPO_ROOT

Doc = dict[str, Any]
DESIGN = "docs/design/engine-phase2"
O208_FIXTURES = f"{DESIGN}/O208-fixtures.json"
ROLES = ("draft", "resolution", "business")
# Each role's protocol members (``x-milestone-study-roles``; business is nested).
ROLE_MEMBERS = {
    "draft": {
        "study": "draft_study_ref",
        "frame": "draft_frame_ref",
        "metric": "draft_metric_policy_ref",
        "rubric": "draft_truth_rubric_ref",
    },
    "resolution": {
        "study": "resolution_study_ref",
        "frame": "resolution_frame_ref",
        "metric": "resolution_metric_policy_ref",
        "rubric": "resolution_truth_rubric_ref",
    },
}
TASK_KINDS = {
    "draft": "milestone_source_drafting",
    "resolution": "milestone_entity_resolution",
    "business": "milestone_business_relationship",
}
# The synthetic E201 metric of each fixture policy entry, by index (``precision`` follows them).
E201_METRICS = ("recall", "yield", "latency", "abstention", "human_work", "cash_cost",
                "fabrication")  # fmt: skip
THRESHOLD_METRIC = {"draft": "correctness", "resolution": "pair_correctness",
                    "business": "correctness"}  # fmt: skip


def o207_ref(kind: str, identifier: str, version: str = "1") -> Doc:
    """An exact ref under the O207 contract (cited only: it names no recorded artifact)."""
    return s.ext_ref(kind, identifier, version) | {"schema_uri": O207}


def fixture_protocol() -> Doc:
    """The O208 fixture's exact protocol body (its design stand-in refs unbound)."""
    found: Doc = json.loads((REPO_ROOT / O208_FIXTURES).read_bytes())["protocol"]
    return found


@dataclass
class FixtureReferences:
    """Confirms every outside reference except ``refused`` pointers; ``unknown``: ``None``."""

    refused: set[str] = field(default_factory=set)
    unknown: bool = False
    calls: list[str] = field(default_factory=list)

    def resolves(
        self, realm: str, tenant_id: str, pointer: str, ref: Mapping[str, Any]
    ) -> bool | None:
        self.calls.append(pointer)
        if self.unknown:
            return None
        return pointer not in self.refused


@dataclass
class MilestoneWorld:
    world: s.DesignWorld
    references: FixtureReferences | None
    chains: dict[str, Doc]

    @property
    def designs(self) -> EvaluationDesigns:
        return self.world.designs

    def body(self, **changes: Any) -> Doc:
        return protocol_body(self.chains, **changes)

    def author(self, body: Doc, actor: str = s.AUTHOR) -> RecordState:
        return self.world.author(MILESTONE_KIND, body, actor)


def build_chains(
    world: s.DesignWorld, metrics: Mapping[str, list[Doc]] | None = None
) -> dict[str, Doc]:
    """Each role's frozen frame, metric policy, rubric, split, manifest and study protocol
    (``metrics``: a role's own policy entries)."""
    chains: dict[str, Doc] = {}
    for role in ROLES:
        refs: dict[str, Any] = dict(world.study((metrics or {}).get(role)))
        refs["metric"] = world.refs["metric"]
        study = world.protocol(s.fixture_protocol("A", refs))
        refs["study"] = world.ref_of(study)
        refs["study_lifecycle"] = study.lifecycle
        chains[role] = copy.deepcopy(refs)
    return chains


def fixture_metrics(role: str) -> list[Doc]:
    """A frozen metric policy for ``role`` that every one of the O208 fixture protocol's
    thresholds of that duty binds exactly: one entry per row at its ``metric_policy_index``
    (its unit and direction; its adopted threshold the row's value when the row decides one,
    else a synthetic adopted value the null row leaves undecided), then the ``precision`` entry
    the promotion predicate requires."""
    rows = sorted(
        (t for t in fixture_protocol()["thresholds"] if t["duty"] == role),
        key=lambda t: int(t["metric_policy_index"]),
    )
    assert [int(t["metric_policy_index"]) for t in rows] == list(range(len(rows)))
    # E201 metric names are their own closed vocabulary (not O207's families): each row binds its
    # entry by index, unit, direction and value (D-PROOF03A-4(b)).
    entries = [
        s.metric(
            E201_METRICS[index],
            unit=t["unit"],
            direction=t["direction"],
            threshold=1 if t["value"] is None else t["value"],
        )
        for index, t in enumerate(rows)
    ]
    return [*entries, s.metric(direction="at_least", threshold=0.5)]


def fixture_chains(world: s.DesignWorld) -> dict[str, Doc]:
    """``build_chains`` with each role's ``fixture_metrics`` policy (the full O208 protocol)."""
    return build_chains(world, metrics={role: fixture_metrics(role) for role in ROLES})


def fixture_milestone(chains: Mapping[str, Doc]) -> Doc:
    """The whole O208 fixture protocol rebound to ``fixture_chains``: every one of its 21
    thresholds, 17 current dependencies and populations kept, only the role refs rebound."""
    body = protocol_body(chains)
    thresholds = copy.deepcopy(fixture_protocol()["thresholds"])
    for row in thresholds:
        row["metric_policy_ref"] = copy.deepcopy(chains[row["duty"]]["metric"])
    body["thresholds"] = thresholds
    return body


def milestone_world(*, references: bool = True, fixture: bool = False) -> MilestoneWorld:
    """``fixture``: each role's chain is ``fixture_chains`` (its policy binds the O208 rows)."""
    authorities, evidence = s.FixtureAuthorities(), s.FixtureEvidence()
    seam = FixtureReferences() if references else None
    designs = EvaluationDesigns(authorities, evidence, seam)
    world = s.DesignWorld(designs, authorities, evidence, s.T0)
    chains = fixture_chains(world) if fixture else build_chains(world)
    return MilestoneWorld(world, seam, chains)


def threshold(chains: Mapping[str, Doc], role: str, value: Any = 0.5, **changes: Any) -> Doc:
    row: Doc = {
        "duty": role,
        "metric": THRESHOLD_METRIC[role],
        "unit": "ratio",
        "direction": "at_least",
        "value": value,
        "metric_policy_ref": copy.deepcopy(chains[role]["metric"]),
        "metric_policy_index": 0,
    }
    return row | changes


def protocol_body(chains: Mapping[str, Doc], **changes: Any) -> Doc:
    """The O208 fixture protocol rebound to ``chains`` (module docstring)."""
    body = copy.deepcopy(fixture_protocol())
    for role, members in ROLE_MEMBERS.items():
        for name, member in members.items():
            body[member] = copy.deepcopy(chains[role][name])
    business = body["business_protocol"]
    chain = chains["business"]
    business["study_ref"] = copy.deepcopy(chain["study"])
    business["frame_ref"] = copy.deepcopy(chain["frame"])
    business["split_ref"] = copy.deepcopy(chain["split"])
    business["opportunity_manifest_ref"] = copy.deepcopy(chain["manifest"])
    business["rubric_ref"] = copy.deepcopy(chain["rubric"])
    business["metric_policy_ref"] = copy.deepcopy(chain["metric"])
    body["thresholds"] = [threshold(chains, role) for role in ROLES]
    return body | changes
