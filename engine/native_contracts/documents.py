"""Closed decoders of the C201 native-contract documents and of the C201 ``Capability`` claims.

Each decoder accepts exactly its C201 definition (``additionalProperties: false`` at every depth,
every required member, exact types, enums, the ``Digest`` hex pattern, the ``const`` and
``maxItems`` members) and returns a deep plain-JSON copy; otherwise it raises ``ContractShapeError``
with every problem at its RFC 6901 pointer:

* ``decode_stream_contract``: ``StreamContract`` (with ``Envelope``, ``Ref``, ``Digest``,
  ``EvidenceRef``, ``Capability`` and ``UseEvaluationRef``);
* ``decode_native_schema``: ``NativeSchemaRevision`` (with ``NativeSchemaField``);
* ``decode_preservation_profile``: ``NativePreservationProfile`` (its ``const`` members and its
  empty ``canonical_predicates`` are the preservation rule: AC2);
* ``capability_problems``: the problems of a JSON array of C201 ``Capability`` claims at a pointer
  (the connector profile's and the probe plan's ``claimed_capabilities``, whose E201 members the
  workbench owner reads).

The shared C201 base definitions are read by the one C201 reader of the source catalog
(``engine.source_catalog.C201Reader``); there is no second reader of ``Ref``, ``Digest``,
``EvidenceRef`` or ``Envelope``. Tests derive the member sets from the pinned contract and check
every accepted and refused case against the one schema validator over an extended registry (an
independent oracle, as ADR-136 §2). A decoded document is a proposal: the registry replaces the
server-owned members and checks the rest against current state (``registry``).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from engine.source_catalog import C201Reader, Problem, plain_copy

from .vocabulary import (
    CAPABILITY_NAMES,
    CAPABILITY_STATUSES,
    DRIFT_CLASSES,
    F1_EVALUATION_OWNER,
    KEY_ROLES,
    KEY_SEMANTICS,
    PRESERVATION_PURPOSE,
)


class NativeContractError(Exception):
    """The base of every native-contract error."""


class ContractShapeError(NativeContractError):
    """The document is not the closed C201 shape."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__(f"{len(problems)} shape problem(s)")
        self.problems = tuple(problems)


STREAM_CONTRACT_MEMBERS: Final = (
    "envelope",
    "ref",
    "publisher_ref",
    "system_ref",
    "dataset_ref",
    "distribution_refs",
    "service_refs",
    "native_namespace",
    "source_epoch",
    "grain_statement",
    "universe_statement",
    "schema_ref",
    "projection_ref",
    "connector_ref",
    "parser_ref",
    "key_selectors",
    "capabilities",
    "clock_semantics_refs",
    "deletion_semantics_refs",
    "policy_evaluation",
    "budget_ref",
    "retention_ref",
    "allowed_claims",
    "owner_id",
)
CAPABILITY_MEMBERS: Final = (
    "name",
    "status",
    "deployment_ref",
    "api_version",
    "evidence_refs",
    "limitation",
    "expires_at",
)
NATIVE_SCHEMA_MEMBERS: Final = (
    "envelope",
    "ref",
    "stream_id",
    "source_epoch",
    "declared_schema_refs",
    "observation_refs",
    "fields",
    "drift_class",
    "affected_contract_refs",
)
FIELD_MEMBERS: Final = (
    "selector",
    "declared_type",
    "observed_types",
    "units_claim",
    "codebook_refs",
    "required_for_contract",
    "key_role",
    "missingness_states",
)
PRESERVATION_MEMBERS: Final = (
    "ref",
    "schema_version",
    "purpose",
    "source_schema_ref",
    "projection_ref",
    "parser_ref",
    "preserve_literal_type_state_precision",
    "preserve_source_locator_and_clocks",
    "canonical_predicates",
    "identity_resolution_allowed",
    "semantic_code_coercion_allowed",
    "native_grain_statement",
    "key_semantics",
    "review_ref",
    "input_evidence_refs",
)
USE_EVALUATION_REF_MEMBERS: Final = ("contract_owner", "id", "evidence_locator")


