"""``NativeIntake``: preservation profiles, native intakes staged from acquisition runs, coverage
assessments, acceptance proposals and decisions, and rebaseline proposals (C201 R2, §9; F2 §§4-5;
C201-UI13).

* ``record_profile`` records a C201 ``NativePreservationProfile`` decoded closed (no canonical
  predicate, no identity resolution, no code coercion) against the exact current version of its
  stream: its source schema, projection and parser references must be that version's
  (D-DISC03A-5).
* ``stage`` is ``parseNativeV2``: the retained evidence of one finished acquisition run (and of
  the runs it continues), parsed in the parser sandbox by ``engine.extraction`` under a current
  ``extract`` evaluation judged now by the one evaluator, becomes ``NativeObservationV2`` records
  (every projected field kept as stated; duplicate rows stay distinct observations; a key seen
  with different content is ``conflicting``), the intake's parse manifest and the run's
  ``CoverageAssessment``. A run with a required partition that did not validate is staged too:
  its coverage blocks comparison and its decision can only reject, quarantine or suspend (C201
  I06: never narrowed into a smaller success). ``stage(..., supersedes_batch_id=)`` is a parser
  re-extraction of an accepted batch's captures under a new preservation profile: new
  observation and extraction identities and a new interpretation time, the same origin and the
  original observation clock, each new observation superseding the one of its origin (C201 I20).
  A run has one live interpretation: it is staged again only after a rejecting decision, and a
  re-extraction supersedes the current interpretation only, under a profile whose stream version
  keeps the run's epoch, namespace and key (ADR-172).
* ``propose`` checks an acceptance proposal (the exact staged batch and its parse manifest, the
  ``NativeAcceptancePolicyBinding`` sidecar against the recorded ``store`` evaluation, whose scope
  covers the intake's resource and field policies, judged now: a separate act from the
  observations' ``extract``) and records it only when the caller's kernel
  admission of the deciding job succeeds; ``work``, ``decide``, ``refuse`` and ``unknown`` are
  the acceptance transaction's (``engine.native_acceptance.acceptance``).
* ``author_rebaseline`` records an immutable E201 ``RebaselineDraft`` version (expected-previous
  compare-and-set); applying a rebaseline is not this owner's act here (D-DISC03C-5).

In process under one lock (D-DISC03C-1): no database object; every refusal comes before any
change. Preservation profiles are keyed by tenant. See ADR-170, ADR-172.
"""

from __future__ import annotations

import copy
import secrets
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from engine.acquisition import CHECKPOINT_KIND, AcquisitionRuns, RunView, policy_binding
from engine.acquisition import SCHEMA_OF as ACQUISITION_SCHEMA_OF
from engine.codec import PointerError, encode, escape, resolve_pointer
from engine.extraction import ExtractionRefusal, parse_evidence_json
from engine.native_contracts import (
    STREAM_KIND,
    STREAM_SCHEMA,
    ContractVersion,
    NativeContractError,
    NativeContracts,
    decode_preservation_profile,
)
from engine.use_policy import GateFailure, body_sha256, evaluate_use

from . import documents as docs
from .records import (
    AcceptanceRefusal,
    Decision,
    Draft,
    Event,
    IntakeSpec,
    Proposal,
    StagedBatch,
)
from .vocabulary import (
    COVERAGE_KIND,
    DECISION_KIND,
    REBASELINE_KIND,
    SCHEMA_OF,
)

# The F2 run states an intake may stage (a run still planned or fetching cannot be assessed).
FINISHED: frozenset[str] = frozenset({"staged", "partial", "failed", "quarantined", "suspended"})
# What a re-extraction keeps from the stream version its captures were made under: a parser
# change re-interprets the same captures, never relabels them with another epoch, namespace or key.
REEXTRACTION_KEEPS: tuple[str, ...] = ("source_epoch", "native_namespace", "key_selectors")
Admit = Callable[[Proposal], str]


