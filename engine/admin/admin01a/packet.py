"""The SHA-256-pinned ADMIN01A normative packet loader (115a deliverable 1).

``load_normative_packet`` reads ``docs/build/planning/v09/packets/ADMIN01A/normative.json``
from its pinned committed bytes (any byte change refuses) and decodes the
``readable-json-object-overrides/1`` factoring: ``{$packet_value: id}`` recursively expands
``dictionary[id]``; ``{$packet_object: id, set: {...}}`` expands the complete dictionary
object then replaces exactly each named key with its decoded explicit value. The decode
convention is the same one the test decoder implements independently — never a second rule.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

REPO_ROOT: Final = Path(__file__).resolve().parents[3]
PACKET_PATH: Final = "docs/build/planning/v09/packets/ADMIN01A/normative.json"
PACKET_SHA256: Final = "b037b965c946f4a1c7c2fcb110d253b697da4604f81fd49e69fe9e9752d58359"


class PacketError(ValueError):
    """Pinned bytes differ, the encoding is unknown, or the factoring cannot decode."""


@dataclass(frozen=True, slots=True)
class NormativePacket:
    """The decoded normative packet: every root and the dictionary ids the decode used."""

    roots: tuple[Any, ...]
    dictionary_ids: frozenset[str]
    raw: dict[str, Any]


def _decode(node: Any, dictionary: dict[str, Any], used: set[str]) -> Any:
    if isinstance(node, dict):
        if set(node) == {"$packet_value"}:
            key = node["$packet_value"]
            used.add(key)
            try:
                return _decode(dictionary[key], dictionary, used)
            except KeyError:
                raise PacketError(f"$packet_value {key!r} absent from dictionary") from None
        if "$packet_object" in node:
            if set(node) - {"$packet_object", "set"}:
                raise PacketError(f"$packet_object node has stray keys {sorted(node)}")
            key = node["$packet_object"]
            used.add(key)
            try:
                base = _decode(dictionary[key], dictionary, used)
            except KeyError:
                raise PacketError(f"$packet_object {key!r} absent from dictionary") from None
            if not isinstance(base, dict):
                raise PacketError(f"$packet_object {key!r} is not an object")
            for name, value in node.get("set", {}).items():
                if name not in base:
                    raise PacketError(f"set key {name!r} absent from base {key!r}")
                base[name] = _decode(value, dictionary, used)
            return base
        return {k: _decode(v, dictionary, used) for k, v in node.items()}
    if isinstance(node, list):
        return [_decode(v, dictionary, used) for v in node]
    return node


def load_normative_packet(
    *, root: Path = REPO_ROOT, path: str = PACKET_PATH, sha256: str = PACKET_SHA256
) -> NormativePacket:
    """Load and fully decode the pinned packet; refuse changed bytes or foreign factoring."""
    raw = (root / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise PacketError(f"{path} does not match its pinned SHA-256")
    document = json.loads(raw)
    if document.get("encoding") != "readable-json-object-overrides/1":
        raise PacketError(f"unknown packet encoding {document.get('encoding')!r}")
    dictionary = document["dictionary"]
    used: set[str] = set()
    roots = _decode(document["roots"], dictionary, used)
    if not isinstance(roots, list):
        raise PacketError("packet roots are not a list")
    return NormativePacket(tuple(roots), frozenset(used), document)


__all__ = [
    "PACKET_PATH",
    "PACKET_SHA256",
    "REPO_ROOT",
    "NormativePacket",
    "PacketError",
    "load_normative_packet",
]
