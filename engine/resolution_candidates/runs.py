"""Freezing what a search is about, admitting it as a job, and reading what became of it
(ADR-343, ADR-344, ADR-346, ADR-350).

**Before a task.** ``declare_policy`` records a blocking policy, and ``freeze_population`` the exact
accepted assertions, by name, that the two populations rest on at one knowledge vector, with the
number of entities of each side. Each of them has to have its own index row by then. Both are acts
of a library caller; no route leads to them (D-RES02A-2).

**The task.** ``admit`` takes the D202 ``ResolutionTask``. It has to name such a policy and such a
population of the tenant, at the vector of the population and for the policy's relation. The index
generation at exactly that vector has to be there. Whether the resolution policy that the task names
may be run is asked of its owner (``PolicyStanding``). Nobody is that owner before RES02B, so in
production every task is refused ``resolution_policy_not_active``.

The task and its **frame** are then recorded with the first run. The frame names all that was fixed:
the task, population, policy, generation, predicate semantics, how many entities and pairs there are
to search, and the partitions in their order. A run is one kernel job of the root that the task
names. The same task asked again under another command **continues**: another run of the same frame,
which takes every partition that is recorded as it is and searches the others. It is refused while a
run is open and once a recorded run has the row of every partition. A run that nobody holds and
whose deadline is over is open no more, whatever its job says (D-OPS02-2).

The one order of the locks is that of the effect key (class 164), then the kernel's. ``admit`` does
not wait for the first.

**Reading.** What a run found is made, each time, of the same records by the same function
(``accounting.candidate_run``). One that has no outcome is told with the partitions that were
recorded up to its own end. It is then an ``incomplete_search``, whatever they hold.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, Protocol

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Bounds as VectorBounds
from engine.canonical_projections import (
    Builder,
    current_generation,
    is_sealed,
    latest_vector,
    require_every_scope,
    require_vector,
)
from engine.codec import VersionRef, selected_bytes_digest
from engine.execution import (
    CurrentContext,
    JobPlan,
    RecordAuthority,
    read_job,
    read_ledger,
    register_job,
    scoped_ref,
)
from engine.schemas import D202

from .accounting import (
    DEFERRED,
    Account,
    Block,
    candidate_run,
    pair_id,
    require_run,
)
from .declared import (
    RUNNABLE,
    BlockingPass,
    BlockingPolicy,
    Named,
    Side,
    Task,
    decode_passes,
    decode_side,
    decode_task,
    named_json,
)
from .inputs import Bounds, Clock, Connection, Judge, Name, eligible, features, uses_of
from .passes import Eligible, Feature, Populations, Rest, partitions_of, unsearched
from .record_store import (
    BLOCK_KIND,
    FRAME_KIND,
    PLAN_KIND,
    POLICY_KIND,
    POPULATION_KIND,
    RUN_KIND,
    TASK_KIND,
    read_exact,
    read_records,
    record_id,
    store_record,
)

# The kernel has no kind for resolution. A search derives proposals from accepted records, so the
# job is of this kind; its payload says whose it is (``engine.scheduling.PayloadHandlers``).
JOB_KIND: Final = "normalize"
PAYLOAD_PREFIX: Final = "candidate-run:"
WINDOW: Final = timedelta(hours=6)
# What one answer may take, less what a page or an inspection puts around a document.
DOCUMENT_OCTETS: Final = 1_000_000
IDENTITY: Final = "identity"
ENDED: Final = ("succeeded", "dead_letter", "quarantined", "cancelled")
_LOCK: Final = b"SELECT pg_advisory_xact_lock(hashtextextended(%s, 164))"
_TRY_LOCK: Final = b"SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 164))"
_PREDICATE: Final = (
    b"SELECT value_kind, relation_semantics FROM engine_p2.predicate_revision"
    b" WHERE predicate_id = %s AND version = %s"
)
_ENDPOINT: Final = {
    "domain": b"SELECT EXISTS (SELECT 1 FROM engine_p2.predicate_domain WHERE predicate_id = %s"
    b" AND predicate_version = %s AND type_id = %s AND type_version = %s)",
    "range": b"SELECT EXISTS (SELECT 1 FROM engine_p2.predicate_range WHERE predicate_id = %s"
    b" AND predicate_version = %s AND type_id = %s AND type_version = %s)",
}
# A job past its deadline that no lease holds can do nothing any more, but the kernel leaves it in
# the state it had (D-OPS02-2).
_OPEN: Final = (
    "(j.state NOT IN ('" + "', '".join(ENDED) + "') AND (w.deadline > clock_timestamp()"
    " OR EXISTS (SELECT 1 FROM j1_contract.lease_scope l WHERE l.scope_id = j.scope_id"
    " AND l.lease_key = j.lease_key AND l.current_job_id = j.job_id AND l.claim_state = 'active'"
    " AND l.lease_until > clock_timestamp())))"
)
_JOBS: Final = (
    " FROM j1_contract.job j JOIN g2_contract.worker_lease w ON w.job_id = j.job_id"
    " JOIN engine_p2.artifact_version p"
    " ON p.kind = 'CandidateRunPlan' AND p.artifact_id = j.job_id AND p.version = '1'"
    " LEFT JOIN engine_p2.artifact_version o ON o.kind = 'CandidateRun'"
    " AND o.artifact_id = j.job_id AND o.version = '1' WHERE j.tenant_id = %(tenant)s"
)
# Of a frame, its runs by their number; of a tenant, by the time at which they were recorded.
_RUNS: Final = (
    "SELECT p.artifact_id, j.state, " + _OPEN + ", p.recorded_at, p.digest, p.body, o.digest,"
    " o.body, o.recorded_at" + _JOBS
    + " AND (%(run)s::text IS NULL OR p.artifact_id = %(run)s)"
    " AND (%(frame)s::text IS NULL OR p.body#>>'{frame_ref,id}' = %(frame)s)"
    " ORDER BY CASE WHEN %(frame)s::text IS NULL THEN 0 ELSE (p.body->>'position')::bigint END"
    ' DESC, p.recorded_at DESC, p.artifact_id COLLATE "C" DESC LIMIT %(most)s'
).encode()  # fmt: skip
_EFFECT_TAKEN: Final = (
    "SELECT EXISTS (SELECT 1" + _JOBS + " AND p.body#>>'{task,effect_key}' = %(effect)s"
    " AND p.body#>>'{task,task_id}' <> %(task)s AND (o.artifact_id IS NOT NULL OR " + _OPEN + "))"
).encode()


class PolicyStanding(Protocol):
    """The owner of resolution policies (RES02B, 171)."""

    def may_run(
        self, conn: Connection, tenant_id: str, policy: VersionRef, blocking_policy: VersionRef,
        feature_program: Mapping[str, Any], relation: Named,
    ) -> bool:  # fmt: skip
        """Whether exactly this policy is activated now for the relation, and names exactly this
        blocking policy and feature program. Only ``True`` says so."""
        ...


@dataclass(frozen=True, slots=True)
class Population:
    """A frozen population: the accepted assertions it rests on, by name, and how many entities of
    each side they are about."""

    ref: VersionRef
    left: Side
    right: Side | None  # ``None``: both sides are the one population
    vector: tuple[tuple[str, int], ...]
    inputs: tuple[Name, ...] = field(repr=False)
    counts: tuple[int, int | None]

    def sides(self, found: Sequence[Feature], *, ordered: bool) -> Populations:
        """The entities of each side. They are as many as were frozen."""

        def side(of: Side) -> frozenset[str]:
            wanted = of.type, of.identity_scope
            return frozenset(f.entity_id for f in found if (f.type, f.identity_scope) == wanted)

        left = side(self.left)
        right = left if self.right is None else side(self.right)
        if self.counts != (len(left), None if self.right is None else len(right)):
            raise CommitRefusal("candidate_records_differ", "unavailable", POPULATION_KIND)
        return Populations(left, right, ordered)


@dataclass(frozen=True, slots=True)
class Frame:
    """All that a search was fixed to, and by what its account is made."""

    ref: VersionRef
    frame_id: str
    task: Task
    task_ref: VersionRef
    policy: BlockingPolicy
    population: Population
    generation: VersionRef
    ordered: bool

    @property
    def eligible(self) -> Eligible:
        """What there is to search: the denominator of every account of the frame."""
        return Eligible(*self.population.counts, self.ordered)

    def populations(self, found: Sequence[Feature]) -> Populations:
        return self.population.sides(found, ordered=self.ordered)


@dataclass(frozen=True, slots=True)
class Statement:
    """A run as it is told: its D202 ``CandidateRun``, and what the document has no member for:
    whether a limit of the task itself left pairs (``spent``), and whether a partition that was
    searched met an entity that is ``unseen`` in its pass."""

    document: dict[str, Any]
    spent: bool
    unseen: bool


@dataclass(frozen=True, slots=True)
class Request:
    """``body``: the ``ResolutionTask`` as it was sent. ``root_id``: the budget root of the command,
    which has to be the one the task names."""

    body: Any = field(repr=False)
    command_id: str
    actor_ref: str
    root_id: str


@dataclass(frozen=True, slots=True)
class Run:
    """One run as its records state it. ``open``: it may still search and record something.
    ``position``: the how-manieth run of its task it is."""

    run_id: str
    job_state: str
    open: bool
    recorded_at: datetime
    plan: Mapping[str, Any] = field(repr=False)
    plan_ref: VersionRef = field(repr=False)
    outcome: Mapping[str, Any] | None = field(repr=False)
    outcome_ref: VersionRef | None = field(repr=False)
    ended_at: datetime | None

    @property
    def position(self) -> int:
        return int(self.plan["position"])

    @property
    def frame_id(self) -> str:
        return str(self.plan["frame_ref"]["id"])

    @property
    def effect_key(self) -> str:
        return str(self.plan["task"]["effect_key"])


def database_now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    assert row is not None
    found: datetime = row[0]
    return found


def lock_effect(conn: Connection, tenant_id: str, effect_key: str) -> None:
    """Until the transaction ends. Taken before any lock of the kernel, never after one."""
    conn.execute(_LOCK, (scoped_ref("candidate-effect", tenant_id, effect_key),))


# --- before a task --------------------------------------------------------------------------
def declare_policy(
    conn: Connection, tenant_id: str, name: str, relation: Named, passes: list[dict[str, Any]],
    builder: Builder,
) -> BlockingPolicy:  # fmt: skip
    """Record one blocking policy. Every predicate it takes keys from has to be registered with the
    kind of value that its family needs. It activates nothing. A name is one policy: declared again
    it is the one that is there, and another one under it is refused."""
    found = decode_passes(passes)
    _semantics(conn, relation)
    for one in found:
        if one.family in RUNNABLE and one.predicate is not None:
            row = conn.execute(_PREDICATE, one.predicate).fetchone()
            if row is None or row[0] != RUNNABLE[one.family]:
                raise CommitRefusal("pass_predicate_differs", "invalid", one.pass_id)
    body = {"tenant_id": tenant_id, "policy_id": name, "relation": named_json(relation),
            "null_handling": "a_null_is_no_key_and_joins_nothing", "passes": passes}  # fmt: skip
    policy_id = record_id("blocking-policy", tenant_id, name)
    held = read_records(conn, tenant_id, POLICY_KIND, [policy_id]).get(policy_id)
    if held is not None:
        if {k: v for k, v in held[1].items() if k != "artifact"} != body:
            raise CommitRefusal("blocking_policy_differs", "conflict", name)
        return BlockingPolicy(held[0], relation, found)
    ref = store_record(conn, builder, body, POLICY_KIND, policy_id, database_now(conn))
    return BlockingPolicy(ref, relation, found)


def freeze_population(
    conn: Connection, tenant_id: str, name: str, left: Side, right: Side | None, judge: Judge,
    builder: Builder, *, bounds: Bounds | None = None, clock: Clock = database_now,
) -> Population:  # fmt: skip
    """Record the population at the tenant's latest vector: the names of every accepted assertion
    about an entity of a side that may be used now, and how many entities those are about. An entity
    without one is not in it, and in no count. Only accepted records of the tenant are read: a
    reference that somebody holds in private is no seed here (F4, D-RES02A-6). One of them without
    its own index row refuses the whole: the index has to be repaired first. A population without
    anybody is recorded as one, and a search over it says so.

    A name is one population: frozen again for the same sides it is the one that is there, at the
    vector it was frozen at, and for others it is refused. Whether its inputs may still be used is
    not asked again here: every task over it is asked (``admit``)."""
    bounds = bounds or Bounds()
    if right == left:
        right = None
    sides = {"left": left.to_json(), "right": None if right is None else right.to_json()}
    population_id = record_id("eligible-population", tenant_id, name)
    held = read_records(conn, tenant_id, POPULATION_KIND, [population_id]).get(population_id)
    if held is not None:
        if {side: held[1][side] for side in sides} != sides:
            raise CommitRefusal("population_differs", "conflict", name)
        return _population(*held)
    vector = latest_vector(conn, tenant_id)
    require_vector(conn, vector, VectorBounds())
    require_every_scope(conn, tenant_id, vector)
    wanted = [left] if right is None else [left, right]
    under = eligible(conn, tenant_id, wanted, vector, bounds)
    names = judge.admitted(conn, tenant_id, under, clock)
    found = features(conn, tenant_id, names)
    counts = [len({f.entity_id for f in found if (f.type, f.identity_scope)
                   == (side.type, side.identity_scope)}) for side in wanted]  # fmt: skip
    body = {
        "tenant_id": tenant_id, "population_id": name, **sides,
        "vector": [list(cut) for cut in vector], "inputs": [list(one) for one in names],
        "eligible": {"left": counts[0], "right": None if right is None else counts[1]},
    }  # fmt: skip
    ref = store_record(conn, builder, body, POPULATION_KIND, population_id, database_now(conn))
    return _population(ref, body)


def _semantics(conn: Connection, relation: Named) -> str:
    row = conn.execute(_PREDICATE, relation).fetchone()
    if row is None or row[0] != "object":
        raise CommitRefusal("relation_unregistered", "invalid", relation[0])
    return str(row[1])


# --- asking for a search ----------------------------------------------------------------------
def admit(
    conn: Connection, request: Request, *, context: CurrentContext, authority: RecordAuthority,
    builder: Builder, judge: Judge, policies: PolicyStanding | None,
) -> Run:  # fmt: skip
    """Record one run and its job in the caller's transaction (module docstring)."""
    tenant, task = context.tenant_id, decode_task(request.body)
    effect = scoped_ref("candidate-effect", tenant, task.effect_key)
    free = conn.execute(_TRY_LOCK, (effect,)).fetchone()
    run_id = record_id("candidate-run", tenant, request.command_id)
    held = read_run(conn, tenant, run_id)
    if held is not None:
        if held.plan["task"] != task.body() or held.plan["actor_ref"] != request.actor_ref:
            raise CommitRefusal("candidate_run_differs", "conflict", run_id)
        # it is told no more than a read of the run would tell
        _require_usable(conn, tenant, read_population(conn, tenant, task.population), judge,
                        [(builder.scope_id, (RUN_KIND, run_id, "1"))])  # fmt: skip
        return held
    if free is None or free[0] is not True:
        raise CommitRefusal("task_run_open", "conflict")
    now = database_now(conn)
    if task.root_id != request.root_id:
        raise CommitRefusal("root_budget_differs", "invalid", "/root_budget_id")
    if task.expires_at <= now:
        raise CommitRefusal("task_expired", "invalid", "/limits/expires_at")
    frame, position = _framed(conn, tenant, task, builder, judge, policies, now)
    plan = {
        "tenant_id": tenant, "run_id": run_id, "command_id": request.command_id,
        "actor_ref": request.actor_ref, "task": task.body(), "task_ref": frame.task_ref.to_json(),
        "frame_ref": frame.ref.to_json(), "position": position,
    }  # fmt: skip
    _register(conn, request, run_id, task, context, authority, now)
    store_record(conn, builder, plan, PLAN_KIND, run_id, now)
    found = read_run(conn, tenant, run_id)
    if found is None:
        raise CommitRefusal("candidate_run_unrecorded", "unavailable", run_id)
    return found


