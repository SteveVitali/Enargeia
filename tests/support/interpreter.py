"""Builders of the interpreter tests: pinned fixture tables, admitted frames and a recorded rule
world whose operator registry version binds every pure operator the tests run.

``fixture_tzif`` writes a synthetic TZif version-1 zone (``Fixture/Eastern``, tz database
``fixture-2026a``: UTC-5, UTC-4 from 2026-03-08T07:00Z, UTC-5 again from 2026-11-01T06:00Z), so a
wall time of 2026-11-01 01:30 is a fold and 2026-03-08 02:30 does not exist. It is never the host
zone database. ``pinned_inputs`` adds the Unicode tables of the interpreter's own Unicode version,
two CRSs and an identity and a scaling fixture pipeline. ``InterpreterWorld`` records the
registry, transforms and condition rules through the one ``SemanticRules`` owner (the rule world
of ``tests.support.semantic_rules``) and reads them through ``RecordedRules``. Nothing here is
runtime, source or production evidence.
"""

from __future__ import annotations

import copy
import struct
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from engine.codec import JsonNumber, parse
from engine.interpreter import (
    CrsDefinition,
    ExecutionFrame,
    Interpreter,
    PinnedInputs,
    Pipeline,
    ProgramRun,
    RecordedRules,
    RuntimeRefusal,
    StepBudget,
    admitted_record,
    execution_frame,
    interpreter_unicode_tables,
    run_program,
    value_result,
    value_result_problems,
    zone_rules,
)
from engine.schemas import D202, InstanceError, json_instance, schema_validator

from .semantic_rules import (
    REALM,
    TENANT,
    TRANSFORM_OPERATORS,
    RulesWorld,
    artifact_ref,
    condition,
    journey_instance,
    registry_body,
    rules_world,
    transform_body,
)

Doc = dict[str, Any]
ZONE = "Fixture/Eastern"
TZDB = "fixture-2026a"
DIGEST = "0" * 64
IDENTITY_PIPELINE = artifact_ref("ArtifactDescriptor", "pipeline-identity-fixture")
SCALING_PIPELINE = artifact_ref("ArtifactDescriptor", "pipeline-fixture")
KEY_NAMESPACE_REF = artifact_ref("ArtifactDescriptor", "key-namespace-fixture")
KEY_EPOCH_REF = artifact_ref("ArtifactDescriptor", "key-epoch-fixture")
MODEL_REFS = {
    member: artifact_ref("ArtifactDescriptor", f"{member}-fixture")
    for member in ("model_program_ref", "task_policy_ref", "result_schema_ref")
}
PURE_OPERATORS = (
    "literal",
    "case",
    "abstain",
    "not_equal",
    "is_present",
    "is_known",
    "all",
    "any",
    "not",
)
MODEL_OPERATORS = ("model_extract", "model_classify")


def _epoch(moment: datetime) -> int:
    return int(moment.timestamp())


def fixture_tzif() -> bytes:
    """The synthetic ``Fixture/Eastern`` TZif v1 bytes (module docstring)."""
    transitions = (
        (_epoch(datetime(2026, 3, 8, 7, tzinfo=UTC)), 1),
        (_epoch(datetime(2026, 11, 1, 6, tzinfo=UTC)), 0),
    )
    types = ((-5 * 3600, 0, 0), (-4 * 3600, 1, 4))
    chars = b"EST\x00EDT\x00"
    header = b"TZif" + b"\x00" + b"\x00" * 15
    header += struct.pack(">6l", 0, 0, 0, len(transitions), len(types), len(chars))
    body = b"".join(struct.pack(">l", t) for t, _ in transitions)
    body += bytes(i for _, i in transitions)
    body += b"".join(struct.pack(">lbB", off, dst, idx) for off, dst, idx in types)
    return header + body + chars


def fixed_tzif(offset_seconds: int, designation: bytes = b"FIX") -> bytes:
    """A synthetic TZif v1 zone with no transitions: one fixed UTC offset (never the host zone
    database)."""
    chars = designation + b"\x00"
    header = b"TZif" + b"\x00" + b"\x00" * 15
    header += struct.pack(">6l", 0, 0, 0, 0, 1, len(chars))
    return header + struct.pack(">lbB", offset_seconds, 0, 0) + chars


def edge_fold_tzif() -> bytes:
    """A synthetic TZif version-2 zone with no transitions and the footer rule
    ``EST5EDT,J1/1,J365/23:30``: daylight time from 01:00 on 1 January to 23:30 on 31 December of
    every year, so the two fold readings of 23:00 on 31 December differ, on the calendar's last
    day (9999-12-31) too."""
    chars = b"EST\x00"

    def block() -> bytes:
        header = b"TZif2" + b"\x00" * 15 + struct.pack(">6l", 0, 0, 0, 0, 1, len(chars))
        return header + struct.pack(">lbB", -5 * 3600, 0, 0) + chars

    return block() + block() + b"\nEST5EDT,J1/1,J365/23:30\n"