class _Reader(C201Reader):
    """The one C201 base reader plus the native-contract definitions."""

    def boolean(self, value: object, pointer: str) -> None:
        if type(value) is not bool:
            self.bad(pointer, "boolean_expected")

    def const(self, value: object, pointer: str, expected: object) -> None:
        if type(value) is not type(expected) or value != expected:
            self.bad(pointer, "const_value")

    def texts(self, value: object, pointer: str) -> None:
        self.array(value, pointer, self.name)

    def capability(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, CAPABILITY_MEMBERS)
        if "name" in got:
            self.enum(got["name"], f"{pointer}/name", CAPABILITY_NAMES)
        if "status" in got:
            self.enum(got["status"], f"{pointer}/status", CAPABILITY_STATUSES)
        if "deployment_ref" in got:
            self.ref(got["deployment_ref"], f"{pointer}/deployment_ref")
        if "api_version" in got:
            self.nullable(got["api_version"], f"{pointer}/api_version", self.name)
        if "evidence_refs" in got:
            self.array(got["evidence_refs"], f"{pointer}/evidence_refs", self.evidence)
        if "limitation" in got:
            self.text(got["limitation"], f"{pointer}/limitation")
        if "expires_at" in got:
            self.nullable(got["expires_at"], f"{pointer}/expires_at", self.time)

    def use_evaluation_ref(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, USE_EVALUATION_REF_MEMBERS)
        if "contract_owner" in got:
            self.const(got["contract_owner"], f"{pointer}/contract_owner", F1_EVALUATION_OWNER)
        if "id" in got:
            self.identifier(got["id"], f"{pointer}/id")
        if "evidence_locator" in got:
            self.text(got["evidence_locator"], f"{pointer}/evidence_locator")

    def field(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, FIELD_MEMBERS)
        if "selector" in got:
            self.text(got["selector"], f"{pointer}/selector")
        if "declared_type" in got:
            self.nullable(got["declared_type"], f"{pointer}/declared_type", self.name)
        for name in ("observed_types", "missingness_states"):
            if name in got:
                self.texts(got[name], f"{pointer}/{name}")
        if "units_claim" in got:
            self.nullable(got["units_claim"], f"{pointer}/units_claim", self.evidence)
        if "codebook_refs" in got:
            self.array(got["codebook_refs"], f"{pointer}/codebook_refs", self.evidence)
        if "required_for_contract" in got:
            self.boolean(got["required_for_contract"], f"{pointer}/required_for_contract")
        if "key_role" in got:
            self.enum(got["key_role"], f"{pointer}/key_role", KEY_ROLES)

    def finish(self) -> None:
        if self.problems:
            raise ContractShapeError(self.problems)


