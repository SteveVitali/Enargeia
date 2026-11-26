"""What a complete integrated J1 installation must look like in ``pg_catalog``.

Three kinds of check, all read-only:

* ``installed_definition`` snapshots every definition the SQL controls (columns, constraints,
  domains, indexes, triggers, policies, RLS flags, views, function definitions, privileges,
  comments and both schema-catalog tables) as ``key -> text``. Its digest is pinned in
  ``INTEGRATED_DEFINITION_SHA256``; dropping, editing or adding any of them changes it.
* ``declared_function_bodies`` / ``installed_function_bodies``: every function's installed body
  is the LAST definition in the SQL (so the tail's ``CREATE OR REPLACE`` really replaced the
  base ``check_refund_capacity``).
* ``TYPED_DOCUMENT_PROJECTIONS`` is the J1 contract's ``/typed_document_projections`` map;
  ``installed_typed_projections`` reads the ``typed_document_reference`` triggers that enforce it.

Role names never enter the snapshot: a privilege grantee is ``owner``, ``PUBLIC`` or the role.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import psycopg

from engine.database.catalog_inventory import catalog_interface
from engine.database.sql_script import Statement

SCHEMAS = ("g2_contract", "j1_contract")

# Fixed name resolution while installing and reading definitions: deparsed definitions depend
# on search_path, and an unqualified CREATE then fails instead of landing in ``public``.
SAFE_SEARCH_PATH = "pg_catalog, pg_temp"

# Digest of ``installed_definition`` for the complete original J1 SQL on PostgreSQL 18
# (deparse output is major-version specific). See ADR-003.
INTEGRATED_DEFINITION_SHA256 = "392325cde62388d47ed41f9e542b37a07929def432f7821f069b013cdc256b3f"

# J1 contract (docs/research/J1_artifacts/P01_contract.json, selector /typed_document_projections):
# table -> column -> the only j1_contract.document record_type that column may reference.
TYPED_DOCUMENT_PROJECTIONS: dict[str, dict[str, str]] = {
    "membership": {"document_id": "G3.Membership"},
    "credential": {"metadata_id": "G3.CredentialMetadata"},
    "job": {"job_document_id": "G4.JobSpec"},
    "cancellation_scope": {"authority_id": "G4.CancellationScope"},
    "root_budget": {"approved_limits_id": "G4.Limits"},
    "staging_attempt": {"evidence_id": "G4.StagingAttempt"},
    "control_intent": {"evidence_id": "G5.ControlMutation"},
    "recovery_floor": {"witness_id": "G5.WitnessEnvelope"},
    "effect_witness_binding": {"witness_id": "G5.EffectWitness"},
    "offer": {
        "document_id": "J1.Offer",
        "public_preview_id": "G7.ReleaseCandidate",
        "adoption_id": "J1.AdoptionDecision",
    },
    "assent": {"evidence_id": "J1.Assent"},
    "provider_realm": {"admission_id": "J1.ProviderAdmission"},
    "invoice": {"reconciliation_id": "J1.InvoiceSnapshot"},
    "refund_authority": {"decision_id": "J1.RefundAuthority"},
    "work_activity": {"evidence_id": "J1.WorkEntry"},
    "evaluation_charter": {
        "charter_id": "J1.EvaluationCharter",
        "authorization_id": "J1.AdoptionDecision",
        "threshold_id": "J1.ThresholdPolicy",
    },
    "evaluation_frame": {"frame_id": "J1.EvaluationFrame"},
    "evaluation_unit": {
        "document_id": "J1.EvaluationUnit",
        "independent_budget_id": "J1.IndependentBudget",
    },
    "evaluation_label": {"label_id": "J1.EvaluationLabel", "human_evidence_id": "J1.HumanEvidence"},
    "evaluation_readout": {
        "readout_id": "J1.LockedReadout",
        "label_manifest_id": "J1.LabelManifest",
        "policy_id": "J1.ThresholdPolicy",
    },
    "reliance_decision": {"decision_id": "J1.RelianceDecision"},
    "work_item": {"current_document_id": "J1.WorkItem"},
    "economic_input": {"document_id": "J1.EconomicInput"},
    "cash_entry": {"entry_id": "J1.CashEntry"},
    "metric_window": {"document_id": "J1.MetricWindow"},
    "budget_decision": {"document_id": "J1.BudgetDecision"},
    "release_candidate": {"candidate_id": "G7.ReleaseCandidate"},
    "publication_authorization": {"authorization_id": "J1.PublicationAuthorization"},
    "public_upload_attempt": {"receipt_id": "J1.UploadReceipt"},
    "notice_binding": {"evidence_id": "J1.NoticeBinding"},
    "provider_command_binding": {"evidence_id": "J1.ProviderCommandBinding"},
    "evaluation_opportunity": {"document_id": "J1.EvaluationOpportunity"},
    "evaluation_followup": {"followup_id": "J1.EvaluationFollowup"},
    "label_manifest": {"manifest_id": "J1.LabelManifest"},
    "reconciliation_attempt": {"evidence_id": "J1.ReconciliationAttempt"},
    "offer_price_binding": {"evidence_id": "J1.OfferPriceBinding"},
}

TypedProjection = tuple[str, str, str]  # (table, column, record_type)


def contract_typed_projections() -> frozenset[TypedProjection]:
    return frozenset(
        (table, column, record_type)
        for table, columns in TYPED_DOCUMENT_PROJECTIONS.items()
        for column, record_type in columns.items()
    )


@contextmanager
def safe_search_path(conn: psycopg.Connection[Any]) -> Iterator[None]:
    """Use ``SAFE_SEARCH_PATH`` inside the block, then restore the caller's value."""
    row = conn.execute("SELECT current_setting('search_path')").fetchone()
    assert row is not None
    conn.execute("SELECT set_config('search_path', %s, true)", (SAFE_SEARCH_PATH,))
    try:
        yield
    finally:
        if conn.info.transaction_status == psycopg.pq.TransactionStatus.INTRANS:
            conn.execute("SELECT set_config('search_path', %s, true)", (row[0],))


