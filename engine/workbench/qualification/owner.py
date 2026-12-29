"""The ARCH-C17 and ARCH-C18 owner: compatibility evaluations, metrics, costs, audit and
diagnostic-bundle requests (ADR-221; OPS04 AC-UI).

``QualificationOwner`` installs the two commands on the shared command registry (``with_handler``
only) under the ``operations qualification`` purpose and serves the eight reads:

* ``arch_c17_4`` (``POST /v1/engine/compatibility/evaluations``) records one closed E201
  ``CompatibilityEvaluationDraft`` (``activation_allowed`` is the constant ``false``) as a new
  immutable version of its named evaluation. ``expected_previous`` is the compare-and-set on the
  named head: ``null`` only for a new name, else exactly the head's ref (409 ``head_changed``); a
  version recorded under the name is 409 ``version_exists``. Recording plans an evaluation: it
  runs nothing and activates nothing.
* ``arch_c17_1``/``2``/``3`` serve the E201 ``CompatibilityInspection`` of each head (the draft,
  each positive and negative case's state from the connected ``CaseResults`` seam: ``pass``,
  ``fail``, ``unknown`` or ``unexecuted`` when no result is recorded, its eligible and
  ineligible features and the recording command's own ``Operation`` receipt) and its history.
  A feature is eligible only when there is at least one case and every case passes; any other
  case state makes every feature ineligible.
* ``arch_c18_6`` (``POST /v1/engine/diagnostic-bundles``) records one closed E201
  ``DiagnosticBundleDraft``: no secret value and no source payload (both constants ``false``), a
  window ``from < until``, a retention at most ``DIAGNOSTIC_RETENTION_MAX`` (G5 §6's 30-day
  diagnostics maximum; 422 ``retention_exceeds_maximum``). Recording assembles no bundle: an
  assembly needs a permitted logging basis and a recipient that do not exist here (D-OPS04-7).
* ``arch_c18_1``/``2``/``3`` (metrics), ``arch_c18_4`` (costs) and ``arch_c18_5`` (audit) serve
  what the connected ``OperationalSources`` answer: G5 ``MetricObservation``s (closed, through
  ``inventory.metric_observation``), E201 ``CostReadout``s and ``AuditInspection``s. An audit
  entry's actor is the reader's pseudonym (``resources.actor_display``) and says so in its
  redaction codes. A missing source is a typed 503; a source that raises (any exception),
  answers ``None`` or out of shape (a metric record or event whose time is not an aware
  instant included) is unknown current state (503), never a placeholder or a 500.

Visibility (ADR-222 §6): each record belongs to its author within the creating tenant and realm,
the namespace of the recording command's own receipt. Reads, history, list and the
compare-and-set of a write all use that one namespace: the author reads every record it may
write, another member's write under the same name is that member's own record (it never moves
the author's head), and no read or history shows a ref of a record the caller cannot read.
Another principal's or tenant's record is absent (404). Capacity is per author namespace too
(``RECORDS_PER_AUTHOR``; ADR-223 §9): the 429 ``qualification_records_full`` counts only the
caller's own records, so one member never fills the tenant and the refusal reveals nothing of
another member's records. A NUL anywhere in a submitted Ref is refused (400
``nul_character``). In
process, Django-free (view adapter ``engine.workbench.views.qualification``). ``Runtime.
qualification`` is ``None`` in the shipped runtime, so every route is a typed 503.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.release import RecordError, parse_instant
from engine.security import DigestKey, SecurityContext, new_identifier

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from ..inventory import metric_observation
from ..registration import GrantScope
from ..resources import (
    E201,
    action,
    actor_display,
    digest_of,
    history_page,
    page,
    query_parameters,
    wire_time,
)

QUALIFICATION_PURPOSE: Final = "operations qualification"
OWNER_ROLE: Final = "operations qualification"
READS: Final = (
    "arch_c17_1", "arch_c17_2", "arch_c17_3",
    "arch_c18_1", "arch_c18_2", "arch_c18_3", "arch_c18_4", "arch_c18_5",
)  # fmt: skip
COMMANDS: Final = ("arch_c17_4", "arch_c18_6")
EVALUATION_KIND: Final = "CompatibilityEvaluationDraft"
BUNDLE_KIND: Final = "DiagnosticBundleDraft"
DIAGNOSTIC_RETENTION_MAX: Final = 30 * 86400
BUNDLE_INCLUDES: Final = (
    "configuration_metadata", "health", "metrics", "safe_audit", "error_codes", "effect_receipts",
)  # fmt: skip
# Capacity is per author namespace (ADR-223 §9): a 429 counts only the caller's own records, so
# it says nothing about another member's.
RECORDS_PER_AUTHOR: Final = 1000
CASE_STATES: Final = ("pass", "fail", "unknown", "unexecuted")
_LIST_MAX: Final = 1000
_ID_MAX: Final = 256
_DEPENDENCY_ERRORS: Final = (TimeoutError, ConnectionError)
# The caller's own retained receipt of a command (``None``: not the caller's or not retained).
Receipt = Callable[[str], dict[str, Any] | None]
_COST_MEMBERS: Final = frozenset(
    {"basis", "period_start", "period_end", "root_refs", "lines", "known_subtotals",
     "unpriced_categories", "whole_cost_known", "correct_useful_count",
     "cost_per_correct_useful", "allocation_policy_ref"}
)  # fmt: skip
_AUDIT_MEMBERS: Final = frozenset(
    {"id", "at", "actor_id", "realm", "operation_id", "target_refs", "effect_key", "result_code",
     "evidence_refs", "redaction_codes"}
)  # fmt: skip


class CaseResults(Protocol):
    """The compatibility case owner's recorded result of one case (``None``: unexecuted)."""

    def result(self, grant: GrantScope, case_ref: Ref) -> tuple[str, tuple[Ref, ...]] | None: ...


