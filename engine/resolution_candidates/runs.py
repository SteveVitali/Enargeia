"""Freezing what a search is about, admitting it as a job, and reading what became of it
(ADR-343, ADR-344, ADR-346).

**Before a task.** ``declare_policy`` records a blocking policy, and ``freeze_population`` the exact
accepted assertions, by name, that the two populations rest on at one knowledge vector. Both are
acts of a library caller; no route leads to them (D-RES02A-2).

**The task.** ``admit`` takes the D202 ``ResolutionTask``. It has to name such a policy and such a
population of the tenant, at the vector of the population and for the policy's relation. The index
generation at exactly that vector has to be there: it says that no accepted assertion lacks its
index row. Whether the resolution policy that the task names may be run is asked of its owner
(``PolicyStanding``). Nobody is that owner before RES02B, so in production every task is refused
``resolution_policy_not_active``.

The task and its **frame** are then recorded with the first run. The frame names all that was fixed:
the task, population, policy, generation, predicate semantics and the partitions in their order. A
run is one kernel job of the root that the task names. The same task asked again under another
command **continues**: another run of the same frame, which takes every partition that is recorded
as it is and searches the others. It is refused while a run is open and once all are searched.

The one order of the locks is the tenant's (class 164), then the kernel's. ``admit`` does not wait
for the tenant's.

**Reading.** What a run found is made, each time, of the same records by the same function
(``accounting.candidate_run``). A run whose job is not done is told with what it has so far, and is
then an ``incomplete_search``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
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

from .accounting import Account, Block, candidate_run, require_run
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
from .inputs import Bounds, Clock, Connection, Feature, Judge, Name, eligible, features, uses_of
from .passes import Populations, Rest, partitions_of, unsearched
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
IDENTITY: Final = "identity"
RUNS_MAX: Final = 100  # the runs of one tenant that a list looks at, the newest first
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
_RUNS: Final = (
    b"SELECT p.artifact_id, j.state, p.recorded_at, p.digest, p.body, o.digest, o.body,"
    b" o.recorded_at FROM j1_contract.job j JOIN engine_p2.artifact_version p"
    b" ON p.kind = 'CandidateRunPlan' AND p.artifact_id = j.job_id AND p.version = '1'"
    b" LEFT JOIN engine_p2.artifact_version o ON o.kind = 'CandidateRun'"
    b" AND o.artifact_id = j.job_id AND o.version = '1' WHERE j.tenant_id = %s"
    b" AND (%s::text IS NULL OR p.artifact_id = %s)"
    b" AND (%s::text IS NULL OR p.body#>>'{frame_ref,id}' = %s)"
    b' ORDER BY p.recorded_at DESC, p.artifact_id COLLATE "C" DESC LIMIT %s'
)
_EFFECT_TAKEN: Final = (
    b"SELECT EXISTS (SELECT 1 FROM engine_p2.artifact_version WHERE scope_id = %s"
    b" AND kind = 'ResolutionTask' AND body->>'tenant_id' = %s"
    b" AND body#>>'{task,effect_key}' = %s AND artifact_id <> %s)"
)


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
    """A frozen population: the accepted assertions it rests on, by name."""

    ref: VersionRef
    left: Side
    right: Side | None  # ``None``: both sides are the one population
    vector: tuple[tuple[str, int], ...]
    inputs: tuple[Name, ...] = field(repr=False)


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

    def populations(self, found: Sequence[Feature]) -> Populations:
        def side(of: Side) -> frozenset[str]:
            wanted = of.type, of.identity_scope
            return frozenset(f.entity_id for f in found if (f.type, f.identity_scope) == wanted)

        left = side(self.population.left)
        right = left if self.population.right is None else side(self.population.right)
        return Populations(left, right, self.ordered)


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
    """One run as its records state it. ``position``: the how-manieth run of its task it is."""

    run_id: str
    job_state: str
    recorded_at: datetime
    plan: Mapping[str, Any] = field(repr=False)
    plan_ref: VersionRef = field(repr=False)
    outcome: Mapping[str, Any] | None = field(repr=False)
    outcome_ref: VersionRef | None = field(repr=False)
    ended_at: datetime | None

    @property
    def open(self) -> bool:
        return self.outcome is None and self.job_state not in ENDED

    @property
    def position(self) -> int:
        return int(self.plan["position"])

    @property
    def frame_id(self) -> str:
        return str(self.plan["frame_ref"]["id"])


def database_now(conn: Connection) -> datetime:
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    assert row is not None
    found: datetime = row[0]
    return found


def lock_tenant(conn: Connection, tenant_id: str) -> None:
    """Until the transaction ends. Taken before any lock of the kernel, never after one."""
    conn.execute(_LOCK, (tenant_id,))


# --- before a task --------------------------------------------------------------------------
def declare_policy(
    conn: Connection, tenant_id: str, name: str, relation: Named, passes: list[dict[str, Any]],
    builder: Builder,
) -> BlockingPolicy:  # fmt: skip
    """Record one blocking policy. Every predicate it takes keys from has to be registered with the
    kind of value that its family needs. It activates nothing."""
    found = decode_passes(passes)
    _semantics(conn, relation)
    for one in found:
        if one.family in RUNNABLE and one.predicate is not None:
            row = conn.execute(_PREDICATE, one.predicate).fetchone()
            if row is None or row[0] != RUNNABLE[one.family]:
                raise CommitRefusal("pass_predicate_differs", "invalid", one.pass_id)
    body = {"tenant_id": tenant_id, "policy_id": name, "relation": named_json(relation),
            "null_handling": "a_null_is_no_key_and_joins_nothing", "passes": passes}  # fmt: skip
    ref = store_record(
        conn, builder, body, POLICY_KIND, record_id("blocking-policy", tenant_id, name),
        database_now(conn),
    )  # fmt: skip
    return BlockingPolicy(ref, relation, found)


def freeze_population(
    conn: Connection, tenant_id: str, name: str, left: Side, right: Side | None, judge: Judge,
    builder: Builder, *, bounds: Bounds | None = None, clock: Clock = database_now,
) -> Population:  # fmt: skip
    """Record the population at the tenant's latest vector: the names of every accepted assertion
    about an entity of a side that may be used now. Only accepted records of the tenant are read: a
    reference that somebody holds in private is no seed here (F4, D-RES02A-6). An empty population
    is recorded as one; what a search over it says is ``incomplete_search``."""
    bounds = bounds or Bounds()
    if right == left:
        right = None
    vector = latest_vector(conn, tenant_id)
    require_vector(conn, vector, VectorBounds())
    require_every_scope(conn, tenant_id, vector)
    under = eligible(conn, tenant_id, left, vector, bounds)
    if right is not None:
        under += eligible(conn, tenant_id, right, vector, bounds)
    names = judge.admitted(conn, tenant_id, under, clock)
    if len(names) > bounds.assertions:
        raise CommitRefusal("population_exceeds_bound", "unavailable")
    body = {
        "tenant_id": tenant_id, "population_id": name, "left": left.to_json(),
        "right": None if right is None else right.to_json(),
        "vector": [list(cut) for cut in vector], "inputs": [list(one) for one in names],
    }  # fmt: skip
    ref = store_record(
        conn, builder, body, POPULATION_KIND, record_id("eligible-population", tenant_id, name),
        database_now(conn),
    )  # fmt: skip
    return Population(ref, left, right, vector, names)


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
    free = conn.execute(_TRY_LOCK, (tenant,)).fetchone()
    run_id = record_id("candidate-run", tenant, request.command_id)
    held = read_run(conn, tenant, run_id)
    if held is not None:
        if held.plan["task"] != task.body() or held.plan["actor_ref"] != request.actor_ref:
            raise CommitRefusal("candidate_run_differs", "conflict", run_id)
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


def _framed(
    conn: Connection, tenant: str, task: Task, builder: Builder, judge: Judge,
    policies: PolicyStanding | None, now: datetime,
) -> tuple[Frame, int]:  # fmt: skip
    """The task's frame, recorded now or by its first run, and the number of the new run."""
    frame_id = record_id("resolution-frame", tenant, task.task_id)
    task_name = record_id("resolution-task", tenant, task.task_id)
    population = read_population(conn, tenant, task.population)
    policy = read_policy(conn, tenant, task.blocking_policy)
    told: bool | None = False
    if population is not None:
        under = uses_of(conn, tenant, population.inputs)
        told = judge.all_stand(conn, tenant, under, database_now)
    if told is None:
        raise CommitRefusal("current_use_unknown", "unavailable")
    if population is None or told is not True:  # one that is withheld never was
        raise CommitRefusal("population_absent", "invalid", "/eligible_population_manifest")
    if policy is None:
        raise CommitRefusal("blocking_policy_absent", "invalid", "/blocking_policy_ref")
    if not policy_stands(conn, tenant, task, policies):
        raise CommitRefusal("resolution_policy_not_active", "unavailable", "/policy_ref")
    frame = read_frame(conn, tenant, frame_id)
    if frame is not None:
        if frame.task.body() != task.body():
            raise CommitRefusal("task_differs", "conflict", "/task_id")
        last = read_runs(conn, tenant, 1, frame_id=frame_id)
        if last and last[0].open:
            raise CommitRefusal("task_run_open", "conflict")
        rows = rows_of(frame, empty=not population.inputs)
        if len(read_blocks(conn, tenant, frame)) == len(rows):
            raise CommitRefusal("task_already_searched", "conflict")
        if not generation_stands(conn, tenant, frame):
            raise CommitRefusal("index_generation_absent", "unavailable", "/base_snapshot")
        return frame, last[0].position + 1 if last else 1
    taken = conn.execute(
        _EFFECT_TAKEN, (builder.scope_id, tenant, task.effect_key, task_name)
    ).fetchone()
    if taken is None or taken[0] is not False:
        raise CommitRefusal("effect_key_taken", "conflict", "/effect_key")
    ordered = _require_fitting(conn, task, policy, population)
    generation = current_generation(conn, tenant, population.vector)
    if generation is None or dict(generation.vector) != dict(population.vector):
        raise CommitRefusal("index_generation_absent", "unavailable", "/base_snapshot")
    task_ref = store_record(
        conn, builder, {"tenant_id": tenant, "task": task.body()}, TASK_KIND, task_name, now
    )
    body = {
        "tenant_id": tenant, "frame_id": frame_id, "task_ref": task_ref.to_json(),
        "population_ref": population.ref.to_json(), "blocking_policy_ref": policy.ref.to_json(),
        "generation_ref": generation.ref.to_json(), "ordered": ordered,
        "partitions": [list(row) for row in _rows(policy, empty=not population.inputs)],
    }  # fmt: skip
    ref = store_record(conn, builder, body, FRAME_KIND, frame_id, now)
    return Frame(ref, frame_id, task, task_ref, policy, population, generation.ref, ordered), 1