def _require_usable(
    conn: Connection, tenant: str, population: Population | None, judge: Judge,
    named: Sequence[tuple[str, tuple[str, str, str]]] = (),
) -> Population:  # fmt: skip
    """The population, every assertion of which may be used now. One that is withheld never was."""
    told: bool | None = False
    if population is not None:
        under = uses_of(conn, tenant, population.inputs)
        told = judge.all_stand(conn, tenant, under, database_now, named)
    if told is None:
        raise CommitRefusal("current_use_unknown", "unavailable")
    if population is None or told is not True:
        raise CommitRefusal("population_absent", "invalid", "/eligible_population_manifest")
    return population


def _framed(
    conn: Connection, tenant: str, task: Task, builder: Builder, judge: Judge,
    policies: PolicyStanding | None, now: datetime,
) -> tuple[Frame, int]:  # fmt: skip
    """The task's frame, recorded now or by its first run, and the number of the new run."""
    frame_id = record_id("resolution-frame", tenant, task.task_id)
    task_name = record_id("resolution-task", tenant, task.task_id)
    population = _require_usable(
        conn, tenant, read_population(conn, tenant, task.population), judge
    )
    policy = read_policy(conn, tenant, task.blocking_policy)
    if policy is None:
        raise CommitRefusal("blocking_policy_absent", "invalid", "/blocking_policy_ref")
    if policy_stands(conn, tenant, task, policies) is not True:
        raise CommitRefusal("resolution_policy_not_active", "unavailable", "/policy_ref")
    taken = conn.execute(
        _EFFECT_TAKEN, {"tenant": tenant, "effect": task.effect_key, "task": task.task_id}
    ).fetchone()
    if taken is None or taken[0] is not False:
        raise CommitRefusal("effect_key_taken", "conflict", "/effect_key")
    frame = read_frame(conn, tenant, frame_id)
    if frame is not None:
        if frame.task.body() != task.body():
            raise CommitRefusal("task_differs", "conflict", "/task_id")
        last = next(iter(read_runs(conn, tenant, 1, frame_id=frame_id)), None)
        if last is not None and last.open:
            raise CommitRefusal("task_run_open", "conflict")
        # the run that has the last row is recorded with it, so there is nothing more to say
        every = len(read_blocks(conn, tenant, frame)) == len(rows_of(frame))
        if every and last is not None and last.outcome is not None:
            raise CommitRefusal("task_already_searched", "conflict")
        if not generation_stands(conn, tenant, frame):
            raise CommitRefusal("index_generation_absent", "unavailable", "/base_snapshot")
        return frame, 1 if last is None else last.position + 1
    ordered = _require_fitting(conn, task, policy, population)
    generation = current_generation(conn, tenant, population.vector)
    if generation is None or dict(generation.vector) != dict(population.vector):
        raise CommitRefusal("index_generation_absent", "unavailable", "/base_snapshot")
    task_ref = store_record(
        conn, builder, {"tenant_id": tenant, "task": task.body()}, TASK_KIND, task_name, now
    )
    there = Eligible(*population.counts, ordered)
    body = {
        "tenant_id": tenant, "frame_id": frame_id, "task_ref": task_ref.to_json(),
        "population_ref": population.ref.to_json(), "blocking_policy_ref": policy.ref.to_json(),
        "generation_ref": generation.ref.to_json(), "ordered": ordered,
        "eligible": _counted(there), "partitions": [list(row) for row in _rows(policy, there)],
    }  # fmt: skip
    ref = store_record(conn, builder, body, FRAME_KIND, frame_id, now)
    return Frame(ref, frame_id, task, task_ref, policy, population, generation.ref, ordered), 1


