"""Strict bounded JSON: a structural pre-scan, then the engine codec's strict parse.

``bounded_json`` first scans the source bytes without decoding them: the body is at most the
plan's body bound, containers nest at most ``json_depth`` deep and every string token (member
names included) is at most ``json_string_bytes`` long, measured on its source bytes. Only then
does it hand the bytes to ``engine.codec.parse``, the engine's one strict JSON parser, which
refuses a byte-order mark, invalid UTF-8, duplicate decoded member names, lone surrogates and
non-JSON constants and keeps numbers exact. String values such as ``"00123"`` keep their
leading zeros and ``null`` stays ``None``: nothing is coerced into a fact.
"""

from __future__ import annotations

from dataclasses import dataclass

from engine.codec import CodecError, Json, parse
from engine.security import LIMITS

from .refusals import JsonRefused


@dataclass(frozen=True, slots=True)
class ParseLimits:
    """Effective strict-JSON bounds; ``0`` disables parsing. A value above its G3 ceiling is
    refused at construction and again by ``bounded_json``."""

    body_bytes: int
    depth: int
    string_bytes: int

    def __post_init__(self) -> None:
        self.check()

    def check(self) -> None:
        ceilings = {
            "body_bytes": LIMITS.fetch_decoded_bytes,
            "depth": LIMITS.json_depth,
            "string_bytes": LIMITS.json_string_bytes,
        }
        for name, ceiling in ceilings.items():
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= ceiling:
                raise JsonRefused("invalid_limits", f"{name} is in 0..{ceiling} (G3 ceiling)")

    @classmethod
    def effective(
        cls, body_bytes: int | None, depth: int | None = None, string_bytes: int | None = None
    ) -> ParseLimits:
        """The minimum of the admitted values and the G3 ceilings. ``body_bytes`` is the
        plan's (no G3 parser body ceiling exists beyond the fetch decoded bound); unset depth or
        string bounds take the G3 ceiling, unset or zero body disables."""
        return cls(
            body_bytes=min(body_bytes or 0, LIMITS.fetch_decoded_bytes),
            depth=min(LIMITS.json_depth if depth is None else depth, LIMITS.json_depth),
            string_bytes=min(
                LIMITS.json_string_bytes if string_bytes is None else string_bytes,
                LIMITS.json_string_bytes,
            ),
        )


def bounded_json(data: bytes, limits: ParseLimits) -> Json:
    """Parse ``data`` as strict JSON within ``limits`` (module docstring)."""
    if type(data) is not bytes:
        raise JsonRefused("not_bytes", "strict JSON parses original bytes")
    if not isinstance(limits, ParseLimits):
        raise JsonRefused("invalid_limits", "limits are ParseLimits")
    limits.check()
    if limits.body_bytes <= 0 or limits.depth <= 0 or limits.string_bytes <= 0:
        raise JsonRefused("operation_disabled", "a JSON bound is zero or unset")
    if len(data) > limits.body_bytes:
        raise JsonRefused("body_too_large", f"{len(data)} > {limits.body_bytes} bytes")
    _prescan(data, limits)
    try:
        return parse(data)
    except CodecError as exc:
        raise JsonRefused(exc.code, exc.detail) from exc


def _prescan(data: bytes, limits: ParseLimits) -> None:
    depth = 0
    index, size = 0, len(data)
    while index < size:
        byte = data[index]
        if byte == 0x22:  # a string token: find its end, honouring backslash escapes
            end = index + 1
            while end < size and data[end] != 0x22:
                end += 2 if data[end] == 0x5C else 1
            if end - index - 1 > limits.string_bytes:
                raise JsonRefused("string_too_long", f"a string over {limits.string_bytes} bytes")
            index = end + 1
            continue
        if byte in (0x5B, 0x7B):
            depth += 1
            if depth > limits.depth:
                raise JsonRefused("depth_exceeded", f"nesting deeper than {limits.depth}")
        elif byte in (0x5D, 0x7D):
            depth -= 1
        index += 1


__all__ = ["ParseLimits", "bounded_json"]
