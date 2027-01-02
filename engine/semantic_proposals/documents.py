"""Closed decoding and server identity of mapping, joinability, join-contract, emission and
ontology-extension bodies.

``MappingProposal``, ``JoinabilityProposal``, ``ApprovedJoinContract`` and ``EmissionRule`` are
registered C202 selections: they are decoded by ``engine.semantic_rules.decode_c202``, the one
decoding path of the semantic owners over the one schema validator (``require_plain`` first: one
plain JSON tree, no NUL or lone surrogate, a servable number). The E201 ``OntologyExtensionDraft``
is not in the production schema registry: ``decode_extension`` is a closed decoder of exactly its
pinned members and bounds, and its ``proposed_signature`` is decoded by the ontology registry's
own ``decode_module_version`` (the sole E201 ``OntologyVersion`` decoder); the tests check the
decoder against the one validator over a registry extended with the E201 definitions (ADR-188 §1).

Identity is the server's: a C202 body is sealed by ``engine.semantic_rules.seal`` (opaque ID,
version, kind, the C202 schema version and its ``logical-artifact/1`` digest). An extension draft
(an E201 body without an ``artifact`` member) is identified by the ``logical-artifact/1`` digest of
the owner record ``{artifact, schema_uri, document}`` (``extension_digest``), the pattern of the
other authored E201 drafts.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest
from engine.ontology import ModuleVersion, OntologyError, decode_module_version
from engine.semantic_rules import RuleRefusal, decode_c202, exact, plain, require_plain

from .records import ProposalRefusal
from .vocabulary import (
    COMPATIBILITY,
    CONTRACT_KIND,
    E201_SCHEMA,
    E201_VERSION,
    EMISSION_KIND,
    EXTENSION_ITEMS_MAX,
    EXTENSION_KIND,
    EXTENSION_LONG_TEXT_MAX,
    EXTENSION_MEMBERS,
    EXTENSION_SCOPES,
    EXTENSION_TEXT_MAX,
    JOIN_KIND,
    MAPPING_KIND,
    SCHEMA_URI,
)

_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_REF_MEMBERS: Final = ("schema_uri", "kind", "id", "version", "digest")
_CODES: Final = {
    MAPPING_KIND: "mapping_schema_invalid",
    JOIN_KIND: "join_schema_invalid",
    CONTRACT_KIND: "contract_schema_invalid",
    EMISSION_KIND: "emission_schema_invalid",
}


def decode(raw: Any, kind: str) -> dict[str, Any]:
    """A closed C202 body of ``kind`` (``<kind>_schema_invalid`` at the first failing location)."""
    try:
        return decode_c202(raw, kind, _CODES[kind])
    except RuleRefusal as refusal:
        raise ProposalRefusal("invalid", refusal.code, refusal.pointer) from None


class _Shape:
    """The extension decoder's failure collector: the first failing pointer wins."""

    def __init__(self) -> None:
        self.first: str | None = None

    def fail(self, pointer: str) -> None:
        if self.first is None:
            self.first = pointer or "/"

    def text(self, value: Any, pointer: str, maximum: int) -> None:
        if type(value) is not str or not value or len(value) > maximum:
            self.fail(pointer)

    def array(self, value: Any, pointer: str) -> list[Any]:
        if type(value) is not list or len(value) > EXTENSION_ITEMS_MAX:
            self.fail(pointer)
            return []
        return value

    def texts(self, value: Any, pointer: str, maximum: int) -> None:
        for i, item in enumerate(self.array(value, pointer)):
            self.text(item, f"{pointer}/{i}", maximum)

    def enum(self, value: Any, pointer: str, allowed: tuple[str, ...]) -> None:
        if type(value) is not str or value not in allowed:
            self.fail(pointer)

    def ref(self, value: Any, pointer: str) -> None:
        """An E201 ``Ref``: versioned (all five members) or unversioned (the first three)."""
        if type(value) is not dict or set(value) not in (set(_REF_MEMBERS), set(_REF_MEMBERS[:3])):
            self.fail(pointer)
            return
        for name in value:
            if name == "digest":
                if type(value[name]) is not str or _DIGEST.fullmatch(value[name]) is None:
                    self.fail(f"{pointer}/digest")
            else:
                self.text(value[name], f"{pointer}/{name}", EXTENSION_TEXT_MAX)

    def refs(self, value: Any, pointer: str) -> None:
        for i, item in enumerate(self.array(value, pointer)):
            self.ref(item, f"{pointer}/{i}")


