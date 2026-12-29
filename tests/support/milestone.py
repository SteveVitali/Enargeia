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
THRESHOLD_METRIC = {"draft": "correctness", "resolution": "pair_correctness",
                    "business": "correctness"}  # fmt: skip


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


def build_chains(world: s.DesignWorld) -> dict[str, Doc]:
    """Each role's frozen frame, metric policy, rubric, split, manifest and study protocol."""
    chains: dict[str, Doc] = {}
    for role in ROLES:
        refs: dict[str, Any] = dict(world.study())
        refs["metric"] = world.refs["metric"]
        study = world.protocol(s.fixture_protocol("A", refs))
        refs["study"] = world.ref_of(study)
        refs["study_lifecycle"] = study.lifecycle
        chains[role] = copy.deepcopy(refs)
    return chains


def milestone_world(*, references: bool = True) -> MilestoneWorld:
    authorities, evidence = s.FixtureAuthorities(), s.FixtureEvidence()
    seam = FixtureReferences() if references else None
    designs = EvaluationDesigns(authorities, evidence, seam)
    world = s.DesignWorld(designs, authorities, evidence, s.T0)
    return MilestoneWorld(world, seam, build_chains(world))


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
