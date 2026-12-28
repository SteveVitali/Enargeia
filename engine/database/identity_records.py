"""The durable identity records: the part of the identity store the J1 tables can hold (ADR-215).

``IdentityRecordStore`` is the PostgreSQL backend of the one identity store
(``engine.security.IdentityRecords``, ADR-214 §2): ``IdentityAuthority(..., store=...)`` hands it
each act's ``IdentityChange`` and re-reads its stored current rows at every check. It is not a
second identity authority: it decides nothing, mints nothing and stores no secret.

What it writes, in one transaction per act (``persist``), in ``RECORD_ORDER``:

* ``g2_contract.tenant``: the tenant's ``auth_generation`` and ``state``;
* immutable ``j1_contract.document`` evidence: the J1 ``MailboxVerification`` of each verified
  mailbox (tenantless), the G3 ``RecoveryRequest`` of each challenge state (tenantless, one per
  request and state: a second record of the same state is refused, so a challenge or code is
  consumed once even across processes), and the G3 ``Principal`` (tenantless), G3 ``Membership``
  and J1Security ``CredentialMetadata`` (their tenant's) body of each changed row. Documents are
  content addressed (``<record type>/<body SHA-256>``) except the two per-identifier kinds; a
  document already stored must have the same body;
* the current rows ``j1_contract.principal``, ``membership`` and ``credential``. A new row is
  inserted; a changed row is updated only by compare-and-set from the stored state the act read
  (``before``), so a row another writer changed is never overwritten and the act is refused.

Every document cites the caller-supplied typed authority rows: ``policy_binding_id`` (an actual
``F1.UseEvaluation`` validated record) and ``retention_disposition_id`` (an actual
``F6.RetentionDisposition`` validated record; its writer is still owed, D-OPS03-1). The store
infers neither. Tenantless documents are written with no tenant context, on the AM-02 writer
path (``validated_writer``, ADR-014); tenant rows and documents under their own tenant's context.
The store adds no grant, role or policy (D-ADMIN02-7, F-018).

Outcomes: a write the database refuses before its commit raises
``IdentityRecordsUnavailable(unknown=False)`` and nothing is stored; an error after the last
statement (at COMMIT) raises it with ``unknown=True`` and the store refuses every later call, so
the identity store fails closed (ADR-132's rule). ``current`` reads under the same transaction
discipline. ``nested=True`` makes each call a savepoint of the caller's open transaction (the
tests roll it back); the caller's ``app.tenant_id`` is restored at the end of each call, never
cleared (ADR-216 §R6). Every compare-and-set compares every column the update writes.

No home exists in the installed schema for credential verifiers, password hashes, session
timestamps and scopes, challenge verifiers, replayable effects, idempotent actions, signups or
rate windows: they stay in process, so a restarted process authenticates nobody it did not
itself issue a credential to (D-FUND03-2).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Final

from engine.codec import encode
from engine.security import (
    IdentityChange,
    IdentityRecordsUnavailable,
    RecordChange,
    StoredIdentity,
)

from .migration import MigrationError

if TYPE_CHECKING:
    import psycopg

    Connection = psycopg.Connection[Any]

# The document record type of each kind of record (the tenant is a row, not a document).
RECORD_TYPES: Final = {
    "principal": "G3.Principal",
    "membership": "G3.Membership",
    "credential": "G3.CredentialMetadata",
    "mailbox_verification": "J1.MailboxVerification",
    "recovery_request": "G3.RecoveryRequest",
}


def _canonical(body: Mapping[str, Any]) -> tuple[str, str]:
    """The body's canonical text and its SHA-256 (the codec's bytes, never a second serializer)."""
    data = encode(dict(body))
    return data.decode(), hashlib.sha256(data).hexdigest()


def document_id(change: RecordChange) -> str:
    """The stored document of one record change (module docstring)."""
    kind = change.kind
    if kind == "mailbox_verification":
        return f"J1.MailboxVerification/{change.key}"
    if kind == "recovery_request":
        return f"G3.RecoveryRequest/{change.key}/{change.after['state']}"
    return f"{RECORD_TYPES[kind]}/{_canonical(change.after)[1]}"


class _Refused(MigrationError, RuntimeError):
    """A refusal before the commit (a conflict or a stored history that differs); internal: the
    store turns it into ``IdentityRecordsUnavailable(unknown=False)``."""


class IdentityRecordsConfigurationError(MigrationError, ValueError):
    """The store was built without the typed authority rows every document cites."""


class IdentityChangeTypeError(MigrationError, TypeError):
    """``persist`` was given something other than one ``IdentityChange``."""


class IdentityRecordStore:
    """The PostgreSQL identity records backend (module docstring).

    ``conn`` acts as the validated writer; ``policy_binding_id`` and ``retention_disposition_id``
    are existing validated-record storage ids every document cites. Each call is its own
    committed transaction (the connection must be idle), or with ``nested=True`` a savepoint of
    the caller's open transaction."""

    durable: Final = True

    def __init__(
        self,
        conn: Connection,
        *,
        policy_binding_id: str,
        retention_disposition_id: str,
        nested: bool = False,
    ) -> None:
        if not policy_binding_id or not retention_disposition_id:
            raise IdentityRecordsConfigurationError(
                "a policy binding and a retention disposition storage id are required"
            )
        self._conn: Final = conn
        self.policy_binding_id: Final = policy_binding_id
        self.retention_disposition_id: Final = retention_disposition_id
        self._nested: Final = nested
        self._broken = False
        self._schema_uris: dict[str, str] = {}

    # -- the transaction discipline ---------------------------------------------------------

    @contextmanager
    def _act(self) -> Iterator[None]:
        import psycopg
        from psycopg.pq import TransactionStatus

        if self._broken:
            raise IdentityRecordsUnavailable("an earlier commit's outcome is unknown", unknown=True)
        conn = self._conn
        idle = conn.info.transaction_status == TransactionStatus.IDLE
        if idle == self._nested:
            state = "idle" if idle else "inside a transaction"
            raise IdentityRecordsUnavailable(f"the connection is {state}", unknown=False)
        written = False
        caller: str | None = None
        if self._nested:  # the caller's own tenant context, restored at the end of the act
            row = conn.execute("SELECT current_setting('app.tenant_id', true)").fetchone()
            caller = None if row is None else row[0]
        try:
            with conn.transaction():
                self._context(None)
                yield
                self._context(caller)
                written = True
        except _Refused as refusal:
            raise IdentityRecordsUnavailable(f"refused: {refusal}", unknown=False) from refusal
        except psycopg.Error as error:
            if written and not self._nested:
                self._broken = True
                raise IdentityRecordsUnavailable(
                    f"commit outcome unknown: {error}", unknown=True
                ) from error
            raise IdentityRecordsUnavailable(f"refused: {error}", unknown=False) from error
        except BaseException:
            if written and not self._nested:
                self._broken = True
            raise

    def _context(self, tenant_id: str | None) -> None:
        self._conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id or "",))

    def _one(self, query: str, params: tuple[object, ...]) -> tuple[Any, ...] | None:
        row: tuple[Any, ...] | None = self._conn.execute(query.encode(), params).fetchone()
        return row

    # -- writes -----------------------------------------------------------------------------

    def persist(self, change: IdentityChange) -> None:
        if type(change) is not IdentityChange:
            raise IdentityChangeTypeError("persist takes one IdentityChange")
        if not change.changes:
            return
        with self._act():
            for record in change.changes:
                self._context(record.tenant_id)
                if record.kind == "tenant":
                    self._tenant(record)
                    continue
                stored = self._document(record)
                if record.kind == "principal":
                    self._principal(record, stored)
                elif record.kind == "membership":
                    self._membership(record, stored)
                elif record.kind == "credential":
                    self._credential(record, stored)

    def _schema_uri(self, record_type: str) -> str:
        uri = self._schema_uris.get(record_type)
        if uri is None:
            row = self._one(
                "SELECT schema_uri FROM j1_contract.schema_catalog WHERE record_type = %s",
                (record_type,),
            )
            if row is None:
                raise _Refused(f"{record_type} is not catalogued")
            uri = self._schema_uris[record_type] = str(row[0])
        return uri

    def _document(self, record: RecordChange) -> str:
        record_type = RECORD_TYPES[record.kind]
        text, digest = _canonical(record.after)
        identifier = document_id(record)
        single_use = record.kind == "recovery_request"
        conflict = "" if single_use else " ON CONFLICT (document_id) DO NOTHING"
        inserted = self._one(
            "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            f" VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s, %s, now()){conflict}"
            " RETURNING document_id",
            (identifier, record_type, self._schema_uri(record_type), text, digest,
             record.tenant_id, self.policy_binding_id, self.retention_disposition_id),
        )  # fmt: skip
        if inserted is None:
            kept = self._one(
                "SELECT record_type, body_sha256, tenant_id FROM j1_contract.document"
                " WHERE document_id = %s",
                (identifier,),
            )
            if kept is None or tuple(kept) != (record_type, digest, record.tenant_id):
                raise _Refused(f"document {identifier} is stored with another body")
        return identifier

    def _cas(self, query: str, params: tuple[object, ...], what: str) -> None:
        if self._one(query + " RETURNING 1", params) is None:
            raise _Refused(f"{what} changed since this act read it")

    def _tenant(self, record: RecordChange) -> None:
        after, before = record.after, record.before
        if before is None:
            self._conn.execute(
                "INSERT INTO g2_contract.tenant (tenant_id, auth_generation, watchlist_generation,"
                " state) VALUES (%s, %s, 0, %s)",
                (after["tenant_id"], after["auth_generation"], after["state"]),
            )
            return
        self._cas(
            "UPDATE g2_contract.tenant SET auth_generation = %s, state = %s WHERE tenant_id = %s"
            " AND auth_generation = %s AND state = %s",
            (after["auth_generation"], after["state"], after["tenant_id"],
             before["auth_generation"], before["state"]),
            f"tenant {after['tenant_id']}",
        )  # fmt: skip

    def _principal(self, record: RecordChange, document: str) -> None:
        after, before = record.after, record.before
        evidence = None
        if record.evidence_id is not None:
            evidence = f"J1.MailboxVerification/{record.evidence_id}"
        values = (document, after["security_generation"], after["state"], evidence)
        if before is None:
            self._conn.execute(
                "INSERT INTO j1_contract.principal (principal_id, document_id, generation, state,"
                " verified_mailbox_evidence_id) VALUES (%s, %s, %s, %s, %s)",
                (after["principal_id"], *values),
            )
            return
        self._cas(
            "UPDATE j1_contract.principal SET document_id = %s, generation = %s, state = %s,"
            " verified_mailbox_evidence_id = %s WHERE principal_id = %s AND generation = %s"
            " AND state = %s",
            (*values, after["principal_id"], before["security_generation"], before["state"]),
            f"principal {after['principal_id']}",
        )

    def _membership(self, record: RecordChange, document: str) -> None:
        after, before = record.after, record.before
        if before is None:
            self._conn.execute(
                "INSERT INTO j1_contract.membership (membership_id, principal_id, tenant_id, role,"
                " state, revision, document_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (after["membership_id"], after["principal_id"], after["tenant_id"], after["role"],
                 after["state"], after["scope_revision"], document),
            )  # fmt: skip
            return
        self._cas(
            "UPDATE j1_contract.membership SET role = %s, state = %s, revision = %s,"
            " document_id = %s WHERE membership_id = %s AND role = %s AND state = %s"
            " AND revision = %s",
            (after["role"], after["state"], after["scope_revision"], document,
             after["membership_id"], before["role"], before["state"], before["scope_revision"]),
            f"membership {after['membership_id']}",
        )  # fmt: skip

    def _credential(self, record: RecordChange, document: str) -> None:
        after, before = record.after, record.before
        values = (after["state"], after["principal_generation"], after["tenant_generation"],
                  after["expires_at"], document)  # fmt: skip
        if before is None:
            self._conn.execute(
                "INSERT INTO j1_contract.credential (credential_id, membership_id, principal_id,"
                " tenant_id, kind, state, principal_generation, tenant_generation, expires_at,"
                " metadata_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (after["credential_id"], record.membership_id, after["principal_id"],
                 after["tenant_id"], after["kind"], *values),
            )  # fmt: skip
            return
        prior = f"{RECORD_TYPES['credential']}/{_canonical(before)[1]}"
        self._cas(
            "UPDATE j1_contract.credential SET state = %s, principal_generation = %s,"
            " tenant_generation = %s, expires_at = %s, metadata_id = %s WHERE credential_id = %s"
            " AND state = %s AND principal_generation = %s AND tenant_generation = %s"
            " AND expires_at IS NOT DISTINCT FROM %s::timestamptz AND metadata_id = %s",
            (*values, after["credential_id"], before["state"], before["principal_generation"],
             before["tenant_generation"], before["expires_at"], prior),
            f"credential {after['credential_id']}",
        )  # fmt: skip

    # -- reads ------------------------------------------------------------------------------

    def current(
        self,
        principal_id: str,
        tenant_id: str,
        *,
        membership_id: str | None = None,
        credential_id: str | None = None,
    ) -> StoredIdentity:
        """The stored current rows of a principal in a tenant (``None`` fields: no such row)."""
        with self._act():
            principal = self._one(
                "SELECT state, generation FROM j1_contract.principal WHERE principal_id = %s",
                (principal_id,),
            )
            tenant = self._one(
                "SELECT state, auth_generation FROM g2_contract.tenant WHERE tenant_id = %s",
                (tenant_id,),
            )
            self._context(tenant_id)
            membership = credential = None
            if membership_id is not None:
                membership = self._one(
                    "SELECT state, revision FROM j1_contract.membership WHERE membership_id = %s"
                    " AND principal_id = %s AND tenant_id = %s",
                    (membership_id, principal_id, tenant_id),
                )
            if credential_id is not None:
                credential = self._one(
                    "SELECT state, principal_generation, tenant_generation"
                    " FROM j1_contract.credential WHERE credential_id = %s AND principal_id = %s"
                    " AND tenant_id = %s AND membership_id = %s",
                    (credential_id, principal_id, tenant_id, membership_id),
                )
        return StoredIdentity(
            principal_state=None if principal is None else principal[0],
            principal_generation=None if principal is None else principal[1],
            tenant_state=None if tenant is None else tenant[0],
            tenant_auth_generation=None if tenant is None else tenant[1],
            membership_state=None if membership is None else membership[0],
            membership_revision=None if membership is None else membership[1],
            credential_state=None if credential is None else credential[0],
            credential_principal_generation=None if credential is None else credential[1],
            credential_tenant_generation=None if credential is None else credential[2],
        )

    def stored_body(self, change: RecordChange) -> dict[str, Any] | None:
        """The stored body of one record (a tenant's row), for the teardown mirror check."""
        with self._act():
            self._context(change.tenant_id)
            if change.kind == "tenant":
                row = self._one(
                    "SELECT tenant_id, auth_generation, state FROM g2_contract.tenant"
                    " WHERE tenant_id = %s",
                    (change.key,),
                )
                if row is None:
                    return None
                return {"tenant_id": row[0], "auth_generation": row[1], "state": row[2]}
            current = {
                "principal": "SELECT document_id FROM j1_contract.principal"
                " WHERE principal_id = %s",
                "membership": "SELECT document_id FROM j1_contract.membership"
                " WHERE membership_id = %s",
                "credential": "SELECT metadata_id FROM j1_contract.credential"
                " WHERE credential_id = %s",
            }.get(change.kind)
            identifier: str | None = document_id(change)
            if current is not None:
                found = self._one(current, (change.key,))
                identifier = None if found is None else str(found[0])
            if identifier is None:
                return None
            body = self._one(
                "SELECT body FROM j1_contract.document WHERE document_id = %s", (identifier,)
            )
        return None if body is None else dict(body[0])


__all__ = [
    "RECORD_TYPES",
    "IdentityChangeTypeError",
    "IdentityRecordStore",
    "IdentityRecordsConfigurationError",
    "document_id",
]