def _scale(position: tuple[Decimal, Decimal]) -> tuple[Decimal, Decimal]:
    return (position[0] * 1000, position[1] * 1000)


def _pipeline_key(ref: Mapping[str, Any]) -> tuple[str, str, str, str]:
    return (str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"]))


def pinned_inputs(**changes: Any) -> PinnedInputs:
    """The pinned fixture tables (module docstring); ``changes`` replaces whole members."""
    geographic = CrsDefinition(
        "EPSG:4326", "yx", True, ((Decimal(-180), Decimal(180)), (Decimal(-90), Decimal(90)))
    )
    scaled = CrsDefinition(
        "Fixture:Scaled",
        "xy",
        False,
        ((Decimal(-(10**9)), Decimal(10**9)), (Decimal(-(10**9)), Decimal(10**9))),
    )
    inputs: dict[str, Any] = {
        "unicode": interpreter_unicode_tables(),
        "zones": {(TZDB, ZONE): zone_rules(ZONE, TZDB, fixture_tzif())},
        "crs": {"EPSG:4326": geographic, "Fixture:Scaled": scaled},
        "pipelines": {
            _pipeline_key(IDENTITY_PIPELINE): Pipeline(IDENTITY_PIPELINE, "EPSG:4326", "EPSG:4326"),
            _pipeline_key(SCALING_PIPELINE): Pipeline(
                SCALING_PIPELINE, "EPSG:4326", "Fixture:Scaled", _scale
            ),
        },
    }
    return PinnedInputs(**(inputs | changes))


def logical_ref(identifier: str, kind: str = "observation") -> Doc:
    return {"kind": kind, "id": identifier, "version": "1", "digest": DIGEST}


def cell(state: str = "present", value: Any = None, native_type: str | None = None) -> Doc:
    """A C201 native cell: a present cell's type follows its value unless given."""
    if native_type is None:
        native_type = {str: "string", int: "integer", bool: "boolean"}.get(type(value), "number")
        if state != "present":
            native_type = "null" if state in ("explicit_null", "xml_nil") else "absent"
    present = state == "present"
    return {
        "state": state,
        "native_type": native_type,
        "native_value": value if present else None,
        "parse_state": "valid" if present else "not_applicable",
        "representation_value": None,
        "precision": None,
        "timezone": None,
        "reason": None if present else f"fixture {state}",
        "policy_ref": {"id": "field-policy-fixture", "version": "1"},
    }


def number(token: str) -> Any:
    """An exact JSON number token through the codec (an ``int`` or a ``JsonNumber``)."""
    value = parse(token.encode("ascii"))
    if type(value) not in (int, JsonNumber):
        raise ValueError(token)
    return value


def read(selector: str) -> Doc:
    return {"op": "read", "selector": selector}


def literal(value: Any) -> Doc:
    return {"op": "literal", "value": value}


def compose_key(*components: Doc) -> Doc:
    return {
        "op": "compose_key",
        "components": list(components),
        "namespace_ref": copy.deepcopy(KEY_NAMESPACE_REF),
        "epoch_ref": copy.deepcopy(KEY_EPOCH_REF),
    }


def _shape(value: Any) -> Any:
    if type(value) is JsonNumber:
        return 0
    if isinstance(value, Mapping):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shape(v) for v in value]
    return value


def validated(document: Any, definition: str) -> bool:
    """Whether ``document`` is valid against a D202 definition (an exact codec number checked
    by its place)."""
    try:
        instance = json_instance(document)
    except InstanceError:  # an exact non-binary number: validate its shape
        instance = _shape(document)
    result = schema_validator().validate(
        instance, D202.uri, f"/$defs/{definition}", version=D202.version, digest=D202.sha256
    )
    return bool(result.valid)


def frame(
    cells: Mapping[str, Doc],
    observation: str = "O1",
    alias: str = "obs",
    *,
    schema_ref: Mapping[str, Any] | None = None,
) -> ExecutionFrame:
    """A one-observation frame of ``cells`` (admitted under ``schema_ref`` when given)."""
    record = admitted_record(logical_ref(observation), cells, schema_ref=schema_ref)
    return execution_frame({alias: record}, default_alias=alias)


def entry(op: str) -> Doc:
    """A registry entry of ``op`` over fixture descriptors (a model invocation is never
    deterministic)."""
    return {
        "op": op,
        "contract_ref": artifact_ref("ArtifactDescriptor", f"contract-{op}"),
        "implementation_ref": artifact_ref("ArtifactDescriptor", f"implementation-{op}"),
        "input_schema_ref": artifact_ref("ArtifactDescriptor", "IR-input-fixture"),
        "output_schema_ref": artifact_ref("ArtifactDescriptor", "ValueResult-fixture"),
        "deterministic": op not in MODEL_OPERATORS,
        "network_allowed": False,
        "native_preservation_required": True,
    }


