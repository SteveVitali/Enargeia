"""Recovery rehearsal proposals: the closed E201 ``RecoveryRehearsalDraft`` and its book.

``decode_rehearsal`` accepts exactly the E201 ``RecoveryRehearsalDraft`` (with its embedded
``RecoveryPlanDraft``): every member required, no other member, the declared bounds, constants,
enums and patterns, every field error reported at once (400). ``RehearsalBook`` appends immutable
versions per tenant, realm and rehearsal name: a new name needs ``expected_previous: null``, a new
version names the current head exactly (409 otherwise), and a stored version never changes. The
book also keeps each rehearsal's validation readouts and the command IDs whose receipts it cites.

The book is process-local, like the command ledger: a durable recovery-proposal store is owed
(D-OPS01-7); nothing here is a restore, a candidate or a cutover.
"""

from __future__ import annotations

import copy
import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Any, Final

from engine.codec import encode

from ..commands import CommandRefusal, FieldReader, Ref
from .control_state import ControlOutcome, PlanBinding, RecoveryCheck

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
REHEARSAL_KIND: Final = "RecoveryRehearsalDraft"
INJECTIONS: Final = (
    "missing_manifest",
    "stale_witness",
    "denied_source",
    "missing_original_frontier",
    "lost_effect",
    "missing_part",
    "mismatched_digest",
    "expired_credentials",
)
LIST_MAX: Final = 1000
_DIGEST = re.compile(r"[a-f0-9]{64}")
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")
_PLAN: Final = (
    "name",
    "version",
    "expected_previous",
    "deployment_id",
    "backup_ref",
    "backup_digest",
    "backup_point",
    "expected_schema_digest",
    "expected_release_digest",
    "old_incarnation",
    "new_incarnation",
    "scope_refs",
    "network_isolation",
    "witness_endpoint_ref",
    "original_frontier_ref",
    "required_controls",
    "retention_disposition_ref",
    "negative_canary_refs",
    "positive_canary_refs",
    "max_elapsed_ms",
)
_REHEARSAL: Final = (
    "name",
    "version",
    "expected_previous",
    "plan",
    "rehearsal_only",
    "isolated_target_ref",
    "failure_injections",
    "observe_metrics",
)


def _real_time(value: str) -> bool:
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _optional_ref(reader: FieldReader, value: object, pointer: str) -> Ref | None:
    return None if value is None else reader.ref(value, pointer)


def _plan(reader: FieldReader, value: object, pointer: str) -> PlanBinding:
    got = reader.members(value, pointer, _PLAN)
    for name in ("name", "version", "deployment_id", "old_incarnation", "new_incarnation"):
        reader.text(got.get(name), f"{pointer}/{name}")
    _optional_ref(reader, got.get("expected_previous"), f"{pointer}/expected_previous")
    for name in (
        "backup_ref",
        "witness_endpoint_ref",
        "original_frontier_ref",
        "retention_disposition_ref",
    ):
        reader.ref(got.get(name), f"{pointer}/{name}")
    for name in ("backup_digest", "expected_schema_digest", "expected_release_digest"):
        digest = got.get(name)
        if type(digest) is not str or not _DIGEST.fullmatch(digest):
            reader.fail(f"{pointer}/{name}", "pattern")
    point = got.get("backup_point")
    if type(point) is not str or not _TIME.fullmatch(point) or not _real_time(point):
        reader.fail(f"{pointer}/backup_point", "format")
    if got.get("network_isolation") is not True:
        reader.fail(f"{pointer}/network_isolation", "const")
    elapsed = got.get("max_elapsed_ms")
    if type(elapsed) is not int or elapsed < 1:
        reader.fail(f"{pointer}/max_elapsed_ms", "minimum")
    scopes = reader.refs(got.get("scope_refs"), f"{pointer}/scope_refs")
    for name in ("scope_refs", "negative_canary_refs", "positive_canary_refs"):
        if name != "scope_refs":
            reader.refs(got.get(name), f"{pointer}/{name}")
        if len(reader.items(got.get(name), f"{pointer}/{name}")) > LIST_MAX:
            reader.fail(f"{pointer}/{name}", "max_items")
    controls = reader.items(got.get("required_controls"), f"{pointer}/required_controls", LIST_MAX)
    for index, item in enumerate(controls):
        reader.text(item, f"{pointer}/required_controls/{index}")
    return PlanBinding(
        str(got.get("deployment_id", "")),
        str(got.get("old_incarnation", "")),
        str(got.get("new_incarnation", "")),
        tuple(ref.id for ref in scopes),
    )


