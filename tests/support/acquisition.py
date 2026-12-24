"""Shared builders of the acquisition tests: a qualified stream over fixture routes, the scripted
exchange and range file the collector reads through, the page reader and the origin budget.

Everything here is an engineered stand-in: the resolver, dialer and TLS wrapper are SEC01's test
doubles, the exchange is a script (no HTTP framing, no socket I/O beyond a socketpair), the page
reader decodes a fixture JSON page shape, and the origin budget is a counter. No source is
contacted and nothing here is source, runtime, human or production evidence.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.acquisition import (
    AcquisitionRuns,
    Collector,
    PageReading,
    RefreshSchedules,
    ResponseStart,
    ScheduleInput,
)
from engine.egress import AdmittedLimits, Connection, ParameterType, PathTemplate, PlannedRequest
from engine.native_contracts import STREAM_KIND, STREAM_SCHEMA, AdmittedRoute, ContractVersion

from .egress import SocketpairDialer, StubResolver, TlsSpy
from .native_contracts import (
    HOST,
    ORIGIN_POLICY,
    REALM,
    TENANT,
    ContractWorld,
    FixtureRoutes,
    contract_world,
    e201,
    wire_time,
)
from .source_catalog import BUDGET_ROOT, CatalogProvider

Doc = dict[str, Any]
PUBLIC_ADDRESS = "93.184.216.34"
PAGE = PathTemplate("page", "/api/permits", ("offset",), {"offset": ParameterType("integer", 9)})
FEED = PathTemplate(
    "feed", "/api/feed", ("cursor",), {"cursor": ParameterType("token", max_length=100)}
)
FEED_FIRST = PathTemplate("feed_first", "/api/feed", (), {})
EXPORT = PathTemplate("export", "/exports/permits.json", (), {})
LIMITS = {
    "wire_bytes": 4096,
    "decoded_bytes": 4096,
    "retained_bytes": 100_000,
    "rows": 10,
    "request_seconds": 30,
    "connect_seconds": 5,
    "retries": 2,
    "retry_after_seconds": 60,
}
ROOT = BUDGET_ROOT


def page(
    rows: int,
    *,
    cursor: str | None = None,
    following: str | None = None,
    more: bool | None = None,
    start: int = 0,
) -> bytes:
    """A fixture JSON page of ``rows`` rows (its cursor, the next one and the more flag)."""
    body = {
        "rows": [{"PERMIT_NUM": f"P-{start + i}"} for i in range(rows)],
        "cursor": cursor,
        "next": following,
        "more": more,
    }
    return json.dumps(body, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Scripted:
    status: int
    headers: tuple[tuple[str, str], ...]
    chunks: tuple[bytes, ...]


def ok(
    body: bytes, *, etag: str = '"v1"', media: str = "application/json", encoding: str | None = None
) -> Scripted:
    headers = [("Content-Type", media), ("ETag", etag)]
    if encoding is not None:
        headers.append(("Content-Encoding", encoding))
    return Scripted(200, tuple(headers), (body[: len(body) // 2], body[len(body) // 2 :]))


@dataclass
class RangeFile:
    """A byte-range representation answering ``Range`` windows with exact ``206`` responses;
    ``honour`` false answers ``200`` with the whole body, ``etag`` may change between calls."""

    body: bytes
    etag: str = '"file-v1"'
    honour: bool = True

    def answer(self, headers: tuple[tuple[str, str], ...]) -> Scripted:
        wanted = next((v for k, v in headers if k == "Range"), None)
        base = (("Content-Type", "application/json"), ("ETag", self.etag))
        if wanted is None or not self.honour:
            return Scripted(200, base, (self.body,))
        first, last = (int(n) for n in wanted.removeprefix("bytes=").split("-"))
        last = min(last, len(self.body) - 1)
        rng = ("Content-Range", f"bytes {first}-{last}/{len(self.body)}")
        return Scripted(206, (*base, rng), (self.body[first : last + 1],))


@dataclass
class ScriptedExchange:
    """Answers each request URL from its script in turn (the last one repeats), or from a
    ``RangeFile``; ``sent`` lists ``(url, headers)``; ``streams`` the TLS streams it read."""

    script: dict[str, list[Scripted]] = field(default_factory=dict)
    files: dict[str, RangeFile] = field(default_factory=dict)
    sent: list[tuple[str, tuple[tuple[str, str], ...]]] = field(default_factory=list)
    streams: list[Any] = field(default_factory=list)
    broken: bool = False

    def send(
        self, connection: Connection, request: PlannedRequest, headers: tuple[tuple[str, str], ...]
    ) -> ResponseStart:
        self.sent.append((request.url, headers))
        self.streams.append(connection.stream)
        if self.broken:
            raise ConnectionResetError("the peer reset the connection")
        path = request.url.removeprefix(f"https://{HOST}")
        if path in self.files:
            answer = self.files[path].answer(headers)
        else:
            queue = self.script[path]
            answer = queue.pop(0) if len(queue) > 1 else queue[0]
        return ResponseStart(answer.status, answer.headers, iter(answer.chunks))


class FixturePages:
    """The page reader of the fixture JSON page shape (``rows``, ``cursor``, ``next``,
    ``more``): a test stand-in for the parser owner's sandboxed reader."""

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading:
        document = json.loads(body)
        return PageReading(
            len(document["rows"]), document["cursor"], document["next"], document["more"]
        )


