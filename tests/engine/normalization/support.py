"""Shared edits and readers of the native normalization tests (the builders are
``tests.support.normalization``)."""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable
from typing import Any

import pytest

from engine.normalization import NormalizationRefusal
from engine.normalization.records import RecordedRun
from engine.semantic_rules import freeze, plain
from tests.support.normalization import LICENCE, PERMIT, NormalizationWorld
from tests.support.semantic_eligibility import (
    JOIN,
    MANIFEST,
    PROGRAM,
    TENANT,
    fixture_digest,
)

Edit = Callable[[NormalizationWorld], Any]
STATUS, SITE = "predicate.source_permit_status", "predicate.source_declared_shared_site"


def ran(world: NormalizationWorld) -> dict[str, Any]:
    result: dict[str, Any] = plain(world.run().result)
    return result


def batch(world: NormalizationWorld) -> dict[str, Any]:
    found: dict[str, Any] = ran(world)["emission_batch"]
    return found


def of(found: dict[str, Any], predicate: str) -> list[dict[str, Any]]:
    return [p for p in found["proposals"] if p["predicate"]["id"] == predicate]


def reasons(found: dict[str, Any]) -> set[tuple[str, str, str]]:
    return {(a["observation_id"], a["selector"], a["reason"]) for a in found["abstentions"]}


def cell(world: NormalizationWorld, name: str, field: str, **changes: Any) -> None:
    world.native.observation(name)["fields"][field].update(changes)


def absent(state: str = "source_omitted") -> dict[str, Any]:
    return {"state": state, "native_type": "absent", "native_value": None,
            "parse_state": "not_applicable"}  # fmt: skip


def another(
    world: NormalizationWorld, name: str, like: str, record: str | None, **changes: Any
) -> None:
    """Another observation ``name`` like ``like`` (of ``record``, else of the same record)."""
    world.native.add(name, like, record)
    for field, value in changes.items():
        cell(world, name, field, native_value=value)
    world.include(name)


def second_permit(world: NormalizationWorld, key: str = "0007") -> None:
    """A permit of another record that states ``key``."""
    another(world, "permit-b", PERMIT, "record-permit-b", record_id=key)
    world.native.handles["record-permit-b"]["body"]["native_key_values"] = [key]
    world.native.observation("permit-b")["native_key_values"] = [key]
    world.native.bindings["permit-b"]["ordered_key_values"] = [key]
    world.execution["native_subject_bindings"][-1]["ordered_key_values"] = [key]


def second_licence(world: NormalizationWorld, permit: str = "0007") -> None:
    another(world, "licence-b", LICENCE, "record-licence-b", related_permit_id=permit)


def noted(result: dict[str, Any], code: str) -> list[set[str]]:
    """The observations each diagnostic ``code`` names."""
    return [{i["id"] for i in d["input_refs"]} for d in result["diagnostics"] if d["code"] == code]


def refused(world: NormalizationWorld, **where: Any) -> tuple[str, str]:
    """The kind and code of the run's refusal, which records nothing."""
    recorded = dict(world.runs.rows)
    with pytest.raises(NormalizationRefusal) as caught:
        world.run(**where)
    assert world.runs.rows == recorded
    return caught.value.kind, caught.value.code


def room(world: NormalizationWorld, **limits: int) -> None:
    """Limits that a larger fixture does not reach."""
    world.request["limits"].update(
        {"max_output_assertions": 99, "max_candidate_pairs": 9999, "max_group_members": 9999,
         "max_group_pair_checks": 9999, "max_dependency_nodes": 9999, "max_dependency_edges": 9999}
        | limits
    )  # fmt: skip


def exclude_missing_keys(world: NormalizationWorld) -> None:
    world.program(lambda b: b["body"].update(missing_key="exclude_with_reason"), "null-abstain")


def widened(world: NormalizationWorld, jurisdiction: str = "elsewhere") -> None:
    """Every scope of the chain approved for one more jurisdiction; the observations stay where
    they were placed."""

    def widen(value: Any) -> None:
        if isinstance(value, dict):
            if "consequence_class" in value and jurisdiction not in value["jurisdictions"]:
                value["jurisdictions"].append(jurisdiction)
            for child in value.values():
                widen(child)
        elif isinstance(value, list):
            for child in value:
                widen(child)

    for name in list(world.chain.records):
        world.chain.reseal(name, widen)
    world.rebind()


def recorded_like(world: NormalizationWorld, name: str, like: str, **changes: Any) -> Any:
    """Another record of the chain like ``like``, pinned by the same manifest; its reference."""
    chain = world.chain
    body = copy.deepcopy(chain.records[like])
    body.update(changes)
    body["artifact"]["id"] = name
    body["artifact"]["digest"] = fixture_digest(body)
    chain.records[name] = body
    entries = chain.records[MANIFEST]["entries"]
    entry = next(e for e in entries if e["ref"]["id"] == like)
    chain.reseal(
        MANIFEST, lambda b: b["entries"].append(copy.deepcopy(entry) | {"ref": chain.ref(name)})
    )
    world.rebind()
    return chain.ref(name)


def second_contract(world: NormalizationWorld, **changes: Any) -> None:
    ref = recorded_like(world, "approved-join-2", JOIN, **changes)
    world.program(lambda b: b["approved_join_refs"].append(ref), PROGRAM)


def rerecord(world: NormalizationWorld, **changes: Any) -> None:
    """The recorded run with members changed by whoever keeps it."""
    key = (TENANT, world.execution["effect_key"])
    row: RecordedRun = world.runs.rows[key]
    world.runs.rows[key] = dataclasses.replace(row, **changes)


def recorded_result(world: NormalizationWorld) -> dict[str, Any]:
    found: dict[str, Any] = plain(world.runs.rows[(TENANT, world.execution["effect_key"])].result)
    return found


__all__ = [
    "LICENCE",
    "PERMIT",
    "SITE",
    "STATUS",
    "Edit",
    "absent",
    "another",
    "batch",
    "cell",
    "exclude_missing_keys",
    "freeze",
    "noted",
    "of",
    "ran",
    "reasons",
    "recorded_like",
    "recorded_result",
    "refused",
    "rerecord",
    "room",
    "second_contract",
    "second_licence",
    "second_permit",
    "widened",
]
