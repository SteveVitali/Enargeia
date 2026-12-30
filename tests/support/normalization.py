"""Builders of the native normalization tests.

``NormalizationWorld`` puts ``engine.normalization`` over the pinned C202 review journey
(``JourneyChain``: activation, program, join, emission rules), the pinned D201 handles and batches
and the D202 request of schema example 32. ``Native``, ``Jobs``, ``Runs`` and ``Facts`` are
synthetic owners: each keeps what it was asked, raises for a name in ``fails`` and otherwise answers
exactly the fixture. What no input artifact states (output grain, why an extent is unknown, relation
scope, evidence locators, lineage manifest) is read from the expected result of example 33 and is
therefore no evidence that the kernel produces it. Synthetic realm only.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.codec import owner_digest
from engine.execution import CurrentContext, ExecutionRefusal
from engine.interpreter import RuntimeRefusal
from engine.native_acceptance import BatchInspection
from engine.native_handles import HandleView
from engine.native_handles.reads import Attachment
from engine.normalization import (
    EmissionWords,
    JobHeld,
    Normalization,
    NormalizationRun,
    RecordedRun,
    StoredJobs,
    StoredNative,
    database_clock,
)

from .canonical_commits import FixtureUse, _d201, _d202, available_witness
from .interpreter import pinned_inputs
from .native_handles import NativeWorld, journey
from .semantic_eligibility import (
    EFFECT,
    PROGRAM,
    TENANT,
    FakeConnection,
    JourneyChain,
    fixture_digest,
    journey_chain,
    standing_chain,
)

Doc = dict[str, Any]
REQUEST, RESULT = 32, 33
PERMIT, LICENCE = "native-v2-1", "native-licence-v2-1"
PERMIT_BATCH, LICENCE_BATCH = "native-batch-v2-1", "native-licence-batch-v2-1"
PERMIT_RECORD, LICENCE_RECORD = "source-record-permit-0007", "source-record-licence-L001"
STREAMS = {"permit-profile-1": ("permit-stream", "1"), "licence-profile-1": ("licence-stream", "1")}
AT = datetime(2026, 11, 12, 12, 16, 5, tzinfo=UTC)  # five seconds after the fixture's inference
UNTIL = "2099-01-01T00:00:00Z"
CLAIMED = datetime(2026, 11, 12, 12, 15, 30, tzinfo=UTC)


def request_document() -> Doc:
    return copy.deepcopy(_d202()["schema_examples"][REQUEST]["instance"])


def expected_result() -> Doc:
    return copy.deepcopy(_d202()["schema_examples"][RESULT]["instance"])


def refingerprinted(request: Doc) -> Doc:
    request["request_fingerprint"] = owner_digest("normalize-effect/1", request).hex
    return request


def _handle_body(index: int) -> Doc:
    (found,) = [
        e["instance"] for e in _d201()["schema_examples"] if e["id"] == f"new-native-handle-{index}"
    ]
    return copy.deepcopy(found)


@dataclass
class Asked:
    fails: set[str] = field(default_factory=set)
    answers: dict[str, Any] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)
    before: Callable[[str], None] | None = None

    def ask(self, name: str, answer: Callable[[], Any]) -> Any:
        self.asked.append(name)
        if self.before is not None:
            self.before(name)
        if name in self.fails:
            raise ConnectionError(f"synthetic: {name} is unreachable")
        return self.answers[name] if name in self.answers else answer()


@dataclass
class Native(Asked):
    """The accepted batches, handles and registered bindings of the D201 native trace."""

    batches: dict[str, Doc] = field(default_factory=dict)
    handles: dict[str, Doc] = field(default_factory=dict)
    bindings: dict[str, Doc] = field(default_factory=dict)
    # accepted corrections in other batches, as (correction, corrected)
    corrected: list[tuple[str, str]] = field(default_factory=list)

    @classmethod
    def fixture(cls) -> Native:
        native = cls()
        accepted: Any = journey("native_acceptance_sidecars")
        sidecars = {s["batch_id"]: s for s in accepted}
        for scope, batch, observation, i in (
            ("A", "primary_native_batch", "primary_native_observation", 0),
            ("B", "complementary_native_batch", "complementary_native_observation", 1),
        ):
            body, observed = journey(batch), journey(observation)
            native.batches[body["id"]] = {
                "scope_id": scope, "batch": body, "observations": [observed],
                "store_binding": sidecars[body["id"]], "completeness": "complete_in_frame",
            }  # fmt: skip
            handle = _handle_body(i)
            native.handles[handle["id"]] = {
                "scope_id": scope, "sequence": 1, "verified": True, "body": handle,
                "attachments": [(observed["id"], body["id"], scope, 1)],
            }  # fmt: skip
        for binding in request_document()["execution_request"]["native_subject_bindings"]:
            native.bindings[binding["observation_id"]] = binding
        return native

    def add(self, observation_id: str, like: str, record_id: str | None = None) -> Doc:
        """Another observation like ``like`` in the same batch and stream (of a new record, or
        of the same one); returns its body to edit. Its binding is ``self.bindings``'s."""
        held = next(b for b in self.batches.values()
                    if like in [o["id"] for o in b["observations"]])  # fmt: skip
        body: Doc = copy.deepcopy(next(o for o in held["observations"] if o["id"] == like))
        body["id"] = observation_id
        held["observations"].append(body)
        held["batch"]["observation_refs"].append(observation_id)
        binding = copy.deepcopy(self.bindings[like])
        binding["observation_id"] = observation_id
        source = binding["source_subject"]["id"]
        if record_id is not None:
            self.handles[record_id] = copy.deepcopy(self.handles[source])
            self.handles[record_id]["body"]["id"] = record_id
            self.handles[record_id]["attachments"] = []
            binding["source_subject"]["id"] = source = record_id
        self.handles[source]["attachments"].append(
            (observation_id, held["batch"]["id"], held["scope_id"], 1)
        )
        self.bindings[observation_id] = binding
        return body

    def observation(self, observation_id: str) -> Doc:
        found: Doc = next(
            o for b in self.batches.values() for o in b["observations"] if o["id"] == observation_id
        )
        return found

    def batch(self, conn: Any, tenant_id: str, batch_id: str) -> Any:
        def answer() -> BatchInspection | None:
            held = self.batches.get(batch_id)
            if held is None or tenant_id != TENANT:
                return None
            return BatchInspection(
                held["scope_id"],
                copy.deepcopy({k: v for k, v in held.items() if k != "scope_id"}),
            )

        return self.ask("batch", answer)

    def handle(self, conn: Any, tenant_id: str, record_id: str) -> Any:
        def answer() -> HandleView | None:
            held = self.handles.get(record_id)
            if held is None or tenant_id != TENANT:
                return None
            attached = tuple(Attachment(f"at-{a[0]}", *a) for a in held["attachments"])
            return HandleView(record_id, f"storage-{record_id}", held["scope_id"],
                              held["sequence"], "0" * 64, "G1", held["verified"], attached,
                              copy.deepcopy(held["body"]))  # fmt: skip

        return self.ask("handle", answer)

    def binding(self, conn: Any, source_record_id: str, observation_id: str) -> Any:
        return self.ask("binding", lambda: copy.deepcopy(self.bindings.get(observation_id)))

    def corrections(self, conn: Any, tenant_id: str, observation_ids: Sequence[str]) -> Any:
        return self.ask("corrections", lambda: list(self.corrected))

    def coherent(self, conn: Any, vector: Sequence[tuple[str, int]]) -> Any:
        return self.ask("coherent", lambda: True)


