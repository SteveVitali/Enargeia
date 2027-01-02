"""No reader tells of what an open repair holds (D202 scenario R18), and the ports of the writer
over the landed owners."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import DependencyGraph
from engine.provenance import (
    LAYER_IDS,
    LAYERS,
    AdapterRegistry,
    LayerReport,
    PropagationRuns,
    ProvenanceAuthority,
    Run,
)
from engine.repair_runs import (
    CurrentBarrier,
    CurrentImpact,
    GraphImpacts,
    Held,
    Installed,
    LayerAnswer,
    PropagationLayers,
    ServingBarriers,
    checked_plan,
    containment_record,
    exact_ref,
    installed,
)
from engine.semantic_acceptance import AssertionIdentity
from tests.support.accepted_questions import QuestionWorld
from tests.support.causal_lineage import LineageWorld, Records, every_domain
from tests.support.causal_lineage import assertion as node
from tests.support.normalization import AT
from tests.support.provenance import (
    CompleteSemantic,
    ScriptedAdapter,
    all_adapters,
    assertion,
    authority,
    barrier,
    budget,
    directive,
    keep,
    manifest,
    rv,
)
from tests.support.release_holds import FixtureHolds
from tests.support.repair_runs import CLEANED, DETECTED, new_plan, node_plan, settled
from tests.support.semantic_eligibility import TENANT
from tests.support.use_policy import DAY, T0, World, evidence


def held_record(plan: Any) -> Installed:
    record = containment_record(plan, [node("a")], detected_at=DETECTED)
    return installed({"artifact": {}} | record)


class Owner:
    """The holds of these containments, as the stored owner answers them."""

    def __init__(self, *plans: Installed, answer: Any = None) -> None:
        self.answer = Held(plans) if answer is None else answer

    def held(self, conn: Any, tenant_id: str) -> Any:
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


def code_of(work: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        work()
    return caught.value.code


CLEAR_B = node_plan("source_correction", held=(node("a"),), known=(node("a"), node("b")))


# --- the readers -----------------------------------------------------------------------------


@pytest.fixture
def questions() -> QuestionWorld:
    world = QuestionWorld()
    world.records.accept("a", "Issued")
    world.records.accept("b", "Closed", scope="B")
    return world


def told_questions(world: QuestionWorld) -> tuple[Any, bool]:
    found = world.reader().reading(world.conn, TENANT, AT).listing()
    return found.question_ids, found.unknown


def test_a_held_assertion_is_untold_like_one_whose_use_ended(questions: QuestionWorld) -> None:
    reading = questions.reader().reading(questions.conn, TENANT, AT)
    question = reading.about("a").question.question_id
    questions.holds = Owner(held_record(CLEAR_B))
    now = questions.reader().reading(questions.conn, TENANT, AT)
    assert code_of(lambda: now.about("a")) == "reconciliation_absent"
    found = now.read(question)
    assert [r.identity.assertion_id for r, _ in found.told] == ["b"] and found.missing


def test_a_repair_opened_after_the_read_stops_its_release(questions: QuestionWorld) -> None:
    found = questions.reader().reading(questions.conn, TENANT, AT).about("a")
    questions.holds = Owner(held_record(node_plan("policy_withdrawal")))
    (now,), _ = questions.reader().released(questions.conn, TENANT, [found], lambda conn: AT)
    assert isinstance(now, CommitRefusal) and now.code == "reconciliation_absent"


@pytest.mark.parametrize(
    "holds",
    [None, Owner(answer=RuntimeError("down")), Owner(answer=object()),
     type("Silent", (), {"held": lambda *a: None})(), FixtureHolds(lambda node: 0)],
)  # fmt: skip
def test_nobody_is_told_while_the_holds_are_unknown(questions: QuestionWorld, holds: Any) -> None:
    questions.holds = holds
    assert told_questions(questions) == ((), True)


def test_a_deadlock_of_the_holds_stays_itself(questions: QuestionWorld) -> None:
    questions.holds = Owner(answer=psycopg.errors.DeadlockDetected())
    with pytest.raises(psycopg.errors.DeadlockDetected):
        told_questions(questions)


def test_an_attachment_is_asked_for_under_its_own_name(questions: QuestionWorld) -> None:
    questions.records.attach("again", "b", "observation-again")
    told = questions.reader().reading(questions.conn, TENANT, AT).about("b").answer().attachments
    (name,) = {ref.id for ref in told}
    questions.holds = FixtureHolds(lambda node: node[1] == name)
    held = questions.reader().reading(questions.conn, TENANT, AT).about("b")
    # Its assertion, which nothing holds, is still told.
    assert held.answer().attachments == () and held.told and not held.missing


def test_a_lineage_leaves_out_what_is_held(lineage: LineageWorld) -> None:
    for name in ("a", "b", "since"):
        lineage.records.accept(name)
    assert len(lineage.reader().reading(lineage.conn, TENANT, AT).listing()[0]) == 3
    lineage.holds = Owner(held_record(CLEAR_B))
    now = lineage.reader().reading(lineage.conn, TENANT, AT)
    assert [r.identity.assertion_id for r in now.listing()[0]] == ["b"]
    assert code_of(lambda: now.about(AssertionIdentity("since", "1"))) == "artifact_absent"


@pytest.fixture
def lineage() -> LineageWorld:
    return LineageWorld()


# --- F6 barriers -----------------------------------------------------------------------------


def standing(**members: Any) -> tuple[ProvenanceAuthority, Any]:
    found = authority(World().registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    found.barriers.propose(barrier("B", **members))
    stands = found.install_barrier("B", rv("B"), [evidence()], T0)
    return found, exact_ref("ServingBarrier", "B", stands.ref.version, stands.record)


def asks(found: ProvenanceAuthority, ref: Any, held: Installed, tenant: str = TENANT) -> Any:
    return ServingBarriers(found.barriers).current(None, tenant, "A", ref, held)  # type: ignore[arg-type]


WHOLE = held_record(node_plan())
PART = held_record(CLEAR_B)


def test_a_barrier_must_withhold_the_whole_of_what_is_held() -> None:
    found, ref = standing(precision="tenant_use", tenant_id=TENANT)
    assert asks(found, ref, WHOLE) == asks(found, ref, PART) == CurrentBarrier(ref)
    assert asks(found, ref, WHOLE, "t2") is None
    assert asks(found, replace(ref, digest="0" * 64), WHOLE) is None
    assert asks(found, replace(ref, version="1"), WHOLE) is None  # not the current version
    assert asks(found, replace(ref, id="none"), WHOLE) is None
    found, ref = standing(precision="tenant_use", tenant_id=TENANT, gates=("notice",))
    assert asks(found, ref, WHOLE) is None
    found, ref = standing(precision="artifact_set", artifacts=[assertion("a")], tenant_id=TENANT)
    assert asks(found, ref, PART) == CurrentBarrier(ref)
    assert asks(found, ref, WHOLE) is None
    wider = held_record(node_plan("conflict", held=(node("a"), node("c")),
                                  known=(node("a"), node("b"), node("c"))))  # fmt: skip
    assert asks(found, ref, wider) is None
    assert asks(found, ref, replace(PART, roots=(node("c"),))) is None  # a root nothing rests on
    # Every node that is named is covered, and yet more is held than anybody named.
    nothing_clear = held_record(
        node_plan("source_correction", held=(node("a"),), known=(node("a"),))
    )
    whole_scope = held_record(node_plan("source_correction", held=(node("a"),), scopes=["B"],
                                        known=(node("a"), node("b"))))  # fmt: skip
    assert asks(found, ref, nothing_clear) is None and asks(found, ref, whole_scope) is None
    found, ref = standing(tenant_id=TENANT)  # by resource: nobody knows which nodes that reaches
    assert asks(found, ref, PART) is None


def test_a_barrier_that_is_only_proposed_withholds_nothing() -> None:
    found = authority(World().registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    proposed = found.barriers.propose(barrier("B", precision="tenant_use", tenant_id=TENANT))
    ref = exact_ref("ServingBarrier", "B", proposed.ref.version, proposed.record)
    current = found.barriers.current("B")
    assert current is not None and current.ref == proposed.ref  # the newest version there is
    assert asks(found, ref, WHOLE) is None


# --- F6 layers -------------------------------------------------------------------------------


@dataclass
class Worked:
    """A layer consumer that worked on the assertion ``a``."""

    scripted: ScriptedAdapter

    def dispose(self, request: Any) -> LayerReport:
        report = self.scripted.dispose(request)
        return replace(report, outcome=dict(report.outcome) | {"affected_refs": [assertion("a")]})


TARGET = {"kind": "AssertionVersion", "id": "a", "version": "1", "digest": "a" * 64}


def worked(
    actions: tuple[str, ...] = ("restrict",), semantic: Any = None, **adapters: Any
) -> tuple[Any, Any, Any]:
    layers = AdapterRegistry()
    for spec in LAYERS:
        scripted = adapters.get(spec.layer_id, ScriptedAdapter())
        layers = layers.with_adapter(spec.layer_id, Worked(scripted))
    found = authority(World().registry, adapters=layers, semantic=semantic or CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A", tenant_id=TENANT))
    found.barriers.propose(barrier("B", precision="tenant_use", tenant_id=TENANT))
    stands = found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN-1", directive(actions=actions), "B", budget(), T0)
    run = found.advance("RUN-1", run.revision, T0 + DAY)
    ref = exact_ref("PropagationRun", "RUN-1", str(run.revision), run.record)
    return found.runs, ref, exact_ref("ServingBarrier", "B", stands.ref.version, stands.record)


def answer(runs: PropagationRuns, ref: Any, stands: Any, layer: str = "P02", **more: Any) -> Any:
    declared = next(a for a in new_plan().plan["obligations"] if a["layer"] == layer)
    action = settled(declared) | {"evidence_refs": [CLEANED, ref.to_json()]}
    action |= {"target_refs": [TARGET]} | more
    return PropagationLayers(runs).answer(None, TENANT, action, stands)  # type: ignore[arg-type]


def test_an_f6_run_answers_for_its_layers_by_exact_reference() -> None:
    runs, ref, stands = worked()
    for layer in LAYER_IDS:
        if not layer.startswith("P08"):
            assert answer(runs, ref, stands, layer[:3]) == LayerAnswer("completed")
    assert answer(runs, ref, stands, "P08") == LayerAnswer("completed", "disposition")
    assert answer(runs, replace(ref, version="1"), stands) is None
    assert answer(runs, replace(ref, digest="0" * 64), stands) is None
    assert answer(runs, ref, replace(stands, id="another")) is None
    assert answer(runs, ref, None) is None
    assert answer(runs, ref, stands, evidence_refs=[CLEANED]) is None
    assert answer(runs, ref, stands, target_refs=[TARGET, TARGET | {"id": "b"}]) is None
    action = settled(new_plan().plan["obligations"][1]) | {"target_refs": [TARGET]}
    action |= {"evidence_refs": [ref.to_json()]}
    asked = PropagationLayers(runs)
    conn: Any = None
    assert asked.answer(conn, TENANT, action, stands) == LayerAnswer("completed")
    assert asked.answer(conn, "t2", action, stands) is None  # the run is another tenant's


def test_an_action_without_a_target_is_answered_by_no_f6_run() -> None:
    """F6 says which artifacts a layer worked on. It cannot show that it covered the scope of a
    whole containment, so nothing is concluded from an empty list of targets."""
    runs, ref, stands = worked()
    assert answer(runs, ref, stands, target_refs=[]) is None


def test_the_current_revision_speaks_wherever_it_stands_in_the_evidence() -> None:
    runs, ref, stands = worked()
    old = replace(ref, version="1", digest="0" * 64)
    for order in ([old, ref], [ref, old]):
        named = [r.to_json() for r in order]
        assert answer(runs, ref, stands, evidence_refs=named) == LayerAnswer("completed")
    assert answer(runs, ref, stands, evidence_refs=[old.to_json()]) is None


def test_a_run_whose_own_impact_is_not_complete_settles_nothing() -> None:
    class Unread:
        def affected(self, nodes: Any, tenant_id: str | None) -> Any:
            return replace(CompleteSemantic().affected(nodes, tenant_id), complete=False)

    runs, ref, stands = worked(semantic=Unread())
    assert runs.current("RUN-1").record["impact_state"] == "incomplete"
    assert answer(runs, ref, stands) is None


def one_run(record: Any, stands: Any) -> tuple[Any, Any]:
    """A hand-made F6 record behind the port, and its exact reference."""
    run = Run(record, 7)
    ref = exact_ref("PropagationRun", run.run_id, "7", record)
    return SimpleNamespace(current=lambda name: run if name == run.run_id else None), ref


def test_every_recipient_duty_is_met_before_the_recipients_are() -> None:
    runs, _, stands = worked()
    record = dict(runs.current("RUN-1").record)
    for states, by in (
        (["fulfilled_to_defined_extent"] * 2, "notice"),
        (["fulfilled_to_defined_extent", "failed"], "disposition"),
        (["unreachable"], "disposition"), ([], "disposition"),
    ):  # fmt: skip
        told = record | {"recipient_repairs": [{"obligation_state": s} for s in states]}
        made, ref = one_run(told, stands)
        assert answer(made, ref, stands, "P08") == LayerAnswer("completed", by)  # type: ignore[arg-type]


def test_two_runs_that_say_different_things_settle_nothing() -> None:
    runs, ref, stands = worked()
    failed = dict(runs.current("RUN-1").record) | {"id": "RUN-2"}
    failed["layer_outcomes"] = [dict(o) | {"state": "failed"} for o in failed["layer_outcomes"]]
    other, second = one_run(failed, stands)
    both: Any = SimpleNamespace(current=lambda n: runs.current(n) or other.current(n))
    for named, said in (([ref], "completed"), ([second], "failed")):
        found = answer(both, ref, stands, evidence_refs=[r.to_json() for r in named])
        assert found == LayerAnswer(said)
    listed = [ref.to_json(), second.to_json()]
    assert answer(both, ref, stands, evidence_refs=listed) is None


def test_a_copy_kept_though_it_is_to_be_deleted_settles_nothing() -> None:
    kept = {LAYER_IDS[1]: ScriptedAdapter("restricted_retained", retained=["RD-keep"])}
    runs, ref, stands = worked(("restrict", "delete"), **kept)
    assert answer(runs, ref, stands) == LayerAnswer("requires_decision")
    runs, ref, stands = worked(("restrict",), **kept)
    assert answer(runs, ref, stands) == LayerAnswer("restricted_retained")
    assert len(LAYERS) == 12


# --- the impact ------------------------------------------------------------------------------


def test_no_impact_is_complete_before_every_domain_answers() -> None:
    """What a completion that rests on a complete impact waits for today: RES04A connects no
    consumer domain, and with all nine connected the same question is answered."""
    records = Records()
    a = records.accept("a")
    records.accept("b")
    base = {"A": 2}
    held = held_record(node_plan("source_correction", held=(a,), known=(a, node("b")), base=base))
    plan: Any = {}
    conn: Any = None
    assert GraphImpacts(DependencyGraph(records)).complete(conn, TENANT, plan, held) is False
    whole = GraphImpacts(DependencyGraph(records, domains=every_domain()))
    assert whole.complete(conn, TENANT, plan, held) is True
    records.accept("c", a)
    freed = held_record(node_plan("source_correction", held=(a,), known=(a, node("c")),
                                  base={"A": 3}))  # fmt: skip
    assert whole.complete(conn, TENANT, plan, freed) is False  # c rests on a and is not held
    assert whole.complete(conn, TENANT, plan, held_record(node_plan(base={}))) is None


def test_the_impact_now_reaches_what_was_accepted_since() -> None:
    """At its own base the plan still holds everything; at the last commits it does not."""
    records = Records()
    a = records.accept("a")
    records.accept("b")
    held = held_record(node_plan("source_correction", held=(a,), known=(a, node("b")),
                                 base={"A": 2}))  # fmt: skip
    connected = GraphImpacts(DependencyGraph(records, domains=every_domain()))
    conn: Any = None
    assert connected.now(conn, TENANT, held) == CurrentImpact(True, frozenset())
    since = records.accept("c", a)
    assert connected.complete(conn, TENANT, {}, held) is True
    assert connected.now(conn, TENANT, held) == CurrentImpact(True, frozenset({(since, "A")}))
    bare = GraphImpacts(DependencyGraph(records)).now(conn, TENANT, held)
    assert bare is not None and not bare.complete  # no consumer domain is connected
    assert connected.now(conn, TENANT, replace(held, roots=())) is None
    # What was accepted after its base is not shown to be clear by a proof at its base.
    other = replace(held, clear=held.clear | {records.accept("d")})
    assert connected.complete(conn, TENANT, {}, other) is False
    assert connected.complete(conn, TENANT, {}, replace(other, base={"A": 4})) is True


def test_the_plan_of_a_repair_says_what_it_holds() -> None:
    held = checked_plan(new_plan()).held
    assert held.whole and held.blocks(node("anything"))
