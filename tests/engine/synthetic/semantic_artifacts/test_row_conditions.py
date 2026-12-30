"""The rows, the identities and the bounds: each is refused where it stands, and a row or a body
that cannot be read is a problem, never an exception and never a pass."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace
from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import OWNED_SELECTORS, selection_problems
from engine.synthetic.semantic_artifacts.bodies import JourneyBodies
from tests.engine.synthetic.mutations import Mutation, drop, put, reverse_members, swap
from tests.engine.synthetic.semantic_artifacts.support import Judge, bodies_of, place, resealed

ROW, IMPORT = "/artifacts/31", "/imports/2"
ROWS: list[Any] = [
    pytest.param(drop("/artifacts/58"), ("inventory:artifacts", "/artifacts", "not 59 rows"),
                 id="rows-missing"),
    pytest.param(swap("/artifacts", 0, 1),
                 ("inventory:artifacts", "/artifacts/0/instance",
                  "not ('nyc-frame', 'ArtifactDescriptor')"), id="rows-reordered"),
    pytest.param(put("/artifacts", {}), ("inventory:artifacts", "/artifacts", "not an array"),
                 id="rows-not-an-array"),
    pytest.param(reverse_members(ROW),
                 ("inventory:artifacts", ROW, "not exactly ('id', 'schema', 'instance')"),
                 id="row-members"),
    pytest.param(put(ROW, None),
                 ("inventory:artifacts", ROW, "not exactly ('id', 'schema', 'instance')"),
                 id="row-null"),
    pytest.param(drop(f"{ROW}/instance/artifact"),
                 ("inventory:artifacts", f"{ROW}/instance", "no artifact identity"),
                 id="row-identity"),
    pytest.param(put(f"{ROW}/id", "other"),
                 ("inventory:artifacts", f"{ROW}/id", "not the body's own identifier"),
                 id="row-id"),
    pytest.param(put(f"{ROW}/schema", "C202-contracts.json#/$defs/SemanticRule"),
                 ("inventory:artifacts", f"{ROW}/schema", "not the body's own kind"),
                 id="row-schema"),
    pytest.param(drop("/imports/21"), ("import:rows", "/imports", "not 22 rows"),
                 id="imports-missing"),
    pytest.param(put("/imports", None), ("import:rows", "/imports", "not an array"),
                 id="imports-not-an-array"),
    pytest.param(drop(f"{IMPORT}/selector"),
                 ("import:rows", IMPORT, "not exactly ('file', 'file_sha256', 'selector', "
                  "'schema_def', 'ref')"), id="import-members"),
    pytest.param(swap("/imports", 1, 2),
                 ("import:rows", f"{IMPORT}/ref", "not program-runtime_ref (ArtifactDescriptor)"),
                 id="imports-reordered"),
    pytest.param(put(f"{IMPORT}/file", "other.json"),
                 ("import:rows", f"{IMPORT}/file", "not C202-contracts.json"), id="import-file"),
    pytest.param(put(f"{IMPORT}/file_sha256", "0" * 64),
                 ("import:rows", f"{IMPORT}/file_sha256", "not the pinned file"),
                 id="import-hash"),
    pytest.param(put(f"{IMPORT}/selector", "/x_review_journey/artifacts/47/instance"),
                 ("import:rows", f"{IMPORT}/selector", "not the body's place"),
                 id="import-selector"),
    pytest.param(put(f"{IMPORT}/schema_def", "SemanticRule"),
                 ("import:rows", f"{IMPORT}/schema_def", "not the body's kind"),
                 id="import-kind"),
    pytest.param(put("/codec", "other"), ("inventory", "/codec", "not the shared text"),
                 id="codec"),
    pytest.param(put("/evidence_class", "observed"),
                 ("inventory", "/evidence_class", "not the shared text"), id="evidence-class"),
]  # fmt: skip


@pytest.mark.parametrize(("mutate", "expected"), ROWS)
def test_a_changed_row_is_refused_where_it_stands(
    judge: Judge, mutate: Mutation, expected: tuple[str, str, str]
) -> None:
    assert JourneyProblem(*expected) in judge(mutate)


@pytest.mark.parametrize("member", ["version", "schema_version", "digest"])
def test_an_import_of_another_identity_has_no_body(judge: Judge, member: str) -> None:
    """The body an import names must be the review journey's exact one, in every member."""
    value = "0" * 64 if member == "digest" else "2"
    found = judge(put(f"{IMPORT}/ref/{member}", value))
    refused = [p for p in found if (p.check, p.pointer) == ("import:rows", f"{IMPORT}/ref")]
    assert [p.detail.startswith("no exact body: ") for p in refused] == [True]


