"""The closed native-contract vocabulary: record kinds, schema URIs and the contract enums.

Each enum tuple is the exact ``enum`` of its definition, in the contract's order: the C201
candidate contract (``urn:enargeia:phase2:c201:candidate:1``: ``Capability``, ``NativeSchemaField``,
``NativeSchemaRevision``, ``NativePreservationProfile``) and the E201 workbench contract
(``urn:enargeia:phase2:E201:contracts:1``: ``ConnectorDraft``, ``CapabilityProbeDraft``,
``ConnectorTestManifest``). The tests re-derive every one from the pinned files.

Four record kinds are kept here: an acquisition stream (the C201 ``StreamContract``, the versioned
recipe of one native namespace and epoch), a native schema (a series of C201
``NativeSchemaRevision`` versions describing one stream), a connector profile (E201
``ConnectorDraft``) and a capability probe plan (E201 ``CapabilityProbeDraft``).
"""

from __future__ import annotations

from typing import Final

C201_SCHEMA: Final = "urn:enargeia:phase2:c201:candidate:1"
E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
STREAM_KIND: Final = "acquisition_stream"
NATIVE_SCHEMA_KIND: Final = "native_schema_revision"
CONNECTOR_KIND: Final = "ConnectorDraft"
PROBE_KIND: Final = "CapabilityProbeDraft"
STREAM_SCHEMA: Final = C201_SCHEMA + "#/$defs/StreamContract"
NATIVE_SCHEMA_SCHEMA: Final = C201_SCHEMA + "#/$defs/NativeSchemaRevision"
CONNECTOR_SCHEMA: Final = E201_SCHEMA + "#/$defs/ConnectorDraft"
PROBE_SCHEMA: Final = E201_SCHEMA + "#/$defs/CapabilityProbeDraft"
SCHEMA_OF: Final = {
    STREAM_KIND: STREAM_SCHEMA,
    NATIVE_SCHEMA_KIND: NATIVE_SCHEMA_SCHEMA,
    CONNECTOR_KIND: CONNECTOR_SCHEMA,
    PROBE_KIND: PROBE_SCHEMA,
}
# The C201 ``Digest.subject`` a recorded version's ref names: a stream contract and a connector
# are contracts, a native schema revision is a schema (the digest covers the recorded document).
SUBJECT_OF: Final = {
    STREAM_KIND: "contract",
    NATIVE_SCHEMA_KIND: "schema",
    CONNECTOR_KIND: "contract",
    PROBE_KIND: "contract",
}
# The C201 document version a recorded envelope names (the URI's version).
C201_SCHEMA_VERSION: Final = "1"

CAPABILITY_NAMES: Final = (
    "metadata_enumeration",
    "metadata_search",
    "bulk",
    "snapshot",
    "offset_paging",
    "keyset_paging",
    "opaque_paging",
    "delta",
    "updated_at",
    "conditional_get",
    "range_resume",
    "browser_recipe",
    "document_extraction",
    "ocr",
)
CAPABILITY_STATUSES: Final = (
    "documented_only",
    "observed",
    "qualified",
    "unsupported",
    "unknown",
    "withdrawn",
)
# The one status that enables a capability, and the statuses that claim an actual observation.
ENABLING_STATUS: Final = "qualified"
OBSERVED_STATUSES: Final = ("observed", "qualified")
# The statuses a connector profile or a probe plan may claim: documentation and its absence only
# (C201 §7: documentation alone may propose but never activates a capability).
DOCUMENTATION_STATUSES: Final = ("documented_only", "unsupported", "unknown", "withdrawn")
# The one documentation status that claims a capability: ``unsupported``, ``unknown`` and
# ``withdrawn`` are the connector's own statement that it does not (ADR-151 §5).
CLAIMING_STATUS: Final = "documented_only"
# The kind a connector profile's ``origin_policy_ref`` names: the exact versioned origin policy
# its routes are admitted under (E201 defines no body for it; ADR-151 §4).
ORIGIN_POLICY_KIND: Final = "OriginPolicy"

DRIFT_CLASSES: Final = (
    "none",
    "optional_addition",
    "representation",
    "key",
    "meaning",
    "universe",
    "unknown",
)
KEY_ROLES: Final = ("none", "candidate", "qualified")
KEY_SEMANTICS: Final = ("documented_native", "candidate", "unknown")
PRESERVATION_PURPOSE: Final = "native_preservation_only"

PLATFORMS: Final = ("catalog_api", "row_api", "bulk_file", "document", "html", "browser_recipe")
PROBE_CLASSES: Final = ("metadata_only", "admitted_bounded_sample")
TEST_VERDICTS: Final = ("valid", "invalid", "partial", "unknown", "unavailable")

# The F1 acts a policy evaluation must answer: a stream contract's acquisition, and each probe
# class's own act (a metadata-only probe reads metadata; a bounded sample acquires once).
ACQUISITION_ACTS: Final = ("acquire_once", "acquire_recurring")
PROBE_ACTS: Final = {
    "metadata_only": ("access_document",),
    "admitted_bounded_sample": ("acquire_once",),
}
F1_EVALUATION_OWNER: Final = "F1.UseEvaluation"
