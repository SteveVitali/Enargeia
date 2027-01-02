"""Builders and fixture seams of the evaluation design tests (synthetic only).

``DesignWorld`` builds one tenant's complete synthetic evaluation design over the real
``EvaluationDesigns`` registry: the six authored kinds, a metric policy, a split policy, a rubric
and a frame draft, each through the library's own entry points. ``FixtureAuthorities`` appoints
exactly the (principal, role) pairs a test names (nothing is appointed by default and no role label
appoints anyone); ``FixtureEvidence`` makes the named evidence ids inaccessible. Every value here is
an isolated synthetic fixture: never a source, a human label, an adopted threshold or a budget.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.codec import load_pinned_json
from engine.evaluation_design import (
    AUTHORED_KINDS,
    CONFIDENCE_KIND,
    FRAME_KIND,
    LABEL_KIND,
    MANIFEST_KIND,
    METRIC_KIND,
    MINIMUM_SAMPLE_KIND,
    PROMOTION_KIND,
    PROTOCOL_KIND,
    RUBRIC_KIND,
    RULES_KIND,
    SPLIT_KIND,
    STRATA_KIND,
    Access,
    EvaluationDesigns,
    RecordState,
    Standing,
)
from engine.security import authoring_permission
from engine.workbench.capability_catalog import catalog
from engine.workbench.evaluation_design import COMMANDS, EVALUATION_DESIGN_PURPOSE, READS

from .paths import REPO_ROOT
from .source_catalog import CatalogProvider, grant

REALM = "synthetic-fixture"
TENANT = "tenant-evaluation"
OTHER = "tenant-other"
T0 = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
AUTHOR = "principal-author"
FREEZER = "principal-freezer"
LABELER = "principal-labeler"
VALIDATOR = "principal-validator"
ADJUDICATOR = "principal-adjudicator"
Doc = dict[str, Any]


def ext_ref(kind: str, identifier: str, version: str | None = "1") -> Doc:
    """An E201 ref of an artifact this package does not own (cited only)."""
    out = {"schema_uri": "urn:enargeia:test:fixture", "kind": kind, "id": identifier}
    if version is not None:
        out |= {"version": version, "digest": "d" * 64}
    return out


def unshared(value: Any) -> Any:
    return copy.deepcopy(value)


def plain_ref(ref: Mapping[str, Any]) -> Doc:
    return {str(k): v for k, v in ref.items()}


@dataclass
class FixtureAuthorities:
    """Appoints exactly ``appointed`` (``(principal, role)``); ``unknown`` answers ``None``,
    ``fails`` raises."""

    appointed: set[tuple[str, str]] = field(default_factory=set)
    unknown: bool = False
    fails: bool = False
    calls: list[tuple[str, str]] = field(default_factory=list)

    def judge(
        self,
        realm: str,
        tenant_id: str,
        principal_id: str,
        role: str,
        authority_ref: Any,
        rubric_ref: Any,
        now: datetime,
    ) -> Standing | None:
        self.calls.append((principal_id, role))
        if self.fails:
            raise ConnectionError("synthetic: the appointment owner is unreachable")
        if self.unknown:
            return None
        return "appointed" if (principal_id, role) in self.appointed else "not_appointed"


@dataclass
class FixtureEvidence:
    """Every evidence item is readable except ``inaccessible`` ids; ``unknown`` answers ``None``."""

    inaccessible: set[str] = field(default_factory=set)
    unknown: bool = False

    def access(
        self, realm: str, tenant_id: str, principal_id: str, ref: Mapping[str, Any], now: datetime
    ) -> Access | None:
        if self.unknown:
            return None
        return "inaccessible" if ref.get("id") in self.inaccessible else "accessible"


def opportunity(identifier: str, **changes: Any) -> Doc:
    body: Doc = {
        "opportunity_id": identifier,
        "source_refs": [ext_ref("SourceVersion", f"source-{identifier}")],
        "family_id": "H1",
        "jurisdiction": "US-NY",
        "time_window": "2026-01-01",
        "entity_cluster": f"cluster-{identifier}",
        "document_family": None,
        "task_kind": "relation",
        "evidence_refs": [],
    }
    return body | changes


def manifest_body(**changes: Any) -> Doc:
    body: Doc = {
        "name": "synthetic frame manifest",
        "version": "1",
        "expected_previous": None,
        "opportunities": [opportunity(f"o{n}") for n in range(1, 5)],
        "frame_complete": True,
        "omitted_opportunity_refs": [],
    }
    return body | changes


def strata_body(**changes: Any) -> Doc:
    body: Doc = {
        "name": "synthetic strata",
        "version": "1",
        "expected_previous": None,
        "dimensions": ["jurisdiction"],
        "cells": [
            {
                "cell_id": "ny",
                "dimension_values": [{"dimension": "jurisdiction", "value": "US-NY"}],
                "minimum_count": 2,
                "required": True,
            }
        ],
    }
    return body | changes


# The synthetic inclusion rule: ``all`` over no rules is refused at freeze (ADR-226 §5).
INCLUDE_RELATIONS: Doc = {
    "field": "task_kind",
    "operator": "eq",
    "values": ["relation"],
    "reason": "synthetic: relation opportunities only",
}


def rules_body(combination: str = "all", **changes: Any) -> Doc:
    body: Doc = {
        "name": "synthetic rules",
        "version": "1",
        "expected_previous": None,
        "rules": [dict(INCLUDE_RELATIONS)] if combination == "all" else [],
        "combination": combination,
    }
    return body | changes


def minimum_sample_body(**changes: Any) -> Doc:
    body: Doc = {
        "name": "synthetic minimum sample",
        "version": "1",
        "expected_previous": None,
        "per_stratum": [{"stratum_id": "ny", "minimum_count": 2, "on_shortfall": "inconclusive"}],
    }
    return body | changes


def confidence_body(**changes: Any) -> Doc:
    body: Doc = {
        "name": "synthetic confidence method",
        "version": "1",
        "expected_previous": None,
        "method": "descriptive_only",
        "confidence_level": 0.5,  # exactly a binary float: the transport refuses any other
        "grouping_dimensions": ["entity_cluster"],
        "resamples": None,
        "seed": None,
        "limitations": ["synthetic fixture: no inference"],
    }
    return body | changes


def promotion_body(**changes: Any) -> Doc:
    artifact = {"id": "population", "version": "1", "kind": "Population",
                "schema_version": "1", "digest": "e" * 64}  # fmt: skip
    body: Doc = {
        "name": "synthetic promotion predicate",
        "version": "1",
        "expected_previous": None,
        "required_metric_ids": ["precision"],
        "required_strata_ids": ["ny"],
        "all_thresholds_required": True,
        "unknown_fails_claim": True,
        "independent_truth_required": True,
        "max_scope": {
            "task_kind": "relation",
            "family_ids": ["H1"],
            "source_refs": [],
            "jurisdictions": ["US-NY"],
            "representation_versions": [],
            "relation_class": "synthetic",
            "consequence_class": "synthetic",
            "population_ref": artifact,
        },
        "expires_after_seconds": None,
    }
    return body | changes


def metric(name: str = "precision", **changes: Any) -> Doc:
    body: Doc = {
        "metric": name,
        "numerator_definition": "supported released outputs",
        "denominator_definition": "every released output",
        "unit": "ratio",
        "aggregation": "ratio",
        "direction": "report_only",
        "threshold": None,
        "unknown_rule": "report_separately_never_zero",
        "stratum_refs": [],
    }
    return body | changes


def metric_policy_body(refs: dict[str, Doc], **changes: Any) -> Doc:
    # The promotion predicate requires ``precision``: it needs an adopted (synthetic) threshold.
    body: Doc = {
        "version": "1",
        "metrics": [metric(direction="at_least", threshold=0.5)],
        "minimum_sample_policy_ref": refs[MINIMUM_SAMPLE_KIND],
        "confidence_method_ref": refs[CONFIDENCE_KIND],
        "promotion_predicate_ref": refs[PROMOTION_KIND],
        "fixed_error_priority": (
            "forbidden/evidence/fabrication; grain/equality/time/correction; unsupported meaning;"
            " missed links/useful coverage; latency/cost at fixed quality"
        ),
        "author_can_lock": False,
    }
    return body | changes


def split_body(**changes: Any) -> Doc:
    partitions = {"o1": "training", "o2": "development", "o3": "heldout", "o4": "heldout"}
    body: Doc = {
        "version": "1",
        "grouping_dimensions": ["entity_cluster"],
        "must_be_disjoint": True,
        "freeze_before_candidate_run": True,
        "assignments": [
            {"opportunity_id": o, "partition": p, "group_key": f"g-{o}"}
            for o, p in partitions.items()
        ],
    }
    return body | changes


def rubric_body(**changes: Any) -> Doc:
    body: Doc = {
        "version": "1",
        "task_kind": "relation",
        "claim_type": "same_entity",
        "definition": "Synthetic rubric: the two records name the same entity.",
        "permitted_truth_bases": ["independent_human", "model_proxy", "synthetic_expected"],
        "support_rules": ["the permitted evidence names both records"],
        "contrary_rules": ["the permitted evidence distinguishes them"],
        "unknown_rules": ["the evidence is unavailable"],
        "positive_example_refs": [],
        "negative_example_refs": [],
        "required_independent_roles": ["first assessor", "second validator", "adjudicator"],
        "correction_invalidation_scope_ref": ext_ref("CorrectionScope", "scope-1"),
    }
    return body | changes


@dataclass
class DesignWorld:
    designs: EvaluationDesigns
    authorities: FixtureAuthorities
    evidence: FixtureEvidence
    clock: datetime = T0
    tenant: str = TENANT
    commands: int = 0
    realm: str = REALM
    refs: dict[str, Doc] = field(default_factory=dict)

    def tick(self) -> datetime:
        self.clock += timedelta(seconds=1)
        return self.clock

    def command(self) -> str:
        self.commands += 1
        return f"cmd-{self.commands}"

    def appoint(self, principal: str, *roles: str) -> None:
        for role in roles:
            self.authorities.appointed.add((principal, role))

    def author(self, kind: str, body: Doc, actor: str = AUTHOR) -> RecordState:
        return self.designs.author(
            self.realm, kind, unshared(body), tenant_id=self.tenant, actor=actor,
            command_id=self.command(), operation_id="e201_authoring_create", now=self.tick(),
        )  # fmt: skip

    def create(self, kind: str, body: Doc, actor: str = AUTHOR) -> RecordState:
        return self.designs.create(
            self.realm, kind, unshared(body), tenant_id=self.tenant, actor=actor,
            command_id=self.command(), operation_id="fixture", now=self.tick(),
        )  # fmt: skip

    def ref_of(self, state: RecordState) -> Doc:
        return plain_ref(state.head.ref)

    def build(
        self,
        by: Mapping[str, str] | None = None,
        metrics: list[Doc] | None = None,
        **overrides: Doc,
    ) -> RecordState:
        """The complete synthetic design and its frame draft; ``overrides`` replace bodies by
        kind name (``manifest``, ``strata``, ``inclusion``, ``exclusion``, ``minimum``,
        ``confidence``, ``promotion``, ``metric``, ``split``, ``rubric``); ``by`` names another
        author of an input by the same names (default: ``AUTHOR``); ``metrics`` replaces the
        metric policy's entries (its other members stay the default's)."""
        authors = dict(by or {})
        bodies = {
            "manifest": (MANIFEST_KIND, manifest_body()),
            "strata": (STRATA_KIND, strata_body()),
            "inclusion": (RULES_KIND, rules_body("all")),
            "exclusion": (RULES_KIND, rules_body("any", name="synthetic exclusions")),
            "minimum": (MINIMUM_SAMPLE_KIND, minimum_sample_body()),
            "confidence": (CONFIDENCE_KIND, confidence_body()),
            "promotion": (PROMOTION_KIND, promotion_body()),
        }
        for name, (kind, body) in bodies.items():
            actor = authors.get(name, AUTHOR)
            self.refs[name] = self.ref_of(self.author(kind, overrides.get(name, body), actor))
        authored = {MINIMUM_SAMPLE_KIND: self.refs["minimum"],
                    CONFIDENCE_KIND: self.refs["confidence"],
                    PROMOTION_KIND: self.refs["promotion"]}  # fmt: skip
        metric_state = self.create(
            METRIC_KIND,
            overrides.get(
                "metric",
                metric_policy_body(authored)
                if metrics is None
                else metric_policy_body(authored, metrics=metrics),
            ),
            authors.get("metric", AUTHOR),
        )
        self.refs["metric"] = self.ref_of(metric_state)
        split = self.create(
            SPLIT_KIND, overrides.get("split", split_body()), authors.get("split", AUTHOR)
        )
        self.refs["split"] = self.ref_of(split)
        self.refs["contamination"] = unshared(
            dict((split.derived or {})["contamination_check_ref"])
        )
        self.refs["rubric"] = self.ref_of(
            self.create(
                RUBRIC_KIND, overrides.get("rubric", rubric_body()), authors.get("rubric", AUTHOR)
            )
        )
        return self.create(FRAME_KIND, self.frame_body(), authors.get("frame", AUTHOR))

    def frame_body(self, **changes: Any) -> Doc:
        body: Doc = {
            "target_definition": "Synthetic same-entity pairs (isolated fixture).",
            "opportunity_manifest_ref": self.refs["manifest"],
            "strata_policy_ref": self.refs["strata"],
            "split_policy_ref": self.refs["split"],
            "sampling_seed": "synthetic-seed-1",
            "inclusion_rules_ref": self.refs["inclusion"],
            "exclusion_rules_ref": self.refs["exclusion"],
            "query_ids": ["Q01"],
            "correction_ids": ["C01"],
            "contamination_check_ref": self.refs["contamination"],
        }
        return body | changes

    def review(self, frame: RecordState, decision: str = "approve", **changes: Any) -> Doc:
        body: Doc = {
            "candidate_ref": self.ref_of(frame),
            "decision": decision,
            "rubric_ref": self.refs["rubric"],
            "readout_refs": [self.refs["metric"], self.refs["split"]],
            "impact_ref": self.refs["contamination"],
            "remaining_obligation_refs": [],
        }
        return body | changes

    def freeze(
        self, frame: RecordState, actor: str = FREEZER, decision: str = "approve", **changes: Any
    ) -> tuple[RecordState, Doc]:
        return self.designs.freeze(
            self.realm, frame.record_id, self.review(frame, decision, **changes),
            tenant_id=self.tenant,
            actor=actor, command_id=self.command(), operation_id="e201_evaluation_frames_decide",
            now=self.tick(),
        )  # fmt: skip

    def frozen(self) -> RecordState:
        """A complete design frozen by an appointed independent freezer."""
        self.appoint(FREEZER, "freezer")
        frame = self.build()
        state, _ = self.freeze(frame)
        return state

    def study(self, metrics: list[Doc] | None = None, **overrides: Doc) -> dict[str, Doc]:
        """The two-study fixture's frame (``study_bodies``, with ``overrides``), designed and
        frozen by an appointed independent freezer at ``STUDY_FRAME_AT`` (before the fixture
        protocols' own ``frozen_at``, which a protocol may not predate: ADR-231 §4); the clock
        then returns to where it was. Returns the refs a protocol binds (``frame`` is the
        frozen version); ``metrics`` replaces its metric policy's entries."""
        self.appoint(FREEZER, "freezer")
        resume, self.clock = self.clock, STUDY_FRAME_AT
        try:
            frame = self.build(metrics=metrics, **(study_bodies() | overrides))
            state, _ = self.freeze(frame)
        finally:
            self.clock = max(resume, self.clock)
        self.refs["frame"] = self.ref_of(state)
        return {name: self.refs[name] for name in ("frame", "split", "manifest", "rubric")}

    def protocol(self, body: Doc, actor: str = AUTHOR) -> RecordState:
        """Author one ``StudyProtocolV1`` version through the registry's one author entry."""
        return self.author(PROTOCOL_KIND, body, actor)

    def opportunity_ref(self, frame: RecordState, opportunity_id: str = "o1") -> Doc:
        entries = (frame.frozen or {})["opportunities"]
        entry = next(e for e in entries if e["opportunity_id"] == opportunity_id)
        return plain_ref(entry["ref"])

    def label_body(self, frame: RecordState, **changes: Any) -> Doc:
        body: Doc = {
            "opportunity_ref": self.opportunity_ref(frame),
            "rubric_ref": self.refs["rubric"],
            "claim_ref": ext_ref("RelationClaim", "claim-1"),
            "verdict": "supported",
            "truth_basis": "independent_human",
            "evidence_refs": [ext_ref("EvidenceSpan", "span-1")],
            "contrary_refs": [],
            "supersedes_ref": None,
            "reviewer_authority_ref": ext_ref("Appointment", "appointment-1"),
            "active_seconds": 120,
            "original_truth_verdict": "supported",
            "uncertainty_reason": None,
        }
        return body | changes

    def label(self, frame: RecordState, actor: str = LABELER, **changes: Any) -> RecordState:
        self.appoint(actor, "labeler")
        return self.create(LABEL_KIND, self.label_body(frame, **changes), actor=actor)

    def adjudicate(
        self, label: RecordState, readouts: list[Doc], actor: str = ADJUDICATOR, **changes: Any
    ) -> tuple[RecordState, Doc]:
        body = label.head.body()
        review: Doc = {
            "candidate_ref": self.ref_of(label),
            "decision": "approve",
            "rubric_ref": body["rubric_ref"],
            "readout_refs": readouts,
            "impact_ref": body["opportunity_ref"],
            "remaining_obligation_refs": [],
        } | changes
        return self.designs.adjudicate(
            self.realm, label.record_id, review, tenant_id=self.tenant, actor=actor,
            command_id=self.command(), operation_id="e201_evaluation_labels_decide",
            now=self.tick(),
        )  # fmt: skip


def design_world(now: datetime | None = None) -> DesignWorld:
    authorities, evidence = FixtureAuthorities(), FixtureEvidence()
    return DesignWorld(EvaluationDesigns(authorities, evidence), authorities, evidence, now or T0)


AUTHORING_OPERATIONS = ("e201_authoring_create", "e201_authoring_read")


def evaluation_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the evaluation design purpose's own operations and permissions, the
    generic authoring create and read and the six authored kinds' and the study protocol's
    permissions (any other purpose
    is the catalog provider's grant)."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == EVALUATION_DESIGN_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS,
             *AUTHORING_OPERATIONS}
        )  # fmt: skip
        permissions = {catalog().operation(op).permission for op in operations}
        permissions |= {
            authoring_permission(kind, act)
            for kind in (*AUTHORED_KINDS, PROTOCOL_KIND)
            for act in ("author", "read")
        }
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class EvaluationDesignProvider(CatalogProvider):
    """The fixture provider of the evaluation design route tests: the catalog provider with the
    evaluation design purpose's grant and the owner's item heads."""

    design_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = evaluation_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.design_owner is None:
            return None
        return self.design_owner.target_head(operation_id, path_parameters, scope)