def decode_stream_contract(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``StreamContract`` at ``pointer`` of a submitted body."""
    reader = _Reader()
    got = reader.members(raw, pointer, STREAM_CONTRACT_MEMBERS)
    if "envelope" in got:
        reader.envelope(got["envelope"], f"{pointer}/envelope")
    for name in (
        "ref", "publisher_ref", "system_ref", "dataset_ref", "schema_ref", "projection_ref",
        "connector_ref", "parser_ref", "budget_ref", "retention_ref",
    ):  # fmt: skip
        if name in got:
            reader.ref(got[name], f"{pointer}/{name}")
    for name in ("distribution_refs", "service_refs"):
        if name in got:
            reader.array(got[name], f"{pointer}/{name}", reader.ref)
    for name in ("native_namespace", "owner_id"):
        if name in got:
            reader.identifier(got[name], f"{pointer}/{name}")
    for name in ("source_epoch", "grain_statement", "universe_statement"):
        if name in got:
            reader.text(got[name], f"{pointer}/{name}")
    for name in ("key_selectors", "allowed_claims"):
        if name in got:
            reader.texts(got[name], f"{pointer}/{name}")
    if "capabilities" in got:
        reader.array(got["capabilities"], f"{pointer}/capabilities", reader.capability)
    for name in ("clock_semantics_refs", "deletion_semantics_refs"):
        if name in got:
            reader.array(got[name], f"{pointer}/{name}", reader.evidence)
    if "policy_evaluation" in got:
        reader.use_evaluation_ref(got["policy_evaluation"], f"{pointer}/policy_evaluation")
    reader.finish()
    copied: dict[str, Any] = plain_copy(raw)
    return copied


def decode_native_schema(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``NativeSchemaRevision`` at ``pointer`` of a submitted body."""
    reader = _Reader()
    got = reader.members(raw, pointer, NATIVE_SCHEMA_MEMBERS)
    if "envelope" in got:
        reader.envelope(got["envelope"], f"{pointer}/envelope")
    if "ref" in got:
        reader.ref(got["ref"], f"{pointer}/ref")
    if "stream_id" in got:
        reader.identifier(got["stream_id"], f"{pointer}/stream_id")
    if "source_epoch" in got:
        reader.text(got["source_epoch"], f"{pointer}/source_epoch")
    for name in ("declared_schema_refs", "observation_refs"):
        if name in got:
            reader.array(got[name], f"{pointer}/{name}", reader.evidence)
    if "fields" in got:
        reader.array(got["fields"], f"{pointer}/fields", reader.field)
    if "drift_class" in got:
        reader.enum(got["drift_class"], f"{pointer}/drift_class", DRIFT_CLASSES)
    if "affected_contract_refs" in got:
        reader.array(got["affected_contract_refs"], f"{pointer}/affected_contract_refs", reader.ref)
    reader.finish()
    copied: dict[str, Any] = plain_copy(raw)
    return copied


def decode_preservation_profile(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``NativePreservationProfile`` at ``pointer``: native preservation only,
    with no canonical predicate, no identity resolution and no semantic code coercion (AC2)."""
    reader = _Reader()
    got = reader.members(raw, pointer, PRESERVATION_MEMBERS)
    for name in ("ref", "source_schema_ref", "projection_ref", "parser_ref", "review_ref"):
        if name in got:
            reader.ref(got[name], f"{pointer}/{name}")
    constants: tuple[tuple[str, object], ...] = (
        ("schema_version", "1"),
        ("purpose", PRESERVATION_PURPOSE),
        ("preserve_literal_type_state_precision", True),
        ("preserve_source_locator_and_clocks", True),
        ("identity_resolution_allowed", False),
        ("semantic_code_coercion_allowed", False),
    )
    for name, expected in constants:
        if name in got:
            reader.const(got[name], f"{pointer}/{name}", expected)
    if "canonical_predicates" in got:
        predicates = got["canonical_predicates"]
        if type(predicates) is not list:
            reader.bad(f"{pointer}/canonical_predicates", "array_expected")
        elif predicates:
            reader.bad(f"{pointer}/canonical_predicates", "canonical_semantics_refused")
    if "native_grain_statement" in got:
        reader.text(got["native_grain_statement"], f"{pointer}/native_grain_statement")
    if "key_semantics" in got:
        reader.enum(got["key_semantics"], f"{pointer}/key_semantics", KEY_SEMANTICS)
    if "input_evidence_refs" in got:
        reader.array(got["input_evidence_refs"], f"{pointer}/input_evidence_refs", reader.evidence)
    reader.finish()
    copied: dict[str, Any] = plain_copy(raw)
    return copied


def capability_problems(
    value: object, pointer: str, max_items: int | None = None
) -> tuple[Problem, ...]:
    """The shape problems of a JSON array of C201 ``Capability`` claims at ``pointer``."""
    reader = _Reader()
    if max_items is not None and type(value) is list and len(value) > max_items:
        reader.bad(pointer, "max_items")
    reader.array(value, pointer, reader.capability)
    return tuple(reader.problems)
