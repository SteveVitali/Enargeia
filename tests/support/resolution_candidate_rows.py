"""Entities with accepted assertions about them in the stored accepted state, for the database tests
of the candidate runs. Nobody writes an entity in production (ADR-342), so the fixture does, at a
commit that a group made; the assertions are written by the real writer of accepted rows, beside the
act. Synthetic fixture state only: nothing here was decided."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from engine.canonical_projections import ROW_QUERY, build, latest_vector
from engine.resolution_candidates import (
    BlockingPolicy,
    Judge,
    Population,
    Request,
    Side,
    declare_policy,
    freeze_population,
)
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_eligibility import StoredControls

from .canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness
from .canonical_projections import BUILDER, fresh_root
from .change_cases import identifier, link, proposal
from .release_holds import NO_HOLDS
from .resolution_candidates import PERMIT_TYPE, SAME, one_pass, task_body
from .semantic_acceptance import MODULE, standing_world
from .semantic_eligibility import RELATION

CUT = (("A", 2), ("B", 2))
LINK_PREDICATE = RELATION["predicate"]
POPULATION = Side(PERMIT_TYPE, "fixture")
# The permit number of each entity; ``e5`` has none. The two of ``0007`` share a link as well.
NUMBERS = {"e1": "0007", "e2": "0007", "e3": "0008", "e4": "0008"}
LINKS = ("e1", "e2")
PASSES = [
    one_pass(),
    one_pass("by-link", "native_cross_reference", predicate=dict(LINK_PREDICATE)),
]


def seeded(conn: Any) -> None:
    """Five permits at A:2, after the generation of that cut was built, and a budget root."""
    fresh_root(conn)
    build(conn, TENANT, latest_vector(conn, TENANT), BUILDER, capabilities=ROW_QUERY,
          now=datetime(2026, 1, 1, tzinfo=UTC))  # fmt: skip
    world = CommitWorld(conn)
    world.x(
        "INSERT INTO engine_p2.predicate_revision VALUES (%s, '1', %s, '1', 'object', 'identity',"
        " 'many', 'none', NULL, 'source_effective', %s)",
        SAME[0], MODULE, "6" * 64,
    )  # fmt: skip
    for table in ("predicate_domain", "predicate_range"):
        world.x(f"INSERT INTO engine_p2.{table} VALUES (%s, '1', 'Permit', '1')", SAME[0])
    for name in (*NUMBERS, "e5"):
        entity(world, name)
    for name, number in NUMBERS.items():
        accepted(conn, name, "number", identifier(issuer="city", literal=number))
    for name in LINKS:
        accepted(conn, name, "link", link(), LINK_PREDICATE)
    accepted(conn, "e5", "number", identifier(issuer="city", literal="0005"), polarity="denies")
    conn.commit()


def entity(world: CommitWorld, name: str) -> None:
    world.x(
        "INSERT INTO engine_p2.entity_anchor VALUES (%s, 'A', 'Permit', '1', 'fixture',"
        " 'source_described', 2)",
        name,
    )  # fmt: skip


def accepted(
    conn: Any, name: str, what: str, value: dict[str, Any],
    predicate: Mapping[str, Any] | None = None, **changes: Any,
) -> None:  # fmt: skip
    """One assertion about the entity ``name``, under a use of its own (``use-<name>-<what>``)."""
    subject = {"kind": "entity", "id": name, "identity_scope": "fixture",
               "type": {"id": "Permit", "version": "1"}}  # fmt: skip
    body = proposal(standing_world(), "identifier", value, subject=subject,
                    effect_id=f"effect-{name}-{what}", **changes)  # fmt: skip
    if predicate is not None:
        body["predicate"] = dict(predicate)
    body["current_policy_binding"]["f1_evaluation"]["id"] = f"use-{name}-{what}"
    write_assertion(
        conn, AssertionIdentity(f"{name}-{what}", "1"), body, ("A", 2),
        Provenance("a" * 64, "scenario-retention", "lineage-AB"),
    )  # fmt: skip


class Standing:
    """A fixture answer of the owner of resolution policies."""

    def __init__(self, said: Any = True) -> None:
        self.said = said

    def may_run(self, *_: Any) -> Any:
        if isinstance(self.said, Exception):
            raise self.said
        return self.said


def judge(use: FixtureUse | None = None, holds: Any = NO_HOLDS) -> Judge:
    generations: Any = SimpleNamespace()
    return Judge(use or FixtureUse(), StoredControls(available_witness, generations), holds)


def prepared(
    conn: Any, passes: Sequence[dict[str, Any]] = tuple(PASSES), *, name: str = "one",
    use: FixtureUse | None = None,
) -> tuple[Population, BlockingPolicy]:  # fmt: skip
    """A frozen population and a declared policy, committed."""
    population = freeze_population(conn, TENANT, name, POPULATION, None, judge(use), BUILDER)
    policy = declare_policy(conn, TENANT, name, SAME, list(passes), BUILDER)
    conn.commit()
    return population, policy


def asking(
    population: Population, policy: BlockingPolicy, command: str = "command-1", **changes: Any
) -> Request:
    """The task over them, as ``command`` sends it."""
    body = task_body(population.ref, policy.ref, population.vector, **changes)
    return Request(body, command, "p1", "ledger-index")


__all__ = [
    "CUT",
    "NUMBERS",
    "PASSES",
    "POPULATION",
    "Standing",
    "accepted",
    "asking",
    "entity",
    "judge",
    "prepared",
    "seeded",
]
