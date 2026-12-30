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
  current appointed freezer who authored no version of any input it freezes (the frame draft, the
  manifest, strata, rule sets, split, rubric, metric policy and the metric policy's minimum-sample,
  confidence and promotion versions: ``author_can_lock`` is const false), who can read every
  evidence item of the manifest's opportunities, the exact frame head, the rubric, exactly
  the metric and split policies as readouts and the contamination check as impact; ``approve``
  records the immutable frozen version (``freezing.freeze_frame``), other decisions are recorded and
  leave the draft (``reject`` ends it). A frozen frame is never frozen again: a new frame is a new
  draft.
* **Labels** (``LabelDecision``) cite a frozen opportunity, the rubric frozen with its frame, a
  permitted truth basis, evidence the labeler may read now and an authority the appointment seam
  judges current. One principal keeps one current label per opportunity and claim and replaces it
  only by superseding it (the earlier label is kept); another principal's label is never superseded.
  A label set is keyed by the claim's complete typed identity (a ``VersionedRef``'s five members or
  an ``UnversionedRef``'s three); independence is judged over every form of the same claim
  (``schema_uri``, ``kind``, ``id``). A model proxy or a synthetic expected answer is never
  independent truth, and two labels by one principal are never two labelers. A label is
  protected: only its labeler reads it, and an appointed adjudicator who labeled no form of its
  claim once labeling has closed (the current independent labels of two appointed principals
  disagree) or after deciding the set (``label_readable``; ``read_label`` records each read by
  anyone but the labeler). The labelers and the adjudicator stay separate in both orders: a label
  is refused from a principal who adjudicated any form of its claim on that opportunity
  (``labeler_adjudicated_claim``) or who read a label of that claim there under the adjudicator
  standing (``labeler_read_verdicts``), so a principal who read another's verdict never labels the
  set, let alone counts as an independent labeler of it (ADR-227).
* **Adjudication** of a label needs a current appointed adjudicator who made none of the labels of
  that opportunity and claim (in any form), a disagreement among the current labels that count
  (independent truth bases of labelers still appointed), the label's rubric and opportunity, and
  exactly the current labels as readouts. It is recorded beside the labels; no initial label
  changes. A command id names one record: reusing it is refused (``command_reused``).
"""

from __future__ import annotations

import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime
from fractions import Fraction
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
from .independence import StudyGroups, study_groups
from .milestone_documents import decode_milestone_protocol
from .milestone_rules import (
    MilestoneRoleInputs,
    body_problems,
    lineage_evidence,
    owned_elsewhere,
    role_members,
    role_of_task_kind,
    threshold_problems,
    undecided_thresholds,
)
from .records import (
    STANDINGS,
    CitedReferences,
    DesignRefusal,
    Event,
    EvidenceAccess,
    ReviewerAuthorities,
    Standing,
    Version,
)
from .study_documents import decode_study_protocol, instant_of, parse_instant
from .study_frame import frame_problems
from .study_methods import cited_evidence, method_problems, protocol_blockers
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
    MILESTONE_KIND,
    MILESTONE_ROLES,
    MINIMUM_SAMPLE_KIND,
    O207,
    PROMOTION_KIND,
    PROTOCOL_KIND,
    RUBRIC_KIND,
    RULES_KIND,
    SPLIT_KIND,
    STRATA_KIND,
    UNTOUCHED,
)

# MP-AUTHOR's one operation: the library records a milestone protocol only under it (ADR-239).
MILESTONE_AUTHORING: Final = "e201_authoring_create"
# A role study's currentness, which its run check names itself (``runnable_protocol``).
_STUDY_CURRENCY: Final = frozenset({"study_superseded", "study_expired"})
_PREFIX: Final = {
    MANIFEST_KIND: "opportunity-manifest",
    STRATA_KIND: "strata-policy",
    RULES_KIND: "rule-set",
    MINIMUM_SAMPLE_KIND: "minimum-sample-policy",
    CONFIDENCE_KIND: "confidence-method",
    PROMOTION_KIND: "promotion-predicate",
    PROTOCOL_KIND: "study-protocol",
    MILESTONE_KIND: "milestone-protocol",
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


@dataclass(frozen=True, slots=True)
class ResolvedTruth:
    """One claim's truth on one opportunity (``resolved_truth``): ``verdict`` is the original
    truth verdict, ``None`` with ``reason`` when no truth is resolved; ``label_refs`` the
    counting labels (and the settling adjudication) it rests on."""

    verdict: str | None
    reason: str | None
    label_refs: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True, slots=True)
class OutcomeExposure:
    """When a frozen opportunity's outcomes were first exposed, and the exact record (a
    completed evaluation run) that exposed them (``record_outcome_exposure``)."""

    at: datetime
    exposed_by: Mapping[str, Any]


_Key = tuple[str, str, str]  # (realm, tenant, record id)


_REF_MEMBERS: Final = ("schema_uri", "kind", "id", "version", "digest")


def _claim_key(claim: Mapping[str, Any]) -> str:
    """The label set key: the claim's complete typed identity under the sole codec (exactly the
    members its decoded form carries, in the contract's order)."""
    return content_digest([[name, claim[name]] for name in _REF_MEMBERS if name in claim])


def _claim_identity(claim: Mapping[str, Any]) -> tuple[str, str, str]:
    """What every form of one claim shares (a versioned and an unversioned ref of it)."""
    return (str(claim["schema_uri"]), str(claim["kind"]), str(claim["id"]))


def _frame_inputs(
    body: Mapping[str, Any],
    rubric: Mapping[str, Any],
    metric: Mapping[str, Any],
    metric_body: Mapping[str, Any],
) -> list[tuple[str, Mapping[str, Any]]]:
    """Every record a frozen frame rests on, each ``(name, ref)``: its manifest, strata, split and
    rules, the rubric, the metric policy and the policies that one cites. The one list for who may
    freeze a frame and who authored it (``_independent_freezer``, ``frame_authors``)."""
    cited: list[tuple[str, Mapping[str, Any]]] = [(name, body[name]) for name in _FRAME_KINDS]
    cited += [("rubric", rubric), ("metric_policy", metric)]
    return [*cited, *((member, metric_body[member]) for member in METRIC_POLICY_REFS)]


def _disagree(counting: Sequence[RecordState]) -> bool:
    """Whether the counting labels of at least two principals give different answers."""
    answers = {
        (s.head.body()["verdict"], s.head.body()["original_truth_verdict"]) for s in counting
    }
    return len({s.author_id for s in counting}) >= 2 and len(answers) >= 2


class EvaluationDesigns:
    """The registry (module docstring). ``authorities`` and ``evidence`` are required seams;
    ``references`` is the optional owner of a milestone protocol's outside references."""

    def __init__(
        self,
        authorities: ReviewerAuthorities,
        evidence: EvidenceAccess,
        references: CitedReferences | None = None,
    ) -> None:
        self.authorities = authorities
        self.evidence = evidence
        # The owners of the references a milestone protocol cites outside this package; ``None``
        # (production): each such reference is a named pending check (D-PROOF03A-3).
        self.references = references
        self._lock = threading.RLock()
        self._records: dict[_Key, RecordState] = {}
        self._order: list[_Key] = []
        # (realm, tenant, opportunity ref id) -> (frame id, frozen entry)
        self._opportunities: dict[_Key, tuple[str, Mapping[str, Any]]] = {}
        # Labels by (realm, tenant, opportunity ref id), in recording order: a read touches only
        # the labels of the opportunities it serves, never every label of the tenant.
        self._labels: dict[_Key, list[_Key]] = {}
        # (realm, tenant, opportunity ref id, claim identity) -> who read a label verdict of
        # that claim there under the adjudicator standing (``read_label``).
        self._verdict_readers: dict[tuple[str, str, str, tuple[str, str, str]], set[str]] = {}
        # (realm, tenant, frame id, opportunity id) -> its first outcome exposure (append-only:
        # the first exposure is kept; ``record_outcome_exposure`` is the one writer).
        self._exposures: dict[tuple[str, str, str, str], OutcomeExposure] = {}
        # (realm, tenant) -> how many records and exposures were ever written (``revision``).
        self._revisions: dict[tuple[str, str], int] = {}

    # --- reads ------------------------------------------------------------------------------

    def record(self, realm: str, record_id: str, *, tenant_id: str) -> RecordState | None:
        with self._lock:
            return self._records.get((realm, tenant_id, record_id))

    def appointment(
        self,
        realm: str,
        tenant_id: str,
        principal_id: str,
        role: str,
        authority: Mapping[str, Any] | None,
        rubric: Mapping[str, Any],
        now: datetime,
    ) -> Standing | None:
        """The appointment owner's word (``ReviewerAuthorities.judge``): exactly one of the
        declared ``STANDINGS``. An owner that raises, or answers anything else, said nothing:
        ``None``, unknown standing, exactly as when it answers so (every caller refuses it 503;
        only a declared "not_appointed" is a lapse, ADR-257 §2)."""
        try:
            answer: object = self.authorities.judge(
                realm, tenant_id, principal_id, role, authority, rubric, now
            )
        except Exception:
            return None
        if type(answer) is not str:
            return None
        return next((standing for standing in STANDINGS if standing == answer), None)

    def frame_authors(self, realm: str, frame: RecordState) -> frozenset[str]:
        """Everyone who made a frozen frame (``frame_authorship``)."""
        return frozenset(author for author, _ in self.frame_authorship(realm, frame))

    def frame_authorship(self, realm: str, frame: RecordState) -> tuple[tuple[str, datetime], ...]:
        """Who made a frozen frame, and when: the author of any version of it (its draft and its
        freeze), the actor of every freeze decision and the author of any version of every input
        it was frozen with (``_frame_inputs``, the list its freezer was judged by). An input with
        no record here has unknown authorship and refuses (503)."""
        with self._lock:
            frozen = frame.frozen
            if frozen is None:
                raise DesignRefusal("conflict", "frame_not_frozen")
            key = (realm, frame.tenant_id)
            metric = self._records.get((*key, str(frozen["metric_policy_ref"]["id"])))
            cited = str(frozen["metric_policy_ref"]["version"])
            bound = None if metric is None else metric.version(cited)
            if bound is None:
                raise DesignRefusal("unavailable", "authorship_unknown:metric_policy")
            found = [(v.author_id, v.recorded_at) for v in frame.versions]
            found += [
                (str(d["actor_id"]), datetime.fromisoformat(str(d["at"]))) for d in frame.decisions
            ]
            for name, ref_ in _frame_inputs(
                frame.head.body(), frozen["rubric_ref"], frozen["metric_policy_ref"], bound.body()
            ):
                state = self._records.get((*key, str(ref_["id"])))
                if state is None:
                    raise DesignRefusal("unavailable", f"authorship_unknown:{name}")
                found += [(v.author_id, v.recorded_at) for v in state.versions]
            return tuple(found)

    def revision(self, realm: str, tenant_id: str) -> int:
        """Changes with every record version, event, label and exposure this tenant writes: equal
        before and after a judgement, nothing recorded here changed while it was made."""
        with self._lock:
            return self._revisions.get((realm, tenant_id), 0)

    @contextmanager
    def still(self) -> Iterator[None]:
        """Nothing is written here while the caller records what it judged (ADR-261 §7)."""
        with self._lock:
            yield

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

    def opportunity_by_id(
        self, realm: str, tenant_id: str, opportunity_id: str
    ) -> tuple[RecordState, dict[str, Any]] | None:
        """The frozen frame and entry of the tenant's frozen opportunity ``opportunity_id``."""
        with self._lock:
            found = self._opportunities.get((realm, tenant_id, opportunity_id))
            if found is None:
                return None
            frame_id, entry = found
            return self._records[(realm, tenant_id, frame_id)], plain(entry)

    def labels_on(self, realm: str, tenant_id: str, opportunity_id: str) -> tuple[RecordState, ...]:
        """Every label (current and superseded) of one frozen opportunity, in order."""
        with self._lock:
            keys = self._labels.get((realm, tenant_id, opportunity_id), ())
            return tuple(self._records[k] for k in keys)

    def labels_in(self, realm: str, frame: RecordState) -> tuple[RecordState, ...]:
        """Every label (current and superseded) of a frozen frame's opportunities, in the
        frame's opportunity order and then in order."""
        if frame.frozen is None:
            return ()
        with self._lock:
            return tuple(
                s
                for e in frame.frozen["opportunities"]
                for s in self.labels_on(realm, frame.tenant_id, str(e["ref"]["id"]))
            )

    def labels_of(
        self, realm: str, tenant_id: str, opportunity_id: str, claim: Mapping[str, Any]
    ) -> tuple[RecordState, ...]:
        """Every label (current and superseded) of one opportunity and claim, in order."""
        key = _claim_key(claim)
        with self._lock:
            return tuple(
                s
                for s in self.labels_on(realm, tenant_id, opportunity_id)
                if _claim_key(s.head.body()["claim_ref"]) == key
            )

    def related_labels(
        self, realm: str, tenant_id: str, opportunity_id: str, claim: Mapping[str, Any]
    ) -> tuple[RecordState, ...]:
        """Every label of one opportunity naming any form of ``claim``'s identity."""
        identity = _claim_identity(claim)
        with self._lock:
            return tuple(
                s
                for s in self.labels_on(realm, tenant_id, opportunity_id)
                if _claim_identity(s.head.body()["claim_ref"]) == identity
            )

    def label_readable(self, realm: str, label: RecordState, reader: str, now: datetime) -> bool:
        """Whether ``reader`` may read ``label``'s verdict now (module docstring): its labeler,
        or an appointed adjudicator independent of every form of the claim once labeling has
        closed or after deciding the set. An unknown appointment refuses (``unavailable``)."""
        if reader == label.author_id:
            return True
        body = label.head.body()
        opportunity_id, claim = body["opportunity_ref"]["id"], body["claim_ref"]
        related = self.related_labels(realm, label.tenant_id, opportunity_id, claim)
        if reader in {s.author_id for s in related}:
            return False
        labels = self.labels_of(realm, label.tenant_id, opportunity_id, claim)
        decided = any(d["actor_id"] == reader for s in labels for d in s.decisions)
        if not decided:
            current = [s for s in labels if s.lifecycle != "superseded"]
            counting = self._counting(realm, label.tenant_id, current, now)
            if not _disagree(counting):
                return False
        standing = self.appointment(
            realm, label.tenant_id, reader, "adjudicator", None, body["rubric_ref"], now
        )
        if standing is None:
            raise DesignRefusal("unavailable", "adjudicator_authority_unknown")
        return standing == "appointed"

    def read_label(
        self, realm: str, label_id: str, *, tenant_id: str, reader: str, now: datetime
    ) -> RecordState | None:
        """The label ``reader`` may read now (``label_readable``), else ``None``. A read by
        anyone but its labeler is a read under the adjudicator standing and is recorded: that
        principal never labels any form of the claim on that opportunity afterwards."""
        with self._lock:
            label = self._records.get((realm, tenant_id, label_id))
            if label is None or label.kind != LABEL_KIND:
                return None
            if not self.label_readable(realm, label, reader, now):
                return None
            if reader != label.author_id:
                body = label.head.body()
                key = (realm, tenant_id, str(body["opportunity_ref"]["id"]))
                readers = self._verdict_readers.setdefault(
                    (*key, _claim_identity(body["claim_ref"])), set()
                )
                readers.add(reader)
            return label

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

    def resolved_truth(
        self,
        realm: str,
        opportunity_id: str,
        claim: Mapping[str, Any],
        *,
        tenant_id: str,
        basis: str,
        now: datetime,
        label_cutoff: Fraction | None = None,
        excluded_actors: frozenset[str] = frozenset(),
    ) -> ResolvedTruth:
        """The truth of one claim on one frozen opportunity for a trusted evaluation run (the
        run owner never reads a verdict otherwise and never shows one to an arm, ADR-246 §5).

        Only current labels of exactly ``basis`` count. An independent basis counts a label
        only while its labeler still holds the appointment it cites (``_counting``); a
        ``synthetic_expected`` or ``model_proxy`` label counts only when its labeler is appointed
        too. The verdict is the labels' ``original_truth_verdict`` (the operational verdict
        never replaces it): one answer among the counting labels, else the answer of the label
        an ``approve`` adjudication of exactly the current set chose, recorded by the cutoff by
        an adjudicator still appointed now (ADR-248 §4). No counting label is
        ``truth_unlabeled``, an unsettled disagreement ``truth_disputed``; nothing is guessed.
        Under a study protocol's ``label_cutoff`` (exact POSIX seconds) only labels whose current
        version was recorded by then count; when only later ones exist the reason is
        ``truth_after_label_cutoff`` (EVAL02A, ADR-247 §5).

        ``excluded_actors`` (the run's evaluator, ADR-249 §1) never count as truth: a label any
        version of which one of them recorded is set aside before anything else, and an
        adjudication one of them made never decides; when only such labels are current the
        reason is ``truth_by_evaluator`` (unknown truth, never a verdict)."""
        labels = self.labels_of(realm, tenant_id, opportunity_id, claim)
        current = [s for s in labels if s.lifecycle != "superseded"]
        if excluded_actors:
            independent = [
                s for s in current if not any(v.author_id in excluded_actors for v in s.versions)
            ]
            if current and not independent:
                return ResolvedTruth(None, "truth_by_evaluator", ())
            current = independent
        if label_cutoff is not None:
            timely = [s for s in current if instant_of(s.head.recorded_at) <= label_cutoff]
            if current and not timely:
                return ResolvedTruth(None, "truth_after_label_cutoff", ())
            current = timely
        of_basis = [s for s in current if s.head.body()["truth_basis"] == basis]
        if basis in INDEPENDENT_BASES:
            counting = self._counting(realm, tenant_id, of_basis, now)
        else:
            counting = [s for s in of_basis if self._appointed_labeler(realm, tenant_id, s, now)]
        refs = tuple(plain(s.head.ref) for s in counting)
        if not counting:
            return ResolvedTruth(None, "truth_unlabeled", refs)
        answers = {str(s.head.body()["original_truth_verdict"]) for s in counting}
        if len(answers) == 1:
            return ResolvedTruth(answers.pop(), None, refs)
        current_refs = sorted(content_digest(plain(s.head.ref)) for s in current)
        for decision in (d for s in labels for d in s.decisions):
            if decision["decision"] != "approve" or list(decision["label_set"]) != current_refs:
                continue
            if str(decision["actor_id"]) in excluded_actors:
                continue  # the run's evaluator never settles its own truth (ADR-249 §1)
            if (
                label_cutoff is not None
                and instant_of(datetime.fromisoformat(str(decision["at"]))) > label_cutoff
            ):
                continue  # a truth act after the label cutoff never decides (ADR-248 §4)
            if not self._appointed_adjudicator(realm, tenant_id, decision, now):
                continue  # a revoked or unappointed adjudicator's decision settles nothing
            chosen = decision["review"]["candidate_ref"]
            winner = next((s for s in counting if same(s.head.ref, chosen)), None)
            if winner is not None:
                verdict = str(winner.head.body()["original_truth_verdict"])
                return ResolvedTruth(verdict, None, (*refs, plain(decision["ref"])))
        return ResolvedTruth(None, "truth_disputed", refs)

    def _appointed_adjudicator(
        self, realm: str, tenant_id: str, decision: Mapping[str, Any], now: datetime
    ) -> bool:
        """Whether the adjudicator of ``decision`` still holds the appointment it decided under
        (judged now, as a counting label's labeler is; an unknown appointment refuses)."""
        standing = self.appointment(
            realm, tenant_id, str(decision["actor_id"]), "adjudicator", None,
            decision["review"]["rubric_ref"], now,
        )  # fmt: skip
        if standing is None:
            raise DesignRefusal("unavailable", "adjudicator_authority_unknown")
        return standing == "appointed"

    def _appointed_labeler(
        self, realm: str, tenant_id: str, state: RecordState, now: datetime
    ) -> bool:
        body = state.head.body()
        standing = self.appointment(
            realm, tenant_id, state.author_id, "labeler", body["reviewer_authority_ref"],
            body["rubric_ref"], now,
        )  # fmt: skip
        if standing is None:
            raise DesignRefusal("unavailable", "labeler_authority_unknown")
        return standing == "appointed"

    def labeled(self, realm: str, frame: RecordState) -> int:
        """How many of a frozen frame's included opportunities have a current label."""
        return len(self.labeled_ids(realm, frame))

    def labeled_ids(self, realm: str, frame: RecordState) -> set[str]:
        """The ref IDs of a frozen frame's included opportunities with a current label."""
        if frame.frozen is None:
            return set()
        with self._lock:
            return {
                str(e["ref"]["id"])
                for e in frame.frozen["opportunities"]
                if e["disposition"] == "included"
                and any(
                    s.lifecycle != "superseded"
                    for s in self.labels_on(realm, frame.tenant_id, str(e["ref"]["id"]))
                )
            }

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
        with self._lock:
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
        """Record one authored-kind version (module docstring); a ``StudyProtocolV1`` also
        passes its own SP-AUTHOR gate (``_author_protocol``), a ``MilestoneProtocolV1`` its
        MP-AUTHOR gate (``_author_milestone``)."""
        if kind == PROTOCOL_KIND:
            return self._author_protocol(
                realm, raw, tenant_id=tenant_id, actor=actor, command_id=command_id,
                operation_id=operation_id, now=now,
            )  # fmt: skip
        if kind == MILESTONE_KIND:
            return self._author_milestone(
                realm, raw, tenant_id=tenant_id, actor=actor, command_id=command_id,
                operation_id=operation_id, now=now,
            )  # fmt: skip
        if kind not in AUTHORED_KINDS:
            raise DesignRefusal("invalid", "kind_not_owned")
        body = AUTHORED_DECODERS[kind](raw)
        with self._lock:
            record_id, state = self._authored_target(realm, tenant_id, kind, body, command_id)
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

    def _authored_target(
        self, realm: str, tenant_id: str, kind: str, body: Mapping[str, Any], command_id: str
    ) -> tuple[str, RecordState | None]:
        """The record an authored body creates or revises (``expected_previous`` CAS)."""
        previous = body["expected_previous"]
        if previous is None:
            return self._fresh_id(realm, tenant_id, kind, command_id), None
        state = self._records.get((realm, tenant_id, str(previous.get("id"))))
        if state is None or state.kind != kind:
            raise DesignRefusal("absent", "expected_previous_absent", "/expected_previous")
        if not same(previous, state.head.ref):
            raise DesignRefusal("conflict", "expected_previous_stale", "/expected_previous")
        if state.version(body["version"]) is not None:
            raise DesignRefusal("conflict", "version_exists", "/version")
        return state.record_id, state

    def _author_protocol(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record one ``StudyProtocolV1`` version behind the SP-AUTHOR gate: the closed body,
        its own method rules (``study_methods``), a freeze time not after now and not before
        the frame's own freeze (``frozen_before_frame``, ADR-231 §4), the exact frozen frame it
        joins (``study_frame``; an unresolvable frame is 404) and every evidence item
        it cites readable by its author (never dropped). A protocol with a blocker is kept a
        ``draft`` (``protocol_blockers``), else ``proposed``."""
        body = decode_study_protocol(raw)
        method_problems(body)
        frozen_at = parse_instant(body["frozen_at"])
        if frozen_at > instant_of(now):
            raise DesignRefusal("invalid", "frozen_at_in_future", "/frozen_at")
        with self._lock:
            record_id, state = self._authored_target(
                realm, tenant_id, PROTOCOL_KIND, body, command_id
            )
            frame = self._frozen_frame(realm, tenant_id, body["frame_ref"])
            if frozen_at < instant_of(
                datetime.fromisoformat(str((frame.frozen or {})["frozen_at"]))
            ):
                # A protocol is frozen over a frame that was already frozen (ADR-231 §4).
                raise DesignRefusal("invalid", "frozen_before_frame", "/frozen_at")
            frame_body = frame.head.body()
            bound = self._bound_frame(realm, tenant_id, frame_body, current=False)
            frame_problems(
                body,
                frame.frozen or {},
                frame_body,
                bound["manifest"],
                bound["strata"],
                bound["split_policy"],
            )
            for pointer, item in cited_evidence(body):
                access = self.evidence.access(realm, tenant_id, actor, item, now)
                if access is None:
                    raise DesignRefusal("unavailable", "evidence_access_unknown", pointer)
                if access != "accessible":
                    raise DesignRefusal("invalid", "evidence_inaccessible", pointer)
            version = self._version(
                PROTOCOL_KIND,
                record_id,
                body["version"],
                body,
                actor,
                command_id,
                now,
                None if state is None else state.head.ref,
            )
            lifecycle = "draft" if protocol_blockers(body) else "proposed"
            action = "created" if state is None else "revised"
            return self._append(
                realm, tenant_id, PROTOCOL_KIND, record_id, state, version, action, operation_id,
                lifecycle,
            )  # fmt: skip

    def _author_milestone(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record one ``MilestoneProtocolV1`` version behind MP-AUTHOR (BR-PROOF ``author``):
        only under the generic authoring create, MP-AUTHOR's one operation (else 503
        ``milestone_operation_untrusted``: the library has no other entry, ADR-239); the closed
        effective body (``milestone_documents``), its own relational rules
        (``milestone_rules.body_problems``), the ``expected_previous`` compare-and-set, each
        role's exact frozen frame, the metric policy and rubric frozen with it, its exact study
        protocol over that frame and rubric, the business split and manifest of its frame,
        every threshold against its role's frozen metric-policy entry (``_milestone_bindings``),
        readable dependence and origin evidence and every outside reference its owner confirms
        (``_milestone_state``). A protocol with a pending decision or check is kept a ``draft``
        (the pending list is its ``derived`` state, as of its authoring), else ``proposed``; no
        run, readout, label, proof or lock is required (no future evidence, ADR-238)."""
        if operation_id != MILESTONE_AUTHORING:
            raise DesignRefusal("unavailable", "milestone_operation_untrusted")
        body = decode_milestone_protocol(raw)
        body_problems(body)
        with self._lock:
            record_id, state = self._authored_target(
                realm, tenant_id, MILESTONE_KIND, body, command_id
            )
            self._milestone_bindings(realm, tenant_id, body)
            pending = [
                item
                for _, item in self._milestone_state(realm, tenant_id, actor, body, now, "author")
            ]
            digest = content_digest(body)
            version = Version(
                freeze({"schema_uri": O207, "kind": MILESTONE_KIND, "id": record_id,
                        "version": body["version"], "digest": digest}),
                actor,
                command_id,
                now,
                None if state is None else state.head.ref,
                freeze(body),
            )  # fmt: skip
            action = "created" if state is None else "revised"
            recorded = self._append(
                realm, tenant_id, MILESTONE_KIND, record_id, state, version, action,
                operation_id, "draft" if pending else "proposed",
            )  # fmt: skip
            return self._store(realm, replace(recorded, derived=freeze({"pending": pending})))

    def _milestone_bindings(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        """Refuse the first unbound present input of a protocol being authored: each role's
        exact frozen frame, metric policy and rubric frozen with it, exact study over that frame
        and rubric, the business frame's own split and manifest, and every threshold against its
        role's frozen policy entry (``_author_milestone``). Recorded versions never change, so
        these hold for as long as the protocol is."""
        policies: dict[str, Mapping[str, Any]] = {}
        for role in MILESTONE_ROLES:
            members = role_members(body, role)
            frame = self._milestone_frame(realm, tenant_id, *members["frame"])
            frozen = frame.frozen or {}
            metric_pointer, metric = members["metric"]
            policy = self._resolve(realm, tenant_id, metric, METRIC_KIND, metric_pointer)
            if not same(metric, frozen.get("metric_policy_ref")):
                raise DesignRefusal(
                    "invalid", "metric_policy_not_frozen_with_frame", metric_pointer
                )
            policies[role] = policy.body()
            rubric_pointer, rubric = members["rubric"]
            self._resolve(realm, tenant_id, rubric, RUBRIC_KIND, rubric_pointer)
            if not same(rubric, frozen.get("rubric_ref")):
                raise DesignRefusal("invalid", "rubric_not_frozen_with_frame", rubric_pointer)
            study_pointer, cited = members["study"]
            study = self.study_protocol(realm, cited, tenant_id=tenant_id)
            if study is None:
                raise DesignRefusal("invalid", "reference_unresolved", study_pointer)
            study_body = study.body()
            if not same(study_body["frame_ref"], frame.head.ref):
                raise DesignRefusal("invalid", "study_frame_differs", study_pointer)
            if not same(study_body["truth_rubric_ref"], rubric):
                raise DesignRefusal("invalid", "study_rubric_differs", study_pointer)
            if role == "business":
                frame_body = frame.head.body()
                business = body["business_protocol"]
                for member, frame_member in (
                    ("split_ref", "split_policy_ref"),
                    ("opportunity_manifest_ref", "opportunity_manifest_ref"),
                ):
                    if not same(business[member], frame_body[frame_member]):
                        raise DesignRefusal(
                            "invalid", f"{member.removesuffix('_ref')}_not_frame_input",
                            f"/business_protocol/{member}",
                        )  # fmt: skip
        threshold_problems(body, policies)

    def _milestone_state(
        self,
        realm: str,
        tenant_id: str,
        principal_id: str,
        body: Mapping[str, Any],
        now: datetime,
        mode: str,
    ) -> list[tuple[str | None, str]]:
        """The protocol's pending decisions and checks *now*, each ``(role, item)`` (``role``:
        the one role it blocks, ``None``: a shared input that blocks every role; ``item``:
        ``<reason>:<pointer>``), judged against current state every time it is asked (MP-READ
        "current unavailable/invalidated state"; landing-boundary "current revocation ... at
        each actual consumer"):

        * each role's cited study version itself (never its record's head): ``study_superseded``
          (a later version is the head), ``study_expired`` (its ``expires_at`` is not after
          ``now``), ``study_draft`` (its own blockers, ``protocol_blockers``);
        * ``criteria_unadopted`` at a role's metric policy member when the role has no
          threshold row (BR-PROOF run: "adopted non-null criteria for that executed role");
        * ``threshold_undefined`` at each null threshold, blocking its duty only;
        * shared: each dependence and origin evidence item ``principal_id`` may not read now
          (``EvidenceAccess``) and each outside reference its owner does not confirm now
          (``CitedReferences``; ``reference_unchecked`` while no owner is connected).

        ``mode``: ``author`` refuses an evidence or reference answer that is not a confirmation
        (422, or 503 when it is unknown); ``run`` refuses only an unknown answer (503) and names
        a revoked one (its run is then blocked); ``read`` names every one."""
        items: list[tuple[str | None, str]] = []
        for role in MILESTONE_ROLES:
            members = role_members(body, role)
            study_pointer, cited = members["study"]
            items += [
                (role, f"{reason}:{study_pointer}")
                for reason in self._study_states(realm, tenant_id, cited, now)
            ]
            if not any(threshold["duty"] == role for threshold in body["thresholds"]):
                items.append((role, f"criteria_unadopted:{members['metric'][0]}"))
        items += undecided_thresholds(body)
        for pointer, item in lineage_evidence(body):
            access = self.evidence.access(realm, tenant_id, principal_id, item, now)
            if access == "accessible":
                continue
            reason = "evidence_access_unknown" if access is None else "evidence_inaccessible"
            if mode == "author" or (mode == "run" and access is None):
                raise DesignRefusal("unavailable" if access is None else "invalid", reason, pointer)
            items.append((None, f"{reason}:{pointer}"))
        for pointer, cited in owned_elsewhere(body):
            if self.references is None:
                items.append((None, f"reference_unchecked:{pointer}"))
                continue
            answer = self.references.resolves(realm, tenant_id, pointer, cited)
            if answer is True:
                continue
            reason = "reference_owner_unknown" if answer is None else "reference_unresolved"
            if mode == "author" or (mode == "run" and answer is None):
                raise DesignRefusal("unavailable" if answer is None else "invalid", reason, pointer)
            items.append((None, f"{reason}:{pointer}"))
        return items

    def _study_states(
        self, realm: str, tenant_id: str, cited: Mapping[str, Any], now: datetime
    ) -> list[str]:
        """What keeps the exact cited study version from being a runnable role study now: a
        later head, its expiry and its own blockers (``runnable_protocol`` refuses each at a
        run; here they are named)."""
        with self._lock:
            version = self.study_protocol(realm, cited, tenant_id=tenant_id)
            if version is None:
                return ["study_unresolved"]
            state = self._records[(realm, tenant_id, str(cited["id"]))]
            superseded = not same(state.head.ref, version.ref)
        study = version.body()
        states = ["study_superseded"] if superseded else []
        expires = study["expires_at"]
        if expires is not None and not parse_instant(expires) > instant_of(now):
            states.append("study_expired")
        if protocol_blockers(study):
            states.append("study_draft")
        return states

    def _milestone_frame(
        self, realm: str, tenant_id: str, pointer: str, cited: Mapping[str, Any]
    ) -> RecordState:
        """The frozen frame a role cites (exact; a draft frame version is refused)."""
        chosen = self._resolve(realm, tenant_id, cited, FRAME_KIND, pointer)
        state = self._records[(realm, tenant_id, str(cited["id"]))]
        if chosen.version != FROZEN_VERSION or state.frozen is None:
            raise DesignRefusal("invalid", "frame_not_frozen", pointer)
        return state

    def milestone_protocol(
        self, realm: str, cited: Mapping[str, Any], *, tenant_id: str
    ) -> Version | None:
        """The exact recorded ``MilestoneProtocolV1`` version ``cited`` names (its O207 ref:
        schema URI, kind, ID, version and digest; ``None``: not exact)."""
        with self._lock:
            state = self._records.get((realm, tenant_id, str(cited.get("id"))))
            if state is None or state.kind != MILESTONE_KIND or cited.get("schema_uri") != O207:
                return None
            chosen = state.version(str(cited.get("version")))
            return chosen if chosen is not None and same(cited, chosen.ref) else None

    def milestone_head(self, realm: str, cited: Mapping[str, Any], *, tenant_id: str) -> bool:
        """Whether ``cited`` names the exact head of its milestone protocol record."""
        with self._lock:
            version = self.milestone_protocol(realm, cited, tenant_id=tenant_id)
            if version is None:
                return False
            state = self._records[(realm, tenant_id, str(cited["id"]))]
            return same(state.head.ref, version.ref)

    def milestone_pending(
        self,
        realm: str,
        cited: Mapping[str, Any],
        *,
        tenant_id: str,
        principal_id: str,
        now: datetime,
    ) -> tuple[str, ...] | None:
        """The pending decisions and checks of the head of the protocol ``cited`` names, judged
        now for ``principal_id`` (``_milestone_state``, ``read``: every unconfirmed answer is
        named, nothing is refused); ``None``: no such protocol, or ``cited`` is not its head (a
        superseded version is read as superseded)."""
        if not self.milestone_head(realm, cited, tenant_id=tenant_id):
            return None
        version = self.milestone_protocol(realm, cited, tenant_id=tenant_id)
        assert version is not None
        state = self._milestone_state(realm, tenant_id, principal_id, version.body(), now, "read")
        return tuple(item for _, item in state)

    def milestone_inputs(
        self,
        realm: str,
        cited: Mapping[str, Any],
        *,
        tenant_id: str,
        principal_id: str,
        task_kind: object,
        submitted_role: object,
        now: datetime,
        exposed_before: datetime | None = None,
    ) -> MilestoneRoleInputs:
        """The present inputs of the role a stored task kind selects, for a run or lock
        (BR-PROOF ``run``/``descriptive_lock``; the role-chain owner binds the charter, run and
        readout closure), judged now for the acting ``principal_id``. ``task_kind`` is the stored
        task policy's kind (never a request field); ``submitted_role`` is the request's
        ``milestone_role``, which must equal the role it selects. Refused: absent (404)
        ``milestone_protocol_unresolved``; conflict (409) ``milestone_protocol_superseded``,
        ``milestone_role_differs`` and ``milestone_blocked:<reason>`` at a current pending
        decision or check of this role (an undecided threshold of its duty, no threshold row,
        its cited study a draft) or of the shared inputs (an unconfirmed or revoked outside
        reference, evidence the principal may not read now); unavailable (503) when an owner
        cannot answer now; invalid (422) ``milestone_role_unselected``; then the role study's
        own runnable checks (``runnable_protocol``: superseded, expired, blocked). Another
        role's pending decisions never block this role (no other role result is a
        prerequisite).

        ``exposed_before`` is the descriptive lock's only (ADR-249 §2): the admission instant of
        the role study's own bound run, so the outcomes that run served never block its own
        lock while an exposure recorded before it (another run's) still does
        (``runnable_protocol``). A run admission never passes it: every recorded exposure
        blocks a new look."""
        role = role_of_task_kind(task_kind)
        with self._lock:
            version = self.milestone_protocol(realm, cited, tenant_id=tenant_id)
            if version is None:
                raise DesignRefusal(
                    "absent", "milestone_protocol_unresolved", "/milestone_protocol_ref"
                )
            if not self.milestone_head(realm, cited, tenant_id=tenant_id):
                raise DesignRefusal(
                    "conflict", "milestone_protocol_superseded", "/milestone_protocol_ref"
                )
        if role is None:
            raise DesignRefusal("invalid", "milestone_role_unselected", "/milestone_role")
        if type(submitted_role) is not str or submitted_role != role:
            raise DesignRefusal("conflict", "milestone_role_differs", "/milestone_role")
        body = version.body()
        members = role_members(body, role)
        study_pointer = members["study"][0]
        for owner, item in self._milestone_state(realm, tenant_id, principal_id, body, now, "run"):
            reason, pointer = item.split(":", 1)
            if owner is not None and owner != role:
                continue
            if pointer == study_pointer and reason in _STUDY_CURRENCY:
                continue  # the role study's own run check names it (runnable_protocol)
            raise DesignRefusal("conflict", f"milestone_blocked:{reason}", pointer)
        study = self.runnable_protocol(
            realm, members["study"][1], tenant_id=tenant_id, now=now, exposed_before=exposed_before
        )
        with self._lock:
            frame = self._records[(realm, tenant_id, str(members["frame"][1]["id"]))]
        frame_body = frame.head.body()
        return MilestoneRoleInputs(
            protocol_ref=version.ref,
            role=role,
            task_kind=str(MILESTONE_ROLES[role]["task_kind"]),
            study_ref=study.ref,
            frame_ref=frame.head.ref,
            split_ref=freeze(frame_body["split_policy_ref"]),
            opportunity_manifest_ref=freeze(frame_body["opportunity_manifest_ref"]),
            rubric_ref=freeze(members["rubric"][1]),
            metric_policy_ref=freeze(members["metric"][1]),
            thresholds=tuple(freeze(t) for t in body["thresholds"] if t["duty"] == role),
        )

    def _frozen_frame(self, realm: str, tenant_id: str, cited: Mapping[str, Any]) -> RecordState:
        """The frozen frame an exact frame ref names: an unresolvable one is the safe 404, a
        draft version is not a frame a protocol can join."""
        state = self._records.get((realm, tenant_id, str(cited.get("id"))))
        chosen = None if state is None else state.version(str(cited.get("version")))
        if (
            state is None
            or state.kind != FRAME_KIND
            or cited.get("schema_uri") != E201
            or chosen is None
            or not same(cited, chosen.ref)
        ):
            raise DesignRefusal("absent", "frame_unresolved", "/frame_ref")
        if chosen.version != FROZEN_VERSION or state.frozen is None:
            raise DesignRefusal("invalid", "frame_not_frozen", "/frame_ref")
        return state

    def study_protocol(
        self, realm: str, cited: Mapping[str, Any], *, tenant_id: str
    ) -> Version | None:
        """The exact recorded ``StudyProtocolV1`` version ``cited`` names (``None``: not
        exact), for the run, lock and readout owners (SP-RUN, SP-LOCK, SP-READ)."""
        with self._lock:
            state = self._records.get((realm, tenant_id, str(cited.get("id"))))
            if state is None or state.kind != PROTOCOL_KIND:
                return None
            chosen = state.version(str(cited.get("version")))
            return chosen if chosen is not None and same(cited, chosen.ref) else None

    def study_groups(
        self, realm: str, cited: Mapping[str, Any], *, tenant_id: str
    ) -> StudyGroups | None:
        """The independent groups of the exact recorded study protocol ``cited`` names (``None``:
        not exact), over exactly the manifest and split versions its frozen frame cites. The one
        read every count of independent groups uses (``independence``; ADR-263 §2)."""
        with self._lock:
            protocol = self.study_protocol(realm, cited, tenant_id=tenant_id)
            if protocol is None:
                return None
            body = protocol.body()
            frame = self._frozen_frame(realm, tenant_id, body["frame_ref"]).head.body()
            manifest, split = (
                self._resolve(realm, tenant_id, frame[member], _FRAME_KINDS[member], f"/{member}")
                for member in ("opportunity_manifest_ref", "split_policy_ref")
            )
        opportunities = {str(o["opportunity_id"]): o for o in manifest.body()["opportunities"]}
        return study_groups(body, opportunities, split.body())

    def record_outcome_exposure(
        self,
        realm: str,
        frame_ref: Mapping[str, Any],
        opportunity_ids: Sequence[str],
        *,
        tenant_id: str,
        exposed_by: Mapping[str, Any],
        at: datetime,
    ) -> None:
        """Record that the outcomes of ``opportunity_ids`` of the exact frozen frame
        ``frame_ref`` were exposed at ``at`` by ``exposed_by`` (the evaluation run owner calls it
        once a run's results are served; ADR-248 §1). The one writer of outcome exposure: an
        opportunity keeps its first exposure and nothing recorded is removed. An unresolvable
        frame is 404, an opportunity the frame does not include 422, and a refusal records
        nothing."""
        with self._lock:
            state = self._frozen_frame(realm, tenant_id, frame_ref)
            assert state.frozen is not None
            included = {
                str(e["opportunity_id"])
                for e in state.frozen["opportunities"]
                if e["disposition"] == "included"
            }
            for opportunity_id in opportunity_ids:
                if opportunity_id not in included:
                    raise DesignRefusal("invalid", "opportunity_not_included")
            exposure = OutcomeExposure(at, freeze(plain(exposed_by)))
            for opportunity_id in opportunity_ids:
                key = (realm, tenant_id, state.record_id, opportunity_id)
                self._exposures.setdefault(key, exposure)
            self._written(realm, tenant_id)

    def outcome_exposure(
        self, realm: str, frame_id: str, opportunity_id: str, *, tenant_id: str
    ) -> OutcomeExposure | None:
        """The first recorded outcome exposure of a frozen frame's opportunity (``None``:
        none recorded)."""
        with self._lock:
            return self._exposures.get((realm, tenant_id, frame_id, opportunity_id))

    def runnable_protocol(
        self,
        realm: str,
        cited: Mapping[str, Any],
        *,
        tenant_id: str,
        now: datetime,
        exposed_before: datetime | None = None,
    ) -> Version:
        """The exact protocol version a run admitted at ``now`` may bind: refused absent (404)
        when ``cited`` names none; conflict (409) ``protocol_superseded`` when a later version
        of the record is its head, ``protocol_expired`` when its ``expires_at`` is not after
        ``now`` (guard_order: "current rights, expiry ... invalidate current reliance"), then at
        its first blocker (an undecided cap, seed or design evidence, an exposed, unknown or
        unestablished-exposure untouched row: ``protocol_blockers``). The run owner's own SP-RUN
        checks (charter, frame, split and candidate equality, current exposure and cutoffs,
        budget and admission) follow; this is only the protocol's own part (ADR-231 §1).

        Current exposure (ADR-248 §1): an untouched-representative row whose frame opportunity
        has a recorded outcome exposure is the same blocker as a row the protocol itself states
        exposed (409 ``protocol_blocked:untouched_exposed``), whenever the protocol was frozen:
        a frozen final look is one look. ``exposed_before`` (a current reader re-judging a run
        it admitted then) counts only exposures recorded before that instant."""
        with self._lock:
            version = self.study_protocol(realm, cited, tenant_id=tenant_id)
            if version is None:
                raise DesignRefusal("absent", "study_protocol_unresolved", "/study_protocol_ref")
            state = self._records[(realm, tenant_id, str(cited.get("id")))]
            if not same(state.head.ref, version.ref):
                raise DesignRefusal("conflict", "protocol_superseded", "/study_protocol_ref")
        body = version.body()
        expires = body["expires_at"]
        if expires is not None and not parse_instant(expires) > instant_of(now):
            raise DesignRefusal("conflict", "protocol_expired", "/expires_at")
        blockers = protocol_blockers(body)
        if blockers:
            reason, pointer = blockers[0].split(":", 1)
            raise DesignRefusal("conflict", f"protocol_blocked:{reason}", pointer)
        frame_id = str(body["frame_ref"]["id"])
        with self._lock:
            for index, row in enumerate(body["opportunities"]):
                if row["analytic_role"] != UNTOUCHED:
                    continue
                seen = self._exposures.get((realm, tenant_id, frame_id, str(row["opportunity_id"])))
                if seen is not None and (
                    exposed_before is None or instant_of(seen.at) < instant_of(exposed_before)
                ):
                    raise DesignRefusal(
                        "conflict",
                        "protocol_blocked:untouched_exposed",
                        f"/opportunities/{index}/exposure",
                    )
        return version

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
            record_id = self._fresh_id(realm, tenant_id, kind, command_id)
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
            readouts = list(review["readout_refs"])
            metric = next((r for r in readouts if r.get("kind") == METRIC_KIND), None)
            if (
                len(readouts) != 2
                or metric is None
                or not any(same(r, body["split_policy_ref"]) for r in readouts)
            ):
                raise DesignRefusal("invalid", "readouts_not_exact", "/readout_refs")
            metric_version = self._resolve(realm, tenant_id, metric, METRIC_KIND, "/readout_refs")
            self._independent_freezer(realm, tenant_id, actor, body, rubric, metric_version)
            self._appointed(realm, tenant_id, actor, "freezer", None, rubric.ref, now)
            if not same(review["impact_ref"], body["contamination_check_ref"]):
                raise DesignRefusal("invalid", "impact_not_contamination_check", "/impact_ref")
            decision = str(review["decision"])
            frozen = None
            if decision == "approve":
                bound = self._bound_frame(realm, tenant_id, body, current=True)
                self._freezer_reads_evidence(realm, tenant_id, actor, bound["manifest"], now)
                metric_inputs = bound["metric_inputs"](metric_version)
                frozen = freeze_frame(
                    frame_id,
                    body,
                    bound["manifest"],
                    bound["strata"],
                    bound["inclusion"],
                    bound["exclusion"],
                    bound["split"],
                    metric_version.body(),
                    metric_inputs["minimum_sample_policy_ref"],
                    metric_inputs["promotion_predicate_ref"],
                    metric_inputs["confidence_method_ref"],
                )
                split = bound["split"]
                frozen |= {
                    "partition_refs": {
                        name: plain(split[f"{name}_partition_ref"])
                        for name in ("training", "development", "heldout")
                    },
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
            related = self.related_labels(
                realm, tenant_id, body["opportunity_ref"]["id"], body["claim_ref"]
            )
            if actor in {s.author_id for s in related}:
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
            if not _disagree(self._counting(realm, tenant_id, current, now)):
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

    def _fresh_id(self, realm: str, tenant_id: str, kind: str, command_id: str) -> str:
        """The new record's ID; a command ID already used for a record is refused (a reused
        command never overwrites what it recorded)."""
        record_id = scoped_id(_PREFIX[kind], tenant_id, command_id)
        if (realm, tenant_id, record_id) in self._records:
            raise DesignRefusal("conflict", "command_reused")
        return record_id

    def _counting(
        self, realm: str, tenant_id: str, current: Sequence[RecordState], now: datetime
    ) -> list[RecordState]:
        """The current labels that count toward a disagreement: an independent truth basis
        whose labeler still holds the appointment the label cites (a revoked labeler, a model
        proxy or a synthetic expected answer never counts; an unknown appointment refuses)."""
        counting = []
        for state in current:
            body = state.head.body()
            if body["truth_basis"] not in INDEPENDENT_BASES:
                continue
            standing = self.appointment(
                realm,
                tenant_id,
                state.author_id,
                "labeler",
                body["reviewer_authority_ref"],
                body["rubric_ref"],
                now,
            )
            if standing is None:
                raise DesignRefusal("unavailable", "labeler_authority_unknown")
            if standing == "appointed":
                counting.append(state)
        return counting

    def _independent_freezer(
        self,
        realm: str,
        tenant_id: str,
        actor: str,
        body: Mapping[str, Any],
        rubric: Version,
        metric: Version,
    ) -> None:
        """The freezer authored no version (up to the cited one) of any input it freezes; each
        input is judged on its own (``independent_freezer_required:<input>``)."""
        for name, ref_ in _frame_inputs(body, rubric.ref, metric.ref, metric.body()):
            state = self._records.get((realm, tenant_id, str(ref_.get("id"))))
            if state is None:
                continue
            for version in state.versions:
                if version.author_id == actor:
                    raise DesignRefusal("forbidden", f"independent_freezer_required:{name}")
                if same(version.ref, ref_):
                    break

    def _freezer_reads_evidence(
        self, realm: str, tenant_id: str, actor: str, manifest: Mapping[str, Any], now: datetime
    ) -> None:
        """Every evidence item of the manifest's opportunities is readable by the freezer now
        (an item it cannot read is refused, an unknown answer is unavailable: never dropped)."""
        for index, opportunity in enumerate(manifest["opportunities"]):
            for position, item in enumerate(opportunity["evidence_refs"]):
                pointer = (
                    f"/opportunity_manifest_ref/opportunities/{index}/evidence_refs/{position}"
                )
                access = self.evidence.access(realm, tenant_id, actor, item, now)
                if access is None:
                    raise DesignRefusal("unavailable", "evidence_access_unknown", pointer)
                if access != "accessible":
                    raise DesignRefusal("invalid", "evidence_inaccessible", pointer)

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
        opportunity_id = str(body["opportunity_ref"]["id"])
        self._separate_from_adjudication(realm, tenant_id, actor, opportunity_id, body)
        labels = self.labels_of(realm, tenant_id, opportunity_id, body["claim_ref"])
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
            # Both labels cite the rubric frozen with the one frame of their opportunity, so a
            # superseding label never changes rubric (ADR-226 §10: no separate check).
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
        self._labels.setdefault((realm, tenant_id, opportunity_id), []).append(
            (realm, tenant_id, record_id)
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

    def _separate_from_adjudication(
        self,
        realm: str,
        tenant_id: str,
        actor: str,
        opportunity_id: str,
        body: Mapping[str, Any],
    ) -> None:
        """A labeler of a claim is never its adjudicator: a principal who adjudicated any form of
        the claim on the opportunity, or read a label of it there under the adjudicator standing,
        labels it no more (prose 18.2: independent labelers and a third adjudicator)."""
        related = self.related_labels(realm, tenant_id, opportunity_id, body["claim_ref"])
        if any(d["actor_id"] == actor for s in related for d in s.decisions):
            raise DesignRefusal("forbidden", "labeler_adjudicated_claim")
        identity = _claim_identity(body["claim_ref"])
        if actor in self._verdict_readers.get((realm, tenant_id, opportunity_id, identity), ()):
            raise DesignRefusal("forbidden", "labeler_read_verdicts")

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
        standing = self.appointment(realm, tenant_id, actor, role, authority, rubric, now)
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

        def metric_inputs(metric: Version) -> dict[str, dict[str, Any]]:
            """The metric policy's minimum-sample, confidence and promotion bodies, each still
            its head."""
            return {
                member: self._resolve(
                    realm,
                    tenant_id,
                    metric.body()[member],
                    _METRIC_KINDS[member],
                    "/readout_refs",
                    current=True,
                ).body()
                for member in METRIC_POLICY_REFS
            }

        return {
            "manifest": found["opportunity_manifest_ref"].body(),
            "strata": found["strata_policy_ref"].body(),
            "inclusion": found["inclusion_rules_ref"].body(),
            "exclusion": found["exclusion_rules_ref"].body(),
            "split": split,
            "split_policy": found["split_policy_ref"].body(),
            "metric_inputs": metric_inputs,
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
        self._written(realm, state.tenant_id)
        return state

    def _written(self, realm: str, tenant_id: str) -> None:
        self._revisions[(realm, tenant_id)] = self._revisions.get((realm, tenant_id), 0) + 1