def policy_stands(
    conn: Connection, tenant: str, task: Task, policies: PolicyStanding | None
) -> bool | None:
    """What the owner of the resolution policy says. ``None``: it did not answer, or said neither
    yes nor no. Without an owner no policy is activated."""
    if policies is None:
        return False
    body = task.body()
    try:
        said = policies.may_run(
            conn, tenant, VersionRef.from_json(body["policy_ref"]), task.blocking_policy,
            body["feature_program_ref"], task.relation,
        )  # fmt: skip
    except Exception:  # whatever an owner raises, it did not answer
        return None
    return said if type(said) is bool else None


def generation_stands(conn: Connection, tenant: str, frame: Frame) -> bool:
    """Whether the generation that the frame was fixed to is the last live one at its vector. One
    that was rebuilt since is another: what was searched under the two is not one account."""
    found = current_generation(conn, tenant, frame.population.vector)
    return found is not None and found.ref == frame.generation


def _require_fitting(
    conn: Connection, task: Task, policy: BlockingPolicy, population: Population
) -> bool:
    """Whether the relation has a direction, once the task's parts are about the same thing."""
    if policy.relation != task.relation:
        raise CommitRefusal("relation_differs", "invalid", "/relation")
    if population.vector != task.vector:
        raise CommitRefusal("base_snapshot_differs", "invalid", "/base_snapshot")
    if len(population.inputs) > task.max_input_records:
        raise CommitRefusal("input_limit_exceeded", "invalid", "/limits/max_input_records")
    semantics = _semantics(conn, task.relation)
    if semantics == IDENTITY and population.right is not None:
        raise CommitRefusal("identity_has_one_population", "invalid", "/relation")
    right = population.left if population.right is None else population.right
    for end, side in (("domain", population.left), ("range", right)):
        row = conn.execute(_ENDPOINT[end], (*task.relation, *side.type)).fetchone()
        if row is None or row[0] is not True:
            raise CommitRefusal("relation_endpoint_differs", "invalid", "/relation")
    return semantics != IDENTITY


