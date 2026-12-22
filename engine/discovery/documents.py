"""The closed C201 ``Campaign`` decoder, the C201 ``FrontierEntry`` and ``MetadataObservation``
document builders, and the version digest of every discovery record.

``decode_campaign`` accepts exactly the C201 ``Campaign`` definition (``additionalProperties:
false`` at every depth, every required member, exact types, enums, ``minimum``/``maximum`` and the
nested ``Envelope``, ``Ref``, ``EvidenceRef``, ``UseEvaluationRef``, ``BudgetBinding`` and
``BudgetDimension``) through the catalog's one reader of the shared C201 base definitions
(``engine.source_catalog.C201Reader``) and returns a deep plain copy; otherwise it raises
``ShapeError`` with every problem at its RFC 6901 pointer. Tests check every accepted and refused
case against the one schema validator over a registry extended with the C201 definitions (an
independent oracle, as for the catalog decoders; D-DISC01A-8).

A decoded campaign is a proposal: the registry replaces its server-owned members (the envelope's
``id``, ``schema_version``, ``recorded_at`` and ``producer_id``, the ``ref``, the ``state`` and
every budget dimension's ``spent``/``reserved``/``unknown_expenditure``: spend is the kernel root
ledger's, never the caller's word) and checks the rest against current state.

``record_digest`` is the sole codec's ``logical-artifact/1`` digest of ``{artifact: {kind, id,
version}, schema_uri, document}`` with the document's own ``ref`` left out; a JSON fraction is
hashed as the decimal it is written as (the codec takes no binary float). No second serializer.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest
from engine.source_catalog import C201Reader, plain_copy

from .vocabulary import BUDGET_DIMENSION_NAMES, CAMPAIGN_STATES

CAMPAIGN_MEMBERS: Final = (
    "envelope",
    "ref",
    "purpose",
    "workload_refs",
    "coverage_cell_refs",
    "seed_refs",
    "allowed_route_refs",
    "metadata_admission",
    "ranking_policy_ref",
    "max_depth",
    "max_new_origins",
    "max_candidates",
    "exploration_share",
    "discovery_disabled",
    "budget",
    "schedule_ref",
    "state",
    "stop_rule",
)
_BUDGET_MEMBERS: Final = (
    "root_id",
    "revision",
    "absolute_deadline",
    "dimensions",
    "owner_id",
    "execution_enabled",
)
_DIMENSION_MEMBERS: Final = (
    "name",
    "limit",
    "spent",
    "reserved",
    "unit",
    "currency",
    "unknown_expenditure",
)


def _number(value: object) -> bool:
    return type(value) in (int, float)


class _CampaignReader(C201Reader):
    def count(self, value: object, pointer: str) -> None:
        if type(value) is not int:
            self.bad(pointer, "integer_expected")
        elif value < 0:
            self.bad(pointer, "minimum")

    def quantity(self, value: object, pointer: str, maximum: float | None = None) -> None:
        if not _number(value):
            self.bad(pointer, "number_expected")
        elif cast(float, value) < 0 or (maximum is not None and cast(float, value) > maximum):
            self.bad(pointer, "minimum" if cast(float, value) < 0 else "maximum")

    def flag(self, value: object, pointer: str) -> None:
        if type(value) is not bool:
            self.bad(pointer, "boolean_expected")

    def use_evaluation(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, ("contract_owner", "id", "evidence_locator"))
        if "contract_owner" in got and got["contract_owner"] != "F1.UseEvaluation":
            self.bad(f"{pointer}/contract_owner", "const_value")
        if "id" in got:
            self.identifier(got["id"], f"{pointer}/id")
        if "evidence_locator" in got:
            self.text(got["evidence_locator"], f"{pointer}/evidence_locator")

    def dimension(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, _DIMENSION_MEMBERS)
        if "name" in got:
            self.enum(got["name"], f"{pointer}/name", BUDGET_DIMENSION_NAMES)
        if "limit" in got:
            self.nullable(got["limit"], f"{pointer}/limit", self.quantity)
        for name in ("spent", "reserved"):
            if name in got:
                self.quantity(got[name], f"{pointer}/{name}")
        if "unit" in got:
            self.text(got["unit"], f"{pointer}/unit")
        if "currency" in got:
            self.nullable(got["currency"], f"{pointer}/currency", self.text)
        if "unknown_expenditure" in got:
            self.flag(got["unknown_expenditure"], f"{pointer}/unknown_expenditure")

    def budget(self, value: object, pointer: str) -> None:
        got = self.members(value, pointer, _BUDGET_MEMBERS)
        for name in ("root_id", "owner_id"):
            if name in got:
                self.identifier(got[name], f"{pointer}/{name}")
        if "revision" in got:
            self.text(got["revision"], f"{pointer}/revision")
        if "absolute_deadline" in got:
            self.time(got["absolute_deadline"], f"{pointer}/absolute_deadline")
        if "dimensions" in got:
            self.array(got["dimensions"], f"{pointer}/dimensions", self.dimension)
        if "execution_enabled" in got:
            self.flag(got["execution_enabled"], f"{pointer}/execution_enabled")


def decode_campaign(raw: object, pointer: str = "") -> dict[str, Any]:
    """The exact C201 ``Campaign`` at ``pointer`` of a submitted body (``ShapeError``)."""
    reader = _CampaignReader()
    got = reader.members(raw, pointer, CAMPAIGN_MEMBERS)
    if "envelope" in got:
        reader.envelope(got["envelope"], f"{pointer}/envelope")
    for name in ("ref", "ranking_policy_ref"):
        if name in got:
            reader.ref(got[name], f"{pointer}/{name}")
    for name in ("purpose", "stop_rule"):
        if name in got:
            reader.text(got[name], f"{pointer}/{name}")
    for name in ("workload_refs", "coverage_cell_refs", "allowed_route_refs"):
        if name in got:
            reader.array(got[name], f"{pointer}/{name}", reader.ref)
    if "seed_refs" in got:
        reader.array(got["seed_refs"], f"{pointer}/seed_refs", reader.evidence)
    if "metadata_admission" in got:
        reader.use_evaluation(got["metadata_admission"], f"{pointer}/metadata_admission")
    for name in ("max_depth", "max_new_origins", "max_candidates"):
        if name in got:
            reader.count(got[name], f"{pointer}/{name}")
    if "exploration_share" in got:
        reader.quantity(got["exploration_share"], f"{pointer}/exploration_share", 1)
    if "discovery_disabled" in got:
        reader.flag(got["discovery_disabled"], f"{pointer}/discovery_disabled")
    if "budget" in got:
        reader.budget(got["budget"], f"{pointer}/budget")
    if "schedule_ref" in got:
        reader.nullable(got["schedule_ref"], f"{pointer}/schedule_ref", reader.ref)
    if "state" in got:
        reader.enum(got["state"], f"{pointer}/state", CAMPAIGN_STATES)
    reader.done()
    copied: dict[str, Any] = plain_copy(raw)
    return copied


def _exact(value: Any) -> Any:
    if type(value) is float:
        return Decimal(repr(value))
    if isinstance(value, Mapping):
        return {name: _exact(member) for name, member in value.items()}
    if isinstance(value, list | tuple):
        return [_exact(member) for member in value]
    return value


def record_digest(
    kind: str, record_id: str, version: str, schema_uri: str, document: Mapping[str, Any]
) -> str:
    """The ``logical-artifact/1`` identity of one recorded discovery document (module
    docstring)."""
    record = {
        "artifact": {"kind": kind, "id": record_id, "version": version},
        "schema_uri": schema_uri,
        "document": {k: _exact(v) for k, v in document.items() if k != "ref"},
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def c201_ref(
    kind: str, record_id: str, version: str, hex_digest: str, subject: str
) -> dict[str, Any]:
    """A C201 ``Ref`` document."""
    return {
        "kind": kind,
        "id": record_id,
        "version": version,
        "digest": {"algorithm": "sha256", "hex": hex_digest, "subject": subject},
    }