def _ids(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


def _canonical(value: Any) -> bytes:
    return encode(value)


@dataclass
class _Staged:
    view: StagedBatch
    events: list[Event] = field(default_factory=list)


@dataclass
class _Profile:
    document: dict[str, Any]
    stream_ref: tuple[str, str, str]
    tenant_id: str


class NativeIntake:
    """The in-process native intake registry (module docstring)."""

    def __init__(
        self,
        runs: AcquisitionRuns,
        contracts: NativeContracts,
        *,
        parse: Callable[[bytes, str | None], Any] = parse_evidence_json,
    ) -> None:
        self.runs = runs
        self.contracts = contracts
        self._parse = parse
        self._lock = threading.Lock()
        # (realm, tenant, profile id, version): a profile identity is its tenant's own.
        self._profiles: dict[tuple[str, str, str, str], _Profile] = {}
        self._staged: dict[tuple[str, str], _Staged] = {}
        self._by_command: dict[tuple[str, str, str], str] = {}
        self._coverage: dict[tuple[str, str], str] = {}  # coverage id → batch id
        self._proposals: dict[tuple[str, str], Proposal] = {}
        self._decisions: dict[tuple[str, str], Decision] = {}
        self._drafts: dict[tuple[str, str], list[Draft]] = {}
        self._pending: dict[tuple[str, str], dict[str, Any]] = {}

    # --- preservation profiles ----------------------------------------------------------------

    def record_profile(
        self, realm: str, document: object, *, tenant_id: str, now: datetime
    ) -> dict[str, Any]:
        """Record a ``NativePreservationProfile`` of the current version of a stream of the
        caller's tenant (module docstring)."""
        try:
            profile = decode_preservation_profile(document)
        except NativeContractError:
            raise AcceptanceRefusal("invalid", "preservation_profile_shape") from None
        stream = self._stream_naming(realm, profile, tenant_id)
        if stream is None:
            raise AcceptanceRefusal("invalid", "profile_stream_unknown")
        body = stream.body()
        for name, own in (
            ("source_schema_ref", "schema_ref"),
            ("projection_ref", "projection_ref"),
            ("parser_ref", "parser_ref"),
        ):
            if profile[name] != body[own]:
                raise AcceptanceRefusal("invalid", f"profile_{own}_differs")
        ref = profile["ref"]
        key = (realm, tenant_id, str(ref["id"]), str(ref["version"]))
        with self._lock:
            held = self._profiles.get(key)
            if held is not None:
                if held.document != profile:
                    raise AcceptanceRefusal("conflict", "profile_version_held")
                return copy.deepcopy(held.document)
            self._profiles[key] = _Profile(
                copy.deepcopy(profile),
                (stream.ref.id, stream.ref.version, stream.ref.digest),
                tenant_id,
            )
        return copy.deepcopy(profile)

    def _stream_naming(
        self, realm: str, profile: Mapping[str, Any], tenant_id: str
    ) -> ContractVersion | None:
        """The current stream version of the caller's tenant whose source schema reference is
        the profile's (the profile binds one exact stream version)."""
        for record in self.contracts.records(realm, STREAM_KIND, tenant_id=tenant_id):
            if (
                not record.retired
                and record.head.body()["schema_ref"] == profile["source_schema_ref"]
            ):
                return record.head
        return None

    def profile(
        self, realm: str, ref: Mapping[str, Any], *, tenant_id: str
    ) -> dict[str, Any] | None:
        with self._lock:
            held = self._profiles.get(
                (realm, tenant_id, str(ref.get("id")), str(ref.get("version")))
            )
            if held is None or held.document["ref"] != dict(ref):
                return None
            return copy.deepcopy(held.document)

    # --- staging --------------------------------------------------------------------------------

    def stage(
        self,
        realm: str,
        run_id: str,
        *,
        profile_ref: Mapping[str, Any],
        spec: IntakeSpec,
        extract_evaluation_id: str,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        supersedes_batch_id: str | None = None,
    ) -> StagedBatch:
        """Stage one native intake of a finished run (module docstring). A repeated command
        returns the intake it staged."""
        with self._lock:
            done = self._by_command.get((realm, tenant_id, command_id))
            if done is not None:
                return self._staged[(realm, done)].view
        run = self.runs.run(realm, run_id, tenant_id=tenant_id)
        if run is None:
            raise AcceptanceRefusal("absent", "run_absent")
        if run.state not in FINISHED:
            raise AcceptanceRefusal("conflict", "run_not_finished")
        with self._lock:
            self._require_unoccupied(realm, tenant_id, run_id, supersedes_batch_id)
        with self._lock:
            held = self._profiles.get(
                (realm, tenant_id, str(profile_ref.get("id")), str(profile_ref.get("version")))
            )
        if held is None or held.document["ref"] != dict(profile_ref):
            raise AcceptanceRefusal("invalid", "profile_unknown")
        profile = held.document
        stream_record = self.contracts.record(realm, run.stream_id, tenant_id=tenant_id)
        if stream_record is None:
            raise AcceptanceRefusal("absent", "stream_absent")
        superseded = self._superseded(realm, supersedes_batch_id, run, profile, tenant_id)
        if held.stream_ref[0] != run.stream_id or (
            superseded is None and held.stream_ref[1] != run.stream_ref.version
        ):
            raise AcceptanceRefusal("invalid", "profile_stream_version_differs")
        intake_stream = stream_record.version(held.stream_ref[1])
        if intake_stream is None:
            raise AcceptanceRefusal("invalid", "profile_stream_version_differs")
        stream = intake_stream.body()
        if superseded is not None:
            origin = stream_record.version(run.stream_ref.version)
            if origin is None:
                raise AcceptanceRefusal("invalid", "profile_stream_version_differs")
            for name in REEXTRACTION_KEEPS:
                if origin.body()[name] != stream[name]:
                    raise AcceptanceRefusal("invalid", f"reextraction_changes_{name}")
        binding, evaluation = self._extract_binding(
            realm, extract_evaluation_id, stream, tenant_id, now
        )
        scope = evaluation["request_scope"]
        if dict(spec.resource) not in scope["resource_versions"]:
            raise AcceptanceRefusal("invalid", "resource_not_in_extract_scope")
        for name, policy in spec.fields.items():
            if dict(policy) not in scope["field_policy_versions"]:
                raise AcceptanceRefusal("invalid", f"field_policy_not_in_extract_scope:{name}")
        key_fields = [str(k) for k in stream["key_selectors"]]
        if any(k not in spec.fields for k in key_fields):
            raise AcceptanceRefusal("invalid", "key_field_not_projected")
        evidence = self._evidence(realm, run, tenant_id)
        batch_id, decision_id = _ids("native-batch"), _ids("acceptance-decision")
        extraction_id = _ids("native-intake")
        prior = None if superseded is None else superseded.view
        origins = (
            {}
            if prior is None
            else {str(o["origin_observation_id"]): str(o["id"]) for o in prior.observations}
        )
        rows = self._rows(evidence, spec)
        ids = [_ids("native-observation") for _ in rows]
        keys = [docs.key_values(cells, key_fields) for _, _, cells, _ in rows]
        statuses = docs.key_statuses(
            keys, [c for _, _, c, _ in rows], profile["key_semantics"] == "documented_native"
        )
        superseded_ids = [origins.get(f"{e[0]}#{loc}") for e, loc, _, _ in rows]
        if prior is not None and None in superseded_ids:
            raise AcceptanceRefusal("invalid", "reextraction_origin_unmatched")
        manifest = docs.extraction_record(
            extraction_id=extraction_id,
            run_ref=run.ref(),
            evidence_ids=[e[0] for e in evidence],
            profile_ref=profile["ref"],
            evaluation_id=extract_evaluation_id,
            observation_ids=ids,
            supersedes=None if prior is None else str(prior.extraction["id"]),
            created_at=now,
        )
        observations: list[dict[str, Any]] = []
        for index, ((ev, locator, cells, anomalies), oid) in enumerate(zip(rows, ids, strict=True)):
            body = docs.observation(
                observation_id=oid,
                run_id=run.run_id,
                evidence_id=ev[0],
                row_locator=locator,
                resource=spec.resource,
                stream=stream,
                key_fields=key_fields,
                key=keys[index],
                key_status=statuses[index],
                cells=cells,
                profile=profile,
                binding=binding,
                extraction_ref=manifest["ref"],
                captured_at=ev[4],
                interpreted_at=now,
                origin_id=f"{ev[0]}#{locator}",
                supersedes=superseded_ids[index],
                anomalies=anomalies,
            )
            if docs.schema_problems(body, "NativeObservationV2"):
                raise AcceptanceRefusal("invalid", "observation_invalid")
            observations.append(body)
        adapters = [
            docs.adapter_record(
                adapter_id=_ids("native-adapter"),
                observation_body=o,
                evaluation_id=extract_evaluation_id,
                created_at=now,
            )
            for o in observations
        ]
        conflicting = "conflicting" in statuses
        coverage_id = _ids("coverage")
        retained = all(e[5] for e in evidence)
        coverage = docs.coverage_assessment(
            assessment_id=coverage_id,
            run=run,
            retention=stream["retention_ref"],
            evidence=[(e[0], e[4]) for e in evidence],
            retained=retained,
            rows=len(rows),
            conflicting=conflicting,
            recorded_at=now,
        )
        decision = docs.decision_class(
            run.state, coverage["comparison"]["status"], [s for _, s, _ in run.partition_states]
        )
        reasons = [coverage["declared_frame"]["reason"]]
        if conflicting:
            reasons.append("a native key is observed with different content (no last-row-wins)")
        _, blocked = docs.claims(decision, coverage["absence"]["status"])
        view = StagedBatch(
            batch_id,
            decision_id,
            realm,
            tenant_id,
            run.run_id,
            run.ref(),
            run.stream_id,
            intake_stream.ref.document(),
            copy.deepcopy(profile),
            manifest,
            tuple(observations),
            tuple(adapters),
            coverage,
            decision,
            tuple(blocked),
            tuple(reasons),
            extract_evaluation_id,
            tuple((e[0], e[1], e[2] or "application/json", e[3]) for e in evidence),
            supersedes_batch_id,
            now,
            "staged",
            (),
            spec,
        )
        event = Event(
            1,
            now,
            actor,
            "assessed",
            command_id,
            None,
            docs.c201_ref(
                COVERAGE_KIND, coverage_id, "1", docs.content_digest(coverage), "manifest"
            ),
        )
        with self._lock:
            done = self._by_command.get((realm, tenant_id, command_id))
            if done is not None:
                return self._staged[(realm, done)].view
            self._require_unoccupied(realm, tenant_id, run_id, supersedes_batch_id)
            record = _Staged(replace(view, events=(event,)), [event])
            self._staged[(realm, batch_id)] = record
            self._coverage[(realm, coverage_id)] = batch_id
            self._by_command[(realm, tenant_id, command_id)] = batch_id
            return record.view

    def _superseded(
        self,
        realm: str,
        batch_id: str | None,
        run: RunView,
        profile: Mapping[str, Any],
        tenant_id: str,
    ) -> _Staged | None:
        """The accepted batch a re-extraction supersedes: the same run's captures, accepted, under
        another preservation profile (a parser change needs a new exact profile)."""
        if batch_id is None:
            return None
        with self._lock:
            found = self._staged.get((realm, batch_id))
            decision = (
                None if found is None else self._decisions.get((realm, found.view.decision_id))
            )
        if found is None or found.view.tenant_id != tenant_id:
            raise AcceptanceRefusal("absent", "superseded_batch_absent")
        if decision is None or decision.accepted_batch_id != batch_id:
            raise AcceptanceRefusal("conflict", "superseded_batch_not_accepted")
        if found.view.run_id != run.run_id:
            raise AcceptanceRefusal("invalid", "reextraction_of_another_run")
        if found.view.profile["ref"] == profile["ref"]:
            raise AcceptanceRefusal("invalid", "reextraction_profile_unchanged")
        return found

    def _require_unoccupied(
        self, realm: str, tenant_id: str, run_id: str, supersedes_batch_id: str | None
    ) -> None:
        """Under the lock: one live interpretation of a run's captures. A run is staged once
        (``run_already_staged`` while an intake of it is staged, proposed, of unknown outcome or
        accepted); a re-extraction supersedes the current interpretation only
        (``reextraction_superseded`` when a live re-extraction already supersedes that batch)."""
        for (held_realm, _), held in self._staged.items():
            view = held.view
            if held_realm != realm or view.tenant_id != tenant_id or view.run_id != run_id:
                continue
            if view.state == "decided":
                decision = self._decisions.get((realm, view.decision_id))
                if decision is None or decision.accepted_batch_id != view.batch_id:
                    continue  # rejected, quarantined or suspended: nothing stands
            if supersedes_batch_id is None:
                raise AcceptanceRefusal("conflict", "run_already_staged")
            if view.supersedes_batch_id == supersedes_batch_id:
                raise AcceptanceRefusal("conflict", "reextraction_superseded")

    def _extract_binding(
        self,
        realm: str,
        evaluation_id: str,
        stream: Mapping[str, Any],
        tenant_id: str,
        now: datetime,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """The recorded ``extract`` use review judged now: an F2 ``PolicyBinding`` with
        ``gate_act`` ``extract`` (another act, a non-permit or unknown authority refuses)."""
        desk = self.contracts.desk
        review = desk.review(realm, evaluation_id)
        if review is None or review.tenant_id != tenant_id:
            raise AcceptanceRefusal("invalid", "extract_evaluation_unknown")
        if review.request.scope.act != "extract":
            raise AcceptanceRefusal("invalid", "wrong_act:extract")
        outcome = evaluate_use(review.request, desk.policy, desk.control, now)
        if isinstance(outcome, GateFailure):
            raise AcceptanceRefusal("unavailable", "policy_service_unavailable")
        if outcome.result != "permit":
            raise AcceptanceRefusal("forbidden", f"extract_{outcome.result}")
        record = outcome.to_json()
        return policy_binding(record, stream["retention_ref"], body_sha256(record)), record

    def _evidence(
        self, realm: str, run: RunView, tenant_id: str
    ) -> list[tuple[str, str, str | None, int, datetime, bool, bytes | None]]:
        """Every committed page of the run and of the runs it continues (ancestors first), in
        capture order: ``(evidence id, sha256, media type, bytes, captured at, retained, body)``."""
        chain: list[RunView] = [run]
        while chain[0].parent_run_id is not None:
            parent = self.runs.run(realm, chain[0].parent_run_id, tenant_id=tenant_id)
            if parent is None:
                raise AcceptanceRefusal("absent", "parent_run_absent")
            chain.insert(0, parent)
        found: list[tuple[str, str, str | None, int, datetime, bool, bytes | None]] = []
        for view in chain:
            for attempt in view.attempts:
                if attempt["status"] != "received":
                    continue
                for evidence_id in attempt["evidence_object_refs"]:
                    held = self.runs.evidence(realm, str(evidence_id), tenant_id=tenant_id)
                    if held is None:
                        raise AcceptanceRefusal("absent", "evidence_absent")
                    body = self.runs.retained_bytes(held)
                    media = held.document.get("media_type")
                    found.append(
                        (
                            held.evidence_id,
                            held.sha256,
                            media,
                            len(body or b""),
                            held.captured_at,
                            body is not None,
                            body,
                        )
                    )
        return found

    def _rows(
        self,
        evidence: Sequence[tuple[str, str, str | None, int, datetime, bool, bytes | None]],
        spec: IntakeSpec,
    ) -> list[tuple[Any, str, dict[str, Any], list[str]]]:
        """Each row of every page with its locator, cells and anomaly references."""
        found: list[tuple[Any, str, dict[str, Any], list[str]]] = []
        for item in evidence:
            if item[6] is None:
                raise AcceptanceRefusal("unavailable", "evidence_not_retained")
            try:
                page = self._parse(item[6], item[2])
            except ExtractionRefusal as refusal:
                raise AcceptanceRefusal("invalid", f"page_unreadable:{refusal.code}") from None
            try:
                rows = resolve_pointer(page, spec.rows)
            except PointerError:
                raise AcceptanceRefusal("invalid", "rows_absent") from None
            if not isinstance(rows, list):
                raise AcceptanceRefusal("invalid", "rows_not_array")
            for index, row in enumerate(rows):
                if not isinstance(row, dict):
                    raise AcceptanceRefusal("invalid", "row_not_object")
                cells = docs.row_cells(row, spec.fields)
                anomalies = [
                    f"nested_value:{escape(n)}"
                    for n, c in cells.items()
                    if c["state"] == "unavailable"
                ]
                found.append((item, f"{spec.rows}/{index}", cells, anomalies))
        return found

    # --- reads ----------------------------------------------------------------------------------

    def staged(self, realm: str, batch_id: str, *, tenant_id: str) -> StagedBatch | None:
        with self._lock:
            found = self._staged.get((realm, batch_id))
            return found.view if found is not None and found.view.tenant_id == tenant_id else None

    def staged_list(self, realm: str, *, tenant_id: str) -> tuple[StagedBatch, ...]:
        with self._lock:
            return tuple(
                s.view
                for (r, _), s in self._staged.items()
                if r == realm and s.view.tenant_id == tenant_id
            )

    def by_coverage(self, realm: str, coverage_id: str, *, tenant_id: str) -> StagedBatch | None:
        with self._lock:
            batch = self._coverage.get((realm, coverage_id))
        return None if batch is None else self.staged(realm, batch, tenant_id=tenant_id)

    def decision(self, realm: str, decision_id: str, *, tenant_id: str) -> Decision | None:
        with self._lock:
            found = self._decisions.get((realm, decision_id))
            return found if found is not None and found.tenant_id == tenant_id else None

    def decisions(self, realm: str, *, tenant_id: str) -> tuple[Decision, ...]:
        with self._lock:
            return tuple(
                d
                for (r, _), d in self._decisions.items()
                if r == realm and d.tenant_id == tenant_id
            )

    def proposal(self, realm: str, proposal_id: str) -> Proposal | None:
        with self._lock:
            return self._proposals.get((realm, proposal_id))

    def proposals_of(self, realm: str, batch_id: str) -> tuple[Proposal, ...]:
        with self._lock:
            return tuple(
                p for (r, _), p in self._proposals.items() if r == realm and p.batch_id == batch_id
            )

    # --- proposals and decisions -----------------------------------------------------------------

    def propose(
        self,
        realm: str,
        batch_id: str,
        binding: Mapping[str, Any],
        expected_head: str | None,
        receipts: Sequence[Mapping[str, Any]],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        admit: Admit,
    ) -> Proposal:
        """Check and record one acceptance proposal of a staged batch (module docstring); the
        deciding job is admitted through ``admit`` first (a refused or unknown admission records
        nothing)."""
        staged = self.staged(realm, batch_id, tenant_id=tenant_id)
        if staged is None:
            raise AcceptanceRefusal("absent", "staged_batch_absent")
        if staged.state != "staged":
            raise AcceptanceRefusal("conflict", f"batch_{staged.state}")
        if [dict(r) for r in receipts] != [staged.extraction_ref()]:
            raise AcceptanceRefusal("invalid", "extraction_receipt_mismatch")
        store_id = self.check_store_binding(realm, staged, binding, now)
        proposal = Proposal(
            _ids("acceptance-proposal"),
            batch_id,
            tenant_id,
            copy.deepcopy(dict(binding)),
            store_id,
            expected_head,
            None,
            command_id,
            actor,
            now,
            "pending",
        )
        with self._lock:
            current = self._staged[(realm, batch_id)]
            if current.view.state != "staged":
                raise AcceptanceRefusal("conflict", f"batch_{current.view.state}")
            current.view = replace(current.view, state="proposed")
        try:
            job = admit(proposal)
        except BaseException:
            with self._lock:
                current.view = replace(current.view, state="staged")
            raise
        recorded = replace(proposal, job_id=job)
        with self._lock:
            self._proposals[(realm, recorded.proposal_id)] = recorded
        return recorded

    def check_store_binding(
        self, realm: str, staged: StagedBatch, binding: Mapping[str, Any], now: datetime
    ) -> str:
        """The ``NativeAcceptancePolicyBinding`` sidecar of ``staged``, checked against the
        recorded ``store`` evaluation and judged now (the stored evaluation's id). The sidecar
        names exactly this batch and its acceptance decision; it binds ``store`` (never the
        observations' ``extract``) at the current policy epoch; its evaluation is exactly the
        recorded one and permits now; its F2 binding is the one the recorded evaluation makes."""
        if binding.get("batch_id") != staged.batch_id:
            raise AcceptanceRefusal("invalid", "binding_batch_differs")
        if binding.get("acceptance_decision_ref") != staged.decision_id:
            raise AcceptanceRefusal("invalid", "binding_decision_differs")
        f2 = binding.get("policy_binding")
        f1 = f2.get("f1_evaluation") if isinstance(f2, Mapping) else None
        if not isinstance(f2, Mapping) or not isinstance(f1, Mapping):
            raise AcceptanceRefusal("invalid", "binding_missing")
        if f2.get("gate_act") != "store" or f1.get("request_scope", {}).get("act") != "store":
            raise AcceptanceRefusal("invalid", "wrong_act:store")
        if f1.get("id") == staged.extract_evaluation_id:
            raise AcceptanceRefusal("invalid", "store_evaluation_is_extract")
        desk = self.contracts.desk
        review = desk.review(realm, str(f1.get("id")))
        if review is None or review.tenant_id != staged.tenant_id:
            raise AcceptanceRefusal("invalid", "store_evaluation_unknown")
        if review.request.scope.act != "store":
            raise AcceptanceRefusal("invalid", "wrong_act:store")
        recorded = review.evaluation.to_json()
        if _canonical(dict(f1)) != _canonical(recorded):
            raise AcceptanceRefusal("invalid", "store_evaluation_differs")
        scope = recorded["request_scope"]
        if dict(staged.spec.resource) not in scope["resource_versions"]:
            raise AcceptanceRefusal("invalid", "resource_not_in_store_scope")
        for name, policy in staged.spec.fields.items():
            if dict(policy) not in scope["field_policy_versions"]:
                raise AcceptanceRefusal("invalid", f"field_policy_not_in_store_scope:{name}")
        snapshot = desk.policy.snapshot()
        epoch = None if snapshot is None else snapshot.epoch
        if f2.get("current_policy_epoch_at_gate") != recorded["policy_epoch"] or epoch != int(
            recorded["policy_epoch"]
        ):
            raise AcceptanceRefusal("stale", "policy_epoch_changed")
        stream = staged.stream_ref
        stream_record = self.contracts.record(realm, staged.stream_id, tenant_id=staged.tenant_id)
        version = None if stream_record is None else stream_record.version(str(stream["version"]))
        if stream_record is None or version is None:
            raise AcceptanceRefusal("absent", "stream_absent")
        if stream_record.retired:
            raise AcceptanceRefusal("conflict", "stream_retired")
        rebuilt = policy_binding(recorded, version.body()["retention_ref"], body_sha256(recorded))
        if _canonical(dict(f2)) != _canonical(rebuilt):
            raise AcceptanceRefusal("invalid", "binding_differs")
        outcome = evaluate_use(review.request, desk.policy, desk.control, now)
        if isinstance(outcome, GateFailure):
            raise AcceptanceRefusal("unavailable", "policy_service_unavailable")
        if outcome.result != "permit":
            raise AcceptanceRefusal("forbidden", f"store_{outcome.result}")
        return str(f1["id"])

    def check_extract(self, realm: str, staged: StagedBatch, now: datetime) -> None:
        """The observations' ``extract`` evaluation still permits now (a withdrawn extraction
        right is never accepted on an old grant)."""
        stream_record = self.contracts.record(realm, staged.stream_id, tenant_id=staged.tenant_id)
        version = (
            None
            if stream_record is None
            else stream_record.version(str(staged.stream_ref["version"]))
        )
        if version is None:
            raise AcceptanceRefusal("absent", "stream_absent")
        self._extract_binding(
            realm, staged.extract_evaluation_id, version.body(), staged.tenant_id, now
        )

    def check_retained(self, realm: str, staged: StagedBatch) -> None:
        """Every captured body the observations were parsed from is still retained (an
        acceptance never stores observations of bytes that are gone)."""
        for evidence_id, *_ in staged.evidence:
            held = self.runs.evidence(realm, evidence_id, tenant_id=staged.tenant_id)
            if held is None or self.runs.retained_bytes(held) is None:
                raise AcceptanceRefusal("unavailable", "evidence_not_retained")

    def pending_decision(self, realm: str, proposal_id: str) -> dict[str, Any] | None:
        """The decision an attempt whose commit outcome was lost would have committed."""
        with self._lock:
            found = self._pending.get((realm, proposal_id))
            return None if found is None else copy.deepcopy(found)

    def work(self, realm: str, proposal_id: str) -> tuple[Proposal, StagedBatch]:
        """The pending proposal and its staged batch, for the deciding transaction."""
        with self._lock:
            proposal = self._proposals.get((realm, proposal_id))
            if proposal is None:
                raise AcceptanceRefusal("absent", "proposal_absent")
            staged = self._staged[(realm, proposal.batch_id)].view
            return proposal, staged

    def decide(
        self,
        realm: str,
        proposal_id: str,
        document: Mapping[str, Any],
        *,
        actor: str,
        now: datetime,
    ) -> Decision:
        """Record the deciding transaction's committed F2 ``AcceptanceDecision`` (once: a replay
        of the same decision returns it)."""
        with self._lock:
            proposal = self._proposals[(realm, proposal_id)]
            staged = self._staged[(realm, proposal.batch_id)]
            held = self._decisions.get((realm, str(document["id"])))
            if held is not None:
                return held
            after = docs.c201_ref(
                DECISION_KIND,
                str(document["id"]),
                "1",
                docs.content_digest(dict(document)),
                "manifest",
            )
            event = Event(
                1, now, actor, f"decided:{document['decision']}", proposal.command_id, None, after
            )
            decision = Decision(
                str(document["id"]),
                proposal.tenant_id,
                proposal.batch_id,
                copy.deepcopy(dict(document)),
                document.get("accepted_batch_id"),
                (event,),
            )
            self._decisions[(realm, decision.decision_id)] = decision
            self._proposals[(realm, proposal_id)] = replace(proposal, state="decided")
            staged.events.append(replace(event, sequence=len(staged.events) + 1))
            staged.view = replace(staged.view, state="decided", events=tuple(staged.events))
            return decision

    def refuse(self, realm: str, proposal_id: str, code: str, *, now: datetime) -> None:
        """A refusal of the deciding transaction: the proposal records it and the staged batch is
        staged again (a corrected proposal may follow; nothing was decided)."""
        with self._lock:
            proposal = self._proposals[(realm, proposal_id)]
            if proposal.state != "pending":
                return
            self._proposals[(realm, proposal_id)] = replace(proposal, state=f"refused:{code}")
            staged = self._staged[(realm, proposal.batch_id)]
            if staged.view.state == "proposed":
                staged.view = replace(staged.view, state="staged")

    def unknown(self, realm: str, proposal_id: str, pending: Mapping[str, Any]) -> None:
        """The deciding transaction's commit outcome is unknown: nothing is decided in process
        until the stored batch reconciles it against ``pending`` (the decision it committed, if it
        committed)."""
        with self._lock:
            proposal = self._proposals[(realm, proposal_id)]
            self._pending[(realm, proposal_id)] = copy.deepcopy(dict(pending))
            self._proposals[(realm, proposal_id)] = replace(proposal, state="outcome_unknown")
            staged = self._staged[(realm, proposal.batch_id)]
            staged.view = replace(staged.view, state="outcome_unknown")

    # --- rebaseline proposals -------------------------------------------------------------------

    def author_rebaseline(
        self,
        realm: str,
        body: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> Draft:
        """Record one immutable ``RebaselineDraft`` version (decoded closed by the caller): its
        stream is the exact current version of a stream of the caller's tenant, its previous
        checkpoint an exact recorded checkpoint of a run of that stream, and its
        ``expected_previous`` the draft's current head (``null`` creates a draft)."""
        stream_ref = body["stream_ref"]
        record = self.contracts.record(realm, str(stream_ref["id"]), tenant_id=tenant_id)
        if (
            record is None
            or record.kind != STREAM_KIND
            or (stream_ref["schema_uri"], stream_ref["kind"]) != (STREAM_SCHEMA, STREAM_KIND)
        ):
            raise AcceptanceRefusal("invalid", "rebaseline_stream_unknown")
        head = record.head.ref
        if (stream_ref["version"], stream_ref["digest"]) != (head.version, head.digest):
            raise AcceptanceRefusal("stale", "rebaseline_stream_not_current")
        checkpoint = body["previous_checkpoint_ref"]
        if (checkpoint["schema_uri"], checkpoint["kind"]) != (
            ACQUISITION_SCHEMA_OF[CHECKPOINT_KIND],
            CHECKPOINT_KIND,
        ) or not self._checkpoint_known(realm, record.record_id, checkpoint, tenant_id):
            raise AcceptanceRefusal("invalid", "rebaseline_checkpoint_unknown")
        expected = body["expected_previous"]
        with self._lock:
            existing = [d for d in self._by_draft_command(realm, tenant_id, command_id)]
            if existing:
                return existing[0]
            if expected is None:
                draft_id, previous = _ids("rebaseline"), None
            else:
                draft_id = str(expected["id"])
                versions = self._drafts.get((realm, draft_id))
                if not versions or versions[-1].tenant_id != tenant_id:
                    raise AcceptanceRefusal("absent", "rebaseline_absent")
                last = versions[-1]
                if expected.get("kind") != REBASELINE_KIND or (
                    expected.get("version"),
                    expected.get("digest"),
                ) != (last.version, last.digest):
                    raise AcceptanceRefusal("stale", "rebaseline_head_changed")
                previous = (last.draft_id, last.version, last.digest)
            versions = self._drafts.setdefault((realm, draft_id), [])
            version = str(len(versions) + 1)
            stored = copy.deepcopy(dict(body))
            digest = docs.content_digest(
                {
                    "artifact": {"kind": REBASELINE_KIND, "id": draft_id, "version": version},
                    "schema_uri": SCHEMA_OF[REBASELINE_KIND],
                    "document": stored,
                }
            )
            draft = Draft(
                draft_id, version, digest, tenant_id, stored, previous, actor, now, command_id
            )
            versions.append(draft)
            return draft

    def _by_draft_command(self, realm: str, tenant_id: str, command_id: str) -> list[Draft]:
        return [
            d
            for (r, _), vs in self._drafts.items()
            if r == realm
            for d in vs
            if d.tenant_id == tenant_id and d.command_id == command_id
        ]

    def _checkpoint_known(
        self, realm: str, stream_id: str, ref: Mapping[str, Any], tenant_id: str
    ) -> bool:
        for run in self.runs.runs(realm, tenant_id=tenant_id):
            if run.stream_id != stream_id:
                continue
            for checkpoint in run.checkpoints:
                if str(checkpoint["envelope"]["id"]) == ref.get("id") and docs.content_digest(
                    dict(checkpoint)
                ) == ref.get("digest"):
                    return True
        return False

    def drafts(self, realm: str, draft_id: str, *, tenant_id: str) -> tuple[Draft, ...]:
        with self._lock:
            versions = self._drafts.get((realm, draft_id), [])
            return tuple(d for d in versions if d.tenant_id == tenant_id)

    def draft_kind(self, realm: str, draft_id: str, *, tenant_id: str) -> str | None:
        return REBASELINE_KIND if self.drafts(realm, draft_id, tenant_id=tenant_id) else None