# --- the prospective study protocol (EVAL01B, ADR-230) ----------------------------------------
# The two-study, four-role fixture of E201-study-fixtures.json: opportunities dev, cal, u1, u2 and
# challenge of one frozen frame (``study_bodies``), and its two protocols (``fixture_protocol``)
# with the fixture's exact numbers (pi 0.1 and weight 10 travel only as exact decimals: the
# shared transport refuses a number that is not exactly a binary float, D-SEM03A-5), rebound to
# the frozen frame the registry actually holds (the fixture's frame, split and manifest refs are
# design stand-ins; its candidate arm refs stay as they are: cited, never resolved).

STUDY_FIXTURES = "docs/design/engine-phase2/E201-study-fixtures.json"
STUDY_FIXTURES_SHA256 = "c46e086fbb24f89066feb0b94f1fedcc19d0666448240456cbd02ba36ef561e1"
STUDY_IDS = ("dev", "cal", "u1", "u2", "challenge")
# When the library world freezes the study frame: before the fixture protocols' ``frozen_at``
# (2026-01-02T00:00:00Z), which ADR-231 §4 requires to be at or after the frame's own freeze.
STUDY_FRAME_AT = datetime(2026, 1, 1, tzinfo=UTC)
STUDY_PARTITIONS = {
    "dev": "training",
    "cal": "development",
    "u1": "heldout",
    "u2": "heldout",
    "challenge": "heldout",
}


