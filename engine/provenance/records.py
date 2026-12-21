"""F6 provenance records: their exact definitions, typed identities and the one way to accept one.

The F6 design schema (``urn:enargeia:schema:F6:1.0.0``: ``LineageManifest``, ``ServingBarrier``,
``RetentionDisposition``, ``PropagationRun`` and their parts) is checked by the sole policy-record
validator, ``engine.use_policy.validate``; no second validator is added. ``accepted`` runs that
check, then the record kind's semantic invariants (which JSON shape cannot state), and returns a
deeply read-only copy: a caller that keeps and mutates its own value changes nothing recorded.

``ArtifactRef`` identities keep the upstream owner's exact shape (F6 §2): a versioned owned record
by its ``VersionRef``, an unversioned one by its actual ID (no invented version), a public binding
by ``public_id`` plus ``version``, a controlled copy by owner, copy reference and generation.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.use_policy import (
    F1_URI,
    F6_URI,
    RecordVersion,
    SchemaError,
    definition_uri,
    freeze,
    parse_time,
    validate,
)

LINEAGE_MANIFEST: Final = definition_uri(F6_URI, "LineageManifest")
SERVING_BARRIER: Final = definition_uri(F6_URI, "ServingBarrier")
RETENTION_DISPOSITION: Final = definition_uri(F6_URI, "RetentionDisposition")
PROPAGATION_RUN: Final = definition_uri(F6_URI, "PropagationRun")
LAYER_OUTCOME: Final = definition_uri(F6_URI, "LayerOutcome")
RECIPIENT_REPAIR: Final = definition_uri(F6_URI, "RecipientRepair")
PROPAGATION_BUDGET: Final = definition_uri(F6_URI, "PropagationBudget")
ARTIFACT_REF: Final = definition_uri(F6_URI, "ArtifactRef")
CORRECTION_DIRECTIVE: Final = definition_uri(F1_URI, "CorrectionDirective")
EVIDENCE_REF: Final = definition_uri(F1_URI, "EvidenceRef")

ArtifactKey = tuple[str, ...]


class ProvenanceError(ValueError):
    """The base of every refusal this package raises."""


class RecordRejected(ProvenanceError):
    """A record outside its exact schema or one of its semantic invariants: nothing recorded."""

    def __init__(self, code: str, problems: Sequence[str] = ()) -> None:
        self.code = code
        self.problems = tuple(problems)
        super().__init__(f"{code}: {'; '.join(self.problems) or code}")


class Refused(ProvenanceError):
    """An act refused before any change (control, barrier, state, budget, conflict)."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


def accepted(
    definition: str, raw: object, problems: Callable[[Mapping[str, Any]], list[str]] | None = None
) -> Mapping[str, Any]:
    """``raw`` checked against ``definition`` and its invariants, frozen (else rejected)."""
    try:
        validate(definition, raw)
    except SchemaError as error:
        raise RecordRejected("schema", [f"{error.path or '/'}: {error.detail}"]) from None
    frozen: Mapping[str, Any] = freeze(raw)
    found = [] if problems is None else problems(frozen)
    if found:
        raise RecordRejected("invariant", found)
    return frozen


def version_of(ref: Mapping[str, Any]) -> RecordVersion:
    """The F1 ``VersionRef`` ``{id, version}`` as a ``RecordVersion``."""
    return RecordVersion(str(ref["id"]), str(ref["version"]))


def artifact_key(ref: Mapping[str, Any]) -> ArtifactKey:
    """The exact identity of an F6 ``ArtifactRef`` (its own discriminated shape)."""
    kind = str(ref["kind"])
    if kind == "versioned_owned_record":
        return (kind, str(ref["owner_type"]), str(ref["ref"]["id"]), str(ref["ref"]["version"]))
    if kind == "unversioned_owned_record":
        return (kind, str(ref["owner_type"]), str(ref["id"]))
    if kind == "public_binding":
        return (kind, str(ref["owner_type"]), str(ref["public_id"]), str(ref["version"]))
    return (kind, str(ref["owner"]), str(ref["copy_ref"]), str(ref["generation"]))


def time_of(value: object) -> datetime | None:
    """A recorded date-time member, or ``None`` for a JSON null."""
    return None if value is None else parse_time(str(value))


__all__ = [
    "ARTIFACT_REF",
    "CORRECTION_DIRECTIVE",
    "EVIDENCE_REF",
    "LAYER_OUTCOME",
    "LINEAGE_MANIFEST",
    "PROPAGATION_BUDGET",
    "PROPAGATION_RUN",
    "RECIPIENT_REPAIR",
    "RETENTION_DISPOSITION",
    "SERVING_BARRIER",
    "ArtifactKey",
    "ProvenanceError",
    "RecordRejected",
    "Refused",
    "accepted",
    "artifact_key",
    "time_of",
    "version_of",
]