@dataclass
class Jobs(Asked):
    effect_key: str = "program-1:native-batch-v2-1"
    root: str = "fixture-root"
    cancellation: str = "cancel-A"
    generation: int = 3
    claimed_at: Any = CLAIMED
    fence: int = 1
    scope: str = "A"

    def held(self, conn: Any, job_id: str, fence: int, context: CurrentContext) -> Any:
        def answer() -> JobHeld:
            if (job_id, context.scope_id, context.tenant_id) != ("job-A", self.scope, TENANT):
                raise ExecutionRefusal("unknown_job", job_id)
            if fence != self.fence:
                raise ExecutionRefusal("stale_fence", job_id)
            return JobHeld(self.effect_key, self.root, self.cancellation, self.generation,
                           self.claimed_at)  # fmt: skip

        return self.ask("held", answer)


@dataclass
class Runs(Asked):
    rows: dict[tuple[str, str], RecordedRun] = field(default_factory=dict)

    def recorded(self, conn: Any, tenant_id: str, effect_key: str) -> Any:
        return self.ask("recorded", lambda: self.rows.get((tenant_id, effect_key)))

    def record(self, conn: Any, tenant_id: str, run: RecordedRun, request: Any) -> None:
        def keep() -> None:
            if (tenant_id, run.effect_key) in self.rows:
                raise RuntimeError("the effect is recorded")
            self.rows[(tenant_id, run.effect_key)] = run

        self.ask("record", keep)


