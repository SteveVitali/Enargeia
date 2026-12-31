"""What the kernel asks and does not own.

``NativeRecords`` and ``Jobs`` are landed (``owners``). The rest has no landed owner (D-RES01B-1,
D-RES01B-2): ``UNCONNECTED`` answers "unknown" to every question, so the shipped runtime runs
nothing. A port reads on ``conn`` in the caller's transaction, holds what it read against change
until that transaction ends, and never waits for a control scope row on another connection or for
a lock whose holder waits for one (ADR-268 §1).

Every answer is copied and checked by exact type before it is read: one that is malformed, cyclic,
too large or a subclass says as little as ``None``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Final, Protocol

from engine.execution import CurrentContext
from engine.interpreter import RuleSource
from engine.native_acceptance import BatchInspection
from engine.native_handles import HandleView

from .records import (
    Authority,
    Connection,
    Doc,
    EmissionWords,
    JobHeld,
    KeptRun,
    ListedRun,
    Mode,
    RecordedRun,
)


class NativeRecords(Protocol):
    """The accepted native records of one tenant (``None``: it has no such record)."""

    def batch(self, conn: Connection, tenant_id: str, batch_id: str) -> BatchInspection | None: ...

    def handle(self, conn: Connection, tenant_id: str, record_id: str) -> HandleView | None: ...

    def binding(
        self, conn: Connection, source_record_id: str, observation_id: str
    ) -> Mapping[str, Any] | None:
        """The registered C202 ``NativeSubjectBinding`` of the observation to that record."""
        ...

    def corrections(
        self, conn: Connection, tenant_id: str, observation_ids: Sequence[str]
    ) -> Sequence[tuple[str, str]] | None:
        """Every accepted observation of the tenant that corrects one of these, directly or
        through another correction, as ``(correction, corrected)``; none is an empty answer."""
        ...

    def coherent(self, conn: Connection, vector: Sequence[tuple[str, int]]) -> bool:
        """Whether the knowledge vector is retained and closed under its cuts' frontiers."""
        ...


class Jobs(Protocol):
    def scope_of(
        self, conn: Connection, job_id: str, scope_ids: Sequence[str], tenant_id: str
    ) -> str | None:
        """Which of these scopes the tenant's job runs in, read without a lock (``None``: it has no
        such job there). It only names the scope ``held`` is asked in; it authorizes nothing."""
        ...

    def held(self, conn: Connection, job_id: str, fence: int, context: CurrentContext) -> JobHeld:
        """The job, after the execution kernel granted it effect authority now; it raises
        ``ExecutionRefusal`` otherwise."""
        ...


class ExecutionRules(RuleSource, Protocol):
    def rule(self, ref: Doc, kind: str, pointer: str) -> Doc:
        """The decoded ``SemanticRule`` body ``ref`` names, current now and of body ``kind``."""
        ...


class Runs(Protocol):
    """The durable record of run effects, one per tenant and effect key."""

    def recorded(self, conn: Connection, tenant_id: str, effect_key: str) -> RecordedRun | None:
        """The effect's record (``None``: it never ran)."""
        ...

    def record(self, conn: Connection, tenant_id: str, run: RecordedRun, request: Doc) -> None:
        """Record the completed run in the caller's transaction; a key another transaction
        recorded raises."""
        ...

    def served(self, conn: Connection, tenant_id: str, request: Doc) -> None:
        """Keep, in the caller's transaction, that the recorded run of ``request``'s effect was
        served under the use ``request`` states."""
        ...


class RunRecords(Protocol):
    """The durable store behind ``Runs``, for both ways a run is asked for, and what a list, an
    inspection and a history read of it (D-RES01B-1: no landed table; the owner is DATA08 with the
    storage owner). Its records are one tenant's, and nothing in one changes but its authorities,
    which are only added to. A tenant has at most one record per mode and effect key and at most
    one fingerprint per run ID, whoever writes at the same time."""

    def effect(
        self, conn: Connection, tenant_id: str, mode: Mode, effect_key: str
    ) -> RecordedRun | None: ...

    def keep(self, conn: Connection, tenant_id: str, kept: KeptRun) -> None:
        """Keep the record in the caller's transaction; one that breaks a rule above raises."""
        ...

    def authorize(
        self, conn: Connection, tenant_id: str, mode: Mode, effect_key: str, authority: Authority
    ) -> None:
        """Add ``authority`` after the record's others in the caller's transaction; a record that
        is not there raises."""
        ...

    def run(self, conn: Connection, tenant_id: str, run_id: str) -> Sequence[KeptRun] | None:
        """Every record of the run in the order they were kept (none: empty)."""
        ...

    def listed(self, conn: Connection, tenant_id: str) -> Iterable[ListedRun] | None:
        """Every run of the tenant once, the latest first; read only as far as it is asked."""
        ...


class ExecutionFacts(Protocol):
    """What the records do not state. ``None``: unknown."""

    def knowledge_head(
        self, conn: Connection, tenant_id: str, name: str
    ) -> Sequence[tuple[str, int]] | None:
        """The knowledge vector the named head stands for."""
        ...

    def streams(self, realm: str, tenant_id: str, profile_ref: Doc) -> frozenset[Any] | None:
        """The ``(id, version)`` of every native stream the source profile was written for."""
        ...

    def placed(self, realm: str, tenant_id: str, observation: Doc) -> Doc | None:
        """The C202 ``Scope`` this one observation falls in, as recorded: its source contract,
        representation and jurisdictions, its family, classes and population. Facts, never a
        copy of the scope an activation was approved for."""
        ...

    def key_authority(
        self, realm: str, tenant_id: str, observation: Doc, selector: str
    ) -> tuple[str, str] | None:
        """The namespace and issuer the source documents for the key in ``selector``."""
        ...

    def words(self, realm: str, tenant_id: str, rule_ref: Doc) -> EmissionWords | None: ...

    def locator(
        self, conn: Connection, tenant_id: str, observation_id: str, batch_id: str, selector: str
    ) -> Doc | None:
        """The registered D202 ``EvidenceLocator`` of one cell of an accepted observation."""
        ...

    def lineage(self, conn: Connection, tenant_id: str, run_id: str, edges: Doc) -> Doc | None:
        """The ``VersionRef`` of the dependency manifest staged for exactly these inputs."""
        ...


class _Unconnected:
    def recorded(self, conn: Connection, tenant_id: str, effect_key: str) -> RecordedRun | None:
        raise ConnectionError("no run effect store is connected")

    def record(self, conn: Connection, tenant_id: str, run: RecordedRun, request: Doc) -> None:
        raise ConnectionError("no run effect store is connected")

    def served(self, conn: Connection, tenant_id: str, request: Doc) -> None:
        raise ConnectionError("no run effect store is connected")

    def effect(
        self, conn: Connection, tenant_id: str, mode: Mode, effect_key: str
    ) -> RecordedRun | None:
        raise ConnectionError("no run effect store is connected")

    def authorize(
        self, conn: Connection, tenant_id: str, mode: Mode, effect_key: str, authority: Authority
    ) -> None:
        raise ConnectionError("no run effect store is connected")

    def keep(self, conn: Connection, tenant_id: str, kept: KeptRun) -> None:
        raise ConnectionError("no run effect store is connected")

    def run(self, conn: Connection, tenant_id: str, run_id: str) -> Sequence[KeptRun] | None:
        return None

    def listed(self, conn: Connection, tenant_id: str) -> Iterable[ListedRun] | None:
        return None

    def knowledge_head(
        self, conn: Connection, tenant_id: str, name: str
    ) -> Sequence[tuple[str, int]] | None:
        return None

    def streams(self, realm: str, tenant_id: str, profile_ref: Doc) -> frozenset[Any] | None:
        return None

    def placed(self, realm: str, tenant_id: str, observation: Doc) -> Doc | None:
        return None

    def key_authority(
        self, realm: str, tenant_id: str, observation: Doc, selector: str
    ) -> tuple[str, str] | None:
        return None

    def words(self, realm: str, tenant_id: str, rule_ref: Doc) -> EmissionWords | None:
        return None

    def locator(
        self, conn: Connection, tenant_id: str, observation_id: str, batch_id: str, selector: str
    ) -> Doc | None:
        return None

    def lineage(self, conn: Connection, tenant_id: str, run_id: str, edges: Doc) -> Doc | None:
        return None


UNCONNECTED: Final = _Unconnected()