def decode_extension(raw: Any) -> tuple[dict[str, Any], ModuleVersion]:
    """A closed E201 ``OntologyExtensionDraft`` and its decoded proposed signature
    (``extension_schema_invalid`` at the first failing location)."""
    try:
        require_plain(raw)
    except RuleRefusal as refusal:
        raise ProposalRefusal("invalid", refusal.code, refusal.pointer) from None
    shape = _Shape()
    if type(raw) is not dict or set(raw) != set(EXTENSION_MEMBERS):
        missing = sorted(set(EXTENSION_MEMBERS) - set(raw)) if type(raw) is dict else []
        pointer = f"/{missing[0]}" if missing else "/"
        raise ProposalRefusal("invalid", "extension_schema_invalid", pointer)
    for name in ("name", "version", "owner_id"):
        shape.text(raw[name], f"/{name}", EXTENSION_TEXT_MAX)
    for name in ("proposed_definition", "why_existing_insufficient"):
        shape.text(raw[name], f"/{name}", EXTENSION_LONG_TEXT_MAX)
    for name in ("expected_previous", "migration_plan_ref"):
        if raw[name] is not None:
            shape.ref(raw[name], f"/{name}")
    shape.enum(raw["scope"], "/scope", EXTENSION_SCOPES)
    shape.enum(raw["backward_compatibility"], "/backward_compatibility", COMPATIBILITY)
    for name in ("family_ids", "query_ids"):
        shape.texts(raw[name], f"/{name}", EXTENSION_TEXT_MAX)
    for name in ("identity_constraints", "time_constraints", "value_constraints"):
        shape.texts(raw[name], f"/{name}", EXTENSION_LONG_TEXT_MAX)
    for name in ("nearest_existing_refs", "evidence_refs", "counterexample_refs"):
        shape.refs(raw[name], f"/{name}")
    shape.refs(raw["evaluation_case_refs"], "/evaluation_case_refs")
    if shape.first is not None:
        raise ProposalRefusal("invalid", "extension_schema_invalid", shape.first)
    try:
        signature = decode_module_version(raw["proposed_signature"])
    except OntologyError as error:
        problems = getattr(error, "problems", ())
        where = str(problems[0].pointer) if problems else ""
        raise ProposalRefusal(
            "invalid", "extension_schema_invalid", f"/proposed_signature{where}"
        ) from None
    body: dict[str, Any] = plain(raw)
    return body, signature


def extension_ref(identifier: str, version: str, document: Mapping[str, Any]) -> dict[str, str]:
    """The C202 ``ArtifactRef``-shaped identity of one recorded extension draft version."""
    return {
        "id": identifier,
        "version": version,
        "kind": EXTENSION_KIND,
        "schema_version": E201_VERSION,
        "digest": extension_digest(identifier, version, document),
    }


def extension_digest(identifier: str, version: str, document: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a recorded extension draft version."""
    record = {
        "artifact": {
            "kind": EXTENSION_KIND,
            "id": identifier,
            "version": version,
            "schema_version": E201_VERSION,
        },
        "schema_uri": SCHEMA_URI[EXTENSION_KIND],
        "document": exact(plain(document)),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def e201_ref(ref: Mapping[str, Any]) -> dict[str, str]:
    """The E201 ``Ref`` of a recorded extension draft version (what ``expected_previous``
    names)."""
    return {
        "schema_uri": E201_SCHEMA,
        "kind": str(ref["kind"]),
        "id": str(ref["id"]),
        "version": str(ref["version"]),
        "digest": str(ref["digest"]),
    }