@dataclass
class Facts(Asked):
    scope: Doc = field(default_factory=dict)
    head: list[tuple[str, int]] = field(default_factory=lambda: [("A", 1), ("B", 1)])
    authority: dict[str, tuple[str, str]] = field(default_factory=dict)  # by observation
    outside: set[str] = field(default_factory=set)  # observations of another jurisdiction
    lineages: list[Any] = field(default_factory=list)

    def knowledge_head(self, conn: Any, tenant_id: str, name: str) -> Any:
        return self.ask(
            "knowledge_head", lambda: list(self.head) if name == "AB-native-head" else None
        )

    def streams(self, realm: str, tenant_id: str, profile_ref: Mapping[str, Any]) -> Any:
        def answer() -> frozenset[Any] | None:
            stream = STREAMS.get(str(profile_ref["id"]))
            return None if stream is None else frozenset({stream})

        return self.ask("streams", answer)

    def placed(self, realm: str, tenant_id: str, observation: Mapping[str, Any]) -> Any:
        def answer() -> Doc:
            scope = copy.deepcopy(self.scope)
            if observation["id"] in self.outside:
                scope["jurisdictions"] = ["another-jurisdiction"]
            return scope

        return self.ask("placed", answer)

    def key_authority(
        self, realm: str, tenant_id: str, observation: Mapping[str, Any], selector: str
    ) -> Any:
        stated = ("synthetic-publisher:permits", "synthetic-publisher")
        return self.ask("key_authority", lambda: self.authority.get(observation["id"], stated))

    def words(self, realm: str, tenant_id: str, rule_ref: Mapping[str, Any]) -> Any:
        def answer() -> EmissionWords | None:
            for proposal in expected_result()["emission_batch"]["proposals"]:
                if proposal["emission_rule_ref"]["id"] == rule_ref["id"]:
                    value = proposal["value"]["value"]
                    return EmissionWords(
                        proposal["output_grain"], proposal["valid_extent"]["uncertainty_reason"],
                        value.get("relation_scope"),
                    )  # fmt: skip
            return None

        return self.ask("words", answer)

    def locator(
        self, conn: Any, tenant_id: str, observation_id: str, batch_id: str, selector: str
    ) -> Any:
        def answer() -> Doc:
            held = [e for p in expected_result()["emission_batch"]["proposals"]
                    for e in p["support"]]  # fmt: skip
            like = next((e for e in held if e["selector"] == selector), held[0])
            out: Doc = copy.deepcopy(like)
            out["observation_ref"]["id"], out["batch_ref"]["id"] = observation_id, batch_id
            out["selector"] = selector
            field_name = selector.rsplit("/", 1)[1]
            out["locator_ref"]["id"] = f"{observation_id}-locator-{field_name}"
            return out

        return self.ask("locator", answer)

    def lineage(self, conn: Any, tenant_id: str, run_id: str, edges: Any) -> Any:
        self.lineages.append(copy.deepcopy(edges))
        return self.ask("lineage", lambda: expected_result()["lineage_manifest_ref"])


@dataclass
class ChainRules:
    """The journey's rules and registry under the chain's own fixture identities."""

    chain: JourneyChain
    asked: list[str] = field(default_factory=list)

    def _exact(self, ref: Mapping[str, Any], pointer: str) -> Doc:
        self.asked.append(str(ref["id"]))
        body = self.chain.records.get(str(ref["id"]))
        if body is None or body["artifact"]["kind"] != ref["kind"]:
            raise RuntimeRefusal("absent", "reference_not_recorded", pointer)
        if fixture_digest(body) != ref["digest"]:
            raise RuntimeRefusal("stale", "reference_not_current", pointer)
        return copy.deepcopy(body)

    def transform(self, ref: Mapping[str, Any], operator: str, pointer: str) -> Doc:
        return self._exact(ref, pointer)

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Doc:
        return self.rule(ref, "condition", pointer)

    def rule(self, ref: Mapping[str, Any], kind: str, pointer: str) -> Doc:
        body = self._exact(ref, pointer)
        if body["body"]["kind"] != kind:
            raise RuntimeRefusal("invalid", "rule_kind_mismatch", pointer)
        return body

    def registry(self, ref: Mapping[str, Any], pointer: str) -> Doc:
        return self._exact(ref, pointer)

    def judge(self, citations: Any) -> None:
        return None

    def rejudge(self, acts: Any, charge: Callable[[Any, int], None]) -> None:
        for act in acts:
            charge(act, 1)