def study_fixtures() -> Any:
    """The pinned study fixture document with its exact numbers (codec ``JsonNumber``)."""
    data = (REPO_ROOT / STUDY_FIXTURES).read_bytes()
    return load_pinned_json(data, STUDY_FIXTURES_SHA256, STUDY_FIXTURES)


def study_bodies() -> dict[str, Doc]:
    """``DesignWorld.build`` overrides of the study frame: the five fixture opportunities (the
    fixture manifest's own members, each with its own source so the split's ``source`` grouping
    is verifiable), the fixture split's assignments and group keys, one stratum
    ``S`` and an inclusion rule over the fixture task kind."""
    manifest = manifest_body(
        name="study opportunities",
        opportunities=[
            opportunity(
                identifier, family_id="H3", jurisdiction="synthetic",
                time_window="2026-01", entity_cluster=None, task_kind="fixture accuracy",
            )
            for identifier in STUDY_IDS
        ],
    )  # fmt: skip
    cell = {
        "cell_id": "S",
        "dimension_values": [{"dimension": "jurisdiction", "value": "synthetic"}],
        "minimum_count": 1,
        "required": True,
    }
    include = {
        "field": "task_kind",
        "operator": "eq",
        "values": ["fixture accuracy"],
        "reason": "synthetic: fixture accuracy opportunities only",
    }
    promotion = promotion_body(required_strata_ids=["S"])
    promotion["max_scope"]["jurisdictions"] = ["synthetic"]
    return {
        "manifest": manifest,
        "strata": strata_body(dimensions=["jurisdiction"], cells=[cell]),
        "inclusion": rules_body("all", rules=[include]),
        "minimum": minimum_sample_body(
            per_stratum=[{"stratum_id": "S", "minimum_count": 1, "on_shortfall": "inconclusive"}]
        ),
        "promotion": promotion,
        "split": split_body(
            grouping_dimensions=["source"],
            assignments=[
                {"opportunity_id": o, "partition": p, "group_key": f"g-{o}"}
                for o, p in STUDY_PARTITIONS.items()
            ],
        ),
    }


