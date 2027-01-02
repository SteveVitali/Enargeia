"""Frames, features and runs in memory for the tests of ``engine.resolution_candidates``, its routes
and the browser server. Synthetic fixture state only: no entity here was ever registered."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from functools import cache
from typing import Any

from engine.codec import VersionRef
from engine.resolution_candidates import Frame, decode_passes, decode_task
from engine.resolution_candidates.accounting import Block
from engine.resolution_candidates.declared import SAME_TARGET, BlockingPolicy, Named, Side
from engine.resolution_candidates.inputs import unseen_value
from engine.resolution_candidates.passes import (
    WHOLE,
    Feature,
    Room,
    keys_of,
    search,
    unsearched,
)
from engine.resolution_candidates.runs import (
    DOCUMENT_OCTETS,
    Population,
    Statement,
    compose,
    rows_of,
)
from engine.schemas import D202, SchemaValidator, Selection, schema_registry

Doc = dict[str, Any]
LINK = SAME_TARGET
SAME: Named = ("same_identity", "1")
PERMIT_TYPE: Named = ("Permit", "1")
NUMBER: Named = ("predicate.identifier", "1")
LINKED: Named = ("predicate.source_link", "1")
ALL_TIME = {"shape": "state_interval", "lower": None, "upper": None, "lower_state": "unbounded",
            "upper_state": "unbounded", "bounds": "[)", "uncertainty_reason": None}  # fmt: skip
UNREGISTERED = ("ResolutionTask", "CandidateRun", "Candidate", "BlockAccounting",
                "ExecutionLimits", "PredicateRef")  # fmt: skip


def ref(kind: str, name: str = "", digest: str = "a") -> VersionRef:
    return VersionRef(kind, name or kind.lower(), "1", digest * 64)


def one_pass(pass_id: str = "by-number", family: str = "scoped_identifier", **changes: Any) -> Doc:
    """A pass as a policy declares it."""
    predicate = {"scoped_identifier": NUMBER, LINK: LINKED}.get(family)
    named = None if predicate is None else {"id": predicate[0], "version": predicate[1]}
    return {"pass_id": pass_id, "family": family, "predicate": named, "qualifiers": [],
            "partitions": 2, "max_key_records": 10, "max_pairs": 1000, **changes}  # fmt: skip


def task_body(
    population: VersionRef | None = None, policy: VersionRef | None = None,
    vector: Sequence[tuple[str, int]] = (("A", 2), ("B", 2)),
    limits: Mapping[str, Any] | None = None,
    **changes: Any,
) -> Doc:  # fmt: skip
    """A D202 ``ResolutionTask`` of whole valid time."""
    counts = dict.fromkeys(
        ("max_output_assertions", "max_group_members", "max_group_pair_checks",
         "max_dependency_nodes", "max_dependency_edges", "max_review_tasks", "max_review_seconds"),
        0,
    )  # fmt: skip
    found = {
        "contract_type": "ResolutionTask", "task_id": "task-1", "effect_key": "effect-task-1",
        "base_snapshot": [{"scope_id": s, "sequence": n} for s, n in vector],
        "relation": {"id": SAME[0], "version": SAME[1]},
        "eligible_population_manifest": (population or ref("EligiblePopulation")).to_json(),
        "valid_scope": ALL_TIME, "policy_ref": ref("ResolutionPolicy").to_json(),
        "feature_program_ref": {"kind": "FeatureProgram", "id": "features", "version": "1",
                                "schema_version": "1", "digest": "b" * 64},
        "blocking_policy_ref": (policy or ref("BlockingPolicy")).to_json(),
        "limits": {"binding_ref": ref("LimitBinding").to_json(), "max_input_records": 1000,
                   "max_candidate_pairs": 1000, "max_bytes": 1_000_000,
                   "max_elapsed_ms": 600_000, "expires_at": "2099-01-01T00:00:00Z",
                   **counts, **(limits or {})},
        "root_budget_id": "ledger-index",
    }  # fmt: skip
    return copy.deepcopy(found | changes)


def feature(
    entity: str, number: str | None = None, *, name: str | None = None, issuer: str = "city",
    target: str | None = None, held: bool = True, stated: bool = True, asserts: bool = True,
    program: str | None = None, epoch: str | None = None, kind: Named = PERMIT_TYPE,
    identity_scope: str = "fixture", predicate: Named | None = None,
) -> Feature:  # fmt: skip
    """One admitted assertion about ``entity``: of its ``number``, or of the record it links to. It
    denies it (not ``asserts``), says that there is none (not ``stated``), or the index does not
    hold it (not ``held``)."""
    source = name or f"{entity}-{number or target}"
    identifier, whole = None, held and stated and asserts
    if number is not None and whole:
        identifier = {"issuer": issuer, "namespace": "permits", "program": program,
                      "epoch": epoch, "literal": number}  # fmt: skip
    return Feature(
        entity, kind, identity_scope, (source, "1", "c" * 64),
        predicate or (LINKED if target is not None else NUMBER),
        unseen_value("asserts" if asserts else "denies", "present" if stated else "explicit_null",
                     held=held),
        identifier, target if whole else None,
    )  # fmt: skip


def frame_of(
    passes: Sequence[Doc] | None = None, *, features: Sequence[Feature] = (), ordered: bool = False,
    left: Side | None = None, right: Side | None = None,
    limits: Mapping[str, Any] | None = None, task_id: str = "task-1",
) -> Frame:  # fmt: skip
    """The frame of ``features``, as one that was recorded."""
    relation = SAME
    body = task_body(limits=limits, task_id=task_id)
    policy = BlockingPolicy(
        ref("BlockingPolicy"),
        relation,
        decode_passes([one_pass()] if passes is None else list(passes)),
    )
    left = left or Side(PERMIT_TYPE, "fixture")
    counts = [
        len({f.entity_id for f in features
             if (f.type, f.identity_scope) == (side.type, side.identity_scope)})
        for side in (left, right or left)
    ]  # fmt: skip
    population = Population(
        ref("EligiblePopulation"), left, right, (("A", 2), ("B", 2)),
        tuple(sorted(f.source[:2] for f in features)),
        (counts[0], None if right is None else counts[1]),
    )  # fmt: skip
    return Frame(
        ref("ResolutionFrame", f"frame-{task_id}"), f"frame-{task_id}", decode_task(body),
        ref("ResolutionTask", task_id), policy, population, ref("GenerationManifest"), ordered,
    )  # fmt: skip


def stated(
    frame: Frame, features: Sequence[Feature], *, octets: int | None = None,
    rows: int | None = None, rest: Any = "deferred", run_id: str = "run-1", recorded: bool = True,
) -> Statement:  # fmt: skip
    """The run of ``frame`` over ``features``, after its first ``rows`` partitions (all).
    ``octets``: what is left of the one document for its pairs."""
    populations, blocks = frame.populations(features), dict[tuple[str, str], Block]()
    own = frame.task.max_octets < DOCUMENT_OCTETS
    room = Room(frame.task.max_pairs, octets or frame.task.max_octets, 600, own_octets=own)
    keys = keys_of(frame.policy.passes, features, populations)
    for declared, name in rows_of(frame)[:rows]:
        if name == WHOLE:
            block = unsearched(declared, name, populations, "blocked")
        else:
            made = sum(b.account.generated for (p, _), b in blocks.items() if p == declared.pass_id)
            block = search(declared, name, keys[declared.pass_id], populations, room, made)
        room.take(block)
        blocks[declared.pass_id, name] = block
    return compose(run_id, frame, features, blocks, rest, recorded=recorded)


def searched(frame: Frame, features: Sequence[Feature], **options: Any) -> Doc:
    """The document of ``stated``."""
    return stated(frame, features, **options).document


def pairs_of(run: Mapping[str, Any]) -> list[tuple[str, str]]:
    return sorted((p["left"]["id"], p["right"]["id"]) for p in run["pairs"])


def rows_by(run: Mapping[str, Any]) -> dict[tuple[str, str], Doc]:
    return {(p["pass_id"], p["partition_id"]): p for p in run["passes"]}


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with what of D202 it does not hold."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [Selection(D202, f"/$defs/{name}") for name in UNREGISTERED
                  if f"{D202.uri}#/$defs/{name}" not in registered]  # fmt: skip
    return SchemaValidator(
        schema_registry().extend("RESOLUTION-CANDIDATES-TEST-ORACLE", selections)
    )


def schema_problems(instance: Any, definition: str) -> list[str]:
    found = _oracle().validate(
        instance, D202.uri, f"/$defs/{definition}", version=D202.version, digest=D202.sha256
    )
    return [f"{i.instance_path}: {i.message}" for i in found.issues]
