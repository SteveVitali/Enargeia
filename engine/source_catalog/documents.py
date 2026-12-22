"""Closed decoders of the C201 ``CatalogObject`` and ``SourceGroup`` documents.

Each decoder accepts exactly its C201 definition (``additionalProperties: false`` at every depth,
every required member, exact types, enums, the ``Digest`` hex pattern and the ``const`` members)
and returns a deep plain-JSON copy; otherwise it raises ``ShapeError`` with every problem at its
RFC 6901 pointer. The nested definitions are C201 ``Envelope``, ``Ref``, ``Digest``,
``EvidenceRef`` and ``NativeIdentity``. Tests derive the member sets from the pinned contract and
check every accepted and refused case against the one schema validator over a registry extended
with these definitions (an independent oracle; ADR-136 §2).

A decoded document is a proposal: the registry replaces the server-owned members (the envelope's
``id``, ``schema_version``, ``recorded_at`` and ``producer_id``, the ``ref``, and a group's
``resolved_at`` and ``membership_digest``) and checks the rest against the current catalog.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.codec import escape

from .vocabulary import DIGEST_SUBJECTS, EVIDENCE_KINDS, HEALTH, ID_MAX, OBJECT_KINDS, READINESS

_HEX: Final = re.compile(r"[0-9a-f]{64}")


class CatalogError(Exception):
    """The base of every source-catalog error."""


@dataclass(frozen=True, slots=True)
class Problem:
    """One refusal reason at an RFC 6901 pointer of the submitted document."""

    pointer: str
    code: str


class ShapeError(CatalogError):
    """The document is not the closed C201 shape."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__(f"{len(problems)} shape problem(s)")
        self.problems = tuple(problems)


Item = Callable[[object, str], None]


class _Reader:
    def __init__(self) -> None:
        self.problems: list[Problem] = []

    def bad(self, pointer: str, code: str) -> None:
        self.problems.append(Problem(pointer, code))

    def members(self, value: object, pointer: str, names: tuple[str, ...]) -> dict[str, Any]:
        if type(value) is not dict:
            self.bad(pointer, "object_expected")
            return {}
        for name in value:
            if name not in names:
                self.bad(f"{pointer}/{escape(name)}", "member_unexpected")
        for name in names:
            if name not in value:
                self.bad(f"{pointer}/{escape(name)}", "member_missing")
        return {name: value[name] for name in names if name in value}

    def text(self, value: object, pointer: str, maximum: int | None = None) -> None:
        if type(value) is not str:
            self.bad(pointer, "string_expected")
        elif not value or (maximum is not None and len(value) > maximum):
            self.bad(pointer, "string_length")

    def time(self, value: object, pointer: str) -> None:
        """C201 ``Time``: any string (its ``format`` is an annotation, never asserted)."""
        if type(value) is not str:
            self.bad(pointer, "string_expected")

    def identifier(self, value: object, pointer: str) -> None:
        self.text(value, pointer, ID_MAX)

    def enum(self, value: object, pointer: str, allowed: tuple[str, ...]) -> None:
        if type(value) is not str or value not in allowed:
            self.bad(pointer, "enum_value")

    def array(self, value: object, pointer: str, item: Item) -> None:
        if type(value) is not list:
            self.bad(pointer, "array_expected")
            return
        for index, member in enumerate(value):
            item(member, f"{pointer}/{index}")

    def nullable(self, value: object, pointer: str, item: Item) -> None:
        if value is not None:
            item(value, pointer)

    def digest(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, ("algorithm", "hex", "subject"))
        if "algorithm" in got:
            self.enum(got["algorithm"], f"{pointer}/algorithm", ("sha256",))
        if "hex" in got:
            hex_value = got["hex"]
            if type(hex_value) is not str or _HEX.fullmatch(hex_value) is None:
                self.bad(f"{pointer}/hex", "digest_hex")
        if "subject" in got:
            self.enum(got["subject"], f"{pointer}/subject", DIGEST_SUBJECTS)

    def ref(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, ("kind", "id", "version", "digest"))
        if "kind" in got:
            self.text(got["kind"], f"{pointer}/kind")
        if "id" in got:
            self.identifier(got["id"], f"{pointer}/id")
        if "version" in got:
            self.text(got["version"], f"{pointer}/version")
        if "digest" in got:
            self.digest(got["digest"], f"{pointer}/digest")

    def evidence(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, ("kind", "id", "locator_id"))
        if "kind" in got:
            self.enum(got["kind"], f"{pointer}/kind", EVIDENCE_KINDS)
        if "id" in got:
            self.identifier(got["id"], f"{pointer}/id")
        if "locator_id" in got:
            self.nullable(got["locator_id"], f"{pointer}/locator_id", self.identifier)

    def envelope(self, value: object, pointer: str) -> None:
        names = (
            "id",
            "schema_version",
            "recorded_at",
            "producer_id",
            "retention_ref",
            "input_refs",
        )
        got = self.members(value, pointer, names)
        for name in ("id", "producer_id"):
            if name in got:
                self.identifier(got[name], f"{pointer}/{name}")
        if "schema_version" in got:
            self.text(got["schema_version"], f"{pointer}/schema_version")
        if "recorded_at" in got:
            self.time(got["recorded_at"], f"{pointer}/recorded_at")
        if "retention_ref" in got:
            self.ref(got["retention_ref"], f"{pointer}/retention_ref")
        if "input_refs" in got:
            self.array(got["input_refs"], f"{pointer}/input_refs", self.evidence)

    def native_identity(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, ("namespace", "epoch", "literal", "evidence_refs"))
        if "namespace" in got:
            self.identifier(got["namespace"], f"{pointer}/namespace")
        for name in ("epoch", "literal"):
            if name in got:
                self.text(got[name], f"{pointer}/{name}")
        if "evidence_refs" in got:
            self.array(got["evidence_refs"], f"{pointer}/evidence_refs", self.evidence)

    def name(self, value: object, pointer: str) -> None:
        self.text(value, pointer)

    def done(self) -> None:
        if self.problems:
            raise ShapeError(self.problems)