def over_sources(**sources: tuple[str, ...]) -> dict[str, Doc]:
    """The ``study_bodies`` override whose named opportunities have these sources instead of their
    own; every split group key stays distinct."""
    manifest = study_bodies()["manifest"]
    rows = [dict(o) for o in manifest["opportunities"]]
    for row in rows:
        if row["opportunity_id"] in sources:
            row["source_refs"] = [ext_ref("Source", n) for n in sources[row["opportunity_id"]]]
    return {"manifest": manifest | {"opportunities": rows}}


def sharing(body: Doc, member: str, *names: str) -> Doc:
    """``body`` whose named rows state one value of ``member`` (a cluster, lineage or unit)."""
    for row in body["opportunities"]:
        if row["opportunity_id"] in names:
            row[member] = f"shared-{member}"
    return body


def one_unit_protocol(refs: Mapping[str, Any]) -> Doc:
    """The binomial study with a power plan of one unit (reject on it: type I error 0.25 under
    rate 0.25, power 0.875 under rate 0.875), so its author claims no second independent unit."""
    body = binomial_protocol(http_protocol(refs))
    body["power"][0] |= {
        "null_rate": 0.25, "meaningful_difference": 0.625, "planned_independent_n": 1,
        "rejection_counts": [1], "achieved_power": 0.875, "achieved_type_i_error": 0.25,
    }  # fmt: skip
    return body