_FUNCTION_DEF = re.compile(
    r"CREATE (?:OR REPLACE )?FUNCTION (\w+\.\w+)\(.*?\$\$(.*)\$\$", re.DOTALL
)
_LEADING_COMMENTS = re.compile(r"\A(?:\s*--[^\n]*\n)*\s*")


def declared_function_bodies(statements: Iterable[Statement]) -> dict[str, str]:
    """``schema.name -> body`` of the last definition of each function, in statement order."""
    bodies: dict[str, str] = {}
    for statement in statements:
        head = _LEADING_COMMENTS.sub("", statement.text, count=1)
        match = _FUNCTION_DEF.match(head)
        if match is not None:
            bodies[match.group(1)] = match.group(2)
    return bodies


def installed_function_bodies(
    conn: psycopg.Connection[Any], schemas: Sequence[str] = SCHEMAS
) -> dict[str, str]:
    rows = conn.execute(
        "SELECT n.nspname||'.'||p.proname, p.prosrc FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%s)",
        (list(schemas),),
    ).fetchall()
    return {name: body for name, body in rows}


def installed_typed_projections(conn: psycopg.Connection[Any]) -> dict[TypedProjection, int]:
    """``(table, column, record_type) -> tgtype`` for every typed_document_reference trigger."""
    rows = conn.execute(
        "SELECT c.relname, g.tgargs, g.tgtype, g.tgenabled FROM pg_trigger g"
        " JOIN pg_class c ON c.oid=g.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace"
        " JOIN pg_proc p ON p.oid=g.tgfoid JOIN pg_namespace pn ON pn.oid=p.pronamespace"
        " WHERE pn.nspname='j1_contract' AND p.proname='typed_document_reference'"
        " AND n.nspname='j1_contract'"
    ).fetchall()
    found: dict[TypedProjection, int] = {}
    for table, args, tgtype, enabled in rows:
        column, record_type = bytes(args).rstrip(b"\x00").decode().split("\x00")
        # Disabled triggers do not guard anything; report them as a different trigger type.
        found[(table, column, record_type)] = tgtype if enabled == "O" else -tgtype
    return found


# BEFORE (2) | ROW (1) | INSERT (4) | UPDATE (16): the shape every typed guard must have.
TYPED_GUARD_TGTYPE = 1 | 2 | 4 | 16

