"""What the complete storage-schema installation must look like in ``pg_catalog``.

Two pinned facts, both read with the core contract's ``installed_definition`` (same queries, same
deparse, role names never enter the snapshot):

* ``STORAGE_DEFINITION_SHA256``: the definition of the two new schemas (``platform_contract``,
  ``engine_p2``) after the exact overlay + D201 SQL and the declared registration row.
* ``CORE_CONTRACT_CHANGES``: the only changes the D201 SQL (and its registration row) make inside
  the J1 schemas, as ``key -> (before, after)`` (``before`` ``None`` = added). Reverting exactly
  these keys in a live J1 snapshot must reproduce the pinned ``INTEGRATED_DEFINITION_SHA256``:
  every other J1 column, type, PK/FK/unique/check constraint, index, user trigger, RLS flag,
  policy, function, privilege and catalog row in that snapshot is byte-identical to the complete
  integrated installation. (Outside the snapshot, J1 tables referenced by the new foreign keys
  gain PostgreSQL's internal RI triggers, so referenced J1 rows become delete/update-restricted.)

Deparse output is PostgreSQL-major specific (18 here, as in ADR-003). See ADR-005.
"""

from __future__ import annotations

from engine.database.core_contract import INTEGRATED_DEFINITION_SHA256, definition_digest

from .artifacts import NEW_SCHEMAS

# Name resolution while executing each artifact. The overlay needs nothing beyond pg_catalog;
# D201 names PostGIS's ``geometry`` type unqualified, so the PostGIS schema follows pg_catalog.
# pg_catalog is searched first, but an exact-match ``public`` operator on a J1 domain type could
# still be chosen, so the preflight refuses any non-extension object in ``public`` (operators,
# collations, casts, text-search objects included) and the pinned digests catch any deparse drift.
OVERLAY_SEARCH_PATH = "pg_catalog, pg_temp"
D201_SEARCH_PATH = "pg_catalog, public, pg_temp"

# Re-pinned for AM-01 (ADR-014; was 56d6d7bc...c260 before the page-token guard compiled).
STORAGE_DEFINITION_SHA256 = "929cfb4a33b5394116d852ec84da30caf2de1ea20efd9e5acf1ca45fbde2fec5"


_OWNERS = "'F1'::text, 'F2'::text, 'F3'::text, 'F4'::text, 'F5'::text, 'F6'::text"
_UNIQUE_HANDLE = "native_occurrence_source_record_id_storage_id_key"

# Exactly what D201 (lines 257-266) and the handle registration change inside J1. The
# validated_record CHECK is unnamed in D201; PostgreSQL 18 names it ``validated_record_check5``.
CORE_CONTRACT_CHANGES: dict[str, tuple[str | None, str]] = {
    "catalog_row:g2_contract:D201.SourceRecordHandleV2": (
        None,
        '{"schema_uri": "urn:enargeia:phase2:D201:contracts:1#/$defs/SourceRecordHandleV2", '
        '"record_type": "D201.SourceRecordHandleV2", "identity_shape": "id", '
        '"semantic_owner": "D201", "tenant_private": false, "artifact_sha256": '
        '"716a856425c7edbd2e03623909687e8b122be1b998320aa62e526cd215bfad13"}',
    ),
    f"constraint:g2_contract.native_occurrence.{_UNIQUE_HANDLE}": (
        None,
        "UNIQUE (source_record_id, storage_id)",
    ),
    f"index:g2_contract.native_occurrence.{_UNIQUE_HANDLE}": (
        None,
        f"CREATE UNIQUE INDEX {_UNIQUE_HANDLE} ON g2_contract.native_occurrence"
        " USING btree (source_record_id, storage_id)",
    ),
    "constraint:g2_contract.schema_catalog.schema_catalog_semantic_owner_check": (
        f"CHECK ((semantic_owner = ANY (ARRAY[{_OWNERS}])))",
        f"CHECK ((semantic_owner = ANY (ARRAY[{_OWNERS}, 'D201'::text])))",
    ),
    "constraint:g2_contract.validated_record.validated_record_check5": (
        None,
        "CHECK ((((record_type)::text <> 'D201.SourceRecordHandleV2'::text) OR"
        " ((version_key = ''::text) AND ((body ->> 'kind'::text) = 'SourceRecordHandleV2'::text)"
        " AND ((body ->> 'id'::text) = (object_id)::text) AND"
        " ((body #>> '{created_commit,scope_id}'::text[]) = (scope_id)::text) AND"
        " (((body #>> '{created_commit,sequence}'::text[]))::bigint = knowledge_sequence))))",
    ),
}

ALLOWED_NON_OWNER_PRIVILEGE = ("type", "PUBLIC", "USAGE")  # finding F-001; owner: isolation


def core_contract_change_problems(j1_definition: dict[str, str]) -> list[str]:
    """Problems with the J1 part of the live definition (empty = exactly J1 + declared delta)."""
    problems = [
        f"J1 definition {key} is not its declared post-D201 value"
        for key, (_, after) in sorted(CORE_CONTRACT_CHANGES.items())
        if j1_definition.get(key) != after
    ]
    restored = dict(j1_definition)
    for key, (before, _) in CORE_CONTRACT_CHANGES.items():
        if before is None:
            restored.pop(key, None)
        else:
            restored[key] = before
    digest = definition_digest(dict(sorted(restored.items())))
    if digest != INTEGRATED_DEFINITION_SHA256:
        problems.append(
            f"J1 definition minus the declared D201 delta has digest {digest}, not the core "
            f"contract's pinned {INTEGRATED_DEFINITION_SHA256}: an inherited J1 subject changed"
        )
    return problems


__all__ = [
    "ALLOWED_NON_OWNER_PRIVILEGE",
    "CORE_CONTRACT_CHANGES",
    "D201_SEARCH_PATH",
    "NEW_SCHEMAS",
    "OVERLAY_SEARCH_PATH",
    "STORAGE_DEFINITION_SHA256",
    "core_contract_change_problems",
]