@dataclass(frozen=True, slots=True)
class MetricRecord:
    metric_id: str
    observation: Mapping[str, Any] = field(repr=False)
    observed_at: datetime


@dataclass(frozen=True, slots=True)
class MetricEvent:
    at: datetime
    actor_id: str
    action: str
    evidence_refs: tuple[Ref, ...]


class OperationalSources(Protocol):
    """The release, job and audit owners' current answers (``None``: unknown now)."""

    def metrics(self, grant: GrantScope) -> tuple[MetricRecord, ...] | None: ...

    def metric_history(
        self, grant: GrantScope, metric_id: str
    ) -> tuple[MetricEvent, ...] | None: ...

    def costs(self, grant: GrantScope) -> tuple[Mapping[str, Any], ...] | None: ...

    def audit(self, grant: GrantScope) -> tuple[Mapping[str, Any], ...] | None: ...


@dataclass(frozen=True, slots=True)
class Recorded:
    """One recorded draft version (an evaluation or a bundle request)."""

    record_id: str
    kind: str
    name: str
    version: str
    tenant_id: str
    realm: str
    author_id: str
    draft: Mapping[str, Any] = field(repr=False)
    recorded_at: datetime
    command_id: str
    previous: Ref | None

    @property
    def digest(self) -> str:
        return digest_of(dict(self.draft))

    def ref(self) -> Ref:
        return Ref(E201, self.kind, self.record_id, self.version, self.digest)


def _ask[T](lookup: Callable[..., T | None], *args: object) -> T:
    try:
        answer = lookup(*args)
    except _DEPENDENCY_ERRORS:
        raise CommandRefusal("current_authority_unknown", 503, "qualification_dependency") from None
    except Exception:
        # Any failing source is unknown current state, never a 500 (ADR-222 §6).
        raise CommandRefusal("current_authority_unknown", 503, "qualification_source") from None
    if answer is None:
        raise CommandRefusal("current_authority_unknown", 503, "qualification_unanswered")
    return answer


def _nul(reader: FieldReader, value: object, pointer: str) -> None:
    if type(value) is str and "\x00" in value:
        reader.fail(pointer, "nul_character")


def _aware(moment: object) -> bool:
    return (
        type(moment) is datetime and moment.tzinfo is not None and (moment.utcoffset() is not None)
    )


def _ref(reader: FieldReader, value: object, pointer: str) -> Ref:
    """``reader.ref`` with every member free of a NUL (400 ``nul_character``)."""
    found = reader.ref(value, pointer)
    if type(value) is dict:
        for name, member in value.items():
            if type(member) is str and "\x00" in member:
                reader.fail(f"{pointer}/{name}", "nul_character")
    return found


def _texts(reader: FieldReader, got: Mapping[str, Any], name: str, pointer: str) -> list[str]:
    items = reader.items(got.get(name, []), f"{pointer}/{name}", _LIST_MAX)
    out = []
    for index, item in enumerate(items):
        text = reader.text(item, f"{pointer}/{name}/{index}")
        _nul(reader, text, f"{pointer}/{name}/{index}")
        out.append(text)
    return out


def _refs(
    reader: FieldReader, got: Mapping[str, Any], name: str, pointer: str
) -> list[dict[str, Any]]:
    items = reader.items(got.get(name, []), f"{pointer}/{name}", _LIST_MAX)
    return [_ref(reader, item, f"{pointer}/{name}/{i}").wire() for i, item in enumerate(items)]


def _positive(reader: FieldReader, value: object, pointer: str) -> int:
    if type(value) is not int or value < 1:
        reader.fail(pointer, "minimum")
        return 0
    return value


def _const(reader: FieldReader, got: Mapping[str, Any], name: str, pointer: str) -> None:
    if name in got and got[name] is not False:
        reader.fail(f"{pointer}/{name}", "const")


def _named(reader: FieldReader, got: Mapping[str, Any], pointer: str) -> dict[str, Any]:
    name = reader.text(got.get("name"), f"{pointer}/name")
    version = reader.text(got.get("version"), f"{pointer}/version")
    _nul(reader, name, f"{pointer}/name")
    _nul(reader, version, f"{pointer}/version")
    previous = got.get("expected_previous")
    expected = None if previous is None else _ref(reader, previous, f"{pointer}/expected_previous")
    return {"name": name, "version": version,
            "expected_previous": None if expected is None else expected.wire()}  # fmt: skip


EVALUATION_MEMBERS: Final = (
    "name", "version", "expected_previous", "component_versions", "writer_version_ref",
    "reader_version_refs", "format_features", "schema_versions", "positive_case_refs",
    "negative_case_refs", "workload_ids", "max_elapsed_ms", "activation_allowed",
)  # fmt: skip
BUNDLE_MEMBERS: Final = (
    "name", "version", "expected_previous", "component_refs", "job_refs", "from", "until",
    "include", "redaction_policy_ref", "recipient_ref", "purpose", "retention_seconds",
    "max_bytes", "include_secret_values", "include_source_payloads",
)  # fmt: skip