def test_an_import_row_too_many_is_refused(judge: Judge) -> None:
    def append(selection: dict[str, Any]) -> None:
        selection["/imports"].append(dict(selection["/imports"][0]))

    assert JourneyProblem("import:rows", "/imports/22", "not an import of the journey") in judge(
        append
    )


@pytest.mark.parametrize("selector", OWNED_SELECTORS)
def test_a_missing_member_blocks_every_later_check(judge: Judge, selector: str) -> None:
    found = judge(drop(selector))
    assert JourneyProblem("bound", "", "every later check is blocked") in found
    assert {p.check for p in found} == {"inventory", "bound"}


def test_a_member_past_the_bounds_blocks_every_later_check(judge: Judge) -> None:
    deep: Any = "end"
    for _ in range(200):
        deep = [deep]
    found = judge(put(place("nyc-program", "/note"), deep))
    assert JourneyProblem("bound", "", "every later check is blocked") in found


@pytest.mark.parametrize("value", [None, [], "text", 7], ids=["null", "array", "text", "number"])
def test_a_selection_that_is_no_object_is_refused(value: Any) -> None:
    found, outcomes = selection_problems(value, None)
    assert JourneyProblem("inventory", "", "the selection is not an object") in found
    assert outcomes == []


@pytest.mark.parametrize("value", [None, [], "text", 7, {}])
@pytest.mark.parametrize("name", ["nyc-mapping", "nyc-activation", "nyc-closure", "join-BIN"])
def test_a_body_that_cannot_be_read_is_reported(judge: Judge, name: str, value: Any) -> None:
    found = judge(put(place(name), value))
    assert JourneyProblem("inventory:artifacts", place(name), "no artifact identity") in found
    assert any(p.detail.startswith("unevaluable: KeyError") for p in found)


@pytest.mark.parametrize("rest", ["", "/task_policy_ref", "/scope", "/effective_at"])
@pytest.mark.parametrize("value", [None, [], 7], ids=["null", "array", "number"])
def test_a_member_of_another_type_never_passes(judge: Judge, rest: str, value: Any) -> None:
    pointer = place("nyc-activation", rest or "/evaluation_refs")
    found = judge(resealed(put(pointer, value)))
    assert "schema:ActivationBinding" in {p.check for p in found}


def test_an_unavailable_review_journey_leaves_no_import(
    semantic_selection: dict[str, Any],
) -> None:
    """Without the review journey no imported body exists: every import says so and the checks
    that need them are refused, so nothing passes as complete."""
    found, _ = selection_problems(semantic_selection, None)
    why = "unavailable: no review journey was given"
    assert found[0] == JourneyProblem("import:source", "/imports", why)
    missing = [p for p in found if p.detail == "the imported body is unavailable"]
    assert [p.pointer for p in missing] == [f"/imports/{i}/ref" for i in range(22)]
    assert "reference:bodies" in {p.check for p in found}
    assert "no other activation to compare with" in {p.detail for p in found}


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        pytest.param({"realm": "production"}, "not the synthetic review journey", id="realm"),
        pytest.param({"runtime_authority": True}, "not the synthetic review journey",
                     id="authority"),
        pytest.param({"parsed": SimpleNamespace(source=SimpleNamespace(path="x", sha256="0"))},
                     "not the synthetic review journey", id="source"),
        pytest.param({"parsed": None}, "not a review journey", id="shape"),
    ],
)  # fmt: skip
def test_another_journey_is_unavailable(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture,
    changes: dict[str, Any], why: str,
) -> None:  # fmt: skip
    members = ("realm", "runtime_authority", "parsed", "registry")
    given: Any = SimpleNamespace(**{m: getattr(journey_fixture, m) for m in members} | changes)
    found, _ = selection_problems(semantic_selection, given)
    assert found[0].check == "import:source"
    assert found[0].detail.startswith(f"unavailable: {why}")