def _copy(value: Any) -> Any:
    if type(value) is dict:
        return {k: _copy(v) for k, v in value.items()}
    if type(value) is list:
        return [_copy(v) for v in value]
    return value


CATALOG_OBJECT_MEMBERS: Final = (
    "envelope",
    "ref",
    "kind",
    "names",
    "native_identities",
    "parent_refs",
    "authority_scope_claims",
    "metadata_observation_refs",
    "readiness",
    "health",
    "expected_prior_ref",
)
SOURCE_GROUP_MEMBERS: Final = (
    "envelope",
    "ref",
    "purpose",
    "selection_expression_ref",
    "members",
    "resolved_at",
    "membership_digest",
    "authority_union",
)


def decode_catalog_object(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``CatalogObject`` at ``pointer`` of a submitted body (``ShapeError``)."""
    reader = _Reader()
    got = reader.members(raw, pointer, CATALOG_OBJECT_MEMBERS)
    if "envelope" in got:
        reader.envelope(got["envelope"], f"{pointer}/envelope")
    if "ref" in got:
        reader.ref(got["ref"], f"{pointer}/ref")
    if "kind" in got:
        reader.enum(got["kind"], f"{pointer}/kind", OBJECT_KINDS)
    if "names" in got:
        reader.array(got["names"], f"{pointer}/names", reader.name)
    if "native_identities" in got:
        reader.array(
            got["native_identities"], f"{pointer}/native_identities", reader.native_identity
        )
    if "parent_refs" in got:
        reader.array(got["parent_refs"], f"{pointer}/parent_refs", reader.ref)
    for name in ("authority_scope_claims", "metadata_observation_refs"):
        if name in got:
            reader.array(got[name], f"{pointer}/{name}", reader.evidence)
    if "readiness" in got:
        reader.enum(got["readiness"], f"{pointer}/readiness", READINESS)
    if "health" in got:
        reader.enum(got["health"], f"{pointer}/health", HEALTH)
    if "expected_prior_ref" in got:
        reader.nullable(got["expected_prior_ref"], f"{pointer}/expected_prior_ref", reader.ref)
    reader.done()
    copied: dict[str, Any] = _copy(raw)
    return copied


def decode_source_group(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``SourceGroup`` at ``pointer`` of a submitted body (``ShapeError``)."""
    reader = _Reader()
    got = reader.members(raw, pointer, SOURCE_GROUP_MEMBERS)
    if "envelope" in got:
        reader.envelope(got["envelope"], f"{pointer}/envelope")
    if "ref" in got:
        reader.ref(got["ref"], f"{pointer}/ref")
    if "purpose" in got:
        reader.text(got["purpose"], f"{pointer}/purpose")
    if "selection_expression_ref" in got:
        reader.nullable(
            got["selection_expression_ref"], f"{pointer}/selection_expression_ref", reader.ref
        )
    if "members" in got:
        reader.array(got["members"], f"{pointer}/members", reader.ref)
    if "resolved_at" in got:
        reader.time(got["resolved_at"], f"{pointer}/resolved_at")
    if "membership_digest" in got:
        reader.digest(got["membership_digest"], f"{pointer}/membership_digest")
    if "authority_union" in got and got["authority_union"] is not False:
        reader.bad(f"{pointer}/authority_union", "const_value")
    reader.done()
    copied: dict[str, Any] = _copy(raw)
    return copied


# The closed reader of the shared C201 base definitions (``Envelope``, ``Ref``, ``Digest``,
# ``EvidenceRef``) and the plain deep copy, public for the other closed C201 decoders (the
# discovery campaign decoder): one reader of those definitions (ADR-142).
C201Reader = _Reader
plain_copy = _copy
