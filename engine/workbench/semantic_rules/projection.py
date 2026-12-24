"""The SEM-C05 wire documents: the E201 ``ResourceState`` of a typed rule, a transform and an
operator registry version, and their E201 refs.

A record is one immutable version: its state names its exact ref and digest (the ETag), the
lifecycle ``recorded`` (nothing here compiles, activates or reviews it), and, as omissions, what
no longer holds now among the artifacts and records it cites (judged again at every read); a
record that can no longer be bound is ``unavailable`` (E201 has no ``disabled`` availability,
ADR-186 §1). It offers no action and no link: the contract has no revision, list or history
route for these kinds (a changed rule is a new record).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.semantic_rules import SCHEMA_URI, Recorded

from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import wire_time

_OMISSION_MAX: Final = 256


def wire_ref(raw: Mapping[str, Any]) -> Ref:
    """The E201 ``Ref`` of a C202 ``ArtifactRef`` of a kind this owner records; any other kind
    is refused (503: no schema URI is invented for it)."""
    schema = SCHEMA_URI.get(str(raw.get("kind")))
    if schema is None:
        raise CommandRefusal("current_authority_unknown", 503, "record_kind_unknown")
    return Ref(schema, str(raw["kind"]), str(raw["id"]), str(raw["version"]), str(raw["digest"]))


def etag(recorded: Recorded) -> str:
    return f'"{str(recorded.ref["digest"])[:32]}-1"'


def omission(text: str) -> str:
    """An E201 omission (at most 256 characters): a longer ``<code>:<pointer>`` keeps its code
    and names the pointer by its SHA-256 prefix."""
    if len(text) <= _OMISSION_MAX:
        return text
    code, _, pointer = text.partition(":")
    return f"{code[:180]}:sha256-{hashlib.sha256(pointer.encode()).hexdigest()[:32]}"


def resource_state(
    recorded: Recorded,
    grant: GrantScope,
    now: datetime,
    *,
    omissions: Sequence[str],
    unknown: bool,
    disabled: bool = False,
) -> dict[str, Any]:
    """The record's state: ``unavailable`` when it can no longer be bound (``disabled``: its
    operator binding or a record it cites no longer holds; the omissions name why), else
    ``partial`` when anything it cites no longer holds or is unknown."""
    shown = [omission(o) for o in omissions]
    if unknown:
        shown.append("current_authority_unknown")
    return {
        "ref": wire_ref(recorded.ref).wire(),
        "etag": etag(recorded),
        "lifecycle": "recorded",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "unavailable" if disabled else "partial" if shown else "available",
        "omissions": shown,
        "actions": [],
        "links": [],
    }