_PROTOCOL_INSTANTS = (
    "frozen_at", "evidence_cutoff", "feature_cutoff", "label_cutoff", "candidate_selection_at",
    "first_outcome_exposure_at", "expires_at",
)  # fmt: skip


def retime(body: Doc, frozen_at: datetime) -> Doc:
    """``body`` with every instant moved by one shift that makes its ``frozen_at`` exactly
    ``frozen_at``: the fixture's own order and gaps are kept (a route world freezes its frame at
    the server's now, after the fixture's 2026-01-02 freeze; ADR-231 §4)."""
    out: Doc = unshared(body)
    shift = frozen_at - datetime.fromisoformat(out["frozen_at"].replace("Z", "+00:00"))

    def moved(text: str | None) -> str | None:
        if text is None:
            return None
        return (datetime.fromisoformat(text.replace("Z", "+00:00")) + shift).isoformat()

    for name in _PROTOCOL_INSTANTS:
        out[name] = moved(out[name])
    for row in out["opportunities"]:
        for name in ("first_exposed_at", "exposure_cutoff"):
            row["exposure"][name] = moved(row["exposure"][name])
    out["stopping"]["end_at"] = moved(out["stopping"]["end_at"])
    for look in out["stopping"]["looks"]:
        look["at"] = moved(look["at"])
    return out


