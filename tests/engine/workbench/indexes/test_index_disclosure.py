"""What the six answers give away of the assertions behind an index (ADR-321 §§3 and 6). The records
are the real ones: a real admission, its work and its outcome, kept in memory.

A digest tells a small number to whoever knows the rest of the body: they try the numbers. So do
these tests, with every digest that is told."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, seal_artifact
from engine.canonical_projections import IndexOperationHandler, generations, operations
from engine.schemas import D201
from engine.workbench.indexes import StoredIndexes
from tests.support.canonical_commits import available_witness
from tests.support.canonical_projections import (
    BUILDER,
    ScriptedProjections,
    body,
    head_ref,
    read_row,
)
from tests.support.change_cases import KNOWN_EXTENT
from tests.support.execution import AUTHORITY, limits
from tests.support.index_routes import GENERATIONS, INDEXES

from .support import REBUILD, VALIDATE

HELD = read_row("a", body())
OTHER, NATIVE = read_row("b", body()), read_row("b", body(valid_extent=KNOWN_EXTENT))
HEX = re.compile(r"[0-9a-f]{64}")
MOMENT = re.compile(r'"observed_at": "[^"]*"')


class RealIndexes:
    """``StoredIndexes`` on the connection that keeps the records."""

    def __init__(self, conn: Any, told: Any = None) -> None:
        self._conn, self._own = conn, StoredIndexes(BUILDER, AUTHORITY, told=told)

    def standing(self, _: Any, tenant_id: str) -> Any:
        return self._own.standing(self._conn, tenant_id)

    def generation(self, _: Any, tenant_id: str, name: str) -> Any:
        return self._own.generation(self._conn, tenant_id, name)

    def admit(self, _: Any, request: Any, context: Any) -> Any:
        return self._own.admit(self._conn, request, context)


class RealWorld:
    """The mounted owner over ``rows``. The kernel is scripted: every job is admitted and runs."""

    def __init__(self, routes: Any, monkeypatch: pytest.MonkeyPatch, rows: list[Any]) -> None:
        self.routes, self.store = routes, ScriptedProjections(monkeypatch, rows)
        ledger = SimpleNamespace(root_job_id="root", limits=limits(), ledger_id="ledger")
        root = SimpleNamespace(job_id="root", cancellation_scope_id="stop")
        for name, answer in {
            "lock_tenant": lambda *_: None, "require_vector": lambda *_: None,
            "read_ledger": lambda *_: SimpleNamespace(ledger=ledger), "read_job": lambda *_: root,
            "register_job": lambda conn, plan, *_: plan,
            "stored_policy_epoch": lambda *_: 3, "require_effect_authority": lambda *_: None,
        }.items():  # fmt: skip
            monkeypatch.setattr(operations, name, answer)
        routes.owner.records = RealIndexes(self.store.conn)
        self.receipts: list[Any] = []

    def operated(self, operation: str) -> Any:
        """One command, and the one attempt of its job."""
        response, _, _ = self.routes.send(operation)
        assert response.status_code == 202, response.content
        self.receipts.append(json.loads(response.content))
        name = self.receipts[-1]["job_id"]
        handler = IndexOperationHandler(lambda: self.store.conn, available_witness, BUILDER, "A")
        job: Any = SimpleNamespace(
            job_id=name,
            tenant_id=self.routes.tenant,
            spec={"payload_ref": f"index-operation:{name}"},
        )
        claim: Any = SimpleNamespace(attempt_id="attempt", fence=1)
        outcome = handler.run(job, claim, lambda: self.routes.mount.now())
        assert outcome.effect_state == "committed"
        return outcome

    def answers(self) -> list[Any]:
        """Of both commands and of the four reads, without the page's own keyed snapshot."""
        name = next(iter(self.store.conn.generations), "none")
        paths = [INDEXES, f"{INDEXES}/key", f"{INDEXES}/key/history"]
        paths += [f"{GENERATIONS}/{name}/components"] if self.store.conn.generations else []
        found = [self.routes.json(path) for path in paths]
        return [*self.receipts, *({k: v for k, v in one.items() if k != "snapshot_ref"}
                                  for one in found)]  # fmt: skip


def told(answers: list[Any]) -> set[str]:
    return set(HEX.findall(json.dumps(answers)))


