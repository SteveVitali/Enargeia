"""The PLUTO ``LandUse`` candidate codebook (D203 ``/x_land_use``) and its native reading.

``decode_land_use`` accepts exactly the D203 member set: the candidate dictionary version, the
entries (unique native codes, each with its candidate display label and source-specific concept),
the closed native unknown states, the broader-use statement (``no_supported_mapping``: a source
category is never the actual use of a building, tenant or unit) and the ``lookup_codebook``
template, whose entries must be exactly the codebook's (same codes, each target the entry's
source concept) and whose unknown behaviour is ``preserve_unmapped``.

``read_code`` keeps the native value as written. A listed code reads as its source concept under
the template's own relation word (``equivalent_in_scope``, kept, never translated into the
registry's mapping relations: D-PROOF01A-4); a native unknown state (``null``, ``empty``,
``not_in_schema``, ``unavailable``) stays that state; any other code is ``unrecognized_code`` and
unmapped, never forced to a neighbour. The codebook is a candidate documentary basis: its entries
still require source-produced verification before any profile binding.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from .registry_rows import Reader

LAND_USE_MEMBERS: Final = (
    "candidate_dictionary_version",
    "entries",
    "native_unknowns",
    "broader_use_mapping",
    "lookup_template",
)
ENTRY_MEMBERS: Final = ("native_code", "candidate_display_label", "source_concept")
LOOKUP_MEMBERS: Final = ("artifact", "operator", "operator_contract_ref", "config")
CONFIG_MEMBERS: Final = ("kind", "source_namespace", "entries", "unknown_behavior")
LOOKUP_ENTRY_MEMBERS: Final = ("native_code", "target_code", "relation")
REF_MEMBERS: Final = ("id", "version", "kind", "schema_version", "digest")
NATIVE_UNKNOWNS: Final = ("null", "empty", "not_in_schema", "unavailable", "unrecognized_code")
UNRECOGNIZED: Final = "unrecognized_code"
NO_SUPPORTED_MAPPING: Final = "no_supported_mapping"


@dataclass(frozen=True, slots=True)
class CodeReading:
    native: str | None
    state: str
    concept: str | None
    relation: str | None


@dataclass(frozen=True, slots=True)
class LandUseCodebook:
    dictionary_version: str
    entries: MappingProxyType[str, tuple[str, str]]
    native_unknowns: tuple[str, ...]
    broader_use_mapping: str
    source_namespace: str
    relations: MappingProxyType[str, str]
    lookup_artifact: tuple[str, str, str, str, str]

    def read_code(self, native: str | None, state: str = "present") -> CodeReading:
        """The reading of one observed value: ``state`` is the observation's own state
        (``present`` with the native lexeme, or one of the native unknown states)."""
        if state != "present":
            if state not in self.native_unknowns or state == UNRECOGNIZED:
                raise ValueError(f"native state {state!r} is not declared")
            return CodeReading(None, state, None, None)
        if type(native) is not str:
            raise ValueError("a present value is its native lexeme")
        found = self.entries.get(native)
        if found is None:
            return CodeReading(native, UNRECOGNIZED, None, None)
        return CodeReading(native, "present", found[1], self.relations[native])

    def broader_use(self) -> None:
        """There is no supported mapping to building, tenant or unit use."""
        raise ValueError(self.broader_use_mapping)


def decode_land_use(plain: object, pointer: str = "/x_land_use") -> LandUseCodebook:
    """The closed codebook and lookup template (``WorkloadShapeError`` otherwise)."""
    r = Reader()
    got = r.members(plain, pointer, LAND_USE_MEMBERS)
    entries: dict[str, tuple[str, str]] = {}
    for i, row in enumerate(r.items(got.get("entries"), f"{pointer}/entries")):
        p = f"{pointer}/entries/{i}"
        e = r.members(row, p, ENTRY_MEMBERS)
        code = r.text(e.get("native_code"), f"{p}/native_code")
        if code in entries:
            r.fail(f"{p}/native_code", "duplicate_code")
        entries[code] = (
            r.text(e.get("candidate_display_label"), f"{p}/candidate_display_label"),
            r.text(e.get("source_concept"), f"{p}/source_concept"),
        )
    unknowns = r.texts(got.get("native_unknowns"), f"{pointer}/native_unknowns")
    if unknowns != NATIVE_UNKNOWNS:
        r.fail(f"{pointer}/native_unknowns", "native_unknowns")
    broader = r.text(got.get("broader_use_mapping"), f"{pointer}/broader_use_mapping")
    if not broader.startswith(NO_SUPPORTED_MAPPING):
        r.fail(f"{pointer}/broader_use_mapping", "broader_use_mapping")
    lp = f"{pointer}/lookup_template"
    lookup = r.members(got.get("lookup_template"), lp, LOOKUP_MEMBERS)
    artifact = r.members(lookup.get("artifact"), f"{lp}/artifact", REF_MEMBERS)
    r.members(lookup.get("operator_contract_ref"), f"{lp}/operator_contract_ref", REF_MEMBERS)
    if lookup.get("operator") != "lookup_codebook":
        r.fail(f"{lp}/operator", "operator")
    config = r.members(lookup.get("config"), f"{lp}/config", CONFIG_MEMBERS)
    if config.get("kind") != "lookup":
        r.fail(f"{lp}/config/kind", "enum")
    if config.get("unknown_behavior") != "preserve_unmapped":
        r.fail(f"{lp}/config/unknown_behavior", "unknown_behavior")
    relations: dict[str, str] = {}
    for i, row in enumerate(r.items(config.get("entries"), f"{lp}/config/entries")):
        p = f"{lp}/config/entries/{i}"
        e = r.members(row, p, LOOKUP_ENTRY_MEMBERS)
        code = r.text(e.get("native_code"), f"{p}/native_code")
        target = r.text(e.get("target_code"), f"{p}/target_code")
        if code in relations or code not in entries or entries[code][1] != target:
            r.fail(p, "lookup_disagrees_with_codebook")
        relations[code] = r.text(e.get("relation"), f"{p}/relation")
    if set(relations) != set(entries):
        r.fail(f"{lp}/config/entries", "lookup_disagrees_with_codebook")
    r.finish()
    return LandUseCodebook(
        r.text(got.get("candidate_dictionary_version"), f"{pointer}/candidate_dictionary_version"),
        MappingProxyType(entries),
        unknowns,
        broader,
        str(config.get("source_namespace")),
        MappingProxyType(relations),
        tuple(str(artifact.get(n)) for n in REF_MEMBERS),  # type: ignore[arg-type]
    )
