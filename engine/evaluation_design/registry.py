"""``EvaluationDesigns``: the in-process registry of a tenant's evaluation design (D-EVAL01A-1).

Every record is tenant-private and per realm, a sequence of immutable versions with an
append-only history; nothing recorded is changed or removed. Identities are opaque and the
server's (``scoped_id`` from the command identity, never from a name, URL or digest).

* **Authored kinds** (E201 ``EvaluationOpportunityManifest``, ``StrataPolicy``,
  ``EvaluationRuleSet``, ``MinimumSamplePolicy``, ``ConfidenceMethod``, ``PromotionPredicate``):
  ``expected_previous`` null creates an artifact; otherwise it must be exactly the artifact's
  current head (409 ``expected_previous_stale``), the only mutable draft head (compare-and-set
  inside the lock). Each version label is used once per artifact (409 ``version_exists``).
* **Metric policies** cite exact minimum-sample, confidence and promotion versions; a gating metric
  whose threshold is null keeps the policy ``draft`` (``threshold_undefined``) and disables every
  freeze that cites it. ``author_can_lock`` is always false.
* **Split policies** derive their assignment, partition and contamination refs (``derive_split``);
  a failed contamination check is recorded and kept.
* **Rubrics** record the truth bases a label may use and the independent roles it needs.
* **Frames** (``FrameDraft``) cite exact authored and owned versions; the contamination check they
  cite must be the cited split's derived check. ``freeze`` (the E201 freeze protocol) needs a
  current appointed freezer who is not the frame's author, the exact frame head, the rubric, exactly
  the metric and split policies as readouts and the contamination check as impact; ``approve``
  records the immutable frozen version (``freezing.freeze_frame``), other decisions are recorded and
  leave the draft (``reject`` ends it). A frozen frame is never frozen again: a new frame is a new
  draft.
* **Labels** (``LabelDecision``) cite a frozen opportunity, the rubric frozen with its frame, a
  permitted truth basis, evidence the labeler may read now and an authority the appointment seam
  judges current. One principal keeps one current label per opportunity and claim and replaces it
  only by superseding it (the earlier label is kept); another principal's label is never superseded.
  A model proxy or a synthetic expected answer is never independent truth, and two labels by one
  principal are never two labelers.
* **Adjudication** of a label needs a current appointed adjudicator who made none of the labels of
  that opportunity and claim, a disagreement among current labels of distinct principals, the
  label's rubric and opportunity, and exactly the current labels as readouts. It is recorded beside
  the labels; no initial label changes.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

from .documents import (
    AUTHORED_DECODERS,
    METRIC_POLICY_REFS,
    OWNED_DECODERS,
    content_digest,
    digest_of,
    freeze,
    plain,
    ref,
    same,
    scoped_id,
)
from .freezing import FROZEN_VERSION, derive_split, freeze_frame, gating_thresholds_undefined
from .records import DesignRefusal, Event, EvidenceAccess, ReviewerAuthorities, Version
from .vocabulary import (
    ADJUDICATION_KIND,
    AUTHORED_KINDS,
    CONFIDENCE_KIND,
    E201,
    FRAME_KIND,
    FREEZE_DECISION_KIND,
    INDEPENDENT_BASES,
    LABEL_KIND,
    MANIFEST_KIND,
    METRIC_KIND,
    MINIMUM_SAMPLE_KIND,
    PROMOTION_KIND,
    RUBRIC_KIND,
    RULES_KIND,
    SPLIT_KIND,
    STRATA_KIND,
)

_PREFIX: Final = {
    MANIFEST_KIND: "opportunity-manifest",
    STRATA_KIND: "strata-policy",
    RULES_KIND: "rule-set",
    MINIMUM_SAMPLE_KIND: "minimum-sample-policy",
    CONFIDENCE_KIND: "confidence-method",
    PROMOTION_KIND: "promotion-predicate",
    FRAME_KIND: "frame",
    LABEL_KIND: "label",
    METRIC_KIND: "metric-policy",
    SPLIT_KIND: "split-policy",
    RUBRIC_KIND: "rubric",
}
# The kind each frame and metric-policy member must name.
_FRAME_KINDS: Final = {
    "opportunity_manifest_ref": MANIFEST_KIND,
    "strata_policy_ref": STRATA_KIND,
    "split_policy_ref": SPLIT_KIND,
    "inclusion_rules_ref": RULES_KIND,
    "exclusion_rules_ref": RULES_KIND,
}
_METRIC_KINDS: Final = {
    "minimum_sample_policy_ref": MINIMUM_SAMPLE_KIND,
    "confidence_method_ref": CONFIDENCE_KIND,
    "promotion_predicate_ref": PROMOTION_KIND,
}
DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")
# Decisions that settle a label set (a second one on the same set is refused).
_SETTLING: Final = frozenset({"approve", "reject"})


@dataclass(frozen=True, slots=True)
class RecordState:
    """An immutable snapshot of one record. ``frozen`` is a frozen frame's frozen content,
    ``derived`` a split's inspection, ``decisions`` its freeze decisions or a label's
    adjudications (each a mapping with its ``ref``)."""

    kind: str
    record_id: str
    tenant_id: str
    versions: tuple[Version, ...]
    events: tuple[Event, ...]
    lifecycle: str
    frozen: Mapping[str, Any] | None = field(default=None, repr=False)
    derived: Mapping[str, Any] | None = field(default=None, repr=False)
    decisions: tuple[Mapping[str, Any], ...] = field(default=(), repr=False)

    @property
    def head(self) -> Version:
        return self.versions[-1]

    @property
    def author_id(self) -> str:
        return self.versions[0].author_id

    def version(self, label: str) -> Version | None:
        return next((v for v in self.versions if v.version == label), None)

    def frozen_document(self) -> dict[str, Any] | None:
        return None if self.frozen is None else plain(self.frozen)

    def derived_document(self) -> dict[str, Any] | None:
        return None if self.derived is None else plain(self.derived)


_Key = tuple[str, str, str]  # (realm, tenant, record id)


def _claim_key(claim: Mapping[str, Any]) -> str:
    return content_digest(plain(claim))


class EvaluationDesigns:
    """The registry (module docstring). ``authorities`` and ``evidence`` are required seams."""

    def __init__(self, authorities: ReviewerAuthorities, evidence: EvidenceAccess) -> None:
        self.authorities = authorities
        self.evidence = evidence
        self._lock = threading.RLock()
        self._records: dict[_Key, RecordState] = {}
        self._order: list[_Key] = []
        # (realm, tenant, opportunity ref id) -> (frame id, frozen entry)
        self._opportunities: dict[_Key, tuple[str, Mapping[str, Any]]] = {}

    # --- reads ------------------------------------------------------------------------------

    def record(self, realm: str, record_id: str, *, tenant_id: str) -> RecordState | None:
        with self._lock:
            return self._records.get((realm, tenant_id, record_id))

    def records(self, realm: str, kind: str, *, tenant_id: str) -> tuple[RecordState, ...]:
        with self._lock:
            return tuple(
                self._records[k]
                for k in self._order
                if k[:2] == (realm, tenant_id) and self._records[k].kind == kind
            )

    def opportunity(
        self, realm: str, tenant_id: str, opportunity: Mapping[str, Any]
    ) -> tuple[RecordState, dict[str, Any]] | None:
        """The frozen frame and entry an exact opportunity ref names (``None``: not exact)."""
        with self._lock:
            found = self._opportunities.get((realm, tenant_id, str(opportunity.get("id"))))
            if found is None:
                return None
            frame_id, entry = found
            if not same(opportunity, entry["ref"]):
                return None
            frame = self._records[(realm, tenant_id, frame_id)]
            return frame, plain(entry)

    def labels_of(
        self, realm: str, tenant_id: str, opportunity_id: str, claim: Mapping[str, Any]
    ) -> tuple[RecordState, ...]:
        """Every label (current and superseded) of one opportunity and claim, in order."""
        key = _claim_key(claim)
        with self._lock:
            return tuple(
                s
                for s in self.records(realm, LABEL_KIND, tenant_id=tenant_id)
                if s.head.body()["opportunity_ref"]["id"] == opportunity_id
                and _claim_key(s.head.body()["claim_ref"]) == key
            )

    def standing(self, realm: str, label: RecordState) -> dict[str, Any]:
        """The label set of ``label``'s opportunity and claim: current labels, the distinct
        principals, how many are independent truth, whether they disagree, and adjudications."""
        body = label.head.body()
        labels = self.labels_of(
            realm, label.tenant_id, body["opportunity_ref"]["id"], body["claim_ref"]
        )
        current = [s for s in labels if s.lifecycle != "superseded"]
        independent = {
            s.author_id for s in current if s.head.body()["truth_basis"] in INDEPENDENT_BASES
        }
        answers = {
            (s.head.body()["verdict"], s.head.body()["original_truth_verdict"]) for s in current
        }
        adjudications = [d for s in labels for d in s.decisions]
        return {
            "current_label_refs": [plain(s.head.ref) for s in current],
            "labelers": len({s.author_id for s in current}),
            "independent_labelers": len(independent),
            "disagreement": len(answers) > 1,
            "adjudications": [plain(d) for d in adjudications],
        }

    def labeled(self, realm: str, frame: RecordState) -> int:
        """How many of a frozen frame's included opportunities have a current label."""
        if frame.frozen is None:
            return 0
        with self._lock:
            refs = {
                str(e["ref"]["id"])
                for e in frame.frozen["opportunities"]
                if e["disposition"] == "included"
            }
            return len(
                {
                    s.head.body()["opportunity_ref"]["id"]
                    for s in self.records(realm, LABEL_KIND, tenant_id=frame.tenant_id)
                    if s.lifecycle != "superseded"
                    and s.head.body()["opportunity_ref"]["id"] in refs
                }
            )

    def evidence_omissions(
        self, realm: str, label: RecordState, reader: str, now: datetime
    ) -> list[str]:
        """Each cited evidence item the reader may not read now, by pointer (never dropped)."""
        body = label.head.body()
        omissions = []
        for member in ("evidence_refs", "contrary_refs"):
            for index, item in enumerate(body[member]):
                access = self.evidence.access(realm, label.tenant_id, reader, item, now)
                if access != "accessible":
                    code = (
                        "evidence_inaccessible"
                        if access == "inaccessible"
                        else "evidence_access_unknown"
                    )
                    omissions.append(f"{code}:/{member}/{index}")
        return omissions

    def freeze_blockers(self, realm: str, frame: RecordState) -> list[str]:
        """Why the draft cannot be frozen as it stands (empty: only the review is missing)."""
        if frame.kind != FRAME_KIND:
            return []
        if frame.lifecycle != "draft":
            return [f"frame_{frame.lifecycle}"]
        try:
            self._bound_frame(realm, frame.tenant_id, frame.head.body(), current=True)
        except DesignRefusal as refusal:
            return [refusal.code]
        return []

    # --- writes -----------------------------------------------------------------------------

    def author(
        self,
        realm: str,
        kind: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record one authored-kind version (module docstring)."""
        if kind not in AUTHORED_KINDS:
            raise DesignRefusal("invalid", "kind_not_owned")
        body = AUTHORED_DECODERS[kind](raw)
        with self._lock:
            previous = body["expected_previous"]
            if previous is None:
                record_id = scoped_id(_PREFIX[kind], tenant_id, command_id)
                state = None
            else:
                state = self._records.get((realm, tenant_id, str(previous.get("id"))))
                if state is None or state.kind != kind:
                    raise DesignRefusal("absent", "expected_previous_absent", "/expected_previous")
                if not same(previous, state.head.ref):
                    raise DesignRefusal("conflict", "expected_previous_stale", "/expected_previous")
                if state.version(body["version"]) is not None:
                    raise DesignRefusal("conflict", "version_exists", "/version")
                record_id = state.record_id
            version = self._version(
                kind,
                record_id,
                body["version"],
                body,
                actor,
                command_id,
                now,
                None if state is None else state.head.ref,
            )
            action = "created" if state is None else "revised"
            return self._append(
                realm, tenant_id, kind, record_id, state, version, action, operation_id, "draft"
            )

    def create(
        self,
        realm: str,
        kind: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record a new metric policy, split policy, rubric, frame draft or label."""
        if kind not in OWNED_DECODERS:
            raise DesignRefusal("invalid", "kind_not_owned")
        body = OWNED_DECODERS[kind](raw)
        with self._lock:
            record_id = scoped_id(_PREFIX[kind], tenant_id, command_id)
            label = str(body.get("version", "1"))
            derived = None
            lifecycle = "proposed"
            if kind == METRIC_KIND:
                for member in METRIC_POLICY_REFS:
                    self._resolve(
                        realm, tenant_id, body[member], _METRIC_KINDS[member], f"/{member}"
                    )
                lifecycle = "draft" if gating_thresholds_undefined(body) else "proposed"
            elif kind == SPLIT_KIND:
                derived = derive_split(record_id, label, body)
                lifecycle = str(derived["contamination_state"])
            elif kind == FRAME_KIND:
                self._bound_frame(realm, tenant_id, body, current=False)
                lifecycle = "draft"
            elif kind == LABEL_KIND:
                return self._label(
                    realm, tenant_id, record_id, body, actor, command_id, operation_id, now
                )
            version = self._version(kind, record_id, label, body, actor, command_id, now, None)
            state = self._append(
                realm, tenant_id, kind, record_id, None, version, "created", operation_id, lifecycle
            )
            if derived is not None:
                state = self._store(realm, replace(state, derived=freeze(derived)))
            return state

    def freeze(
        self,
        realm: str,
        frame_id: str,
        review: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> tuple[RecordState, dict[str, Any]]:
        """Decide one frame draft (module docstring): ``(state, decision)``."""
        with self._lock:
            frame = self._records.get((realm, tenant_id, frame_id))
            if frame is None or frame.kind != FRAME_KIND:
                raise DesignRefusal("absent", "frame_absent")
            if not same(review["candidate_ref"], frame.head.ref):
                raise DesignRefusal("conflict", "candidate_not_head", "/candidate_ref")
            if frame.lifecycle != "draft":
                raise DesignRefusal("conflict", f"frame_{frame.lifecycle}", "/candidate_ref")
            if actor == frame.author_id:
                raise DesignRefusal("forbidden", "independent_freezer_required")
            body = frame.head.body()
            rubric = self._resolve(
                realm, tenant_id, review["rubric_ref"], RUBRIC_KIND, "/rubric_ref"
            )
            self._appointed(realm, tenant_id, actor, "freezer", None, rubric.ref, now)
            readouts = list(review["readout_refs"])
            metric = next((r for r in readouts if r.get("kind") == METRIC_KIND), None)
            if (
                len(readouts) != 2
                or metric is None
                or not any(same(r, body["split_policy_ref"]) for r in readouts)
            ):
                raise DesignRefusal("invalid", "readouts_not_exact", "/readout_refs")
            metric_version = self._resolve(realm, tenant_id, metric, METRIC_KIND, "/readout_refs")
            if not same(review["impact_ref"], body["contamination_check_ref"]):
                raise DesignRefusal("invalid", "impact_not_contamination_check", "/impact_ref")
            decision = str(review["decision"])
            frozen = None
            if decision == "approve":
                bound = self._bound_frame(realm, tenant_id, body, current=True)
                frozen = freeze_frame(
                    frame_id,
                    body,
                    bound["manifest"],
                    bound["strata"],
                    bound["inclusion"],
                    bound["exclusion"],
                    bound["split"],
                    metric_version.body(),
                    bound["minimum_sample"](metric_version),
                )
                frozen |= {
                    "frame_draft_ref": plain(frame.head.ref),
                    "rubric_ref": plain(rubric.ref),
                    "metric_policy_ref": plain(metric_version.ref),
                    "split_policy_ref": plain(body["split_policy_ref"]),
                    "contamination_check_ref": plain(body["contamination_check_ref"]),
                    "frozen_at": now.isoformat(),
                    "remaining_obligation_refs": [
                        plain(r) for r in review["remaining_obligation_refs"]
                    ],
                }
            record = {
                "decision": decision,
                "review": plain(review),
                "actor_id": actor,
                "at": now.isoformat(),
            }
            record_ref = ref(
                FREEZE_DECISION_KIND,
                scoped_id("freeze", tenant_id, command_id),
                "1",
                content_digest(record),
            )
            record["ref"] = record_ref
            evidence = (record_ref, *review["readout_refs"], review["rubric_ref"])
            if frozen is None:
                lifecycle = "rejected" if decision == "reject" else "draft"
                state = self._event(
                    realm,
                    frame,
                    f"decided:{decision}",
                    actor,
                    operation_id,
                    now,
                    frame.head.ref,
                    frame.head.ref,
                    evidence,
                )
                state = self._store(
                    realm,
                    replace(
                        state, lifecycle=lifecycle, decisions=(*state.decisions, freeze(record))
                    ),
                )
                return state, plain(record)
            digest = digest_of(
                FRAME_KIND, frame_id, FROZEN_VERSION, {"frame": body, "frozen": frozen}
            )
            version = Version(
                freeze(ref(FRAME_KIND, frame_id, FROZEN_VERSION, digest)),
                actor,
                command_id,
                now,
                frame.head.ref,
                freeze(body),
            )
            state = self._append(
                realm,
                tenant_id,
                FRAME_KIND,
                frame_id,
                frame,
                version,
                "frozen",
                operation_id,
                "frozen",
                evidence,
            )
            state = self._store(
                realm,
                replace(state, frozen=freeze(frozen), decisions=(*state.decisions, freeze(record))),
            )
            for entry in frozen["opportunities"]:
                self._opportunities[(realm, tenant_id, entry["ref"]["id"])] = (
                    frame_id,
                    freeze(entry),
                )
            return state, plain(record)

    def adjudicate(
        self,
        realm: str,
        label_id: str,
        review: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> tuple[RecordState, dict[str, Any]]:
        """Adjudicate a label's set (module docstring): ``(label state, adjudication)``."""
        with self._lock:
            label = self._records.get((realm, tenant_id, label_id))
            if label is None or label.kind != LABEL_KIND:
                raise DesignRefusal("absent", "label_absent")
            if not same(review["candidate_ref"], label.head.ref):
                raise DesignRefusal("conflict", "candidate_not_head", "/candidate_ref")
            if label.lifecycle == "superseded":
                raise DesignRefusal("conflict", "label_superseded", "/candidate_ref")
            body = label.head.body()
            labels = self.labels_of(
                realm, tenant_id, body["opportunity_ref"]["id"], body["claim_ref"]
            )
            if actor in {s.author_id for s in labels}:
                raise DesignRefusal("forbidden", "adjudicator_not_independent")
            if not same(review["rubric_ref"], body["rubric_ref"]):
                raise DesignRefusal("invalid", "rubric_differs", "/rubric_ref")
            self._appointed(realm, tenant_id, actor, "adjudicator", None, body["rubric_ref"], now)
            if not same(review["impact_ref"], body["opportunity_ref"]):
                raise DesignRefusal("invalid", "impact_not_opportunity", "/impact_ref")
            current = [s for s in labels if s.lifecycle != "superseded"]
            readouts = list(review["readout_refs"])
            if len(readouts) != len(current) or not all(
                any(same(r, s.head.ref) for r in readouts) for s in current
            ):
                raise DesignRefusal("invalid", "labels_unaccounted", "/readout_refs")
            answers = {
                (s.head.body()["verdict"], s.head.body()["original_truth_verdict"]) for s in current
            }
            if len({s.author_id for s in current}) < 2 or len(answers) < 2:
                raise DesignRefusal("conflict", "no_disagreement", "/readout_refs")
            decision = str(review["decision"])
            current_refs = sorted(content_digest(plain(s.head.ref)) for s in current)
            for earlier in (d for s in labels for d in s.decisions):
                if earlier["decision"] in _SETTLING and list(earlier["label_set"]) == current_refs:
                    raise DesignRefusal("conflict", "already_adjudicated", "/candidate_ref")
            record = {
                "decision": decision,
                "review": plain(review),
                "label_set": current_refs,
                "actor_id": actor,
                "at": now.isoformat(),
            }
            record["ref"] = ref(
                ADJUDICATION_KIND,
                scoped_id("adjudication", tenant_id, command_id),
                "1",
                content_digest(record),
            )
            state = self._event(
                realm,
                label,
                f"adjudicated:{decision}",
                actor,
                operation_id,
                now,
                label.head.ref,
                label.head.ref,
                (record["ref"], *readouts),
            )
            state = self._store(
                realm,
                replace(
                    state,
                    lifecycle=f"adjudicated:{decision}",
                    decisions=(*state.decisions, freeze(record)),
                ),
            )
            return state, plain(record)

    # --- internals --------------------------------------------------------------------------

    def _label(
        self,
        realm: str,
        tenant_id: str,
        record_id: str,
        body: dict[str, Any],
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        found = self.opportunity(realm, tenant_id, body["opportunity_ref"])
        if found is None:
            raise DesignRefusal("invalid", "opportunity_unresolved", "/opportunity_ref")
        frame, entry = found
        if entry["disposition"] != "included":
            raise DesignRefusal("invalid", "opportunity_excluded", "/opportunity_ref")
        frozen = frame.frozen or {}
        if not same(body["rubric_ref"], frozen.get("rubric_ref")):
            raise DesignRefusal("invalid", "rubric_not_frozen_with_frame", "/rubric_ref")
        rubric = self._resolve(realm, tenant_id, body["rubric_ref"], RUBRIC_KIND, "/rubric_ref")
        if body["truth_basis"] not in rubric.body()["permitted_truth_bases"]:
            raise DesignRefusal("invalid", "truth_basis_not_permitted", "/truth_basis")
        self._appointed(
            realm,
            tenant_id,
            actor,
            "labeler",
            body["reviewer_authority_ref"],
            body["rubric_ref"],
            now,
        )
        for member in ("evidence_refs", "contrary_refs"):
            for index, item in enumerate(body[member]):
                access = self.evidence.access(realm, tenant_id, actor, item, now)
                if access is None:
                    raise DesignRefusal(
                        "unavailable", "evidence_access_unknown", f"/{member}/{index}"
                    )
                if access != "accessible":
                    raise DesignRefusal("invalid", "evidence_inaccessible", f"/{member}/{index}")
        labels = self.labels_of(realm, tenant_id, body["opportunity_ref"]["id"], body["claim_ref"])
        mine = [s for s in labels if s.author_id == actor and s.lifecycle != "superseded"]
        superseded = None
        if body["supersedes_ref"] is None:
            if mine:
                raise DesignRefusal("conflict", "label_exists_use_supersedes", "/supersedes_ref")
        else:
            target = next((s for s in labels if same(body["supersedes_ref"], s.head.ref)), None)
            if target is None:
                raise DesignRefusal("invalid", "supersedes_unresolved", "/supersedes_ref")
            if target.author_id != actor:
                raise DesignRefusal("forbidden", "supersedes_another_labeler", "/supersedes_ref")
            if target.lifecycle == "superseded":
                raise DesignRefusal("conflict", "supersedes_not_current", "/supersedes_ref")
            if not same(target.head.body()["rubric_ref"], body["rubric_ref"]):
                raise DesignRefusal("invalid", "rubric_differs", "/supersedes_ref")
            superseded = target
        version = self._version(LABEL_KIND, record_id, "1", body, actor, command_id, now, None)
        state = self._append(
            realm,
            tenant_id,
            LABEL_KIND,
            record_id,
            None,
            version,
            "created",
            operation_id,
            "recorded",
        )
        if superseded is not None:
            earlier = self._event(
                realm,
                superseded,
                "superseded",
                actor,
                operation_id,
                now,
                superseded.head.ref,
                version.ref,
            )
            self._store(realm, replace(earlier, lifecycle="superseded"))
        return state

    def _appointed(
        self,
        realm: str,
        tenant_id: str,
        actor: str,
        role: str,
        authority: Mapping[str, Any] | None,
        rubric: Mapping[str, Any],
        now: datetime,
    ) -> None:
        standing = self.authorities.judge(realm, tenant_id, actor, role, authority, rubric, now)
        if standing is None:
            raise DesignRefusal("unavailable", f"{role}_authority_unknown")
        if standing != "appointed":
            raise DesignRefusal("forbidden", f"{role}_not_appointed")

    def _resolve(
        self,
        realm: str,
        tenant_id: str,
        cited: Mapping[str, Any],
        kind: str,
        pointer: str,
        *,
        current: bool = False,
    ) -> Version:
        """The exact recorded version ``cited`` names (kind, ID, version, digest)."""
        if cited.get("schema_uri") != E201 or cited.get("kind") != kind or "digest" not in cited:
            raise DesignRefusal("invalid", "reference_not_exact", pointer)
        state = self._records.get((realm, tenant_id, str(cited["id"])))
        chosen = None if state is None else state.version(str(cited["version"]))
        if state is None or state.kind != kind or chosen is None or not same(cited, chosen.ref):
            raise DesignRefusal("invalid", "reference_unresolved", pointer)
        if current and not same(cited, state.head.ref):
            raise DesignRefusal("conflict", "reference_not_current", pointer)
        return chosen

    def _bound_frame(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], *, current: bool
    ) -> dict[str, Any]:
        """The exact versions a frame body cites (``current``: each must still be its head)."""
        found: dict[str, Version] = {}
        for member, kind in _FRAME_KINDS.items():
            found[member] = self._resolve(
                realm, tenant_id, body[member], kind, f"/{member}", current=current
            )
        split_state = self._records[(realm, tenant_id, str(body["split_policy_ref"]["id"]))]
        split = split_state.derived_document() or {}
        if not same(body["contamination_check_ref"], split.get("contamination_check_ref")):
            raise DesignRefusal(
                "invalid", "contamination_check_differs", "/contamination_check_ref"
            )

        def minimum_sample(metric: Version) -> dict[str, Any]:
            cited = metric.body()["minimum_sample_policy_ref"]
            for member in METRIC_POLICY_REFS:
                self._resolve(
                    realm,
                    tenant_id,
                    metric.body()[member],
                    _METRIC_KINDS[member],
                    "/readout_refs",
                    current=True,
                )
            return self._resolve(
                realm, tenant_id, cited, MINIMUM_SAMPLE_KIND, "/readout_refs"
            ).body()

        return {
            "manifest": found["opportunity_manifest_ref"].body(),
            "strata": found["strata_policy_ref"].body(),
            "inclusion": found["inclusion_rules_ref"].body(),
            "exclusion": found["exclusion_rules_ref"].body(),
            "split": split,
            "minimum_sample": minimum_sample,
        }

    @staticmethod
    def _version(
        kind: str,
        record_id: str,
        label: str,
        body: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        previous: Mapping[str, Any] | None,
    ) -> Version:
        digest = digest_of(kind, record_id, label, body)
        return Version(
            freeze(ref(kind, record_id, label, digest)),
            actor,
            command_id,
            now,
            previous,
            freeze(body),
        )

    def _append(
        self,
        realm: str,
        tenant_id: str,
        kind: str,
        record_id: str,
        state: RecordState | None,
        version: Version,
        action: str,
        operation_id: str,
        lifecycle: str,
        evidence: Sequence[Mapping[str, Any]] = (),
    ) -> RecordState:
        events = () if state is None else state.events
        event = Event(
            len(events),
            version.recorded_at,
            version.author_id,
            action,
            operation_id,
            None if state is None else state.head.ref,
            version.ref,
            tuple(freeze(e) for e in evidence),
        )
        if state is None:
            fresh = RecordState(kind, record_id, tenant_id, (version,), (event,), lifecycle)
            key = (realm, tenant_id, record_id)
            self._order.append(key)
            return self._store(realm, fresh)
        return self._store(
            realm,
            replace(
                state,
                versions=(*state.versions, version),
                events=(*events, event),
                lifecycle=lifecycle,
            ),
        )

    def _event(
        self,
        realm: str,
        state: RecordState,
        action: str,
        actor: str,
        operation_id: str,
        now: datetime,
        before: Mapping[str, Any] | None,
        after: Mapping[str, Any] | None,
        evidence: Sequence[Mapping[str, Any]] = (),
    ) -> RecordState:
        event = Event(
            len(state.events),
            now,
            actor,
            action,
            operation_id,
            before,
            after,
            tuple(freeze(e) for e in evidence),
        )
        return self._store(realm, replace(state, events=(*state.events, event)))

    def _store(self, realm: str, state: RecordState) -> RecordState:
        self._records[(realm, state.tenant_id, state.record_id)] = state
        return state
