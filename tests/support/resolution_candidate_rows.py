"""Entities with accepted assertions about them in the stored accepted state, for the database tests
of the candidate runs. Nobody writes an entity in production (ADR-342), so the fixture does.

They are accepted in a change of their own (A:3) by the real kernel with the real content and the
real writers of the accepted rows, and the generation is built after it, so that it compares them as
it compares any others. What the change does not have is the eligibility check of
``SemanticAcceptance``: the journey's program emits nothing about an entity. Synthetic fixture state
only: nothing here was decided."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from engine.canonical_commits import Acceptance, ChangeProposal, commit_change
from engine.canonical_content import ContentHandlers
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
from engine.semantic_acceptance import AssertionIdentity, stated_dependencies
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_acceptance.dependencies import write_dependencies
from engine.semantic_eligibility import StoredControls

from .canonical_commits import TENANT, CommitWorld, FixtureUse, available_witness, gates
from .canonical_content import RuleOwners, content_validator, content_validators
from .canonical_projections import BUILDER, fresh_root
from .change_cases import identifier, link, proposal
from .release_holds import NO_HOLDS
from .resolution_candidates import LINK, PERMIT_TYPE, SAME, one_pass, task_body
from .semantic_acceptance import MODULE, standing_world
from .semantic_eligibility import RELATION, STATUS
from .support_attachments import later_change

Doc = dict[str, Any]
CUT = (("A", 3), ("B", 2))
LINK_PREDICATE = RELATION["predicate"]
LICENCE_TYPE = ("License", "1")
# A relation that is no identity: a permit holds a licence.
HOLDS = ("holds_licence", "1")
POPULATION = Side(PERMIT_TYPE, "fixture")
LICENCES = Side(LICENCE_TYPE, "fixture")
# One permit has a number and the other is said to have none of it: no pass has a key of it.
KEYLESS = Side(PERMIT_TYPE, "keyless")
# The second one has a number without an issuer, which the index says that it does not hold.
UNSEEN = Side(PERMIT_TYPE, "unseen")
# The number of both is unavailable at the source.
UNAVAILABLE = Side(PERMIT_TYPE, "unavailable")
NOBODY = Side(PERMIT_TYPE, "nobody's")
PASSES = [one_pass(), one_pass("by-link", LINK, predicate=dict(LINK_PREDICATE))]


def number(literal: str, issuer: str | None = "city") -> Doc:
    return identifier(issuer=issuer, literal=literal)


def unavailable() -> Doc:
    """A cell of which the source says that its value is unavailable."""
    value = copy.deepcopy(dict(STATUS["value"]))
    value["value"]["cell"] |= {
        "state": "unavailable", "native_type": "absent", "native_value": None,
        "parse_state": "not_applicable", "representation_value": None,
        "reason": "synthetic: not available",
    }  # fmt: skip
    return value


# Of each side its entities, and of each of them its assertions: what is said, and how.
Said = tuple[str, Doc, str]
SAID: dict[Side, dict[str, list[Said]]] = {
    POPULATION: {
        "e1": [("number", number("0007"), "asserts"), ("link", link(), "asserts")],
        "e2": [("number", number("0007"), "asserts"), ("link", link(), "asserts")],
        "e3": [("number", number("0008"), "asserts")],
        "e4": [("number", number("0008"), "asserts")],
        "e5": [("number", number("0005"), "asserts")],
    },
    LICENCES: {
        "l1": [("number", number("0007"), "asserts")],
        "l2": [("number", number("0009"), "asserts")],
    },
    KEYLESS: {
        "k1": [("number", number("0101"), "asserts")],
        "k2": [("number", number("0101"), "denies")],
    },
    UNSEEN: {
        "u1": [("number", number("0201"), "asserts")],
        "u2": [("number", number("0201", issuer=None), "asserts")],
    },
    UNAVAILABLE: {
        "q1": [("number", unavailable(), "asserts")],
        "q2": [("number", unavailable(), "asserts")],
    },
}


def bodies() -> dict[AssertionIdentity, Doc]:
    """The proposals of all of them, each under a use of its own (``use-<entity>-<what>``)."""
    found, world = dict[AssertionIdentity, Doc](), standing_world()
    for side, entities in SAID.items():
        for name, said in entities.items():
            for what, value, polarity in said:
                body = proposal(
                    world, "identifier", value, polarity=polarity,
                    effect_id=f"effect-{name}-{what}",
                    subject={"kind": "entity", "id": name, **side.to_json()},
                )  # fmt: skip
                if what == "link":
                    body["predicate"] = dict(LINK_PREDICATE)
                body["current_policy_binding"]["f1_evaluation"]["id"] = f"use-{name}-{what}"
                found[AssertionIdentity(f"{name}-{what}", "1")] = copy.deepcopy(body)
    return found


def entity_change(world: Any, found: Mapping[AssertionIdentity, Doc]) -> ChangeProposal:
    """The change that holds them, on what the journey's first change left."""
    return later_change(
        world, standing_world(), "assertion_effects",
        lambda _: [copy.deepcopy(body) for body in found.values()], 2, "entities",
    )  # fmt: skip