def test_a_journey_whose_attribute_fails_is_unavailable(
    semantic_selection: dict[str, Any],
) -> None:
    """Whatever a given object raises when it is read, it is no review journey: a problem."""

    class Failing:
        @property
        def realm(self) -> str:
            raise RuntimeError("gone")

    given: Any = Failing()
    found, _ = selection_problems(semantic_selection, given)
    why = "unavailable: not a review journey: RuntimeError: gone"
    assert found[0] == JourneyProblem("import:source", "/imports", why)


class _EqualToAny:
    def __eq__(self, other: object) -> bool:
        return True

    __hash__ = None  # type: ignore[assignment]


def _relabelled(record: Any) -> Any:
    return SimpleNamespace(
        identity=dataclasses.replace(record.identity, version="2"), body=record.body
    )


def _changed(record: Any) -> Any:
    return SimpleNamespace(identity=record.identity, body=lambda: {**record.body(), "x": 1})


@pytest.mark.parametrize(
    ("answer", "why"),
    [
        pytest.param(_relabelled, "the registry answered another identity", id="identity"),
        pytest.param(
            lambda r: SimpleNamespace(identity=_EqualToAny(), body=r.body),
            "the registry answered another identity",
            id="identity-type",
        ),
        pytest.param(_changed, "not the committed body", id="body"),
        pytest.param(lambda record: None, "AttributeError", id="no-record"),
        pytest.param(lambda record: 1 / 0, "ZeroDivisionError", id="failing"),
    ],
)
def test_a_registry_answer_is_held_to_the_committed_bytes(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture, answer: Any, why: str
) -> None:
    """The caller's registry only locates a body: another identity or body is refused."""

    class Registry:
        def resolve(self, ref: Any) -> Any:
            return answer(journey_fixture.registry.resolve(ref))

    given: Any = SimpleNamespace(
        realm=journey_fixture.realm, runtime_authority=False, parsed=journey_fixture.parsed,
        registry=Registry(),
    )  # fmt: skip
    found, _ = selection_problems(semantic_selection, given)
    refused = [p for p in found if p.check == "import:rows"]
    assert [p.pointer for p in refused] == [f"/imports/{i}/ref" for i in range(22)]
    assert all(why in p.detail for p in refused)


def test_the_workload_files_are_hashed(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    """The bound charter and workload manifest are the committed bytes; others are refused."""
    found, _ = selection_problems(semantic_selection, journey_fixture, read=lambda path: b"other")
    assert {p.check for p in found} == {"file:workload_binding"}
    assert len(found) == 2


def test_the_first_body_answers_to_an_identity_or_a_name_given_twice(
    semantic_selection: dict[str, Any], journey_fixture: PopulatedFixture
) -> None:
    """In the journey's order: a later body of the same identity, or name, never takes its place."""
    bodies = bodies_of(semantic_selection, journey_fixture)
    first = bodies.of_kind("TaskPolicyVersion")[0]
    again = dataclasses.replace(first, pointer="/again")
    twice = JourneyBodies.of([*bodies.owned, again], bodies.imported)
    assert twice.find(first.ref) is first
    assert twice.named(first.kind, first.id) is first
    with pytest.raises(KeyError, match="2 TaskPolicyVersion bodies, not one"):
        twice.only("TaskPolicyVersion")