def interpreter_registry_body(*without: str) -> Doc:
    """The journey's ``operators-1`` plus every transform, pure and model operator, less
    ``without``."""
    body = registry_body(*TRANSFORM_OPERATORS)
    body["operators"].extend(entry(op) for op in (*PURE_OPERATORS, *MODEL_OPERATORS))
    body["operators"] = [e for e in body["operators"] if e["op"] not in without]
    return body


@dataclass
class InterpreterWorld:
    """A rule world for the interpreter: one registry version, recorded transforms and rules."""

    world: RulesWorld
    registry: Any
    pinned: PinnedInputs = field(default_factory=pinned_inputs)
    cancelled: Callable[[], bool] = field(default=lambda: False)
    max_nodes: int = 1024

    @property
    def registry_ref(self) -> Doc:
        return dict(self.registry.ref)

    def source(self) -> RecordedRules:
        return RecordedRules(self.world.rules, REALM, TENANT)

    def interpreter(self, registry_ref: Mapping[str, Any] | None = None) -> Interpreter:
        budget = StepBudget(self.max_nodes, 64, self.cancelled)
        ref = registry_ref if registry_ref is not None else self.registry_ref
        return Interpreter(self.source(), ref, self.pinned, budget)

    def evaluated(
        self, expression: Mapping[str, Any], cells: Mapping[str, Doc] | None = None
    ) -> Any:
        """``expression`` bound and evaluated over a one-observation frame of ``cells``."""
        interpreter = self.interpreter()
        return interpreter.evaluate(interpreter.bind(expression), frame(cells or {}))

    def value(self, expression: Mapping[str, Any], cells: Mapping[str, Doc] | None = None) -> Doc:
        """The D202 ``ValueResult`` document of ``expression`` (checked by the one validator and
        the runtime's semantic checks)."""
        document = value_result(self.evaluated(expression, cells).result)
        assert value_result_problems(document) == []
        assert validated(document, "ValueResult")
        return document

    def transform(self, operator: str, **config_changes: Any) -> Doc:
        """A recorded transform of ``operator``; its config with ``config_changes`` (a decimal,
        date, unit or key change applies to its ``parameters``)."""
        body = transform_body(operator)
        target = body["config"].get("parameters", body["config"])
        target.update(copy.deepcopy(config_changes))
        return dict(self.world.create("TransformRule", body).ref)

    def condition(self, expression: Mapping[str, Any]) -> Doc:
        return dict(self.world.create("SemanticRule", condition(expression)).ref)


def _pin_world(world: RulesWorld) -> None:
    for op in (*PURE_OPERATORS, *MODEL_OPERATORS):
        for member in ("contract_ref", "implementation_ref"):
            world.artifacts.pin(TENANT, entry(op)[member])
    for ref in (IDENTITY_PIPELINE, KEY_NAMESPACE_REF, KEY_EPOCH_REF, *MODEL_REFS.values()):
        world.artifacts.pin(TENANT, ref)


def interpreter_world(*without: str) -> InterpreterWorld:
    """A fresh world whose registry binds every operator but ``without``."""
    world = rules_world(TENANT)
    _pin_world(world)
    registry = world.create("OperatorRegistryVersion", interpreter_registry_body(*without))
    return InterpreterWorld(world, registry)


PROGRAM_INDEX = 53  # the review journey's ``program-1`` SemanticProgram


@dataclass
class FixturePrograms:
    """The fixture compiler seam: answers exactly the programs it holds."""

    programs: dict[str, Mapping[str, Any]] = field(default_factory=dict)

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        found = self.programs.get(str(ref["id"]))
        if found is None or found["artifact"]["digest"] != ref["digest"]:
            raise RuntimeRefusal("absent", "program_not_compiled")
        return found


def journey_program(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    """The journey's ``program-1`` bound to ``world``'s registry version, with ``changes``."""
    program = journey_instance(PROGRAM_INDEX)
    program["operator_registry_ref"] = world.registry_ref
    return program | changes


def program_frames(*observations: str, status: str = "P") -> dict[str, Any]:
    """One ``permit`` frame per observation, its status cell ``status``."""
    return {
        o: execution_frame(
            {
                "permit": admitted_record(
                    logical_ref(o), {"/fields/status": cell("present", status)}
                )
            },
            default_alias="permit",
        )
        for o in observations
    }


def run_journey_program(
    world: InterpreterWorld, program: dict[str, Any], frames: dict[str, Any], **kw: Any
) -> ProgramRun:
    """``program`` run over ``frames`` through the fixture compiler seam."""
    budget = kw.pop("budget", StepBudget(64, 8))
    return run_program(
        FixturePrograms({program["artifact"]["id"]: program}),
        world.source(),
        world.pinned,
        budget,
        realm=REALM,
        tenant_id=TENANT,
        program_ref=kw.pop("program_ref", program["artifact"]),
        run_effect="run-effect-1",
        observations=frames,
    )