def _register(
    conn: Connection, request: Request, run_id: str, task: Task, context: CurrentContext,
    authority: RecordAuthority, now: datetime,
) -> None:  # fmt: skip
    """The run's job: a child of the job that owns the named root."""
    scopes = (context.scope_id,)
    ledger = read_ledger(conn, request.root_id, scopes, context.tenant_id)
    root = None
    if ledger is not None:
        root = read_job(conn, ledger.ledger.root_job_id, scopes, context.tenant_id)
    if ledger is None or root is None:
        raise CommitRefusal("budget_root_differs", "conflict", request.root_id)
    limits, payload = ledger.ledger.limits, PAYLOAD_PREFIX + run_id
    plan = JobPlan(
        job_id=run_id, kind=JOB_KIND, scope_id=context.scope_id, tenant_id=context.tenant_id,
        effect_key=run_id, payload_ref=payload,
        payload_digest=selected_bytes_digest([payload.encode()]).hex, contract_refs=(D202.uri,),
        dependencies=(), authority_ref=request.command_id,
        budget_ledger_id=ledger.ledger.ledger_id, limits=limits, created_at=now, not_before=now,
        deadline_at=min(limits.expires_at, task.expires_at, now + WINDOW),
        lease_key=scoped_ref("resolution-candidates", context.tenant_id),
        parent_job_id=root.job_id, cancellation_scope_id=root.cancellation_scope_id,
    )  # fmt: skip
    register_job(conn, plan, authority, context)


