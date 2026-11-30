"""Closed checks of the controller's typed values (identifiers, digests, counts, times)."""

from __future__ import annotations

import re
from datetime import datetime

from .refusals import ControlRefusal

_DIGEST = re.compile(r"[a-f0-9]{64}")


def text(name: str, value: object, *, limit: int = 256) -> str:
    if type(value) is not str or not 1 <= len(value) <= limit:
        raise ControlRefusal("invalid_witness", f"{name} must be 1-{limit} characters")
    if any(not " " <= ch <= "~" for ch in value):
        raise ControlRefusal("invalid_witness", f"{name} must be printable ASCII")
    return value


def digest(name: str, value: object, *, nullable: bool) -> str | None:
    if value is None and nullable:
        return None
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise ControlRefusal("invalid_witness", f"{name} must be a lowercase SHA-256 digest")
    return value


def count(name: str, value: object) -> int:
    if type(value) is not int or value < 0:
        raise ControlRefusal("invalid_witness", f"{name} must be a non-negative integer")
    return value


def aware(name: str, value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None:
        raise ControlRefusal("invalid_witness", f"{name} must be an aware datetime")
    return value


__all__ = ["aware", "count", "digest", "text"]