def validators(found: Mapping[AssertionIdentity, Doc]) -> Any:
    """The real validator of the content with the fixture handler: scope A owns all of it."""
    owners = RuleOwners({str(body["predicate"]["id"]): "A" for body in found.values()})
    return content_validators(content_validator(ContentHandlers().with_handler(owners)))


def seeded(conn: Any) -> None:
    """The entities, accepted at A:3, the generation of that cut and a budget root."""
    fresh_root(conn)
    world, found = CommitWorld(conn), bodies()
    relation(world, SAME, "identity", PERMIT_TYPE)
    relation(world, HOLDS, "association", LICENCE_TYPE)
    conn.commit()
    change = entity_change(conn, found)
    references = change.references
    provenance = Provenance(
        references["validator_version"].digest, "scenario-retention",
        references["lineage_manifest"].id,
    )  # fmt: skip

    def write(conn: Any, accepted: Acceptance) -> None:
        cut = "A", dict(accepted.members)["A"]
        for side, entities in SAID.items():
            for name in entities:
                CommitWorld(conn).x(
                    "INSERT INTO engine_p2.entity_anchor VALUES (%s, %s, %s, %s, %s,"
                    " 'source_described', %s)",
                    name, cut[0], *side.type, side.identity_scope, cut[1],
                )  # fmt: skip
        for identity, body in found.items():
            write_assertion(conn, identity, body, cut, provenance)
        write_dependencies(conn, {i: stated_dependencies(i, body, (), "A")
                                  for i, body in found.items()})  # fmt: skip

    commit_change(
        conn, change, tenant_id=TENANT, validators=validators(found), gates=gates(),
        retention_ref="scenario-retention", then=write,
    )  # fmt: skip
    build(conn, TENANT, latest_vector(conn, TENANT), BUILDER, capabilities=ROW_QUERY,
          now=datetime(2026, 1, 1, tzinfo=UTC))  # fmt: skip
    conn.commit()


def relation(
    world: CommitWorld, name: tuple[str, str], semantics: str, right: tuple[str, str]
) -> None:  # fmt: skip
    world.x(
        "INSERT INTO engine_p2.predicate_revision VALUES (%s, %s, %s, '1', 'object', %s, 'many',"
        " 'none', NULL, 'source_effective', %s)",
        *name, MODULE, semantics, "6" * 64,
    )  # fmt: skip
    world.x("INSERT INTO engine_p2.predicate_domain VALUES (%s, %s, %s, %s)", *name, *PERMIT_TYPE)
    world.x("INSERT INTO engine_p2.predicate_range VALUES (%s, %s, %s, %s)", *name, *right)


class Standing:
    """A fixture answer of the owner of resolution policies."""

    def __init__(self, said: Any = True) -> None:
        self.said = said

    def may_run(self, *_: Any) -> Any:
        said = self.said() if callable(self.said) else self.said
        if isinstance(said, Exception):
            raise said
        return said


def judge(use: FixtureUse | None = None, holds: Any = NO_HOLDS) -> Judge:
    generations: Any = SimpleNamespace()
    return Judge(use or FixtureUse(), StoredControls(available_witness, generations), holds)


def prepared(
    conn: Any, passes: Sequence[Doc] = tuple(PASSES), *, name: str = "one",
    use: FixtureUse | None = None, left: Side = POPULATION, right: Side | None = None,
) -> tuple[Population, BlockingPolicy]:  # fmt: skip
    """A frozen population and a declared policy, committed."""
    about = SAME if right is None else HOLDS
    population = freeze_population(conn, TENANT, name, left, right, judge(use), BUILDER)
    policy = declare_policy(conn, TENANT, name, about, list(passes), BUILDER)
    conn.commit()
    return population, policy


def asking(
    population: Population, policy: BlockingPolicy, command: str = "command-1", **changes: Any
) -> Request:
    """The task over them, as ``command`` sends it."""
    named = {"id": policy.relation[0], "version": policy.relation[1]}
    body = task_body(population.ref, policy.ref, population.vector,
                     **{"relation": named, **changes})  # fmt: skip
    return Request(body, command, "p1", "ledger-index")


__all__ = [
    "CUT",
    "HOLDS",
    "KEYLESS",
    "LICENCES",
    "NOBODY",
    "PASSES",
    "POPULATION",
    "SAID",
    "UNAVAILABLE",
    "UNSEEN",
    "Standing",
    "asking",
    "bodies",
    "entity_change",
    "judge",
    "prepared",
    "seeded",
    "validators",
]