def policy_stands(
    conn: Connection, tenant: str, task: Task, policies: PolicyStanding | None
) -> bool:
    """Whether the owner of the resolution policy says, and says nothing but, ``True``."""
    if policies is None:
        return False
    body = task.body()
    try:
        said = policies.may_run(
            conn, tenant, VersionRef.from_json(body["policy_ref"]), task.blocking_policy,
            body["feature_program_ref"], task.relation,
        )  # fmt: skip
    except Exception:  # whatever an owner raises, it did not say yes
        return False
    return said is True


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
    if body is None:
        return None
    return Population(
        ref, decode_side(body["left"], "/left"),
        None if body["right"] is None else decode_side(body["right"], "/right"),
        tuple((scope, sequence) for scope, sequence in body["vector"]),
        tuple((name, version) for name, version in body["inputs"]),
    )  # fmt: skip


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
    rows = [list(row) for row in _rows(policy, empty=not population.inputs)]
    if rows != body["partitions"]:
        raise CommitRefusal("candidate_records_differ", "unavailable", FRAME_KIND)
    return frame


def _rows(policy: BlockingPolicy, *, empty: bool) -> list[tuple[str, str]]:
    some = Populations(frozenset() if empty else frozenset({"one"}), frozenset(), False)
    return [(one.pass_id, name) for one in policy.passes for name in partitions_of(one, some)]


