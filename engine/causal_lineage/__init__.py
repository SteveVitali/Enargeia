"""Causal lineage, impact and containment planning (RES04A; 09 §7; ADR-293 to ADR-297): what an
accepted record rests on, what rests on it, and what must be held when one of them changes.

* ``graph``, ``stored``, ``programs``: the one forward and reverse dependency graph of a base, in
  bounds, from the authoritative bodies and manifests;
* ``coverage``: when a stored reverse index may be believed instead;
* ``impact``: what a change reaches, what it may reach, and the full scan it is compared with;
* ``causes``, ``containment``: which change it is and what must be held and planned whole;
* ``semantic_impact``: the answer that F6 propagation asks for;
* ``reads``: what of it a reader may be told, judged twice.

What accepted assertions rest on is stated and written by ``engine.semantic_acceptance``. No Django,
route, worker, grant or shipped construction; checkout-only. A plan is no repair: nothing here
closes, recomputes, accepts or releases anything. While one consumer domain is not connected no
impact is complete, and none is ever said to be nothing.
"""

from engine.semantic_acceptance import ASSERTION, ROLES, AssertionIdentity

from .causes import TRIGGERS, Classified, Evidence, Trigger, Unclassified, cause_of
from .containment import (
    COMPONENT_MAX,
    REPAIR_OWNER,
    ContainmentPlan,
    contain,
    contain_scopes,
    obligations,
    whole_scope,
)
from .coverage import (
    NO_COVERAGE,
    CoverageRecords,
    IndexCoverage,
    checksum_problem,
    edges_checksum,
    proof_problems,
)
from .graph import ATTACHED_MAX, DOMAINS, NO_DOMAINS, ConsumerDomain, DependencyGraph
from .impact import Impact, differences, full_impact, impact
from .nodes import root_problem
from .reads import (
    ABSENT,
    READ_MAX,
    UNKNOWN,
    AcceptedLineage,
    Answer,
    Artifact,
    Found,
    Named,
    Question,
    Reading,
    Verdicts,
    answer,
    rows_of,
)
from .records import CODEC, Accepted, Counts, Edge, Graph, Group, Limits, Node, as_stored, node_of
from .semantic_impact import F6_MANIFEST, TenantSemanticImpact
from .stored import LineageRecords, StoredLineage

__all__ = [
    "ABSENT",
    "ASSERTION",
    "ATTACHED_MAX",
    "CODEC",
    "COMPONENT_MAX",
    "DOMAINS",
    "F6_MANIFEST",
    "NO_COVERAGE",
    "NO_DOMAINS",
    "READ_MAX",
    "REPAIR_OWNER",
    "ROLES",
    "TRIGGERS",
    "UNKNOWN",
    "Accepted",
    "AcceptedLineage",
    "Answer",
    "Artifact",
    "AssertionIdentity",
    "Classified",
    "ConsumerDomain",
    "ContainmentPlan",
    "Counts",
    "CoverageRecords",
    "DependencyGraph",
    "Edge",
    "Evidence",
    "Found",
    "Graph",
    "Group",
    "Impact",
    "IndexCoverage",
    "Limits",
    "LineageRecords",
    "Named",
    "Node",
    "Question",
    "Reading",
    "StoredLineage",
    "TenantSemanticImpact",
    "Trigger",
    "Unclassified",
    "Verdicts",
    "answer",
    "as_stored",
    "cause_of",
    "checksum_problem",
    "contain",
    "contain_scopes",
    "differences",
    "edges_checksum",
    "full_impact",
    "impact",
    "node_of",
    "obligations",
    "proof_problems",
    "root_problem",
    "rows_of",
    "whole_scope",
]