@dataclass
class FixtureOrigins:
    """The one shared origin budget, as a counter of request tokens per origin."""

    tokens: int = 1000
    taken: list[tuple[str, str]] = field(default_factory=list)
    unanswered: bool = False

    def reserve(self, origin: str, tenant_id: str, now: datetime) -> bool:
        if self.unanswered:
            raise ConnectionResetError("the origin budget authority did not answer")
        if len(self.taken) >= self.tokens:
            return False
        self.taken.append((origin, tenant_id))
        return True


@dataclass
class Crashes:
    """A boundary seam that kills the process once at a named boundary."""

    at: str | None = None
    hits: list[str] = field(default_factory=list)
    hook: Callable[[str], None] | None = None  # runs at every boundary (a concurrent act)

    def __call__(self, boundary: str) -> None:
        from engine.acquisition import Crash

        self.hits.append(boundary)
        if self.hook is not None:
            self.hook(boundary)
        if boundary == self.at:
            self.at = None
            raise Crash(boundary)


@dataclass
class AcquisitionWorld:
    contracts: ContractWorld
    stream: ContractVersion
    connector: ContractVersion
    exchange: ScriptedExchange
    origins: FixtureOrigins
    runs: AcquisitionRuns
    schedules: RefreshSchedules
    crashes: Crashes
    resolver: StubResolver
    dialer: SocketpairDialer
    clock_at: list[datetime]

    @property
    def now(self) -> datetime:
        return self.clock_at[0]

    def tick(self, seconds: int = 1) -> datetime:
        self.clock_at[0] += timedelta(seconds=seconds)
        return self.clock_at[0]

    def clock(self) -> datetime:
        return self.clock_at[0]

    tenant: str = TENANT

    def plan(self, trigger: str = "manual:c-1", **changes: Any) -> Any:
        return self.runs.plan_run(
            REALM,
            self.stream.ref.id,
            tenant_id=self.tenant,
            budget_root_id=ROOT,
            actor="operator",
            command_id=trigger,
            now=self.now,
            trigger=trigger,
            **changes,
        )

    def step(self, run_id: str, fence: int = 1, holder: str = "job-a", pages: int = 8) -> Any:
        return self.runs.run_step(
            REALM,
            run_id,
            holder,
            fence,
            self.clock,
            self.clock,
            reservation={"requests": pages},
        )

    def view(self, run_id: str) -> Any:
        return self.runs.run(REALM, run_id, tenant_id=self.tenant)

    def schedule_body(self, **changes: Any) -> Doc:
        """The closed E201 ``ScheduleDraft`` of this world's stream (hourly from now)."""
        body = {
            "stream_ref": {"schema_uri": STREAM_SCHEMA, "kind": STREAM_KIND, **self.stream_ref()},
            "interval_seconds": 3600,
            "start_at": wire_time(self.now),
            "coalesce_missed": True,
            "max_lag_seconds": 600,
            "budget_root_id": ROOT,
            "expected_previous": None,
        }
        return body | changes

    def schedule_input(self, **changes: Any) -> ScheduleInput:
        given = ScheduleInput(
            stream={"kind": STREAM_KIND, **self.stream_ref()},
            interval_seconds=3600,
            start_at=self.now,
            max_lag_seconds=600,
            budget_root_id=ROOT,
            expected_previous=None,
            body=self.schedule_body(),
        )
        return replace(given, **changes)

    def stream_ref(self) -> Doc:
        ref = self.stream.ref
        return {"id": ref.id, "version": ref.version, "digest": ref.digest}