@dataclass(frozen=True, slots=True)
class Rehearsal:
    """One decoded rehearsal draft: its plain body, identity and controller-checked plan."""

    name: str
    version: str
    expected_previous: Ref | None
    plan: PlanBinding
    body: dict[str, Any] = field(repr=False)


def decode_rehearsal(plain: object, pointer: str = "/input") -> Rehearsal:
    """The E201 ``RecoveryRehearsalDraft`` at ``pointer`` (400 with every field error)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, _REHEARSAL)
    name = reader.text(got.get("name"), f"{pointer}/name")
    version = reader.text(got.get("version"), f"{pointer}/version")
    previous = _optional_ref(reader, got.get("expected_previous"), f"{pointer}/expected_previous")
    plan = _plan(reader, got.get("plan"), f"{pointer}/plan")
    if got.get("rehearsal_only") is not True:
        reader.fail(f"{pointer}/rehearsal_only", "const")
    reader.ref(got.get("isolated_target_ref"), f"{pointer}/isolated_target_ref")
    injections = reader.items(
        got.get("failure_injections"), f"{pointer}/failure_injections", LIST_MAX
    )
    for index, item in enumerate(injections):
        if item not in INJECTIONS:
            reader.fail(f"{pointer}/failure_injections/{index}", "enum")
    metrics = reader.items(got.get("observe_metrics"), f"{pointer}/observe_metrics", LIST_MAX)
    for index, item in enumerate(metrics):
        reader.text(item, f"{pointer}/observe_metrics/{index}")
    reader.done("rehearsal_shape")
    assert type(plain) is dict
    return Rehearsal(name, version, previous, plan, copy.deepcopy(plain))


@dataclass(frozen=True, slots=True)
class RecoveryPlan:
    """One decoded E201 ``RecoveryPlanDraft``: its plain body, identity and controller plan."""

    name: str
    version: str
    expected_previous: Ref | None
    plan: PlanBinding
    body: dict[str, Any] = field(repr=False)


def decode_recovery_plan(plain: object, pointer: str = "/input") -> RecoveryPlan:
    """The E201 ``RecoveryPlanDraft`` at ``pointer`` (400 with every field error); the one
    decoder of the plan, shared by rehearsals and recovery-plan authoring."""
    reader = FieldReader()
    binding = _plan(reader, plain, pointer)
    reader.done("recovery_plan_shape")
    if type(plain) is not dict:  # unreachable: the reader refuses any other shape
        raise CommandRefusal("invalid_request", 400, "recovery_plan_shape")
    previous = _optional_ref(FieldReader(), plain["expected_previous"], "")
    return RecoveryPlan(
        str(plain["name"]), str(plain["version"]), previous, binding, copy.deepcopy(plain)
    )


@dataclass(frozen=True, slots=True)
class Validation:
    """One validation readout of a rehearsal version."""

    sequence: int
    rehearsal_ref: Ref
    check: RecoveryCheck
    at: datetime
    actor_id: str
    command_id: str

    @property
    def ref(self) -> Ref:
        body: Any = {
            "rehearsal": self.rehearsal_ref.wire(),
            "sequence": self.sequence,
            "mode": self.check.mode,
            "reasons": list(self.check.reasons),
            "fence_nonce": self.check.fence_nonce,
        }
        digest = hashlib.sha256(encode(body)).hexdigest()
        return Ref(
            E201,
            "RecoveryValidation",
            f"{self.rehearsal_ref.id}/v{self.sequence}",
            str(self.sequence),
            digest,
        )


@dataclass(frozen=True, slots=True)
class Readmission:
    """One RB7 reset-and-readmission run of a rehearsal under its ``reset_only`` decision."""

    sequence: int
    rehearsal_ref: Ref
    validation_ref: Ref
    outcome: ControlOutcome
    at: datetime
    actor_id: str
    command_id: str

    @property
    def ref(self) -> Ref:
        body: Any = {
            "rehearsal": self.rehearsal_ref.wire(),
            "validation": self.validation_ref.wire(),
            "sequence": self.sequence,
            "state": self.outcome.state,
            "refusal": self.outcome.refusal,
            "evidence_id": self.outcome.evidence_id,
            "retired": [*self.outcome.retired],
            "admitted": [*self.outcome.admitted],
            "kept": [*self.outcome.kept],
        }
        digest = hashlib.sha256(encode(body)).hexdigest()
        return Ref(
            E201,
            "RecoveryReadmission",
            f"{self.rehearsal_ref.id}/r{self.sequence}",
            str(self.sequence),
            digest,
        )


@dataclass(frozen=True, slots=True)
class Version:
    """One immutable stored rehearsal version."""

    ref: Ref
    rehearsal: Rehearsal
    previous: Ref | None
    created_at: datetime
    author_id: str
    command_id: str


@dataclass
class Record:
    """Everything the book holds for one rehearsal name in one tenant and realm."""

    rehearsal_id: str
    versions: list[Version] = field(default_factory=list)
    validations: list[Validation] = field(default_factory=list)
    readmissions: list[Readmission] = field(default_factory=list)

    @property
    def head(self) -> Version:
        return self.versions[-1]

    @property
    def readmitted(self) -> bool:
        return any(r.outcome.state == "completed" for r in self.readmissions)

    @property
    def etag(self) -> str:
        last = self.validations[-1].ref.digest if self.validations else ""
        run = self.readmissions[-1].ref.digest if self.readmissions else ""
        preimage = f"{self.head.ref.digest}:{last}" + (f":{run}" if run else "")
        return hashlib.sha256(preimage.encode()).hexdigest()[:32]


def rehearsal_id_of(name: str) -> str:
    """A rehearsal's resource ID: one URL path segment for any name."""
    return "rehearsal-" + hashlib.sha256(name.encode()).hexdigest()[:24]


