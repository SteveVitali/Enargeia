"""``EvidenceViews``: task-scoped C202 ``SemanticEvidenceView`` assembly from one accepted packet,
its selective receipt, its evidence needs and its validation (07 §3.1; in process, D-SEM01A-1).

Assembly (``sem_c01_5``) reads exactly one accepted packet named by its exact C201 ``Ref`` (kind,
ID, version and fingerprint digest equal to the recorded packet's, else refused before anything
is authored: SEAM-FINGERPRINT-MISMATCH), judges its use again now, verifies its refs again and,
for a native batch packet, its stored batch binding again. A view's identity is its command: the
same command and request again answers the recorded view, any other request under it is a
conflict (``view_identity_reused``); a recorded view or need is never replaced.
Each requested section the packet supplies is included; every other section is named in
``excluded_scope_reasons``. A section a metadata-only packet cannot supply (catalog metadata,
codebook, sample, extraction) proposes one ``EvidenceNeed`` to the admission owner: a finite,
scoped proposal (``proposed``, with a content-addressed budget proposal, no result plan and no
fetch authority) that never fetches (``needs_evidence --propose_evidence_need-->
C201_admission_review``, guards ``no_implicit_fetch``, ``scoped_selectors_and_budget_proposal``).
A need's identity is its packet, act, selectors and request (never the command), so a retry after
a partial hand-over proposes the same need IDs to the idempotent inbox; at most
``MAX_SELECTORS`` selectors are proposed and the rest are named as an exclusion. The view's
``consumer_receipt_ref`` is the selection receipt that names exactly the refs the view consumed
(the coverage it binds as ``population_ref`` included) and the needs it proposed. The view
claims no relation or consequence class (it records ``unassessed``) and interprets no capture:
C201 evidence references stay cited by the packet.

Validation (``sem_c01_6``) re-checks the parent packet's exact ref and fingerprint, the selection
receipt, the view's own digest and closed shape, current use, every ref and a native batch
packet's stored batch binding; a failing check is recorded ``blocked`` with its reasons
(SEAM-STALE-PERMISSION).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, cast

from engine.codec import JsonValue, encode
from engine.use_policy import F1_SCHEMA_CONTRACT_VERSION, body_sha256

from .documents import (
    artifact_ref,
    need_document,
    need_ref,
    plain,
    problems,
    receipt_document,
    receipt_ref,
    record_ref,
    scoped_id,
    seal_view,
    view_digest,
)
from .intake import SemanticIntake
from .records import AssembleRequest, Event, EvidenceInbox, IntakeRefusal, Receipt, Validation
from .vocabulary import (
    BUDGET_KIND,
    MAX_SELECTORS,
    NATIVE_BATCH_READY,
    NEED_ACT_OF,
    SECTIONS,
    UNASSESSED,
    VIEW_DEFINITION,
    VIEW_KIND,
    VIEW_OWNER_ID,
    VIEW_SCHEMA_VERSION,
)

MAX_VIEW_BYTES = 1_048_576
EVALUATION_KIND = "UseEvaluation"


@dataclass(frozen=True, slots=True)
class ViewState:
    """One recorded evidence view (copies; validations and history in order)."""

    view_id: str
    packet_id: str
    ref: Mapping[str, Any] = field(repr=False)
    receipt: Receipt = field(repr=False)
    need_ids: tuple[str, ...]
    validations: tuple[Validation, ...]
    events: tuple[Event, ...] = field(repr=False)
    _document: Mapping[str, Any] = field(repr=False)

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body

    @property
    def lifecycle(self) -> str:
        """``assembled`` until validated, then the latest validation's lifecycle."""
        return self.validations[-1].lifecycle if self.validations else "assembled"


@dataclass
class _View:
    packet_id: str
    document: dict[str, Any]
    receipt: Receipt
    need_ids: tuple[str, ...]
    request: AssembleRequest
    actor: str
    validations: list[Validation] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)

    def state(self) -> ViewState:
        artifact = self.document["artifact"]
        return ViewState(
            str(artifact["id"]), self.packet_id, plain(artifact), self.receipt, self.need_ids,
            tuple(self.validations), tuple(self.events), plain(self.document),
        )  # fmt: skip


def _need_plan(
    packet: Mapping[str, Any], sections: tuple[str, ...]
) -> list[tuple[str, str, list[str], int]]:
    """``(section, reason, selectors, omitted)`` of each requested section the packet cannot
    supply that an admitted act could: catalog metadata, a codebook, a sample, a document
    extraction. At most ``MAX_SELECTORS`` selectors; ``omitted`` counts the rest."""
    plan: list[tuple[str, str, list[str], int]] = []
    metadata_only = packet["kind"] != NATIVE_BATCH_READY
    if "metadata" in sections and not packet["catalog_refs"]:
        plan.append(("metadata", "packet_names_no_catalog_metadata", ["/catalog_refs"], 0))
    if "codebook" in sections:
        plan.append(("codebook", "packets_carry_no_codebook", ["/schema_ref"], 0))
    if "sample" in sections and metadata_only:
        plan.append(("sample", "metadata_only_packet_has_no_admitted_sample", ["/coverage_ref"],
                     0))  # fmt: skip
    if "extraction" in sections and not packet["extraction_refs"]:
        locators = [str(x) for x in packet["locator_ids"]]
        selectors = locators[:MAX_SELECTORS] or ["/evidence_refs"]
        plan.append(("extraction", "packet_names_no_extraction", selectors,
                     max(0, len(locators) - MAX_SELECTORS)))  # fmt: skip
    return plan


class EvidenceViews:
    """The evidence views over one ``SemanticIntake`` (module docstring); ``inbox`` is the
    admission owner's need intake (``None``: proposed needs stay recorded here only)."""

    def __init__(self, intake: SemanticIntake, inbox: EvidenceInbox | None = None) -> None:
        self.intake = intake
        self.inbox = inbox
        self._lock = threading.RLock()
        self._views: dict[tuple[str, str, str], _View] = {}
        self._needs: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._budgets: dict[tuple[str, str, str], dict[str, Any]] = {}

    # --- assembly ------------------------------------------------------------------------

    def _request_problems(self, request: AssembleRequest) -> str | None:
        if len(request.source_packet_refs) != 1:
            return "single_source_packet_only"
        if request.profile_ref is not None:
            return "profile_not_supported"
        if request.knowledge_package_refs:
            return "knowledge_packages_not_supported"
        sections = request.requested_sections
        if not sections or len(set(sections)) != len(sections) or set(sections) - set(SECTIONS):
            return "requested_sections_invalid"
        if not 1 <= request.max_bytes <= MAX_VIEW_BYTES:
            return "max_bytes_invalid"
        return None

    def assemble(
        self, realm: str, request: AssembleRequest, *, tenant_id: str, actor: str,
        command_id: str, now: datetime,
    ) -> ViewState:  # fmt: skip
        """Assemble and record one view (module docstring). Refused before any change: request
        shape (``invalid``), packet absent (``absent``), exact ref or fingerprint differs
        (``invalid``), packet not accepted (``conflict``), use not permitted now
        (``forbidden``), a ref or the stored batch binding no longer verified (``stale``),
        the command already recorded another request (``conflict`` ``view_identity_reused``),
        unknown control (``unavailable``). The same command and request again answers the
        recorded view."""
        problem = self._request_problems(request)
        if problem is not None:
            raise IntakeRefusal("invalid", problem)
        asked = plain(request.source_packet_refs[0])
        with self._lock:
            state = self.intake.packet(realm, str(asked.get("id")), tenant_id=tenant_id)
            if state is None:
                raise IntakeRefusal("absent", "packet_absent")
            for name in ("kind", "version", "digest"):
                if asked.get(name) != state.ref[name]:
                    code = "fingerprint" if name == "digest" else name
                    raise IntakeRefusal("invalid", f"packet_{code}_mismatch")
            if state.status != "accepted":
                raise IntakeRefusal("conflict", f"packet_not_accepted:{state.status}")
            packet = state.document()
            use = self.intake.use_state(realm, tenant_id, packet, now)
            if use != "permit":
                raise IntakeRefusal("forbidden", use)
            missing = self.intake.unresolved(realm, tenant_id, packet)
            if missing:
                raise IntakeRefusal("stale", missing[0])
            if packet["kind"] == NATIVE_BATCH_READY:
                status, reason = self.intake.batch_binding(realm, tenant_id, packet)
                if status != "accepted":
                    raise IntakeRefusal("stale", reason)
            view_id = scoped_id("evidence-view", realm, tenant_id, state.packet_id, command_id)
            recorded = self._views.get((realm, tenant_id, view_id))
            if recorded is not None:  # a recorded view is never replaced
                if (recorded.request, recorded.actor) != (request, actor):
                    raise IntakeRefusal("conflict", "view_identity_reused")
                return recorded.state()
            families = packet["candidate_family_ids"] or packet["workload_binding"]["horizon_ids"]
            if not families:
                raise IntakeRefusal("invalid", "no_family_scope")
            return self._author(realm, tenant_id, state.ref, packet, request, families, actor,
                                command_id, view_id, now)  # fmt: skip

    def _author(self, realm: str, tenant_id: str, parent: Mapping[str, Any],
                packet: dict[str, Any], request: AssembleRequest, families: list[str],
                actor: str, command_id: str, view_id: str, now: datetime) -> ViewState:  # fmt: skip
        sections = request.requested_sections
        packet_id = str(packet["envelope"]["id"])

        def art(ref: Mapping[str, Any]) -> dict[str, Any]:
            return artifact_ref(ref, self.intake.resolved(realm, tenant_id, ref))

        included: list[Mapping[str, Any]] = [packet["envelope"]["retention_ref"],
                                             packet["stream_ref"]]  # fmt: skip
        excluded: list[str] = [f"not_requested:{s}" for s in SECTIONS if s not in sections]
        source_refs: list[dict[str, Any]] = []
        contracts = [art(packet["stream_ref"])]
        if "metadata" in sections and packet["catalog_refs"]:
            source_refs = [art(r) for r in packet["catalog_refs"]]
            included += packet["catalog_refs"]
        if "native_schema" in sections:
            contracts += [art(packet["schema_ref"]), art(packet["projection_ref"])]
            included += [packet["schema_ref"], packet["projection_ref"]]
        coverage = art(packet["coverage_ref"])
        coverage_refs = [coverage] if "coverage" in sections else []
        included.append(packet["coverage_ref"])  # the view's population_ref, requested or not
        extractions: list[dict[str, Any]] = []
        if "extraction" in sections and packet["extraction_refs"]:
            extractions = [art(r) for r in packet["extraction_refs"]]
            included += packet["extraction_refs"]
        if "contrary" in sections:
            excluded.append("unavailable:contrary:captures_not_interpreted")
        review = self.intake.desk.review(realm, str(packet["admission"]["id"]))
        assert review is not None  # use_state just judged it
        record = review.evaluation.to_json()
        current_use = {"id": record["id"], "version": "1", "kind": EVALUATION_KIND,
                       "schema_version": F1_SCHEMA_CONTRACT_VERSION,
                       "digest": body_sha256(record)}  # fmt: skip
        imports = [packet["admission"]]
        if packet["kind"] == NATIVE_BATCH_READY:
            imports.append(packet["accepted_batch"])
        # Evidence needs: each a scoped proposal with its own budget proposal record.
        needs: list[dict[str, Any]] = []
        budgets: list[tuple[str, dict[str, Any]]] = []
        fresh: list[dict[str, Any]] = []  # needs not recorded yet: handed over, then recorded
        for section, reason, selectors, omitted in _need_plan(packet, sections):
            act = NEED_ACT_OF[section]
            excluded.append(f"evidence_needed:{section}:{reason}")
            if omitted:
                excluded.append(f"truncated:{section}:selectors:{omitted}_beyond_{MAX_SELECTORS}")
            # Never the command: a retry of a refused assembly proposes the same need IDs.
            need_id = scoped_id("evidence-need", realm, tenant_id, packet_id, act,
                                request.task_kind, str(request.max_bytes), str(len(selectors)),
                                *selectors)  # fmt: skip
            known = self._needs.get((realm, tenant_id, need_id))
            if known is not None:  # one need per identity, never replaced
                needs.append(known)
                continue
            budget = {"kind": BUDGET_KIND, "need_id": need_id, "proposed_act": act,
                      "max_bytes": request.max_bytes, "requested_scope_ref": parent,
                      "auto_fetch_authority": False}  # fmt: skip
            budget_id = scoped_id("evidence-budget", realm, tenant_id, need_id)
            budgets.append((budget_id, budget))
            need = need_document(
                need_id, packet, requester_id=VIEW_OWNER_ID, reason=reason,
                needed_claim=f"{section} evidence for {request.task_kind}", proposed_act=act,
                selectors=selectors, budget_ref=record_ref(BUDGET_KIND, budget_id, budget),
                now=now,
            )  # fmt: skip
            needs.append(need)
            fresh.append(need)
        sample_available = "sample" in sections and packet["kind"] == NATIVE_BATCH_READY
        sample: dict[str, Any] = {
            "availability": "unavailable" if sample_available or "sample" not in sections
            else "not_admitted",
            "frame_ref": None, "selection_method": "none", "selected_count": None,
            "population_count": None, "seed": None, "truncated": False, "coverage_limits": [],
            "missing_reason": (
                "the accepted batch's sample is selected by its sampling owner, not by intake"
                if sample_available else "metadata-only packet: no admitted sample"
                if "sample" in sections else "sample not requested"
            ),
        }  # fmt: skip
        if sample_available:
            excluded.append("unavailable:sample:batch_not_sampled_by_intake")
        receipt_id = scoped_id("receipt", realm, tenant_id, packet_id, "selection", view_id)
        cited = len(packet["evidence_refs"]), len(packet["support"]), len(packet["contrary"])
        receipt = receipt_document(
            receipt_id, packet, "accepted",
            f"selected for {request.task_kind}: "
            + ", ".join(s for s in sections) + f"; {len(excluded)} exclusions recorded",
            now, consumed_refs=included, consumed_imports=imports, next_owner_id=VIEW_OWNER_ID,
            need_refs=[need_ref(n) for n in needs],
        )  # fmt: skip
        selection = Receipt(receipt_id, "selection", "accepted", receipt, receipt_ref(receipt), now,
                            actor, command_id)  # fmt: skip
        view = seal_view({
            "artifact": {"id": view_id, "version": "1", "kind": VIEW_KIND,
                         "schema_version": VIEW_SCHEMA_VERSION, "digest": "0" * 64},
            "scope": {"task_kind": request.task_kind, "family_ids": list(families),
                      "source_refs": source_refs, "jurisdictions": [],
                      "representation_versions": [], "relation_class": UNASSESSED,
                      "consequence_class": UNASSESSED, "population_ref": coverage},
            "evidence": [],
            "source_contracts": contracts,
            "sample": sample,
            "extraction_versions": extractions,
            "coverage_refs": coverage_refs,
            "current_use_refs": [current_use],
            "retention_refs": [art(packet["envelope"]["retention_ref"])],
            "limits": [
                f"the parent packet cites {cited[0]} evidence, {cited[1]} support and {cited[2]}"
                " contrary references; their captures are not interpreted here",
                "intake is not semantic activation: no relation or consequence is assessed",
            ],
            "parent_packet_ref": plain(parent),
            "parent_packet_kind": packet["kind"],
            "parent_packet_fingerprint": plain(packet["fingerprint"]),
            "consumer_receipt_ref": selection.ref,
            "excluded_scope_reasons": excluded,
            "workload_binding": plain(packet["workload_binding"]),
        })  # fmt: skip
        if len(encode(cast(JsonValue, view))) > request.max_bytes:
            raise IntakeRefusal("invalid", "max_bytes_exceeded")
        if self.inbox is not None:  # handed over before recording: an unavailable inbox
            for need in fresh:  # refuses the whole act (it is idempotent by need ID)
                self.inbox.propose(realm, tenant_id, need)
        for (budget_id, budget), need in zip(budgets, fresh, strict=True):
            self._budgets[realm, tenant_id, budget_id] = budget
            self._needs[realm, tenant_id, str(need["envelope"]["id"])] = need
        entry = _View(packet_id, view, selection, tuple(str(n["envelope"]["id"]) for n in needs),
                      request, actor)  # fmt: skip
        entry.events.append(Event(1, now, actor, "assembled", None, plain(view["artifact"]),
                                  (plain(parent), selection.ref)))  # fmt: skip
        self._views[realm, tenant_id, view_id] = entry
        self.intake.record_selection(realm, tenant_id, packet_id, selection, view["artifact"])
        return entry.state()

    # --- validation ----------------------------------------------------------------------

    def validate(
        self, realm: str, view_id: str, *, tenant_id: str, actor: str, now: datetime
    ) -> ViewState:
        """Validate one recorded view now and record the result (module docstring); refused only
        when the view is absent or control is unknown (nothing recorded)."""
        with self._lock:
            entry = self._views.get((realm, tenant_id, view_id))
            if entry is None:
                raise IntakeRefusal("absent", "view_absent")
            reasons = self.view_problems(realm, tenant_id, entry.state(), now)
            lifecycle: Literal["valid", "blocked"] = "blocked" if reasons else "valid"
            entry.validations.append(Validation(lifecycle, tuple(reasons), now))
            entry.events.append(Event(len(entry.events) + 1, now, actor, f"validated:{lifecycle}",
                                      plain(entry.document["artifact"]),
                                      plain(entry.document["artifact"]),
                                      tuple({"reason": r} for r in reasons)))  # fmt: skip
            return entry.state()

    def view_problems(
        self, realm: str, tenant_id: str, view: ViewState, now: datetime
    ) -> list[str]:
        """Every reason ``view`` is not valid now (empty: valid). Unknown control is refused."""
        document = view.document()
        reasons: list[str] = []
        if problems(document, VIEW_DEFINITION, document="C202"):
            reasons.append("view_not_closed")
        if view_digest(document) != document["artifact"]["digest"]:
            reasons.append("view_digest_differs")
        state = self.intake.packet(realm, view.packet_id, tenant_id=tenant_id)
        if state is None:
            return [*reasons, "parent_packet_absent"]
        packet = state.document()
        if document["parent_packet_ref"] != state.ref:
            reasons.append("parent_packet_ref_differs")
        if document["parent_packet_fingerprint"] != packet["fingerprint"]:
            reasons.append("parent_fingerprint_differs")
        if document["parent_packet_kind"] != packet["kind"]:
            reasons.append("parent_kind_differs")
        selected = [r for r in state.receipts if r.ref == document["consumer_receipt_ref"]]
        if not selected:
            reasons.append("receipt_absent")
        elif (
            selected[0].document["packet_fingerprint"] != document["parent_packet_fingerprint"]
            or selected[0].status != "accepted"
        ):
            reasons.append("receipt_differs")
        if state.status != "accepted":
            reasons.append(f"packet_not_accepted:{state.status}")
        use = self.intake.use_state(realm, tenant_id, packet, now)
        if use != "permit":
            reasons.append(use)
        reasons += self.intake.unresolved(realm, tenant_id, packet)
        if packet["kind"] == NATIVE_BATCH_READY:
            status, reason = self.intake.batch_binding(realm, tenant_id, packet)
            if status != "accepted":
                reasons.append(reason)
        return list(dict.fromkeys(reasons))  # a stream no longer verified is one reason

    # --- reads ---------------------------------------------------------------------------

    def view(self, realm: str, view_id: str, *, tenant_id: str) -> ViewState | None:
        with self._lock:
            entry = self._views.get((realm, tenant_id, view_id))
            return None if entry is None else entry.state()

    def views(self, realm: str, *, tenant_id: str) -> tuple[ViewState, ...]:
        """The tenant's views in view-ID order."""
        with self._lock:
            return tuple(
                e.state() for k, e in sorted(self._views.items()) if k[:2] == (realm, tenant_id)
            )

    def needs(self, realm: str, *, tenant_id: str) -> tuple[dict[str, Any], ...]:
        """The tenant's proposed evidence needs (closed C201 ``EvidenceNeed`` copies)."""
        with self._lock:
            return tuple(
                plain(n) for k, n in sorted(self._needs.items()) if k[:2] == (realm, tenant_id)
            )

    def budget(self, realm: str, budget_id: str, *, tenant_id: str) -> dict[str, Any] | None:
        with self._lock:
            found = self._budgets.get((realm, tenant_id, budget_id))
            return None if found is None else plain(found)


__all__ = ["EvidenceViews", "ViewState"]