def rebind(body: Doc, refs: Mapping[str, Any]) -> Doc:
    """A protocol body bound to the registry's frozen frame (``refs``: ``frame``, ``split``,
    ``manifest``, ``rubric``): every frame, split, manifest and rubric ref is replaced. When
    ``refs`` also names ``frame_frozen_at`` (a route world's frame, frozen at the server's now),
    the body is ``retime``d to that instant."""
    out: Doc = unshared(body)
    if "frame_frozen_at" in refs:
        out = retime(out, refs["frame_frozen_at"])
    out["frame_ref"] = unshared(refs["frame"])
    out["split_manifest_ref"] = unshared(refs["split"])
    out["opportunity_manifest_ref"] = unshared(refs["manifest"])
    out["truth_rubric_ref"] = unshared(refs["rubric"])
    for member in ("sampling_designs", "estimands"):
        for item in out[member]:
            item["frame_ref"] = unshared(refs["frame"])
    return out


def fixture_protocol(study: str, refs: Mapping[str, Any]) -> Doc:
    """Study ``A`` or ``B``'s exact authored protocol body, rebound to ``refs``."""
    found = next(s for s in study_fixtures()["studies"] if s["id"] == study)
    return rebind(found["author"]["input"]["body"], refs)


def http_protocol(refs: Mapping[str, Any], **changes: Any) -> Doc:
    """Study A's protocol with every non-integer number exactly a binary float (the transport
    refuses any other): pi 0.125 and weight 8 for u2, confidence 0.75 and alpha 0.25."""
    document = json.loads((REPO_ROOT / STUDY_FIXTURES).read_bytes())
    found = next(s for s in document["studies"] if s["id"] == "A")
    body = rebind(found["author"]["input"]["body"], refs)
    u2 = next(o for o in body["opportunities"] if o["opportunity_id"] == "u2")
    u2["inclusion_probability"], u2["analysis_weight"] = 0.125, 8.0
    plan = body["interval_plans"][0]
    plan["confidence_level"], plan["alpha"] = 0.75, 0.25
    body["multiplicity"]["family_alpha"] = 0.25
    body["multiplicity"]["allocations"][0]["alpha"] = 0.25
    return body | changes