@dataclass
class NormalizationWorld:
    chain: JourneyChain = field(default_factory=journey_chain)
    native: Any = field(default_factory=Native.fixture)
    jobs: Any = field(default_factory=Jobs)
    runs: Runs = field(default_factory=Runs)
    facts: Facts = field(default_factory=Facts)
    use: FixtureUse | None = field(default_factory=FixtureUse)
    conn: Any = field(default_factory=FakeConnection)
    request: Doc = field(default_factory=request_document)
    ticks: list[datetime] = field(default_factory=list)  # the clock's next answers, then ``at``
    at: datetime = AT
    clock: Callable[[Any], datetime] | None = None
    changes: Doc = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.facts.scope:
            self.facts.scope = copy.deepcopy(self.chain.records["activation-1"]["scope"])

    @property
    def execution(self) -> Doc:
        found: Doc = self.request["execution_request"]
        return found

    def now(self, conn: Any) -> datetime:
        return self.ticks.pop(0) if self.ticks else self.at

    def include(self, *observation_ids: str) -> None:
        """Ask for these observations too, under their registered bindings (one more allowed
        record each)."""
        self.request["limits"]["max_input_records"] += len(observation_ids)
        for name in observation_ids:
            self.execution["observation_ids"].append(name)
            self.execution["native_subject_bindings"].append(
                copy.deepcopy(self.native.bindings[name])
            )

    def program(self, edit: Callable[[Doc], Any], name: str = PROGRAM) -> None:
        """Reseal one record of the chain and name the resealed chain in the request."""
        self.chain.reseal(name, edit)
        self.rebind()

    def rebind(self) -> None:
        self.request["execution_request"] = self.chain.current(self.execution)

    def kernel(self) -> Normalization:
        members: Doc = {
            "realm": self.chain.realm, "effect": EFFECT, "eligibility": self.chain.check(),
            "native": self.native, "jobs": self.jobs,
            "rules": lambda realm, tenant: ChainRules(self.chain), "pinned": pinned_inputs(),
            "control": available_witness, "use": self.use, "runs": self.runs, "facts": self.facts,
            "clock": self.clock or self.now,
        }  # fmt: skip
        return Normalization(**(members | self.changes))

    def run(
        self, *, exact: bool = False, tenant_id: str = TENANT, scope: str = "A"
    ) -> NormalizationRun:
        """Run the request, refingerprinted unless ``exact``."""
        request = self.request if exact else refingerprinted(self.request)
        return self.kernel().run(self.conn, request, tenant_id=tenant_id, scope_id=scope)


def stored_world(native: NativeWorld) -> NormalizationWorld:
    """``execution-AB`` over ``native``'s own database rows, job kernel and clock: its registered
    records (``accept`` first), and ``job-A`` a claimed kernel child of the native job. The
    activation chain, the facts and the run effect store stay fixtures; every fixture interval is
    moved to end in 2099 because the database's clock is the real one."""
    chain = standing_chain(UNTIL)
    chain.tenant = native.tenant
    native.semantic_job("job-A", "A", "native-job-A", "cancel-A", "program-1:native-batch-v2-1")
    world = NormalizationWorld(
        chain=chain, native=StoredNative(), jobs=StoredJobs(), conn=native.conn,
        clock=database_clock,
    )  # fmt: skip
    world.rebind()
    world.request["limits"]["expires_at"] = UNTIL
    evaluation = world.execution["current_policy_binding"]["f1_evaluation"]
    evaluation["valid_until"] = evaluation["request_scope"]["valid_until"] = UNTIL
    infer_now(world)
    return world


def infer_now(world: NormalizationWorld) -> None:
    """The request's inference at the database's clock, as a worker states it when it starts."""
    moment = database_clock(world.conn).astimezone(UTC)
    world.execution["inference_at"] = moment.isoformat().replace("+00:00", "Z")


def later(seconds: float) -> datetime:
    return AT + timedelta(seconds=seconds)