def decode_evaluation(plain: object, pointer: str = "/input") -> dict[str, Any]:
    """The closed E201 ``CompatibilityEvaluationDraft`` at ``pointer`` as a plain copy (400)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, EVALUATION_MEMBERS)
    draft = _named(reader, got, pointer)
    for name in ("component_versions", "reader_version_refs", "schema_versions",
                 "positive_case_refs", "negative_case_refs"):  # fmt: skip
        draft[name] = _refs(reader, got, name, pointer)
    writer = got.get("writer_version_ref")
    draft["writer_version_ref"] = _ref(reader, writer, f"{pointer}/writer_version_ref").wire()
    draft["format_features"] = _texts(reader, got, "format_features", pointer)
    draft["workload_ids"] = _texts(reader, got, "workload_ids", pointer)
    draft["max_elapsed_ms"] = _positive(
        reader, got.get("max_elapsed_ms"), f"{pointer}/max_elapsed_ms"
    )
    _const(reader, got, "activation_allowed", pointer)
    draft["activation_allowed"] = False
    reader.done("compatibility_evaluation_shape")
    return {name: draft[name] for name in EVALUATION_MEMBERS}


def decode_bundle(plain: object, pointer: str = "/input") -> dict[str, Any]:
    """The closed E201 ``DiagnosticBundleDraft`` at ``pointer`` as a plain copy (400)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, BUNDLE_MEMBERS)
    draft = _named(reader, got, pointer)
    draft["component_refs"] = _refs(reader, got, "component_refs", pointer)
    draft["job_refs"] = _refs(reader, got, "job_refs", pointer)
    for name in ("from", "until"):
        value = got.get(name)
        try:
            parse_instant(value)
        except RecordError:
            reader.fail(f"{pointer}/{name}", "format")
        draft[name] = value
    include = _texts(reader, got, "include", pointer)
    for index, item in enumerate(include):
        if item not in BUNDLE_INCLUDES:
            reader.fail(f"{pointer}/include/{index}", "enum")
    draft["include"] = include
    for name in ("redaction_policy_ref", "recipient_ref"):
        draft[name] = _ref(reader, got.get(name), f"{pointer}/{name}").wire()
    draft["purpose"] = reader.text(got.get("purpose"), f"{pointer}/purpose", 4096)
    _nul(reader, draft["purpose"], f"{pointer}/purpose")
    draft["retention_seconds"] = _positive(reader, got.get("retention_seconds"),
                                           f"{pointer}/retention_seconds")  # fmt: skip
    draft["max_bytes"] = _positive(reader, got.get("max_bytes"), f"{pointer}/max_bytes")
    for name in ("include_secret_values", "include_source_payloads"):
        _const(reader, got, name, pointer)
        draft[name] = False
    reader.done("diagnostic_bundle_shape")
    return {name: draft[name] for name in BUNDLE_MEMBERS}


def _ref_of(wire: Mapping[str, Any]) -> Ref:
    return Ref(
        wire["schema_uri"], wire["kind"], wire["id"], wire.get("version"), wire.get("digest")
    )