def version_ref(rehearsal_id: str, body: dict[str, Any], version: str) -> Ref:
    return Ref(
        E201, REHEARSAL_KIND, rehearsal_id, version, hashlib.sha256(encode(body)).hexdigest()
    )


class RehearsalBook:
    """The append-only, process-local rehearsal store (module docstring)."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str, str], Record] = {}
        self._lock = Lock()

    def append(
        self,
        tenant_id: str,
        realm: str,
        rehearsal: Rehearsal,
        author_id: str,
        command_id: str,
        now: datetime,
    ) -> Version:
        rehearsal_id = rehearsal_id_of(rehearsal.name)
        with self._lock:
            record = self._records.get((tenant_id, realm, rehearsal_id))
            head = None if record is None else record.head.ref
            if rehearsal.expected_previous != head:
                raise CommandRefusal("conflict", 409, "rehearsal_head_moved")
            if record is not None and any(
                v.ref.version == rehearsal.version for v in record.versions
            ):
                raise CommandRefusal("conflict", 409, "rehearsal_version_exists")
            ref = version_ref(rehearsal_id, rehearsal.body, rehearsal.version)
            version = Version(ref, rehearsal, head, now, author_id, command_id)
            if record is None:
                record = self._records[tenant_id, realm, rehearsal_id] = Record(rehearsal_id)
            record.versions.append(version)
            return version

    def validate(
        self,
        tenant_id: str,
        realm: str,
        rehearsal_id: str,
        target: Ref,
        check: RecoveryCheck,
        actor_id: str,
        command_id: str,
        now: datetime,
    ) -> Validation:
        with self._lock:
            record = self._records.get((tenant_id, realm, rehearsal_id))
            if record is None:
                raise CommandRefusal("absent", 404, "rehearsal_absent")
            if target != record.head.ref:
                raise CommandRefusal("conflict", 409, "rehearsal_head_differs")
            validation = Validation(
                len(record.validations) + 1, target, check, now, actor_id, command_id
            )
            record.validations.append(validation)
            return validation

    def readmit(
        self,
        tenant_id: str,
        realm: str,
        rehearsal_id: str,
        validation: Ref,
        outcome: ControlOutcome,
        actor_id: str,
        command_id: str,
        now: datetime,
    ) -> Readmission:
        with self._lock:
            record = self._records.get((tenant_id, realm, rehearsal_id))
            if record is None:
                raise CommandRefusal("absent", 404, "rehearsal_absent")
            readmission = Readmission(
                len(record.readmissions) + 1,
                record.head.ref,
                validation,
                outcome,
                now,
                actor_id,
                command_id,
            )
            record.readmissions.append(readmission)
            return readmission

    def record(self, tenant_id: str, realm: str, rehearsal_id: str) -> Record | None:
        with self._lock:
            return self._records.get((tenant_id, realm, rehearsal_id))

    def records(self, tenant_id: str, realm: str) -> tuple[Record, ...]:
        with self._lock:
            found = [r for (t, m, _), r in self._records.items() if (t, m) == (tenant_id, realm)]
        return tuple(sorted(found, key=lambda r: r.rehearsal_id))