def rows_of(frame: Frame, *, empty: bool) -> list[tuple[BlockingPass, str]]:
    """Every pass and partition of the frame, in the order in which they are searched."""
    by_id = {one.pass_id: one for one in frame.policy.passes}
    return [(by_id[pass_id], name) for pass_id, name in _rows(frame.policy, empty=empty)]


def block_id(frame: Frame, declared: BlockingPass, partition_id: str) -> str:
    """Of the frame and not of the run, so that no partition is recorded twice."""
    return record_id("candidate-block", frame.frame_id, declared.pass_id, partition_id)


def block_body(tenant_id: str, frame: Frame, block: Block) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id, "frame_ref": frame.ref.to_json(), "account": block.account.body(),
        "pairs": [[*pair, [list(one) for one in inputs]]
                  for pair, inputs in sorted(block.pairs.items())],
    }  # fmt: skip


def read_blocks(conn: Connection, tenant_id: str, frame: Frame) -> dict[tuple[str, str], Block]:
    """The partitions that are recorded, whichever run searched them."""
    rows = rows_of(frame, empty=not frame.population.inputs)
    names = {block_id(frame, one, name): (one.pass_id, name) for one, name in rows}
    found = {}
    for name, (_, body) in read_records(conn, tenant_id, BLOCK_KIND, list(names)).items():
        account = Account.read(body["account"])
        if body["frame_ref"] != frame.ref.to_json() or (
            account.pass_id, account.partition_id
        ) != names[name]:  # fmt: skip
            raise CommitRefusal("candidate_records_differ", "unavailable", BLOCK_KIND)
        found[names[name]] = Block(account, {
            (left, right): tuple((n, v, d) for n, v, d in inputs)
            for left, right, inputs in body["pairs"]
        })  # fmt: skip
    return found