# --- reading ------------------------------------------------------------------------------------
def read_policy(conn: Connection, tenant_id: str, ref: VersionRef) -> BlockingPolicy | None:
    body = read_exact(conn, tenant_id, ref, POLICY_KIND)
    if body is None:
        return None
    relation = body["relation"]
    return BlockingPolicy(ref, (relation["id"], relation["version"]), decode_passes(body["passes"]))


def read_population(conn: Connection, tenant_id: str, ref: VersionRef) -> Population | None:
    body = read_exact(conn, tenant_id, ref, POPULATION_KIND)
    return None if body is None else _population(ref, body)


def _population(ref: VersionRef, body: Mapping[str, Any]) -> Population:
    return Population(
        ref, decode_side(body["left"], "/left"),
        None if body["right"] is None else decode_side(body["right"], "/right"),
        tuple((scope, sequence) for scope, sequence in body["vector"]),
        tuple((name, version) for name, version in body["inputs"]),
        (body["eligible"]["left"], body["eligible"]["right"]),
    )  # fmt: skip


def _counted(eligible: Eligible) -> dict[str, Any]:
    return {"left": eligible.left, "right": eligible.right, "entities": eligible.entities,
            "pairs": eligible.pairs}  # fmt: skip


def read_frame(conn: Connection, tenant_id: str, frame_id: str) -> Frame | None:
    """The frame with all that it names, each by its exact reference."""
    held = read_records(conn, tenant_id, FRAME_KIND, [frame_id]).get(frame_id)
    if held is None:
        return None
    ref, body = held
    refs = {name: VersionRef.from_json(body[f"{name}_ref"])
            for name in ("task", "population", "blocking_policy", "generation")}  # fmt: skip
    task = read_exact(conn, tenant_id, refs["task"], TASK_KIND)
    policy = read_policy(conn, tenant_id, refs["blocking_policy"])
    population = read_population(conn, tenant_id, refs["population"])
    if task is None or policy is None or population is None:
        raise CommitRefusal("candidate_records_differ", "unavailable", FRAME_KIND)
    frame = Frame(ref, frame_id, decode_task(task["task"]), refs["task"], policy, population,
                  refs["generation"], body["ordered"])  # fmt: skip
    rows = [list(row) for row in _rows(policy, frame.eligible)]
    if (rows, _counted(frame.eligible)) != (body["partitions"], body["eligible"]):
        raise CommitRefusal("candidate_records_differ", "unavailable", FRAME_KIND)
    return frame


