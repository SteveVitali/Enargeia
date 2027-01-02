"""The path identifier of one exact artifact, shared by the owners whose routes name artifacts."""

from __future__ import annotations

import base64
import binascii
from typing import Final

from engine.codec import CodecError, encode, parse

from .commands import CommandRefusal

ID_MAX: Final = 256  # of every E201 identifier


def path_name(node: tuple[str, str, str]) -> str:
    """The path identifier of the artifact ``(kind, ID, version)``: base64url of its canonical JSON.
    An E201 path carries one ``{id}`` of one segment, a stored ID may hold any character, and an ID
    without its version would name a history, not an artifact. Refused 503 where no path could carry
    it: it is never cut to fit."""
    name = _spelled(node)
    if len(name) > ID_MAX:
        raise CommandRefusal("dependency_unavailable", 503, "identifier_too_long")
    return name


def _spelled(node: tuple[str, str, str]) -> str:
    return base64.urlsafe_b64encode(encode(list(node))).decode().rstrip("=")


def named_by(identifier: str) -> tuple[str, str, str] | None:
    """The artifact that ``identifier`` names, if ``path_name`` writes it exactly so."""
    if not 1 <= len(identifier) <= ID_MAX:
        return None
    try:
        padded = identifier + "=" * (-len(identifier) % 4)
        node = parse(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, CodecError, ValueError):
        return None
    if not isinstance(node, list) or len(node) != 3 or not all(type(n) is str for n in node):
        return None
    kind, name, version = map(str, node)
    if "\x00" in kind + name + version or _spelled((kind, name, version)) != identifier:
        return None
    return kind, name, version


__all__ = ["ID_MAX", "named_by", "path_name"]
