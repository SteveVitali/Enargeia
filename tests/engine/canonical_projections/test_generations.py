"""What names a generation, and what a repeat and a comparison of it say (ADR-318 §3)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, seal_artifact
from engine.canonical_projections import (
    BUILT,
    ROW_QUERY,
    Bounds,
    build,
    compare,
    current_generation,
    epochs_at_build,
    generations,
    read_generation,
    record_store,
    restore,
)
from engine.canonical_projections.generations import generation_id_of
from engine.semantic_acceptance import asked_entry
from tests.support.canonical_projections import (
    AT,
    BUILDER,
    TENANT,
    ScriptedProjections,
    body,
    edge_of,
    head_ref,
    read_row,
)
from tests.support.change_cases import decimal

CUT = (("A", 1),)
ROWS = (read_row("a", body()), read_row("b", body("source_link")))
IN_M2 = body("decimal", decimal("7", unit="m2"))
UNIT = asked_entry(IN_M2, "decimal")
assert UNIT is not None
BEFORE = read_row("c", IN_M2, absent=[UNIT])  # its unit was not registered then


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> ScriptedProjections:
    return ScriptedProjections(monkeypatch, ROWS)


def made(stored: Any, **options: Any) -> Any:
    options = dict[str, Any]({"capabilities": ROW_QUERY, "now": AT} | options)
    return build(stored.conn, TENANT, CUT, BUILDER, **options)


def with_unit(stored: Any, *, registered: bool) -> None:
    """A third row, whose unit is registered or is not yet."""
    row = read_row("c", IN_M2) if registered else BEFORE
    stored.rows, stored.edges = [*ROWS, row], [edge_of(r) for r in (*ROWS, row)]
    stored.missing = set() if registered else {UNIT}


def test_the_name_is_of_the_work() -> None:
    name = generation_id_of(TENANT, CUT, BUILT)
    assert name == generation_id_of(TENANT, CUT, BUILT)
    others = {generation_id_of("t2", CUT, BUILT), generation_id_of(TENANT, (("A", 2),), BUILT),
              generation_id_of(TENANT, (*CUT, ("B", 1)), BUILT),
              generation_id_of(TENANT, CUT, BUILT[:2])}  # fmt: skip
    assert len(others) == 4 and name not in others


def test_another_projection_version_is_another_generation(monkeypatch: pytest.MonkeyPatch) -> None:
    name = generation_id_of(TENANT, CUT, BUILT)
    monkeypatch.setattr(generations, "VERSION", "assertion-index/3")
    assert generation_id_of(TENANT, CUT, BUILT) != name


def test_a_repeat_that_would_differ_is_refused(stored: Any) -> None:
    first = made(stored)
    again = made(stored)
    assert again.resumed and again.generation == first.generation
    stored.edges = stored.edges[:1]
    with pytest.raises(CommitRefusal) as caught:
        made(stored)
    assert (caught.value.disposition, caught.value.code) == ("conflict", "generation_differs")
    assert "lineage_index" in str(caught.value) and len(stored.conn.generations) == 1


def test_only_rows_that_are_not_projected_are_written_again(stored: Any) -> None:
    sound = made(stored)
    assert (sound.rewritten, stored.projected) == (0, [])
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    again = made(stored)
    assert (again.rewritten, stored.projected) == (1, ["b"]) and again.coverage.projected
    assert again.resumed and again.generation == sound.generation


@pytest.mark.parametrize("refuses", ["predicate_unregistered", "index_row_refused"])
def test_a_body_that_cannot_be_projected_stops_the_build(stored: Any, refuses: str) -> None:
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    stored.refuses = refuses
    with pytest.raises(CommitRefusal, match="projection_incomplete") as caught:
        made(stored)
    assert refuses in str(caught.value) and not stored.conn.artifacts


def test_a_caller_that_may_not_go_on_stops_between_the_steps(stored: Any) -> None:
    stored.rows[1] = read_row("b", body("source_link"), linked=None)

    def beat() -> None:
        raise TimeoutError

    with pytest.raises(TimeoutError):
        made(stored, beat=beat)
    assert not stored.projected and not stored.conn.artifacts


def test_a_registration_gives_another_revision_and_leaves_the_first(stored: Any) -> None:
    """ADR-321 §2: the body can be held now, and the first generation says what it said."""
    with_unit(stored, registered=False)
    first = made(stored)
    assert first.coverage.counts["native_only"] == 1 and made(stored).resumed
    stored.missing = set()
    second = made(stored)
    assert (second.resumed, second.rewritten, stored.projected) == (False, 1, ["c"])
    assert second.coverage.counts["native_only"] == 0
    assert second.generation.generation_id == f"{first.generation.generation_id}-2"
    assert made(stored).generation == second.generation and made(stored).resumed
    assert read_generation(stored.conn, TENANT, first.generation.generation_id) == first.generation
    assert current_generation(stored.conn, TENANT, CUT) == second.generation
    assert compare(stored.conn, TENANT, first.generation).differing == ("pg_serving",)


def test_a_build_that_would_change_a_published_heads_rows_is_refused(stored: Any) -> None:
    """Index rows are in place, so the newer generation has them and the head does not
    (ADR-323 §3)."""
    with_unit(stored, registered=False)
    stored.conn.heads["release-1"] = made(stored).generation.generation_id
    assert made(stored).resumed  # nothing was written
    stored.missing = set()
    with pytest.raises(CommitRefusal, match="release_rests_on_rows") as caught:
        made(stored)
    assert caught.value.disposition == "conflict"


def test_a_release_that_is_named_gives_way_and_no_other(stored: Any) -> None:
    with_unit(stored, registered=False)
    held = made(stored).generation.generation_id
    stored.conn.heads |= {"release-1": held, "release-2": held}
    for named in (head_ref("release-1"), head_ref("release-2", "0" * 64)):
        with_unit(stored, registered=False)  # what PostgreSQL gives back with the transaction
        stored.missing = set()
        with pytest.raises(CommitRefusal, match="release_rests_on_rows"):
            made(stored, yielding=[named])
    with_unit(stored, registered=False)
    stored.missing, stored.conn.heads = set(), {"release-1": held}
    assert made(stored, yielding=[head_ref("release-1")]).rewritten == 1


@pytest.mark.parametrize("damaged", [{}, {"projection_receipt_ref": "another"}])
def test_rows_are_written_again_as_the_generation_had_them(
    stored: Any, damaged: dict[str, Any]
) -> None:
    """The registry has the unit by now. The row was written with it, or is damaged."""
    with_unit(stored, registered=False)
    first = made(stored).generation
    stored.missing = set()
    stored.rows[2] = read_row("c", IN_M2, **damaged)
    done = restore(stored.conn, TENANT, first, BUILDER, now=AT)
    assert (done.resumed, done.rewritten, done.generation) == (True, 1, first)
    assert stored.rows[2] == BEFORE
    assert compare(stored.conn, TENANT, first).differing == ()
    assert len(stored.conn.generations) == 1


def test_another_definition_under_the_same_name_is_another_revision(stored: Any) -> None:
    """No row changes, and the generation says which definitions it rests on."""
    with_unit(stored, registered=True)
    first = made(stored).generation
    stored.digests = {UNIT: "2" * 64}
    second = made(stored)
    assert not second.resumed and second.rewritten == 0
    assert [c["digest"] for c in second.generation.components] == [
        c["digest"] for c in first.components
    ]
    stored.digests = {}
    assert made(stored).generation == first  # an earlier revision whose registry is back


def test_a_restore_that_cannot_give_the_same_is_refused(stored: Any) -> None:
    held = made(stored).generation
    stored.edges = []
    with pytest.raises(CommitRefusal, match="generation_differs"):
        restore(stored.conn, TENANT, held, BUILDER, now=AT)


@pytest.mark.parametrize("state", ["failed", "abandoned"])
def test_a_generation_that_was_given_up_is_neither_found_nor_numbered_again(
    stored: Any, state: str
) -> None:
    first = made(stored).generation
    stored.conn.states[first.generation_id] = state
    assert current_generation(stored.conn, TENANT, CUT) is None
    second = made(stored)
    assert not second.resumed
    assert second.generation.generation_id == f"{first.generation_id}-2"


@pytest.mark.parametrize(
    "harm",
    [lambda a: a.pop("artifact"), lambda a: a.update(rows={}), lambda a: a["registry"].clear()],
)
def test_an_account_that_is_not_the_recorded_one_is_refused(stored: Any, harm: Any) -> None:
    held = made(stored).generation
    harm(stored.conn.artifacts["GenerationAccount", held.generation_id])
    for again in (
        lambda: made(stored),
        lambda: restore(stored.conn, TENANT, held, BUILDER, now=AT),
    ):
        with pytest.raises(CommitRefusal, match="generation_records_differ"):
            again()


@pytest.mark.parametrize(
    "harm",
    [
        lambda a: a["ValidationReceipt"].update(checks=[]),
        lambda a: a["ValidationReceipt"].pop("component_digest"),
        lambda a: a["GenerationManifest"].update(account_id="another"),  # no row mirrors it
        lambda a: a["GenerationManifest"]["components"][0].update(digest="0" * 64),
    ],
)
def test_a_generation_is_not_told_beside_an_altered_receipt_or_manifest(
    stored: Any, harm: Any
) -> None:
    held = made(stored).generation
    kept = stored.conn.artifacts
    harm({"ValidationReceipt": kept["ValidationReceipt", f"{held.generation_id}:key_index"],
          "GenerationManifest": kept["GenerationManifest", held.generation_id]})  # fmt: skip
    for name in (held.generation_id, None):
        with pytest.raises(CommitRefusal, match="generation_records_differ"):
            read_generation(stored.conn, TENANT, name)


def sealed_again(stored: Any, kind: str, name: str, **changes: Any) -> str:
    """The record with ``changes`` and a digest that is right for them."""
    body = {k: v for k, v in stored.conn.artifacts[kind, name].items() if k != "artifact"}
    sealed = seal_artifact(body | changes, kind, name)
    stored.conn.artifacts[kind, name] = sealed
    digest = stored.conn.digests[kind, name] = str(sealed["artifact"]["digest"])
    return digest


def test_the_epoch_of_each_scope_is_kept_as_the_build_found_it(stored: Any) -> None:
    """ADR-330 §7. Nobody is told of it here: the candidate of the generation says it."""
    stored.conn.epochs["A"] = 4
    held = made(stored).generation
    stored.conn.epochs["A"] = 5
    assert made(stored).resumed
    assert epochs_at_build(stored.conn, held.ref) == {"A": 4}
    assert "policy_epochs" not in held.body()
    sealed_again(stored, "GenerationAccount", held.generation_id, policy_epochs=None)
    with pytest.raises(CommitRefusal, match="build_epoch_unstated"):
        epochs_at_build(stored.conn, held.ref)
    again = made(stored)  # the same work at the same commits, and its account says it
    assert (again.resumed, again.rewritten) == (False, 0)
    assert again.generation.generation_id == f"{held.generation_id}-2"
    assert epochs_at_build(stored.conn, again.generation.ref) == {"A": 5}
    assert made(stored).generation == again.generation
    assert read_generation(stored.conn, TENANT, held.generation_id) == held


def test_an_account_of_another_generation_stands_for_none(stored: Any) -> None:
    held = made(stored).generation
    another = held.ref.to_json() | {"id": "another"}
    sealed_again(stored, "GenerationAccount", held.generation_id, generation_ref=another)
    with pytest.raises(CommitRefusal, match="generation_records_differ"):
        made(stored)


def test_a_manifest_names_the_vector_that_its_components_are_of(stored: Any) -> None:
    """Sealed rightly, and its row names it: only the vector is not the one of the digest."""
    name = made(stored).generation.generation_id
    vector = [{"scope_id": "A", "sequence": 9}]
    digest = sealed_again(stored, "GenerationManifest", name, vector=vector)
    row = list(stored.conn.generations[name])
    stored.conn.generations[name] = (*row[:2], digest, *row[3:])
    with pytest.raises(CommitRefusal, match="generation_records_differ"):
        read_generation(stored.conn, TENANT, name)


def test_a_generation_whose_receipt_is_gone_is_not_told(stored: Any) -> None:
    held = made(stored).generation
    del stored.conn.artifacts["ValidationReceipt", f"{held.generation_id}:pg_serving"]
    with pytest.raises(CommitRefusal, match="generation_records_differ"):
        read_generation(stored.conn, TENANT, held.generation_id)


def test_the_index_is_judged_by_the_generation_of_its_own_vector(stored: Any) -> None:
    """Built earlier than the newest: the release owner may build any vector (ADR-321 §8)."""
    mine = made(stored).generation
    later = AT.replace(year=2027)
    other = build(stored.conn, TENANT, (("A", 0),), BUILDER, capabilities=ROW_QUERY, now=later)
    assert read_generation(stored.conn, TENANT, None) == other.generation
    assert current_generation(stored.conn, TENANT, CUT) == mine
    assert current_generation(stored.conn, TENANT, (("A", 2),)) == other.generation
    assert current_generation(stored.conn, TENANT, ()) == other.generation


def test_a_record_that_the_table_cannot_keep_is_refused_first(
    stored: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as small:
        small.setattr(record_store, "RECORD_OCTETS", 300)
        with pytest.raises(CommitRefusal, match="projection_exceeds_bound"):
            made(stored)
    assert not stored.conn.artifacts
    with pytest.raises(CommitRefusal, match="projection_exceeds_bound"):
        made(stored, bounds=Bounds(predicates=1))


def test_the_size_is_what_postgresql_counts() -> None:
    """``octet_length(body::text)`` of a jsonb: a blank after each comma and colon."""
    assert record_store.record_octets({"a": [1, 2], "é": "\u00e9\n"}) == len(
        '{"a": [1, 2], "é": "é\\n"}'.encode()
    )


def test_a_comparison_names_what_differs_and_repairs_nothing(stored: Any) -> None:
    held = made(stored).generation
    assert compare(stored.conn, TENANT, held).differing == ()
    stored.rows[1] = read_row("b", body("source_link"), linked=None)
    assert compare(stored.conn, TENANT, held).differing == ("key_index", "pg_serving")
    assert not stored.projected
    stored.rows[:] = ROWS
    stored.edges = []
    assert compare(stored.conn, TENANT, held).differing == ("lineage_index",)


def test_a_group_that_cannot_be_read_proves_no_component(
    stored: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    held, codes = made(stored).generation, ["accepted_rows_differ", "projection_exceeds_bound"]

    def refuse(*_: Any) -> Any:
        raise CommitRefusal(codes.pop(0), "unavailable")

    monkeypatch.setattr(generations, "_edges", refuse)
    assert compare(stored.conn, TENANT, held).differing == BUILT
    with pytest.raises(CommitRefusal, match="projection_exceeds_bound"):  # no finding at all
        compare(stored.conn, TENANT, held)