def binomial_protocol(body: Doc) -> Doc:
    """``body`` made an exact-binomial study of its two untouched rows (u1, u2 at pi 1, weight 1,
    an independent Bernoulli sample): a one-sided lower exact-binomial bound at confidence
    0.75 (alpha 0.25, the whole Bonferroni family; ``tail`` names the bound reported, ADR-232 §2)
    and its exact power plan for n = 2 (an upper region, reject on 2 successes: type I error 0.25
    under rate 0.5, power 0.765625 under rate 0.875). Every number is exactly a binary float, so
    the body also travels over HTTP."""
    out: Doc = unshared(body)
    for row in out["opportunities"]:
        if row["opportunity_id"] in ("u1", "u2"):
            row["inclusion_probability"], row["analysis_weight"] = 1, 1
    independence = [ext_ref("IndependenceEvidence", "independent-units")]
    out["interval_plans"] = [
        {
            "estimand_id": "accuracy",
            "method": "exact_binomial_independent",
            "confidence_level": 0.75,
            "alpha": 0.25,
            "tail": "lower",
            "dependence_unit": "opportunity",
            "grouping_dimensions": ["publisher_lineage"],
            "minimum_independent_groups": 2,
            "bootstrap_resamples": None,
            "bootstrap_seed": None,
            "independence_evidence_refs": independence,
            "variance_basis": "independent_units",
            "insufficient_groups_action": "descriptive_inconclusive",
        }
    ]
    out["multiplicity"]["family_alpha"] = 0.25
    out["multiplicity"]["allocations"][0]["alpha"] = 0.25
    out["stopping"]["planned_units"] = 2
    out["stopping"]["looks"][0]["after_units"] = 2
    out["power"] = [
        {
            "method": "exact_binomial_rejection_region",
            "estimand_id": "accuracy",
            "null_rate": 0.5,
            "alternative_rate": 0.875,
            "meaningful_difference": 0.375,
            "alpha": 0.25,
            "target_power": 0.75,
            "planned_independent_n": 2,
            "rejection_counts": [2],
            "achieved_power": 0.765625,
            "achieved_type_i_error": 0.25,
            "development_basis_refs": [ext_ref("DevelopmentReadout", "pilot")],
            "independence_evidence_refs": independence,
            "claim": "superiority",
        }
    ]
    return out