_DEFINITION_QUERIES: dict[str, str] = {
    "index": """SELECT n.nspname||'.'||t.relname||'.'||i.relname, pg_get_indexdef(x.indexrelid)
        FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class t ON t.oid=x.indrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace WHERE n.nspname = ANY(%(s)s)""",
    "trigger": """SELECT n.nspname||'.'||c.relname||'.'||g.tgname,
        pg_get_triggerdef(g.oid)||' enabled='||g.tgenabled::text
        FROM pg_trigger g JOIN pg_class c ON c.oid=g.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE NOT g.tgisinternal AND n.nspname = ANY(%(s)s)""",
    "policy": """SELECT schemaname||'.'||tablename||'.'||policyname,
        permissive||' '||array_to_string(roles, ',')||' '||cmd||' USING '||coalesce(qual, '-')
        ||' CHECK '||coalesce(with_check, '-')
        FROM pg_policies WHERE schemaname = ANY(%(s)s)""",
    "rls": """SELECT n.nspname||'.'||c.relname,
        'enabled='||c.relrowsecurity||' forced='||c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('r','p') AND n.nspname = ANY(%(s)s)""",
    "view": """SELECT n.nspname||'.'||c.relname,
        pg_get_viewdef(c.oid)||' options='||coalesce(array_to_string(c.reloptions, ','), '')
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('v','m') AND n.nspname = ANY(%(s)s)""",
    "function": """SELECT p.oid::regprocedure::text, pg_get_functiondef(p.oid)
        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
        WHERE n.nspname = ANY(%(s)s)""",
    "comment": """SELECT pg_describe_object(d.classoid, d.objoid, d.objsubid), d.description
        FROM pg_description d WHERE (d.classoid='pg_namespace'::regclass AND d.objoid IN
          (SELECT oid FROM pg_namespace WHERE nspname = ANY(%(s)s)))
        OR (d.classoid='pg_class'::regclass AND d.objoid IN (SELECT c.oid FROM pg_class c
          JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname = ANY(%(s)s)))
        OR (d.classoid='pg_proc'::regclass AND d.objoid IN (SELECT p.oid FROM pg_proc p
          JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%(s)s)))""",
    # Every privilege on the schemas and their relations, columns, functions and types. ``owner`` is
    # the object owner (role names differ between databases), ``PUBLIC`` is grantee 0.
    "acl": """WITH objects(kind, name, acl, owner) AS (
          SELECT 'schema', nspname::text, coalesce(nspacl, acldefault('n', nspowner)), nspowner
            FROM pg_namespace WHERE nspname = ANY(%(s)s)
          UNION ALL SELECT 'relation', c.oid::regclass::text,
            coalesce(relacl, acldefault(
              (CASE WHEN relkind='S' THEN 's' ELSE 'r' END)::"char", relowner)), relowner
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname = ANY(%(s)s) AND c.relkind IN ('r','p','v','m','S','f')
          UNION ALL SELECT 'function', p.oid::regprocedure::text,
            coalesce(proacl, acldefault('f', proowner)), proowner
            FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname = ANY(%(s)s)
          UNION ALL SELECT 'column', c.oid::regclass::text||'.'||a.attname, a.attacl, c.relowner
            FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname = ANY(%(s)s) AND a.attnum>0 AND NOT a.attisdropped
              AND a.attacl IS NOT NULL
          UNION ALL SELECT 'type', t.oid::regtype::text,
            coalesce(typacl, acldefault('T', typowner)), typowner
            FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
            WHERE n.nspname = ANY(%(s)s))
        SELECT o.kind||':'||o.name||':'||
          CASE WHEN a.grantee=o.owner THEN 'owner' WHEN a.grantee=0 THEN 'PUBLIC'
               ELSE a.grantee::regrole::text END||':'||a.privilege_type,
          CASE WHEN a.grantor=o.owner THEN 'owner' ELSE a.grantor::regrole::text END
          ||' grantable='||a.is_grantable
        FROM objects o, LATERAL aclexplode(o.acl) a""",
}


def installed_definition(
    conn: psycopg.Connection[Any], schemas: Sequence[str] = SCHEMAS
) -> dict[str, str]:
    """The complete definition snapshot (``kind:name -> text``), read under the safe path.

    ``schemas`` defaults to the two J1 schemas; a later additive installation (the storage
    installer, ADR-005) snapshots its own schemas with the same queries.
    """
    with safe_search_path(conn):
        definition = {
            key: text
            for key, text in catalog_interface(conn).items()  # spans every user schema
            if key.split(":", 1)[1].split(".", 1)[0] in schemas
        }
        for kind, query in _DEFINITION_QUERIES.items():
            for key, text in conn.execute(query.encode(), {"s": list(schemas)}).fetchall():
                definition[f"{kind}:{key}"] = text
        for schema in schemas:
            if _has_table(conn, f"{schema}.schema_catalog"):
                for record_type, row in conn.execute(
                    f"SELECT record_type, to_jsonb(c)::text FROM {schema}.schema_catalog c".encode()
                ).fetchall():
                    definition[f"catalog_row:{schema}:{record_type}"] = row
    return dict(sorted(definition.items()))


def definition_digest(definition: dict[str, str]) -> str:
    payload = json.dumps(sorted(definition.items()), separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def non_owner_privileges(definition: dict[str, str]) -> list[tuple[str, str, str, str]]:
    """``(kind, object, grantee, privilege)`` for every privilege not held by the owner."""
    found = []
    for key in definition:
        if key.startswith("acl:"):
            kind_and_name, grantee, privilege = key[len("acl:") :].rsplit(":", 2)
            kind, name = kind_and_name.split(":", 1)
            if grantee != "owner":
                found.append((kind, name, grantee, privilege))
    return found


def _has_table(conn: psycopg.Connection[Any], name: str) -> bool:
    row = conn.execute("SELECT to_regclass(%s) IS NOT NULL", (name,)).fetchone()
    return bool(row and row[0])