class QualificationOwner:
    """The owner of the ARCH-C17/C18 handlers and reads (module docstring)."""

    def __init__(
        self,
        catalog: Catalog,
        *,
        cases: CaseResults | None = None,
        sources: OperationalSources | None = None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.catalog = catalog
        self.cases = cases
        self.sources = sources
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self._lock = threading.Lock()
        self._records: list[Recorded] = []

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        evaluate: CommandHandler = self.evaluate
        bundle: CommandHandler = self.bundle
        registry = registry.with_handler("arch_c17_4", evaluate, purpose=QUALIFICATION_PURPOSE)
        return registry.with_handler("arch_c18_6", bundle, purpose=QUALIFICATION_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return None  # both are collection commands: their admission has no resource head

    # --- commands -----------------------------------------------------------------------------

    def _tenants(self, realm: str, tenant: str) -> list[Recorded]:
        return [r for r in self._records if (r.realm, r.tenant_id) == (realm, tenant)]

    def _mine(
        self, realm: str, tenant: str, principal: str, kind: str | None = None
    ) -> list[Recorded]:
        """The records of one author's namespace (module docstring)."""
        return [
            r
            for r in self._tenants(realm, tenant)
            if r.author_id == principal and (kind is None or r.kind == kind)
        ]

    def _record(self, invocation: Invocation, kind: str, draft: dict[str, Any]) -> OwnerResult:
        tenant = invocation.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        expected = draft["expected_previous"]
        with self._lock:
            mine = self._mine(invocation.realm, tenant, invocation.principal_id)
            if len(mine) >= RECORDS_PER_AUTHOR:
                raise CommandRefusal("capacity", 429, "qualification_records_full")
            versions = [r for r in mine if (r.kind, r.name) == (kind, draft["name"])]
            head = versions[-1] if versions else None
            if (None if head is None else head.ref().wire()) != expected:
                raise CommandRefusal("conflict", 409, "head_changed")
            if any(r.version == draft["version"] for r in versions):
                raise CommandRefusal("conflict", 409, "version_exists")
            record_id = head.record_id if head is not None else new_identifier(kind.lower())
            recorded = Recorded(
                record_id, kind, draft["name"], draft["version"], tenant, invocation.realm,
                invocation.principal_id, draft, invocation.now, invocation.command_id,
                None if head is None else head.ref(),
            )  # fmt: skip
            self._records.append(recorded)
        ref = recorded.ref()
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "recorded draft version", None),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def evaluate(self, invocation: Invocation) -> OwnerResult:
        """``arch_c17_4``: record one evaluation plan version (module docstring)."""
        return self._record(invocation, EVALUATION_KIND, decode_evaluation(invocation.input))

    def bundle(self, invocation: Invocation) -> OwnerResult:
        """``arch_c18_6``: record one diagnostic-bundle request version (module docstring)."""
        draft = decode_bundle(invocation.input)
        if not parse_instant(draft["from"]) < parse_instant(draft["until"]):
            raise CommandRefusal("invalid_semantics", 422, "window_order")
        if draft["retention_seconds"] > DIAGNOSTIC_RETENTION_MAX:
            raise CommandRefusal("invalid_semantics", 422, "retention_exceeds_maximum")
        return self._record(invocation, BUNDLE_KIND, draft)

    # --- compatibility reads ------------------------------------------------------------------

    def _heads(self, grant: GrantScope) -> list[Recorded]:
        tenant = grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        with self._lock:
            mine = self._mine(grant.realm, tenant, grant.principal_id, EVALUATION_KIND)
        heads: dict[str, Recorded] = {}
        for record in mine:
            heads[record.record_id] = record
        return sorted(heads.values(), key=lambda r: r.record_id)

    def _versions(self, grant: GrantScope, identifier: str) -> list[Recorded]:
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        tenant = grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        with self._lock:
            mine = self._mine(grant.realm, tenant, grant.principal_id, EVALUATION_KIND)
        found = [r for r in mine if r.record_id == identifier]
        if not found:
            raise CommandRefusal("absent", 404, "evaluation_absent")
        return found

    def _case(self, grant: GrantScope, wire: Mapping[str, Any]) -> dict[str, Any]:
        ref = _ref_of(wire)
        if self.cases is None:
            return {"case_ref": dict(wire), "state": "unexecuted", "evidence_refs": []}
        try:
            answer = self.cases.result(grant, ref)
        except Exception:
            answer = ("unknown", ())
        if answer is None:
            return {"case_ref": dict(wire), "state": "unexecuted", "evidence_refs": []}
        state, evidence = answer if type(answer) is tuple and len(answer) == 2 else ("unknown", ())
        if (
            state not in CASE_STATES
            or type(evidence) is not tuple
            or not all(type(r) is Ref for r in evidence)
        ):
            state, evidence = "unknown", ()
        return {
            "case_ref": dict(wire),
            "state": state,
            "evidence_refs": [r.wire() for r in evidence],
        }

    def inspection(
        self, grant: GrantScope, record: Recorded, operation: dict[str, Any]
    ) -> dict[str, Any]:
        draft = record.draft
        cases = [self._case(grant, w) for w in (*draft["positive_case_refs"],
                                                 *draft["negative_case_refs"])]  # fmt: skip
        eligible = bool(cases) and all(c["state"] == "pass" for c in cases)
        features = list(draft["format_features"])
        return {
            "plan": dict(draft),
            "cases": cases,
            "eligible_features": features if eligible else [],
            "ineligible_features": [] if eligible else features,
            "operation": operation,
        }

    def list_evaluations(
        self, grant: GrantScope, query: Mapping[str, str], receipt: Receipt
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        heads = [h for h in self._heads(grant) if only is None or h.record_id == only]
        if cursor is not None:
            heads = [h for h in heads if h.record_id > cursor]
        shown, more = heads[:limit], len(heads) > limit
        items, omissions = [], []
        for head in shown:
            operation = receipt(head.command_id)
            if operation is None:
                omissions.append("receipt_unavailable")
                continue
            items.append(self.inspection(grant, head, operation))
        next_cursor = shown[-1].record_id if more and shown else None
        return page(items, next_cursor, sorted(set(omissions)), grant, "CompatibilityPage")

    def read_evaluation(
        self, grant: GrantScope, identifier: str, query: Mapping[str, str], receipt: Receipt,
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        head = self._versions(grant, identifier)[-1]
        operation = receipt(head.command_id)
        if operation is None:
            raise CommandRefusal("absent", 404, "receipt_unavailable")
        document = self.inspection(grant, head, operation)
        state = {
            "ref": head.ref().wire(),
            "etag": f'"{head.digest}"',
            "lifecycle": "recorded",
            "observed_at": wire_time(now),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": [],
            "actions": [action(self.catalog, grant, "arch_c17_4", None, OWNER_ROLE)],
            "links": [],
        }
        return {"state": state, "document": document}

    def evaluation_history(
        self, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        entries: list[dict[str, Any]] = [
            {
                "sequence": index,
                "at": wire_time(record.recorded_at),
                "actor_display": actor_display(record.author_id, grant, self.pseudonyms),
                "action": "recorded",
                "before_ref": None if record.previous is None else record.previous.wire(),
                "after_ref": record.ref().wire(),
                "operation_id": "arch_c17_4",
                "evidence_refs": [],
                "outstanding_obligation_refs": [],
            }
            for index, record in enumerate(self._versions(grant, identifier), start=1)
        ]
        return history_page(entries, cursor, limit, only, grant, "CompatibilityHistory")

    # --- operational reads --------------------------------------------------------------------

    def _sources(self) -> OperationalSources:
        if self.sources is None:
            raise CommandRefusal("dependency_unavailable", 503, "operational_sources_unavailable")
        return self.sources

    def _metric_records(self, grant: GrantScope) -> list[MetricRecord]:
        records = _ask(self._sources().metrics, grant)
        if type(records) is not tuple or not all(
            type(r) is MetricRecord
            and type(r.metric_id) is str
            and isinstance(r.observation, Mapping)
            and _aware(r.observed_at)
            for r in records
        ):
            raise CommandRefusal("current_authority_unknown", 503, "metric_records")
        return sorted(records, key=lambda r: r.metric_id)

    def metrics(self, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        records = [r for r in self._metric_records(grant) if only is None or r.metric_id == only]
        if cursor is not None:
            records = [r for r in records if r.metric_id > cursor]
        shown, more = records[:limit], len(records) > limit
        items = [metric_observation(dict(r.observation), "metric_document") for r in shown]
        next_cursor = shown[-1].metric_id if more and shown else None
        return page(items, next_cursor, [], grant, "MetricPage")

    def metric(
        self, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        found = [r for r in self._metric_records(grant) if r.metric_id == identifier]
        if not found:
            raise CommandRefusal("absent", 404, "metric_absent")
        record = found[0]
        document = metric_observation(dict(record.observation), "metric_document")
        state = {
            "ref": Ref(E201, "MetricObservation", record.metric_id).wire(),
            "etag": f'"{digest_of(document)}"',
            "lifecycle": document["status"],
            "observed_at": wire_time(record.observed_at),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": [],
            "actions": [],
            "links": [],
        }
        return {"state": state, "document": document}

    def metric_history(
        self, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        if not any(r.metric_id == identifier for r in self._metric_records(grant)):
            raise CommandRefusal("absent", 404, "metric_absent")
        events = _ask(self._sources().metric_history, grant, identifier)
        if type(events) is not tuple or not all(
            type(e) is MetricEvent
            and _aware(e.at)
            and type(e.actor_id) is str
            and type(e.action) is str
            and type(e.evidence_refs) is tuple
            and all(type(r) is Ref for r in e.evidence_refs)
            for e in events
        ):
            raise CommandRefusal("current_authority_unknown", 503, "metric_history")
        entries: list[dict[str, Any]] = [
            {
                "sequence": index,
                "at": wire_time(event.at),
                "actor_display": actor_display(event.actor_id, grant, self.pseudonyms),
                "action": event.action,
                "before_ref": None,
                "after_ref": None,
                "operation_id": "arch_c18_3",
                "evidence_refs": [r.wire() for r in event.evidence_refs],
                "outstanding_obligation_refs": [],
            }
            for index, event in enumerate(events, start=1)
        ]
        return history_page(entries, cursor, limit, only, grant, "MetricHistory")

    def _listed(
        self, grant: GrantScope, query: Mapping[str, str], answer: object, members: frozenset[str],
        guard: str, kind: str, project: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> dict[str, Any]:  # fmt: skip
        cursor, limit, _ = query_parameters(query)
        if type(answer) is not tuple or not all(
            type(item) is dict and set(item) == members for item in answer
        ):
            raise CommandRefusal("current_authority_unknown", 503, guard)
        start = 0
        if cursor is not None:
            if not cursor.isdecimal() or int(cursor) > len(answer):
                raise CommandRefusal("invalid_request", 400, "cursor_parameter")
            start = int(cursor)
        shown = answer[start : start + limit]
        more = start + limit < len(answer)
        items = [project(dict(item)) for item in shown]
        return page(items, str(start + limit) if more else None, [], grant, kind)

    def costs(self, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        answer = _ask(self._sources().costs, grant)
        return self._listed(grant, query, answer, _COST_MEMBERS, "cost_readout", "CostPage",
                            lambda item: item)  # fmt: skip

    def audit(self, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        answer = _ask(self._sources().audit, grant)

        def pseudonymize(item: dict[str, Any]) -> dict[str, Any]:
            if type(item["actor_id"]) is not str or type(item["redaction_codes"]) is not list:
                raise CommandRefusal("current_authority_unknown", 503, "audit_entry")
            item["actor_id"] = actor_display(item["actor_id"], grant, self.pseudonyms)
            item["redaction_codes"] = sorted({*item["redaction_codes"], "actor_pseudonymized"})
            return item

        return self._listed(grant, query, answer, _AUDIT_MEMBERS, "audit_entry", "AuditPage",
                            pseudonymize)  # fmt: skip


def read_qualification(
    service: CommandService,
    owner: QualificationOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one ARCH-C17/C18 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, QUALIFICATION_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "qualification_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> dict[str, Any] | None:
        # Only the caller's own retained receipt, as the receipt read itself answers it.
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        wired: dict[str, Any] = entry.operation.wire()
        return wired

    if operation_id == "arch_c17_1":
        return owner.list_evaluations(grant, query, receipt)
    if operation_id == "arch_c17_2":
        return owner.read_evaluation(grant, identifier, query, receipt, now)
    if operation_id == "arch_c17_3":
        return owner.evaluation_history(grant, identifier, query)
    if operation_id == "arch_c18_1":
        return owner.metrics(grant, query)
    if operation_id == "arch_c18_2":
        return owner.metric(grant, identifier, query)
    if operation_id == "arch_c18_3":
        return owner.metric_history(grant, identifier, query)
    if operation_id == "arch_c18_4":
        return owner.costs(grant, query)
    return owner.audit(grant, query)


__all__ = [
    "BUNDLE_KIND",
    "COMMANDS",
    "DIAGNOSTIC_RETENTION_MAX",
    "EVALUATION_KIND",
    "QUALIFICATION_PURPOSE",
    "READS",
    "CaseResults",
    "MetricEvent",
    "MetricRecord",
    "OperationalSources",
    "QualificationOwner",
    "Recorded",
    "decode_bundle",
    "decode_evaluation",
    "read_qualification",
]