def _rows(policy: BlockingPolicy, eligible: Eligible) -> list[tuple[str, str]]:
    return [(one.pass_id, name) for one in policy.passes
            for name in partitions_of(one, searchable=not eligible.lacking)]  # fmt: skip


def rows_of(frame: Frame) -> list[tuple[BlockingPass, str]]:
    """Every pass and partition of the frame, in the order in which they are searched."""
    by_id = {one.pass_id: one for one in frame.policy.passes}
    return [(by_id[pass_id], name) for pass_id, name in _rows(frame.policy, frame.eligible)]


def block_id(frame: Frame, declared: BlockingPass, partition_id: str) -> str:
    """Of the frame and not of the run, so that no partition is recorded twice."""
    return record_id("candidate-block", frame.frame_id, declared.pass_id, partition_id)


def block_body(tenant_id: str, frame: Frame, run: Run, block: Block) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id, "frame_ref": frame.ref.to_json(), "run_id": run.run_id,
        "position": run.position, "account": block.account.body(), "spent": block.account.spent,
        "pairs": [[*pair, [list(one) for one in inputs]]
                  for pair, inputs in sorted(block.pairs.items())],
    }  # fmt: skip


def read_blocks(
    conn: Connection, tenant_id: str, frame: Frame, upto: int | None = None
) -> dict[tuple[str, str], Block]:
    """The partitions that are recorded, whichever run searched them, or those that the runs up to
    number ``upto`` did."""
    names = {block_id(frame, one, name): (one.pass_id, name) for one, name in rows_of(frame)}
    found = {}
    for name, (_, body) in read_records(conn, tenant_id, BLOCK_KIND, list(names)).items():
        account = Account.read(body["account"], spent=body["spent"])
        if body["frame_ref"] != frame.ref.to_json() or (
            account.pass_id, account.partition_id
        ) != names[name]:  # fmt: skip
            raise CommitRefusal("candidate_records_differ", "unavailable", BLOCK_KIND)
        if upto is None or body["position"] <= upto:
            found[names[name]] = Block(account, {
                (left, right): tuple((n, v, d) for n, v, d in inputs)
                for left, right, inputs in body["pairs"]
            })  # fmt: skip
    return found


