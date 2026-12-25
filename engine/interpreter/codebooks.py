"""Codebook lookup (C202 ``lookup_codebook`` over a ``TransformRule`` lookup configuration).

A native code maps to a target concept only through an entry whose relation keeps the fact no
stronger than the source states (``equivalent_in_scope`` or ``source_narrower_than_target``). A
broader, approximate or unsupported mapping, and an unknown code, never emit a target concept:
under ``preserve_unmapped`` they keep the namespaced native code with its meaning unresolved (an
unmapped diagnostic), under ``abstain`` nothing. Only a code read from a genuine native cell is
ever kept as a native code (its ``native_cell_ref`` is that cell's selector): a program literal or
a derived text is no native code, so it abstains unmapped. A display label is never a semantic code.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.semantic_rules import freeze

_EMITTING: Final = ("equivalent_in_scope", "source_narrower_than_target")


@dataclass(frozen=True, slots=True)
class LookupOutcome:
    """A mapped concept payload, a preserved unmapped code payload (``unmapped``), or the reason
    nothing is emitted."""

    payload: Mapping[str, Any] | None
    reason: str | None = None
    unmapped: bool = False


def lookup_code(
    code: str,
    config: Mapping[str, Any],
    codebook_ref: Mapping[str, Any],
    unknown_behavior: str,
    native_cell_ref: str | None,
) -> LookupOutcome:
    """``code`` looked up in the codebook (module docstring)."""
    entry = next((e for e in config["entries"] if e["native_code"] == code), None)
    if entry is not None and entry["relation"] in _EMITTING and entry["target_code"] is not None:
        concept = {
            "kind": "concept",
            "id": entry["target_code"],
            "version": codebook_ref["version"],
        }
        return LookupOutcome(freeze({"kind": "literal", "literal": concept}))
    reason = "unmapped_code" if entry is None else f"mapping_{entry['relation']}"
    if unknown_behavior != "preserve_unmapped" or not code:
        return LookupOutcome(None, reason)
    if native_cell_ref is None:  # nothing native to preserve: never credited to another cell
        return LookupOutcome(None, "unmapped_code_not_native")
    value = {
        "kind": "CodeValue",
        "namespace": config["source_namespace"],
        "code": code,
        "native_cell_ref": native_cell_ref,
        "meaning_state": "unresolved",
        "mapping_ref": {"id": codebook_ref["id"], "version": codebook_ref["version"]},
    }
    return LookupOutcome(freeze({"kind": "inherited_native", "value": value}), reason, True)