def route(world: ContractWorld, templates: Sequence[PathTemplate], **limits: int) -> AdmittedRoute:
    admitted = AdmittedLimits(**(LIMITS | limits))
    deployment = world.system.body()["ref"]
    return AdmittedRoute(
        e201("OriginPolicy", ORIGIN_POLICY), dict(deployment), HOST, tuple(templates), admitted
    )


def qualify(world: ContractWorld, capabilities: Sequence[str]) -> tuple[ContractVersion, Any]:
    """A stream qualified for every capability in ``capabilities`` (each claimed by its
    connector and observed by the fixture probe executor)."""
    claims = [world.capability(name) for name in capabilities]
    connector = world.create_connector(claimed_capabilities=claims)
    stream = world.create_stream(connector_ref=connector.ref.document())
    schema = world.contracts.create_native_schema(
        REALM,
        world.native_schema(stream.ref.id),
        "engineer",
        "c-schema",
        world.now,
        tenant_id=world.tenant,
    )
    qualified = []
    for name in capabilities:
        observation = world.observe(stream, connector, capability=name)
        qualified.append(
            world.capability(
                name,
                "qualified",
                observations=[observation],
                expires_at=wire_time(world.now + timedelta(days=7)),
            )
        )
    body = stream.body() | {
        "schema_ref": schema.ref.document(),
        "connector_ref": connector.ref.document(),
        "key_selectors": ["PERMIT_NUM"],
        "capabilities": qualified,
    }
    head = world.contracts.revise_stream(
        REALM, stream.ref.id, body, "engineer", "c-qualify", world.now, tenant_id=world.tenant
    )
    return head, connector


def acquisition_world(
    now: datetime,
    *,
    templates: Sequence[PathTemplate] = (PAGE,),
    capabilities: Sequence[str] = ("bulk",),
    crash_at: str | None = None,
    tenant: str = TENANT,
    extract_processors: Sequence[str] = (),
    native_acts: Sequence[str] = (),
    **limits: int,
) -> AcquisitionWorld:
    routes = FixtureRoutes()
    world = contract_world(
        now, tenant=tenant, routes=routes, extract_processors=extract_processors,
        native_acts=native_acts,
    )  # fmt: skip
    routes.routes.append(route(world, templates, **limits))
    stream, connector = qualify(world, capabilities)
    exchange = ScriptedExchange()
    origins = FixtureOrigins()
    resolver = StubResolver([[PUBLIC_ADDRESS]])
    dialer = SocketpairDialer()
    collector = Collector(world.contracts, resolver, dialer, TlsSpy(), exchange, origins)
    crashes = Crashes(crash_at)
    runs = AcquisitionRuns(world.contracts, collector, FixturePages(), boundary=crashes)
    schedules = RefreshSchedules(world.contracts)
    return AcquisitionWorld(
        world,
        stream,
        connector,
        exchange,
        origins,
        runs,
        schedules,
        crashes,
        resolver,
        dialer,
        [now],
        tenant,
    )


def chunks(*parts: bytes) -> Iterator[bytes]:
    yield from parts


@dataclass
class FixtureJobs:
    """The kernel bridge as a stand-in: records each admission and returns its job ID (the
    PostgreSQL bridge is ``engine.acquisition.KernelRuns``, tested on the real kernel). Armed,
    its next admission happens and then loses its answer."""

    runs: AcquisitionRuns
    admitted: list[tuple[str, str, int]] = field(default_factory=list)
    armed: bool = False  # the next admission happens, then its answer is lost

    def register(self, realm: str, run_id: str, ordinal: int, authority_ref: str) -> str:
        job_id = f"job-{run_id}-{ordinal}"
        self.runs.register_job(realm, run_id, job_id)
        self.admitted.append((realm, run_id, ordinal))
        if self.armed:
            self.armed = False
            raise ConnectionResetError("the kernel's answer was lost after its effect")
        return job_id


@dataclass
class AcquisitionProvider(CatalogProvider):
    """The fixture provider of the acquisition route tests: the catalog provider with the
    acquisition purpose's own operations and permissions and that owner's target heads."""

    acquisition: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = acquisition_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if operation_id.startswith(("c201_ui08", "c201_ui09", "c201_ui11")) and (
            self.acquisition is not None
        ):
            return self.acquisition.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


def acquisition_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    from engine.workbench.acquisition import ACQUISITION_PURPOSE, COMMANDS, READS
    from engine.workbench.capability_catalog import catalog

    from .source_catalog import grant

    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == ACQUISITION_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)