def read_runs(
    conn: Connection, tenant_id: str, most: int, *, run_id: str | None = None,
    frame_id: str | None = None,
) -> tuple[Run, ...]:  # fmt: skip
    """The tenant's runs, the newest first; those of one frame, the last first."""
    asked = {"tenant": tenant_id, "run": run_id, "frame": frame_id, "most": most}
    rows = conn.execute(_RUNS, asked).fetchall()
    return tuple(_run(tenant_id, row) for row in rows)


def runs_as_read(conn: Connection, tenant_id: str, most: int) -> tuple[Run | None, ...]:
    """``read_runs``, with ``None`` in the place of one whose records disagree."""

    def read(row: Sequence[Any]) -> Run | None:
        try:
            return _run(tenant_id, row)
        except CommitRefusal:
            return None

    asked = {"tenant": tenant_id, "run": None, "frame": None, "most": most}
    return tuple(map(read, conn.execute(_RUNS, asked).fetchall()))


def read_run(conn: Connection, tenant_id: str, run_id: str) -> Run | None:
    return next(iter(read_runs(conn, tenant_id, 1, run_id=run_id)), None)


def _run(tenant_id: str, row: Sequence[Any]) -> Run:
    name, state, may_go_on, at, digest, plan, outcome_digest, outcome, ended = row
    if (
        not is_sealed(plan, str(digest))
        or (plan["tenant_id"], plan["run_id"]) != (tenant_id, name)
        or (outcome is not None and (
            not is_sealed(outcome, str(outcome_digest))
            or (outcome["tenant_id"], outcome["run"]["run_id"]) != (tenant_id, name)
        ))
    ):  # fmt: skip
        raise CommitRefusal("candidate_records_differ", "unavailable", RUN_KIND)
    told = None if outcome is None else VersionRef(RUN_KIND, name, "1", str(outcome_digest))
    return Run(str(name), str(state), outcome is None and bool(may_go_on), at, plan,
               VersionRef(PLAN_KIND, name, "1", str(digest)), outcome, told, ended)  # fmt: skip


def told_of(
    conn: Connection, tenant_id: str, run: Run, frame: Frame, read: Sequence[Feature] | None = None
) -> Statement:
    """What was recorded when the run ended, or else what was there when it ended, or is there so
    far. What was recorded is checked again as it was before. ``read``: what ``features`` gives of
    the frame's population, where the caller has it."""
    if run.outcome is not None:
        found = dict(run.outcome["run"])
        _require(found, frame)
        searched = (row for row in found["passes"] if row["continuation_ref"] is None)
        return Statement(found, bool(run.outcome["spent"]), _unseen(searched))
    if read is None:
        read = features(conn, tenant_id, frame.population.inputs)
    blocks = read_blocks(conn, tenant_id, frame, run.position)
    rest: Rest = "waiting" if run.open else "deferred"
    return compose(run.run_id, frame, read, blocks, rest, recorded=False)


