"""Catalog record identities: the C201 ``Ref`` of a version and the two digests the catalog takes.

* ``version_digest``: a version's identity, the sole codec's ``logical-artifact/1`` digest of the
  owner record ``{artifact: {kind, id, version}, schema_uri, document}``, where ``document`` is
  the recorded C201 document without its own ``ref`` (the one member that carries the digest).
  The ``ref`` names it with subject ``selected_projection``: the digest covers that projection.
* ``membership_digest``: a source group's ``membership_digest``, ``logical-artifact/1`` over
  ``{artifact: {kind: "SourceGroupMembership", id}, members}`` (the exact member refs in their
  recorded order, nothing else), with subject ``manifest``: equal memberships of one group have
  equal digests whenever they were frozen.

No second serializer or hash: both go through ``engine.codec.owner_digest`` (ADR-136 §3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest

from .vocabulary import CATALOG_OBJECT_SCHEMA, GROUP_KIND, SOURCE_GROUP_SCHEMA

VERSION_SUBJECT: Final = "selected_projection"
MEMBERSHIP_SUBJECT: Final = "manifest"


@dataclass(frozen=True, slots=True)
class CatalogRef:
    """An exact C201 ``Ref``: kind, opaque identifier, version and SHA-256 digest (hex)."""

    kind: str
    id: str
    version: str
    digest: str
    subject: str = VERSION_SUBJECT

    @classmethod
    def of(cls, raw: Mapping[str, Any]) -> CatalogRef:
        """The ref of a decoded C201 ``Ref`` document."""
        digest = raw["digest"]
        return cls(raw["kind"], raw["id"], raw["version"], digest["hex"], digest["subject"])

    def document(self) -> dict[str, Any]:
        """The C201 ``Ref`` document."""
        return {
            "kind": self.kind,
            "id": self.id,
            "version": self.version,
            "digest": {"algorithm": "sha256", "hex": self.digest, "subject": self.subject},
        }

    @property
    def schema_uri(self) -> str:
        return SOURCE_GROUP_SCHEMA if self.kind == GROUP_KIND else CATALOG_OBJECT_SCHEMA


def version_digest(kind: str, record_id: str, version: str, document: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a recorded version (module docstring)."""
    record = {
        "artifact": {"kind": kind, "id": record_id, "version": version},
        "schema_uri": SOURCE_GROUP_SCHEMA if kind == GROUP_KIND else CATALOG_OBJECT_SCHEMA,
        "document": {k: v for k, v in document.items() if k != "ref"},
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def membership_digest(group_id: str, members: list[Any]) -> dict[str, str]:
    """A source group's C201 ``membership_digest`` (module docstring)."""
    record = {"artifact": {"kind": "SourceGroupMembership", "id": group_id}, "members": members}
    return {
        "algorithm": "sha256",
        "hex": owner_digest("logical-artifact/1", cast(JsonValue, record)).hex,
        "subject": MEMBERSHIP_SUBJECT,
    }