def numbers(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    """Where a sealed body has a whole number, apart from the cuts of its vector, which are told."""
    if type(node) is int:
        yield path
    parts = node.items() if type(node) is dict else enumerate(node) if type(node) is list else ()
    for name, part in parts:
        if name != "vector":
            yield from numbers(part, (*path, name))


def given_away(store: ScriptedProjections, digests: set[str]) -> set[tuple[str, str]]:
    """The members of stored bodies that somebody with these digests finds by trying."""
    found = set()
    for (kind, name), sealed in store.conn.artifacts.items():
        for path in numbers(sealed):
            for guess in range(10):
                tried = copy.deepcopy({k: v for k, v in sealed.items() if k != "artifact"})
                node = tried
                for step in path[:-1]:
                    node = node[step]
                node[path[-1]] = guess
                if seal_artifact(tried, kind, name)["artifact"]["digest"] in digests:
                    found.add((kind, str(path[0])))
    return found


def test_no_digest_that_is_told_gives_a_withheld_number_away(routes, monkeypatch) -> None:
    world = RealWorld(routes, monkeypatch, [HELD, NATIVE])
    world.operated(REBUILD)
    world.operated(VALIDATE)
    answers = world.answers()
    assert len(answers) == 6
    digests = told(answers)
    sealed = world.store.conn.digests
    assert given_away(world.store, digests) == set()
    # the same trying finds them as soon as one of those records is told with its digest
    hidden = {digest for (kind, _), digest in sealed.items()
              if kind not in ("GenerationManifest", "ValidationReceipt")}  # fmt: skip
    assert not hidden & digests
    assert given_away(world.store, digests | hidden) == {
        ("GenerationAccount", "rows"), ("GenerationAccount", "counts"),
        ("GenerationAccount", "coverage"), ("GenerationAccount", "policy_epochs"),
        ("IndexOperationOutcome", "counts"),
        ("IndexOperationOutcome", "rewritten"),
    }  # fmt: skip


def test_every_digest_that_is_told_is_of_something_known(routes, monkeypatch) -> None:
    """Each is of a record without a withheld number, of the content of a component (what that
    tells is D-DATA03A-3), of the vector or of the contract. A new one has to be looked at."""
    world = RealWorld(routes, monkeypatch, [HELD, NATIVE])
    world.operated(REBUILD)
    answers, store = world.answers(), world.store.conn
    (manifest,) = (v for (kind, _), v in store.artifacts.items() if kind == "GenerationManifest")
    known = {d for (kind, _), d in store.digests.items()
             if kind in ("GenerationManifest", "ValidationReceipt")}  # fmt: skip
    known |= {component["digest"] for component in manifest["components"]}
    known |= {manifest["semantic_vector_digest"], D201.sha256}
    known |= told([manifest["generation_id"], *store.operations])  # of the work, of the command
    known |= told([routes.index()["state"]["etag"]])  # over the reference and the last operation
    assert told(answers[1:]) <= known


def test_two_populations_differ_in_digests_alone(routes, monkeypatch) -> None:
    shown = []
    for rows in ([HELD, OTHER], [HELD, NATIVE], [HELD]):
        world = RealWorld(routes, monkeypatch, rows)
        world.operated(REBUILD)
        text = json.dumps(world.answers()[1:])
        assert "native_only" not in text and "projected" not in text
        shown.append(HEX.sub("-", MOMENT.sub("", text)))
    assert shown[0] == shown[1] == shown[2]


def test_a_rebuild_says_nothing_of_a_release_that_may_not_be_told(routes, monkeypatch) -> None:
    """ADR-330 §5: one that is served is answered as a name that never was."""
    world = RealWorld(routes, monkeypatch, [HELD])
    world.operated(REBUILD)
    world.store.conn.heads["release-1"] = next(iter(world.store.conn.generations))

    def asked(told: Any, name: str = "release-1") -> Any:
        routes.owner.records = RealIndexes(world.store.conn, told)
        ref = {"schema_uri": D201.uri, **head_ref(name).to_json()}
        return routes.send(body=routes.body(basis_refs=[ref]))[0]

    said = [
        json.loads(asked(lambda *_, may=may: may, name).content)
        for may, name in ((False, "release-1"), (False, "release-0"), (True, "release-0"))
    ]
    assert {(one["status"], one["code"], one["detail"]) for one in said} == {
        (412, "stale_version", said[0]["detail"])
    }
    assert routes.problem(asked(None)) == (503, "dependency_unavailable")  # nobody can say
    assert asked(lambda *_: True).status_code == 202


@pytest.mark.parametrize("code", ["projection_exceeds_bound", "accepted_digest_differs"])
def test_a_failure_that_depends_on_the_assertions_has_one_general_code(
    routes, monkeypatch, code: str
) -> None:
    """The first alone says that there are more than 5,000. The attempt's result has the exact one,
    for whoever may read the job (``arch_c11_2``)."""
    world = RealWorld(routes, monkeypatch, [HELD])

    def refuse(*_: Any) -> Any:
        raise CommitRefusal(code, "unavailable", "5001 assertions")

    monkeypatch.setattr(generations, "read_rows", refuse)
    outcome = world.operated(REBUILD)
    assert outcome.result_ref.endswith(f":{code}")
    answers = json.dumps(world.answers())
    assert code not in answers
    # the number alone: a random ID or a digest may have these four digits within it
    assert re.search(r"(?<![0-9a-f])5001(?![0-9a-f])", answers) is None
    found = routes.index()
    assert (found["state"]["lifecycle"], found["state"]["omissions"][0]) == ("failed", "refused")
    history = routes.json(f"{INDEXES}/key/history")["items"]
    assert history[-1]["action"] == "rebuild failed: refused"