def compose(
    run_id: str, frame: Frame, read: Sequence[Feature], blocks: Mapping[tuple[str, str], Block],
    rest: Rest, *, recorded: bool = True,
) -> Statement:  # fmt: skip
    """The run with a row for every partition of the frame. ``rest``: why the others were not
    searched (``passes.unsearched``). One that is not ``recorded`` has come to nothing."""
    populations = frame.populations(read)
    ends = {f.entity_id: {"type": named_json(f.type), "identity_scope": f.identity_scope}
            for f in read}  # fmt: skip
    rows = [
        blocks.get((one.pass_id, name)) or unsearched(one, name, populations, rest)
        for one, name in rows_of(frame)
    ]
    found = candidate_run(run_id, frame.task_ref, frame.ref, frame.task.relation, ends, rows,
                          frame.generation, recorded=recorded)  # fmt: skip
    _require(found, frame)
    return Statement(found, any(one.account.spent for one in rows),
                     _unseen(block.account.body() for block in blocks.values()))  # fmt: skip


def _unseen(searched: Iterable[Mapping[str, Any]]) -> bool:
    """A partition that was searched has an unknown number for this reason alone."""
    return any(row["unsearched_pair_count"] is None and row["status"] in ("partial", "overflow")
               for row in searched)  # fmt: skip


def _require(document: Mapping[str, Any], frame: Frame) -> None:
    require_run(document)
    problems = frame_problems(document, frame)
    if problems:
        raise CommitRefusal("candidate_run_inconsistent", "unavailable", ", ".join(problems))


def frame_problems(run: Mapping[str, Any], frame: Frame) -> tuple[str, ...]:
    """What of a run without ``run_problems`` cannot be true of this frame."""
    pairs, passes, there = run["pairs"], run["passes"], frame.eligible
    rows, limit = rows_of(frame), frame.task.max_pairs
    left = frame.population.left
    right = left if frame.population.right is None else frame.population.right
    generation = frame.generation.to_json()
    wanted = {
        "it_is_of_another_frame":
            (run["task_ref"], run["frame_ref"]) == (frame.task_ref.to_json(), frame.ref.to_json())
            and all(p["index_generation_ref"] == generation for p in passes),
        "its_partitions_are_not_those_of_the_frame":
            [(p["pass_id"], p["partition_id"]) for p in passes]
            == [(one.pass_id, name) for one, name in rows],
        "a_partition_looked_at_more_than_there_is":
            all(p["eligible_records"] <= there.entities for p in passes),
        "there_are_more_pairs_than_there_can_be":
            len(pairs) <= min(there.pairs, limit),
        "a_pass_made_more_pairs_than_it_may":
            all(sum(p["generated_pairs"] for p in passes if p["pass_id"] == one.pass_id)
                <= one.max_pairs for one in frame.policy.passes),
        "a_pass_that_cannot_be_run_was_run":
            all((p["status"] == "unavailable") is (one.unavailable is not None)
                for p, (one, _) in zip(passes, rows, strict=False)),
        "a_side_without_anybody_was_searched":
            not there.lacking or all(p["status"] in ("blocked", "unavailable") for p in passes),
        "a_pair_is_not_of_the_frame":
            all(_fits(pair, frame, left, right) for pair in pairs),
        "deferred_though_no_limit_of_the_task_left_a_pair":
            run["outcome"] != DEFERRED
            or any(p["continuation_ref"] is not None for p in passes)
            or frame.task.max_octets < DOCUMENT_OCTETS
            or any(p["status"] == "overflow" and (p["unsearched_pair_count"] is None
                   or len(pairs) + p["unsearched_pair_count"] > limit) for p in passes),
    }  # fmt: skip
    return tuple(name for name, holds in wanted.items() if not holds)


def _fits(pair: Mapping[str, Any], frame: Frame, left: Side, right: Side) -> bool:
    """Whether its ends are of the two sides, in the one order, and its ID and relation its own."""
    relation, ends = frame.task.relation, (pair["left"]["id"], pair["right"]["id"])
    return (
        all({k: end[k] for k in ("type", "identity_scope")} == side.to_json()
            for end, side in ((pair["left"], left), (pair["right"], right)))
        and (frame.ordered or ends[0] < ends[1])
        and pair["relation"] == named_json(relation)
        and pair["id"] == pair_id(relation, ends)
    )  # fmt: skip


__all__ = [
    "DOCUMENT_OCTETS",
    "JOB_KIND",
    "PAYLOAD_PREFIX",
    "Frame",
    "PolicyStanding",
    "Population",
    "Request",
    "Run",
    "Statement",
    "admit",
    "block_body",
    "block_id",
    "compose",
    "database_now",
    "declare_policy",
    "frame_problems",
    "freeze_population",
    "generation_stands",
    "lock_effect",
    "policy_stands",
    "read_blocks",
    "read_frame",
    "read_population",
    "read_run",
    "read_runs",
    "rows_of",
    "runs_as_read",
    "told_of",
]