def read_runs(
    conn: Connection, tenant_id: str, most: int, *, run_id: str | None = None,
    frame_id: str | None = None,
) -> tuple[Run, ...]:  # fmt: skip
    """The tenant's runs, the newest first."""
    rows = conn.execute(_RUNS, (tenant_id, run_id, run_id, frame_id, frame_id, most)).fetchall()
    return tuple(_run(tenant_id, row) for row in rows)


def read_run(conn: Connection, tenant_id: str, run_id: str) -> Run | None:
    return next(iter(read_runs(conn, tenant_id, 1, run_id=run_id)), None)


def _run(tenant_id: str, row: Sequence[Any]) -> Run:
    name, state, at, digest, plan, outcome_digest, outcome, ended = row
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
    return Run(str(name), str(state), at, plan, VersionRef(PLAN_KIND, name, "1", str(digest)),
               outcome, told, ended)  # fmt: skip


def document_of(conn: Connection, tenant_id: str, run: Run, frame: Frame) -> dict[str, Any]:
    """The D202 ``CandidateRun``: what was recorded when it ended, or else what is there so far. One
    that ended says only what its partitions say: they are asked again (check 3 too)."""
    if run.outcome is not None:
        found = dict(run.outcome["run"])
        require_run(found)
        return found
    read = features(conn, tenant_id, frame.population.inputs)
    blocks = read_blocks(conn, tenant_id, frame)
    return compose(run.run_id, frame, read, blocks, "waiting" if run.open else "deferred")


def compose(
    run_id: str, frame: Frame, read: Sequence[Feature], blocks: Mapping[tuple[str, str], Block],
    rest: Rest,
) -> dict[str, Any]:  # fmt: skip
    """The run with a row for every partition of the frame. ``rest``: why the others were not
    searched (``passes.unsearched``)."""
    populations = frame.populations(read)
    ends = {f.entity_id: {"type": named_json(f.type), "identity_scope": f.identity_scope}
            for f in read}  # fmt: skip
    rows = [
        blocks.get((one.pass_id, name)) or unsearched(one, name, populations, rest)
        for one, name in rows_of(frame, empty=not populations.all)
    ]
    return candidate_run(run_id, frame.task_ref, frame.ref, frame.task.relation, ends, rows,
                         frame.generation)  # fmt: skip


__all__ = [
    "JOB_KIND",
    "PAYLOAD_PREFIX",
    "RUNS_MAX",
    "Frame",
    "PolicyStanding",
    "Population",
    "Request",
    "Run",
    "admit",
    "block_body",
    "block_id",
    "compose",
    "database_now",
    "declare_policy",
    "document_of",
    "freeze_population",
    "generation_stands",
    "lock_tenant",
    "policy_stands",
    "read_blocks",
    "read_frame",
    "read_population",
    "read_run",
    "read_runs",
    "rows_of",
]
