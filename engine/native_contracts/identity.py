"""Native-contract record identities: the C201 ``Ref`` of a recorded version and its digest.

``version_digest`` is a version's identity: the sole codec's ``logical-artifact/1`` digest of the
owner record ``{artifact: {kind, id, version}, schema_uri, document}``, where ``document`` is the
recorded document without its own ``ref`` (the one member that carries the digest). A
``ContractRef`` names it with the kind's digest subject (``vocabulary.SUBJECT_OF``). Identifiers
are opaque and assigned by the registry, never derived from a name, URL or content digest.
No second serializer or hash: the digest goes through ``engine.codec.owner_digest``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

from engine.codec import JsonValue, owner_digest

from .vocabulary import SCHEMA_OF, SUBJECT_OF


@dataclass(frozen=True, slots=True)
class ContractRef:
    """An exact recorded version: kind, opaque identifier, version and SHA-256 digest (hex)."""

    kind: str
    id: str
    version: str
    digest: str

    @property
    def subject(self) -> str:
        return SUBJECT_OF[self.kind]

    @property
    def schema_uri(self) -> str:
        return SCHEMA_OF[self.kind]

    def document(self) -> dict[str, Any]:
        """The C201 ``Ref`` document of this version."""
        return {
            "kind": self.kind,
            "id": self.id,
            "version": self.version,
            "digest": {"algorithm": "sha256", "hex": self.digest, "subject": self.subject},
        }

    def names(self, raw: Mapping[str, Any]) -> bool:
        """Whether the C201 ``Ref`` document ``raw`` names exactly this version."""
        return dict(raw) == self.document()


def version_digest(kind: str, record_id: str, version: str, document: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a recorded version (module docstring)."""
    record = {
        "artifact": {"kind": kind, "id": record_id, "version": version},
        "schema_uri": SCHEMA_OF[kind],
        "document": {k: v for k, v in document.items() if k != "ref"},
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex
