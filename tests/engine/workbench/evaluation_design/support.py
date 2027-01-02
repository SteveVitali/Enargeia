"""Builders of the E201-EVAL design route tests.

``DesignRouteWorld`` signs in the owner account (the author), four more members of the author's
tenant (freezer, labeler, validator, adjudicator: ``member_session``, a fixture stand-in for the
absent membership endpoint) and a principal of another tenant; it installs the evaluation design
owner's handlers and authored kinds on the mounted runtime's command registry over a real
``EvaluationDesigns`` with the fixture appointment and evidence seams (nobody is appointed until a
test appoints them), and connects the fixture ``EvaluationDesignProvider`` and a permitting identity
witness. ``command`` runs one command exactly as a client does: the precondition read, then the
POST with its key and If-Match. ``design`` builds the complete synthetic design over HTTP. Every
ref a label or adjudication cites is read over HTTP (``corpus``: the frozen frame's workload
corpus; ``opportunity_ref``: an opportunity by its manifest position), never from the library.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta
from typing import Any

from engine.evaluation_design import PROTOCOL_KIND, EvaluationDesigns
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.evaluation_design import EVALUATION_DESIGN_PURPOSE, EvaluationDesignOwner
from engine.workbench.routes import EVALUATION_DESIGN_ROUTES
from tests.engine.workbench.admission.support import member_session
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support import evaluation_design as s
from tests.support.milestone import protocol_body
from tests.support.source_catalog import BUDGET_ROOT, REALM

AUTHORING = "/v1/engine/authoring-artifacts"
WORKLOADS = "/v1/engine/workloads"
FRAMES = "/v1/engine/evaluation/frames"
LABELS = "/v1/engine/evaluation/labels"
METRICS = "/v1/engine/evaluation/metric-policies"
SPLITS = "/v1/engine/evaluation/split-policies"
RUBRICS = "/v1/engine/evaluation/rubrics"
POSTS = {op: path for path, method, op in EVALUATION_DESIGN_ROUTES if method == "POST"}
POSTS["e201_authoring_create"] = AUTHORING
MEMBERS = {
    "freezer": "freezer@example.invalid",
    "labeler": "labeler@example.invalid",
    "validator": "validator@example.invalid",
    "adjudicator": "adjudicator@example.invalid",
}
OTHER_MAILBOX = "other-tenant@example.invalid"


class LosingDesigns(EvaluationDesigns):
    """Designs whose next create, freeze or adjudication is recorded and then loses its answer."""

    lose_next: bool = False

    def _lost(self, recorded: Any) -> Any:
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the design's answer was lost after its effect")
        return recorded

    def create(self, *args: Any, **kwargs: Any) -> Any:
        return self._lost(super().create(*args, **kwargs))

    def freeze(self, *args: Any, **kwargs: Any) -> Any:
        return self._lost(super().freeze(*args, **kwargs))

    def adjudicate(self, *args: Any, **kwargs: Any) -> Any:
        return self._lost(super().adjudicate(*args, **kwargs))


def context_body(tenant_id: str | None, purpose: str = EVALUATION_DESIGN_PURPOSE) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic evaluation design fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": purpose,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
        },
        "evidence_refs": [],
    }


def command_target(
    tenant_id: str,
    operation_id: str,
    identifier: str | None,
    purpose: str = EVALUATION_DESIGN_PURPOSE,
) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": purpose,
    }


def body_of(response: Any) -> Any:
    return json.loads(response.content)


class DesignRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        for role, mailbox in MEMBERS.items():
            self.sessions[role] = member_session(mount, mailbox, signed.tenant_id)
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.authorities = s.FixtureAuthorities()
        self.evidence = s.FixtureEvidence()
        self.designs = LosingDesigns(self.authorities, self.evidence)
        self.owner = EvaluationDesignOwner(self.designs, catalog(), clock=lambda: mount.now())
        self.provider = s.EvaluationDesignProvider(None, design_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.evaluation_design = self.owner
        self.keys = 0
        self.refs: dict[str, dict[str, Any]] = {}

    def principal(self, who: str) -> str:
        principal: str = self.sessions[who][1].principal_id
        return principal

    def appoint(self, who: str, *roles: str) -> None:
        for role in roles:
            self.authorities.appointed.add((self.principal(who), role))

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return body_of(response)

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        purpose: str = EVALUATION_DESIGN_PURPOSE,
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            target = command_target(signed.tenant_id, operation_id, identifier, purpose)
            pre = session.precondition(target)
            assert pre.status_code == 200, pre.content
            if_match = body_of(pre)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, purpose), "input": copy.deepcopy(body)}
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent

    def ok(self, operation_id: str, body: Any, identifier: str | None = None, **kw: Any) -> Any:
        response = self.command(operation_id, body, identifier, **kw)[0]
        assert response.status_code == 202, response.content
        return body_of(response)

    def created(self, operation_id: str, body: Any, **kw: Any) -> dict[str, Any]:
        target: dict[str, Any] = self.ok(operation_id, body, **kw)["target_ref"]
        return target

    def authored(self, kind: str, body: Any, **kw: Any) -> dict[str, Any]:
        return self.created("e201_authoring_create", {"kind": kind, "body": body}, **kw)

    def design(self, **overrides: Any) -> dict[str, Any]:
        """The complete synthetic design over HTTP; returns the frame draft's ref. ``overrides``
        replace bodies by name (``manifest``, ``strata``, ``inclusion``, ``minimum``,
        ``promotion``, ``split``; ``s.study_bodies()`` is the study frame)."""
        for name, kind, body in (
            ("manifest", "EvaluationOpportunityManifest", s.manifest_body()),
            ("strata", "StrataPolicy", s.strata_body()),
            ("inclusion", "EvaluationRuleSet", s.rules_body("all")),
            ("exclusion", "EvaluationRuleSet", s.rules_body("any", name="synthetic exclusions")),
            ("minimum", "MinimumSamplePolicy", s.minimum_sample_body()),
            ("confidence", "ConfidenceMethod", s.confidence_body()),
            ("promotion", "PromotionPredicate", s.promotion_body()),
        ):
            self.refs[name] = self.authored(kind, overrides.get(name, body))
        authored = {
            "MinimumSamplePolicy": self.refs["minimum"],
            "ConfidenceMethod": self.refs["confidence"],
            "PromotionPredicate": self.refs["promotion"],
        }
        gating = s.metric(direction="at_least", threshold=0.5)
        self.refs["metric"] = self.created(
            "e201_evaluation_metric_policies_post",
            s.metric_policy_body(authored, metrics=[gating]),
        )
        self.refs["split"] = self.created(
            "e201_evaluation_split_policies_post", overrides.get("split", s.split_body())
        )
        inspection = self.json(f"{SPLITS}/{self.refs['split']['id']}")["document"]
        self.refs["contamination"] = inspection["contamination_check_ref"]
        self.refs["rubric"] = self.created("e201_evaluationrubric_propose", s.rubric_body())
        self.refs["frame"] = self.created("e201_evaluation_frames_create", self.frame_body())
        return self.refs["frame"]

    def frame_body(self, **changes: Any) -> dict[str, Any]:
        body = {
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

    def review(self, candidate: dict[str, Any], **changes: Any) -> dict[str, Any]:
        body = {
            "candidate_ref": candidate,
            "decision": "approve",
            "rubric_ref": self.refs["rubric"],
            "readout_refs": [self.refs["metric"], self.refs["split"]],
            "impact_ref": self.refs["contamination"],
            "remaining_obligation_refs": [],
        }
        return body | changes

    def freeze(self, who: str = "freezer", **changes: Any) -> Any:
        frame = self.refs["frame"]
        return self.command(
            "e201_evaluation_frames_decide", self.review(frame, **changes), frame["id"], who
        )[0]

    def frozen(self, **overrides: Any) -> dict[str, Any]:
        """A frozen frame: designed by the author, frozen by the appointed freezer."""
        self.design(**overrides)
        self.appoint("freezer", "freezer")
        response = self.freeze()
        assert response.status_code == 202, response.content
        self.refs["frame"] = body_of(response)["target_ref"]
        return self.refs["frame"]

    def study(self) -> dict[str, Any]:
        """The two-study fixture's frame, frozen over HTTP; the refs a protocol binds, and the
        frame's freeze instant (``frame_frozen_at``: ``s.rebind`` retimes a protocol to it)."""
        self.frozen(**s.study_bodies())
        refs = {name: self.refs[name] for name in ("frame", "split", "manifest", "rubric")}
        frame = self.designs.record(REALM, refs["frame"]["id"], tenant_id=self.tenant)
        assert frame is not None and frame.frozen is not None
        return refs | {"frame_frozen_at": datetime.fromisoformat(frame.frozen["frozen_at"])}

    def corpus(self, who: str = "author", frame_id: str | None = None) -> list[dict[str, Any]]:
        """Every item of the frame's workload corpus page by page, over HTTP only."""
        identifier = frame_id or self.refs["frame"]["id"]
        items: list[dict[str, Any]] = []
        cursor = None
        while True:
            query = f"?filter_ref={identifier}&limit=2" + (
                "" if cursor is None else f"&cursor={cursor}"
            )
            page = self.json(f"{WORKLOADS}{query}", who)
            items += page["items"]
            cursor = page["next_cursor"]
            if cursor is None:
                return items

    def opportunity_ref(self, position: int = 0, who: str = "author") -> dict[str, Any]:
        """The server's ref of the manifest's ``position``-th opportunity, read over HTTP."""
        found = [i for i in self.corpus(who) if i["kind"] == "EvaluationOpportunity"]
        ref: dict[str, Any] = found[position]["state"]["ref"]
        return ref

    def label_body(self, **changes: Any) -> dict[str, Any]:
        body = {
            "opportunity_ref": self.opportunity_ref(),
            "rubric_ref": self.refs["rubric"],
            "claim_ref": s.ext_ref("RelationClaim", "claim-1"),
            "verdict": "supported",
            "truth_basis": "independent_human",
            "evidence_refs": [s.ext_ref("EvidenceSpan", "span-1")],
            "contrary_refs": [],
            "supersedes_ref": None,
            "reviewer_authority_ref": s.ext_ref("Appointment", "appointment-1"),
            "active_seconds": 120,
            "original_truth_verdict": "supported",
            "uncertainty_reason": None,
        }
        return body | changes

    def label(self, who: str = "labeler", **changes: Any) -> Any:
        self.appoint(who, "labeler")
        return self.command("e201_evaluation_labels_create", self.label_body(**changes), who=who)[0]


def milestone_chains(world: DesignRouteWorld) -> dict[str, dict[str, Any]]:
    """The three role chains of a milestone protocol, built over HTTP (PROOF03A): for each role
    a frame frozen by the appointed freezer, its metric policy and rubric, and study A's protocol
    over it (binary-exact numbers: ``s.http_protocol``)."""
    chains: dict[str, dict[str, Any]] = {}
    for role in ("draft", "resolution", "business"):
        refs: dict[str, Any] = dict(world.study())
        refs["metric"] = world.refs["metric"]
        refs["study"] = world.authored(PROTOCOL_KIND, s.http_protocol(refs))
        chains[role] = refs
    return chains


def http_milestone(chains: dict[str, dict[str, Any]], **changes: Any) -> dict[str, Any]:
    """The milestone body of ``chains`` that fits the shared transport's 16,384-byte body bound
    (D-SEM01B-8): the O208 fixture protocol with one current dependency ref (of its 17)."""
    body = protocol_body(chains, **changes)
    body["current_dependency_refs"] = body["current_dependency_refs"][:1]
    return body
