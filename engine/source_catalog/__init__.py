"""The source catalog: distinct catalog identities, frozen source groups and source binding.

* ``vocabulary``: the closed C201 enums (object kinds, readiness, health, evidence kinds, digest
  subjects) and the record schema URIs;
* ``documents``: closed decoders of the C201 ``CatalogObject`` and ``SourceGroup`` documents;
* ``identity``: ``CatalogRef`` and the version and membership digests (through the sole codec);
* ``registry``: ``SourceCatalog``, the in-process append-only catalog of objects and groups, and
  its binding of policy resource ids to one catalog source.

A library (layer ``source_catalog -> codec``): no HTTP, no Django, no database. A catalog record
is metadata about a source; it never admits a source, grants a use or establishes that two
records describe the same real-world thing (C201 I01, I02, I11).
"""

from .documents import (
    CATALOG_OBJECT_MEMBERS,
    SOURCE_GROUP_MEMBERS,
    C201Reader,
    CatalogError,
    Problem,
    ShapeError,
    decode_catalog_object,
    decode_source_group,
    plain_copy,
)
from .identity import CatalogRef, membership_digest, version_digest
from .registry import (
    MEMBER_STATES,
    METADATA_REVIEW_STEPS,
    CatalogRefusal,
    CatalogVersion,
    Event,
    MemberResolver,
    MemberState,
    RecordState,
    SourceCatalog,
    SourceIdentityRecorder,
)
from .vocabulary import (
    C201_SCHEMA,
    CATALOG_OBJECT_SCHEMA,
    GROUP_KIND,
    HEALTH,
    OBJECT_KINDS,
    READINESS,
    SOURCE_GROUP_SCHEMA,
)

__all__ = [
    "C201_SCHEMA",
    "CATALOG_OBJECT_MEMBERS",
    "CATALOG_OBJECT_SCHEMA",
    "GROUP_KIND",
    "HEALTH",
    "MEMBER_STATES",
    "METADATA_REVIEW_STEPS",
    "OBJECT_KINDS",
    "READINESS",
    "SOURCE_GROUP_MEMBERS",
    "SOURCE_GROUP_SCHEMA",
    "C201Reader",
    "CatalogError",
    "CatalogRef",
    "CatalogRefusal",
    "CatalogVersion",
    "Event",
    "MemberResolver",
    "MemberState",
    "Problem",
    "RecordState",
    "ShapeError",
    "SourceCatalog",
    "SourceIdentityRecorder",
    "decode_catalog_object",
    "decode_source_group",
    "membership_digest",
    "plain_copy",
    "version_digest",
]
