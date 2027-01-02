"""Release-owner support shared by the ARCH-C04/C05 route tests and the browser test server: the
purpose's fixture provider and ``MountedReleases``, the owner over generations, candidates and
releases kept in memory. Synthetic fixture state only: nothing here was approved or published."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Generation
from engine.codec import VersionRef
from engine.execution import CurrentContext
from engine.generation_releases import (
    OPERATIONS_MAX,
    Mark,
    Operation,
    Release,
    Request,
    Validation,
    differences,
    manifest_ref,
    mark_of,
    operation_id_of,
    release_ref,
)
from engine.schemas import D201
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import PathParameter, Ref, TargetHead
from engine.workbench.evaluation_design import MilestonePhases
from engine.workbench.generation_releases import (
    COMMANDS,
    READS,
    RELEASES_PURPOSE,
    ReleasesOwner,
)
from engine.workbench.generation_releases.records import COMPARISONS_MAX, Creation
from engine.workbench.jobs import JobStore
from engine.workbench.registration import GrantScope
from engine.workbench.resources import E201

from .canonical_commits import available_witness
from .canonical_projections import generation, operation
from .generation_releases import HOME, example, resealed
from .normalization_routes import MountedReads, NormalizationProvider, ReadConnection
from .normalization_routes import context_body as normalization_context
from .semantic_knowledge import REALM

RELEASES = "/v1/engine/releases"
GENERATIONS = "/v1/engine/generations"
HEADS = "/v1/engine/serving-heads"
PROTOCOL = ("e201_precondition_read", "e201_ops_1", "e201_ops_2")
Doc = Mapping[str, Any]


@dataclass
class ReleasesProvider(NormalizationProvider):
    """The same fixture provider with the grant of the release reads and commands."""

    operations: frozenset[str] = frozenset((*READS, *COMMANDS, *PROTOCOL))
    releases: ReleasesOwner | None = None
    readiness: object | None = None  # who judges a complete claim

    @property
    def complete_readiness(self) -> object | None:
        return self.readiness

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        assert self.releases is not None
        return self.releases.target_head(operation_id, path_parameters, scope)

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> Any:
        assert self.releases is not None
        return self.releases.result_visibility(scope, operation_id, result_refs)

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        assert self.releases is not None
        return self.releases.stored_claim_reliance(operation_id, path_parameters, scope)


@dataclass
class ReleaseRecordsInMemory:
    """What one tenant has. ``refuses``: what the next admission raises. ``withheld``: the releases
    that may not be told now. ``silent``: nobody can say, whatever is asked. ``more``: marks that
    there are beside the ones here, as in a tenant with too many. The rules of an admission and of
    TX-P are ``tests/engine/generation_releases/test_publication_pg.py``."""

    tenant: str
    now: Callable[[], datetime]
    build_scope: str = "A"
    generations: list[Generation] = field(default_factory=list)
    validations: list[Validation] = field(default_factory=list)
    published: list[Release] = field(default_factory=list)
    kept: list[Operation] = field(default_factory=list)
    compared: list[tuple[str, Doc, datetime]] = field(default_factory=list)
    withheld: set[str] = field(default_factory=set)
    silent: bool = False
    refuses: Exception | None = None
    asked: list[Request] = field(default_factory=list)
    created: list[Creation] = field(default_factory=list)
    told_of: list[tuple[str, ...]] = field(default_factory=list)
    read_whole: list[str] = field(default_factory=list)  # the manifests that were read
    more: tuple[Mark, ...] = ()

    def _mine(self, tenant_id: str) -> bool:
        return tenant_id == self.tenant

    def candidates(self, conn: Any, tenant_id: str) -> tuple[Mark, ...]:
        last = {v.generation_ref.id: v.candidate for v in self.validations}
        mine = reversed(last.values()) if self._mine(tenant_id) else ()
        return (*(mark_of(manifest_ref(c), c) for c in mine), *self.more)

    def _marks(self, tenant_id: str) -> list[tuple[Release, Mark]]:
        mine = reversed(self.published) if self._mine(tenant_id) else ()
        return [(r, mark_of(r.ref, r.manifest)) for r in mine]

    def marks(
        self, conn: Any, tenant_id: str, name: str | None, heads: bool
    ) -> tuple[Mark, ...]:  # fmt: skip
        found = [
            m for r, m in self._marks(tenant_id)
            if name in (None, r.release_id) and (r.revision is not None or not heads)
        ]  # fmt: skip
        return (*found, *(self.more if name is None and not heads else ()))

    def head(self, conn: Any, tenant_id: str, home: str) -> Mark | None:
        served = (m for r, m in self._marks(tenant_id) if r.revision is not None)
        return next(served, None)

    def generation(self, conn: Any, tenant_id: str, name: str) -> Generation | None:
        mine = self.generations if self._mine(tenant_id) else []
        return next((g for g in mine if g.generation_id == name), None)

    def validation(self, conn: Any, tenant_id: str, held: Generation) -> Validation | None:
        mine = [v for v in self.validations if v.generation_ref == held.ref]
        return mine[-1] if mine and self._mine(tenant_id) else None

    def validation_of(self, conn: Any, tenant_id: str, name: str) -> Validation | None:
        mine = self.validations if self._mine(tenant_id) else []
        return next((v for v in mine if v.validation_id == name), None)

    def release(self, conn: Any, tenant_id: str, name: str) -> Release | None:
        mine = self.published if self._mine(tenant_id) else []
        self.read_whole.append(name)
        return next((r for r in mine if r.release_id == name), None)

    def operations(self, conn: Any, tenant_id: str) -> tuple[Operation, ...]:
        return tuple(reversed(self.kept))[:OPERATIONS_MAX] if self._mine(tenant_id) else ()

    def operation(self, conn: Any, tenant_id: str, name: str) -> Operation | None:
        mine = self.operations(conn, tenant_id)
        return next((one for one in mine if one.operation_id == name), None)

    def comparisons(
        self, conn: Any, tenant_id: str, release_id: str, with_one_of: Sequence[str]
    ) -> tuple[tuple[str, Doc, datetime], ...]:
        mine = reversed(self.compared) if self._mine(tenant_id) else ()
        return tuple(c for c in mine if c[1]["after_ref"]["id"] == release_id
                     and c[1]["before_ref"]["id"] in with_one_of)[:COMPARISONS_MAX + 1]  # fmt: skip

    def told(
        self, conn: Any, tenant_id: str, home: str, marks: Sequence[Mark]
    ) -> tuple[bool, ...]:
        self.told_of.append(tuple(m.release_id for m in marks))
        if self.silent:
            raise CommitRefusal("serve_use_unknown", "unavailable", "secret")
        return tuple(m.release_id not in self.withheld for m in marks)

    # --- commands -------------------------------------------------------------------------------

    def admit(self, conn: Any, request: Request, context: CurrentContext) -> Operation:
        self.asked.append(request)
        if self.refuses is not None:
            raise self.refuses
        assert context.scope_id == HOME
        name = operation_id_of(context.tenant_id, request.command_id)
        if (held := self.operation(conn, context.tenant_id, name)) is not None:
            return held
        given = request.validation
        plan = {
            "operation_id": name, "action": request.action, "actor_ref": request.actor_ref,
            "generation_ref": request.generation.to_json(), "review": request.review,
            "validation_ref": None if given is None else given.to_json(),
        }  # fmt: skip
        ref = VersionRef("ReleaseOperationPlan", name, "1", "e" * 64)
        place = len(self.kept) + 1
        made = Operation(place, name, "ready", self.now(), plan, ref, None, None, None)
        conn.writes.append(lambda: self.kept.append(made))
        return made

    def create(self, conn: Any, wanted: Creation, context: CurrentContext) -> Any:
        self.created.append(wanted)
        if self.refuses is not None:
            raise self.refuses
        assert context.scope_id == self.build_scope
        return operation("rebuild", "planned", job="ready", name=f"build-{len(self.created)}")

    def compare(
        self, conn: Any, tenant_id: str, home: str, name: str, before: Doc, after: Doc,
        most: int, actor_ref: str,
    ) -> tuple[VersionRef, Doc]:  # fmt: skip
        ref = VersionRef("ReleaseComparison", name, "1", "9" * 64)
        for held, body, _ in self.compared:
            if held == name:
                return ref, body
        found = differences(before, after)
        body = {
            "actor_ref": actor_ref, "before_ref": release_ref(before).to_json(),
            "after_ref": release_ref(after).to_json(), "total": len(found),
            "rows": [{"path": d.path, "before": d.before, "after": d.after} for d in found[:most]],
        }  # fmt: skip
        row = (name, body, self.now())
        conn.writes.append(lambda: self.compared.append(row))
        return ref, body

    # --- what the worker does ---------------------------------------------------------------------

    def build(self, *cuts: tuple[str, int]) -> Generation:
        name, vector = f"generation-{len(self.generations) + 1}", cuts or (("A", 2), ("B", 2))
        made = generation({"key_index": "1" * 64}, vector, name=name, at=self.now())
        self.generations.append(replace(made, digest=f"{len(self.generations) + 1:064x}"))
        return self.generations[-1]

    def finish(self, code: str | None = None) -> Operation:
        """The last operation ends, with what it makes unless it fails with ``code``."""
        last = self.kept[-1]
        outcome: dict[str, Any] = {
            "state": "failed" if code else "completed", "code": code, "validation_ref": None,
            "release_id": None, "ordinal": None, "replayed": False,
        }  # fmt: skip
        if code is None and last.action == "validate":
            outcome["validation_ref"] = self._validate(last).ref.to_json()
        elif code is None:
            outcome["release_id"] = self._publish(last).release_id
        told = VersionRef("ReleaseOperationOutcome", last.operation_id, "1", "f" * 64)
        self.kept[-1] = replace(
            last, job_state="succeeded", outcome=outcome, outcome_ref=told, ended_at=self.now()
        )
        return self.kept[-1]

    def _validate(self, one: Operation) -> Validation:
        held = self.generation(None, self.tenant, one.generation_id)
        assert held is not None
        head = self.head(None, self.tenant, HOME)
        body = example()
        place = len(self.validations) + 1
        body["components"][0]["snapshot_id"] = f"AB2-{held.generation_id}"
        candidate = resealed(
            body, generation_id=held.generation_id, release_id=f"release-{place}",
            expected_prior_release=None if head is None else head.release_id,
        )  # fmt: skip
        artifact = VersionRef("GenerationValidation", one.operation_id, "1", f"{place:064x}")
        self.validations.append(Validation(one.operation_id, {
            "artifact": artifact.to_json(), "generation_ref": held.ref.to_json(),
            "release_candidate": candidate,
        }))  # fmt: skip
        return self.validations[-1]

    def _publish(self, one: Operation) -> Release:
        named = self.validation_of(None, self.tenant, one.plan["validation_ref"]["id"])
        assert named is not None
        revision = 1 + max([r.revision or 0 for r in self.published], default=0)
        self.published = [replace(r, revision=None) for r in self.published]
        candidate, at = named.candidate, self.now()
        self.published.append(Release(
            candidate["release_id"], HOME, len(self.published) + 1, at, at, revision, candidate
        ))  # fmt: skip
        return self.published[-1]


class ReleaseConnection(ReadConnection):
    """What an act wrote is there once it commits. The mounted ``commits`` script the next ones:
    whether the commit is kept, and whether it answers."""

    def __init__(self, mounted: MountedReleases) -> None:
        super().__init__(mounted)
        self.own, self.writes = mounted, list[Callable[[], None]]()

    def execute(self, query: bytes, params: Any = ()) -> Any:
        if b"clock_timestamp" in query:
            return SimpleNamespace(fetchone=lambda: (self.own.records.now(),))
        if query.startswith(b"SET lock_timeout"):
            self.settings.append(query.decode())
            return None
        if b"policy_epoch" in query:
            return SimpleNamespace(fetchall=lambda: [] if self.own.no_scope else [(3,)])
        return super().execute(query, params)

    def commit(self) -> None:
        self.ended.append("commit")
        if not self.writes:
            return
        kept, answers = self.own.commits.pop(0) if self.own.commits else (True, True)
        for write in self.writes if kept else []:
            write()
        self.writes = []
        if not answers:
            raise psycopg.OperationalError("the connection is lost")

    def rollback(self) -> None:
        super().rollback()
        self.writes = []


@dataclass
class MountedReleases(MountedReads):
    """``designs``: the recorded protocols of the milestone guard; an ordinary publication reads
    none, so the default has none to give."""

    tenant: str = ""
    clock: Callable[[], datetime] | None = None
    designs: Any = None
    commits: list[tuple[bool, bool]] = field(default_factory=list)
    no_scope: bool = False

    def __post_init__(self) -> None:
        assert self.clock is not None
        self.records = ReleaseRecordsInMemory(self.tenant, self.clock)
        store = JobStore(self.connect, available_witness, lambda grant: frozenset({"A", HOME}))
        self.owner = ReleasesOwner(
            store, self.records, {self.tenant: HOME}, catalog(),
            MilestonePhases(self.designs, catalog()),
        )  # fmt: skip

    def open(self) -> ReadConnection:
        return ReleaseConnection(self)


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    body = normalization_context(tenant_id, **guard)
    body["reason"] = "Isolated synthetic release fixture; no live authority"
    body["guard"]["scope"]["purpose"] = RELEASES_PURPOSE
    return body


def command_target(operation: str, name: str | None, tenant_id: str | None) -> dict[str, Any]:
    parameters = [] if name is None else [{"name": "id", "value": name}]
    return {"operation_id": operation, "path_parameters": parameters, "realm": REALM,
            "tenant_id": tenant_id, "purpose": RELEASES_PURPOSE}  # fmt: skip


def approval(manifest: Doc, **changes: Any) -> dict[str, Any]:
    """An E201 ``ReviewInput`` that approves exactly ``manifest``."""

    def ref(kind: str, name: str) -> dict[str, Any]:
        return {"schema_uri": E201, "kind": kind, "id": name}

    own = manifest_ref(manifest)
    return {
        "candidate_ref": Ref(D201.uri, own.kind, own.id, own.version, own.digest).wire(),
        "decision": "approve", "rubric_ref": ref("Rubric", "release-rubric"),
        "readout_refs": [ref("Readout", "release-readout")],
        "impact_ref": ref("ImpactPreview", "release-impact"),
        "remaining_obligation_refs": [ref("Obligation", "human-acceptance")],
    } | changes  # fmt: skip


__all__ = [
    "GENERATIONS",
    "HEADS",
    "RELEASES",
    "MountedReleases",
    "ReleaseRecordsInMemory",
    "ReleasesProvider",
    "approval",
    "command_target",
    "context_body",
]
