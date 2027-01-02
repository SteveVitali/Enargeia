"""Closed decoding and identity of profiles, packages and the authored artifacts they cite.

A profile is checked by the one schema validator against the pinned C202
``SemanticMappingProfile``. ``DomainKnowledgePackage`` and the E201 ``KnowledgeDefinition`` and
``RetrievalManifest`` are not in the production schema registry (the E201 document is not a
registered schema document): they are decoded here by closed decoders of exactly their pinned
members (the tests check the package decoder against the one validator over a registry extended
with that definition; ADR-178 §2). A NUL in any text is refused (the durable store cannot hold
it). Identity is the server's: ``seal`` sets the C202 ``ArtifactRef`` (opaque ID, version,
kind, the C202 schema version) and its ``logical-artifact/1`` digest over the whole body.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

from engine.codec import CodecError, encode, escape, owner_digest
from engine.schemas import C202, InstanceError, schema_validator

from .records import KnowledgeRefusal
from .vocabulary import (
    ARTIFACT_REF_MEMBERS,
    C202_VERSION,
    MEANING_MEMBERS,
    PACKAGE_MEMBERS,
    PROFILE_KIND,
    SAFE_INTEGER,
    SEARCH_METHODS,
)

_DIGEST: Final = re.compile(r"^[a-f0-9]{64}$")
_SHORT: Final = 256
_LONG: Final = 4096
_MANY: Final = 1000


def plain(value: Any) -> Any:
    """A private deep copy of a plain JSON value (mappings and sequences become dict/list)."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def freeze(value: Any) -> Any:
    """An immutable view of a plain JSON value (mappings proxied, sequences as tuples)."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


def _surrogate(text: str) -> bool:
    return any("\ud800" <= c <= "\udfff" for c in text)


def _bad_text(value: Any, pointer: str) -> tuple[str, str] | None:
    """``(code, pointer)`` of the first text (member names included) holding a NUL
    (``nul_character``: the durable store cannot hold it) or a lone surrogate
    (``lone_surrogate``: not JSON text, the codec cannot hash it)."""
    if isinstance(value, str):
        if "\x00" in value:
            return "nul_character", pointer
        return ("lone_surrogate", pointer) if _surrogate(value) else None
    if isinstance(value, Mapping):
        for key, item in value.items():
            here = f"{pointer}/{escape(str(key))}"
            found = _bad_text(str(key), here) or _bad_text(item, here)
            if found is not None:
                return found
    if isinstance(value, list):
        for i, item in enumerate(value):
            found = _bad_text(item, f"{pointer}/{i}")
            if found is not None:
                return found
    return None


def refuse_nul(value: Any, pointer: str = "") -> None:
    """Refuse a NUL or a lone surrogate in any text of ``value`` (``invalid``)."""
    found = _bad_text(value, pointer)
    if found is not None:
        raise KnowledgeRefusal("invalid", found[0], found[1] or "/")


def plain_json_problem(value: Any) -> str | None:
    """Why a seam body is not plain JSON the codec can hash (``None``: it is): a NUL or lone
    surrogate (``refuse_nul``), or a value the codec refuses (a float, an integer past the
    interpreter's digit limit, a non-JSON type)."""
    found = _bad_text(value, "")
    if found is not None:
        return found[0]
    try:
        encode(plain(value))
    except (CodecError, TypeError, ValueError, RecursionError):
        return "artifact_not_plain_json"
    return None


def profile_problems(instance: Any) -> list[str]:
    """The one validator's issue locations of ``instance`` as a C202 ``SemanticMappingProfile``
    (``not_plain_json`` when it is not plain JSON)."""
    try:
        result = schema_validator().validate(
            instance, C202.uri, f"/$defs/{PROFILE_KIND}", version=C202.version, digest=C202.sha256
        )
    except InstanceError:
        return ["not_plain_json"]
    return sorted({issue.instance_path or "/" for issue in result.issues})


def decode_profile(raw: Any) -> dict[str, Any]:
    """A private copy of a closed C202 ``SemanticMappingProfile`` or an ``invalid`` refusal
    (``profile_schema_invalid`` at the first failing location)."""
    found = profile_problems(raw)
    if found:
        raise KnowledgeRefusal("invalid", "profile_schema_invalid", found[0])
    body: dict[str, Any] = plain(raw)
    refuse_nul(body)
    return body


class _Shape:
    """A closed decoder's failure collector: the first failing pointer wins."""

    def __init__(self, code: str) -> None:
        self.code = code
        self.first: str | None = None

    def fail(self, pointer: str) -> None:
        if self.first is None:
            self.first = pointer or "/"

    def done(self) -> None:
        if self.first is not None:
            raise KnowledgeRefusal("invalid", self.code, self.first)

    def object(self, value: Any, pointer: str, names: Sequence[str]) -> Mapping[str, Any]:
        if not isinstance(value, dict) or set(value) != set(names):
            self.fail(pointer)
            return value if isinstance(value, dict) else {}
        return value

    def text(self, value: Any, pointer: str, maximum: int | None = None) -> None:
        if type(value) is not str or not value or (maximum is not None and len(value) > maximum):
            self.fail(pointer)

    def texts(self, value: Any, pointer: str, maximum: int | None = None) -> None:
        for i, item in enumerate(self.array(value, pointer)):
            self.text(item, f"{pointer}/{i}", maximum)

    def array(self, value: Any, pointer: str, limit: int | None = None) -> list[Any]:
        if type(value) is not list or (limit is not None and len(value) > limit):
            self.fail(pointer)
            return []
        return value

    def artifact_ref(self, value: Any, pointer: str) -> None:
        ref = self.object(value, pointer, ARTIFACT_REF_MEMBERS)
        for name in ARTIFACT_REF_MEMBERS[:-1]:
            self.text(ref.get(name), f"{pointer}/{name}")
        digest = ref.get("digest")
        if type(digest) is not str or not _DIGEST.match(digest):
            self.fail(f"{pointer}/digest")

    def e201_ref(self, value: Any, pointer: str, *, versioned: bool = False) -> None:
        names = ("schema_uri", "kind", "id", "version", "digest")
        if not isinstance(value, dict) or set(value) not in (set(names), set(names[:3])):
            self.fail(pointer)
            return
        if versioned and set(value) != set(names):
            self.fail(pointer)
        for name in value:
            if name == "digest":
                if type(value[name]) is not str or not _DIGEST.match(value[name]):
                    self.fail(f"{pointer}/digest")
            else:
                self.text(value[name], f"{pointer}/{name}", _SHORT)


def decode_package(raw: Any) -> dict[str, Any]:
    """A private copy of a closed C202 ``DomainKnowledgePackage`` (exactly its pinned members:
    the array minimums ``ontology_refs`` 1, ``counterexample_refs`` 1, ``rubric_refs`` 1) or
    ``invalid`` ``package_schema_invalid`` at the first failing location."""
    shape = _Shape("package_schema_invalid")
    body = shape.object(raw, "", PACKAGE_MEMBERS)
    shape.artifact_ref(body.get("artifact"), "/artifact")
    shape.artifact_ref(body.get("retrieval_manifest_ref"), "/retrieval_manifest_ref")
    for name in PACKAGE_MEMBERS[1:8]:
        items = shape.array(body.get(name), f"/{name}")
        if name in ("ontology_refs", "counterexample_refs", "rubric_refs") and not items:
            shape.fail(f"/{name}")
        for i, item in enumerate(items):
            shape.artifact_ref(item, f"/{name}/{i}")
    for name in ("prohibited_inferences", "incompatibilities"):
        shape.texts(body.get(name), f"/{name}")
    shape.done()
    copy: dict[str, Any] = plain(body)
    refuse_nul(copy)
    return copy


@dataclass(frozen=True, slots=True)
class Definition:
    """The members of an E201 ``KnowledgeDefinition`` this owner interprets (the full body is
    kept and returned as is)."""

    concept_id: str
    definition: str
    roles: tuple[str, ...]
    jurisdiction_scope: tuple[str, ...]
    # The canonical bytes of every meaning member (``MEANING_MEMBERS``): equal meaning only.
    meaning: bytes = b""
    # The E201 refs of the counterexamples this definition cites (what they are about).
    counterexample_refs: tuple[Mapping[str, Any], ...] = ()


def decode_definition(raw: Any) -> Definition:
    """A closed E201 ``KnowledgeDefinition`` (every pinned member) or ``invalid``
    ``definition_shape``."""
    shape = _Shape("definition_shape")
    names = (
        "name",
        "version",
        "expected_previous",
        "concept_id",
        "definition",
        "identity_criteria",
        "temporal_meaning",
        "roles",
        "jurisdiction_scope",
        "prohibited_inferences",
        "codebook_entries",
        "evidence_refs",
        "counterexample_refs",
    )
    body = shape.object(raw, "", names)
    for name, limit in (
        ("name", _SHORT),
        ("version", _SHORT),
        ("concept_id", _SHORT),
        ("definition", _LONG),
        ("temporal_meaning", _LONG),
    ):
        shape.text(body.get(name), f"/{name}", limit)
    if body.get("expected_previous") is not None:
        shape.e201_ref(body.get("expected_previous"), "/expected_previous")
    for name, limit in (
        ("identity_criteria", _LONG),
        ("roles", _SHORT),
        ("jurisdiction_scope", _SHORT),
        ("prohibited_inferences", _LONG),
    ):
        if len(shape.array(body.get(name), f"/{name}", _MANY)) <= _MANY:
            shape.texts(body.get(name), f"/{name}", limit)
    for i, entry in enumerate(
        shape.array(body.get("codebook_entries"), "/codebook_entries", _MANY)
    ):
        here = f"/codebook_entries/{i}"
        got = shape.object(entry, here, ("native_code", "meaning", "evidence_refs"))
        shape.text(got.get("native_code"), f"{here}/native_code", _SHORT)
        shape.text(got.get("meaning"), f"{here}/meaning", _LONG)
        for j, ref in enumerate(
            shape.array(got.get("evidence_refs"), f"{here}/evidence_refs", _MANY)
        ):
            shape.e201_ref(ref, f"{here}/evidence_refs/{j}")
    for name in ("evidence_refs", "counterexample_refs"):
        for i, ref in enumerate(shape.array(body.get(name), f"/{name}", _MANY)):
            shape.e201_ref(ref, f"/{name}/{i}")
    shape.done()
    refuse_nul(body)
    return Definition(
        str(body["concept_id"]),
        str(body["definition"]),
        tuple(body["roles"]),
        tuple(body["jurisdiction_scope"]),
        encode([plain(body[name]) for name in MEANING_MEMBERS]),
        tuple(freeze(ref) for ref in body["counterexample_refs"]),
    )


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    artifact_ref: Mapping[str, Any]
    concept_ids: tuple[str, ...]
    roles: tuple[str, ...]
    use_scope_ref: Mapping[str, Any]
    priority: int


@dataclass(frozen=True, slots=True)
class Manifest:
    """A closed E201 ``RetrievalManifest`` (``include_contrary`` is always true and the
    precedence rule is always explicit ontology scope: both are constants of the contract)."""

    entries: tuple[ManifestEntry, ...]
    search_method: str
    embedding_model_ref: Mapping[str, Any] | None
    max_entries: int
    max_bytes: int


def _positive(value: Any) -> bool:
    return type(value) is int and 1 <= value <= SAFE_INTEGER


def decode_manifest(raw: Any) -> Manifest:
    """A closed E201 ``RetrievalManifest`` or ``invalid`` ``manifest_shape``."""
    shape = _Shape("manifest_shape")
    names = (
        "name",
        "version",
        "expected_previous",
        "entries",
        "search_method",
        "embedding_model_ref",
        "max_entries",
        "max_bytes",
        "include_contrary",
        "precedence_rule",
    )
    body = shape.object(raw, "", names)
    shape.text(body.get("name"), "/name", _SHORT)
    shape.text(body.get("version"), "/version", _SHORT)
    for name in ("expected_previous", "embedding_model_ref"):
        if body.get(name) is not None:
            shape.e201_ref(body.get(name), f"/{name}")
    if body.get("search_method") not in SEARCH_METHODS:
        shape.fail("/search_method")
    for name in ("max_entries", "max_bytes"):
        if not _positive(body.get(name)):
            shape.fail(f"/{name}")
    if body.get("include_contrary") is not True:
        shape.fail("/include_contrary")
    if body.get("precedence_rule") != "explicit_ontology_scope_not_retrieval_rank":
        shape.fail("/precedence_rule")
    entries = []
    for i, entry in enumerate(shape.array(body.get("entries"), "/entries", _MANY)):
        here = f"/entries/{i}"
        members = ("artifact_ref", "concept_ids", "roles", "use_scope_ref", "priority")
        got = shape.object(entry, here, members)
        shape.e201_ref(got.get("artifact_ref"), f"{here}/artifact_ref")
        shape.e201_ref(got.get("use_scope_ref"), f"{here}/use_scope_ref")
        for name in ("concept_ids", "roles"):
            if len(shape.array(got.get(name), f"{here}/{name}", _MANY)) <= _MANY:
                shape.texts(got.get(name), f"{here}/{name}", _SHORT)
        priority = got.get("priority")
        if type(priority) is not int or not 0 <= priority <= SAFE_INTEGER:
            shape.fail(f"{here}/priority")
        if shape.first is None:
            entries.append(
                ManifestEntry(
                    plain(got["artifact_ref"]),
                    tuple(got["concept_ids"]),
                    tuple(got["roles"]),
                    plain(got["use_scope_ref"]),
                    int(str(priority)),
                )
            )
    shape.done()
    refuse_nul(body)
    model = body["embedding_model_ref"]
    return Manifest(
        tuple(entries),
        str(body["search_method"]),
        None if model is None else plain(model),
        int(body["max_entries"]),
        int(body["max_bytes"]),
    )


def scoped_id(prefix: str, *parts: str) -> str:
    """An opaque record ID derived from the command identity (never from a name or URL)."""
    digest = hashlib.sha256(encode(["semantic-knowledge", prefix, *parts])).hexdigest()
    return f"{prefix}-{digest[:24]}"


def seal(body: Mapping[str, Any], identifier: str, version: str, kind: str) -> dict[str, Any]:
    """``body`` with its server-assigned C202 ``ArtifactRef`` and ``logical-artifact/1``
    digest (the whole body with only ``/artifact/digest`` removed)."""
    sealed: dict[str, Any] = plain(body)
    sealed["artifact"] = {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": C202_VERSION,
        "digest": "0" * 64,
    }
    sealed["artifact"]["digest"] = owner_digest("logical-artifact/1", sealed).hex
    return sealed


def same_ref(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Whether two refs name the same exact artifact (kind, id, version, digest)."""
    return all(left.get(n) == right.get(n) for n in ("kind", "id", "version", "digest"))


def size_of(body: Any) -> int:
    """The byte size of a body in canonical form (what a retrieval budget counts)."""
    return len(encode(plain(body)))
