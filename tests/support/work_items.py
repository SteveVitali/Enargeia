"""Work-item test support: the J1 coordination rows of one job world.

``WorkRows`` inserts, as the installation owner and committed, the rows a work-item owner would:
registered origins, ``J1.WorkItem`` observations with their row, effects, activities and wait
outcomes, and the principals and memberships an assignment may name. Every value is synthetic
(the defaults follow the contract's journey example E11); nothing here is human or runtime
evidence.
"""

from __future__ import annotations

from typing import Any

from engine.execution import canonical_digest

from .database.contract_rows import CoreContractRows, sha
from .jobs import JobsWorld
from .postgres import Connection

FIRST_DETECTED = "2026-11-12T12:01:00Z"


def job_ref(world: JobsWorld, job_id: str) -> dict[str, Any]:
    return {"kind": "job", "job_id": job_id, "scope_id": world.scope_id}


class WorkRows:
    """Committed work rows of ``world``'s tenant and scope (each identifier is the caller's)."""

    def __init__(self, world: JobsWorld) -> None:
        self.world = world

    def _document(
        self,
        conn: Connection,
        document_id: str,
        record_type: str,
        body: dict[str, Any],
        digest: str | None = None,
    ) -> str:
        rows = CoreContractRows(conn, integrated=True, seed=False)
        return rows.document(
            document_id,
            record_type,
            body,
            tenant_id=self.world.tenant_id,
            policy=self.world.authority.policy_binding_id,
            retention=self.world.authority.retention_disposition_id,
            body_sha256=digest
            or (canonical_digest(body) if record_type == "J1.WorkItem" else None),
        )

    def origin(self, ref: dict[str, Any]) -> str:
        """Register ``ref`` (an ``OriginRef``) once; its origin identifier."""
        origin_id = "origin:" + canonical_digest(ref)
        columns = {
            "job": ("scope_id", "job_id"),
            "outbox": ("scope_id", "tenant_id", "outbox_id"),
            "provider_command": ("tenant_id", "command_id"),
            "service_notice": ("tenant_id", "notice_id"),
            "unversioned_record": ("record_type", "scope_id", "tenant_id"),
        }[ref["kind"]]
        values = {"origin_id": origin_id, "kind": ref["kind"], **{c: ref[c] for c in columns}}
        if ref["kind"] == "unversioned_record":
            values["object_id"] = ref["id"]
        names, marks = ", ".join(values), ", ".join(["%s"] * len(values))
        with self.world.admin() as conn:
            conn.execute(
                f"INSERT INTO j1_contract.origin_reference ({names}) VALUES ({marks})"
                " ON CONFLICT DO NOTHING".encode(),
                tuple(values.values()),
            )
        return origin_id

    def body(self, work_id: str, trigger: dict[str, Any], **changes: Any) -> dict[str, Any]:
        return {
            "work_id": work_id,
            "manual_duty_id": "M01",
            "trigger_ref": trigger,
            "action": "inspect current native effect",
            "first_detected_at": FIRST_DETECTED,
            "scope_ref": self.world.scope_id,
            "incident_ref": None,
            "parent_ref": None,
            "required": True,
            "owner_id": None,
            "owner_missing_reason": "unassigned",
            "delegation_ref": None,
            "effect_refs": [trigger],
            "status": "open",
            "reason_code": "EFFECT_UNRESOLVED",
            "next_action": "inspect original job effect receipt",
            "next_readout_at": "2026-11-12T13:00:00Z",
            "retention_ref": "scenario-retention",
            "observation_revision": 0,
            **changes,
        }

    def item(
        self,
        work_id: str,
        job_id: str,
        *,
        trigger: dict[str, Any] | None = None,
        effects: list[dict[str, Any]] | None = None,
        row: dict[str, Any] | None = None,
        digest: str | None = None,
        **changes: Any,
    ) -> dict[str, Any]:
        """A work item triggered by ``job_id`` (or ``trigger``); ``row`` overrides row columns
        and ``digest`` the stored digest, so a row may disagree with its document."""
        trigger = trigger or job_ref(self.world, job_id)
        effects = [trigger] if effects is None else effects
        body = self.body(work_id, trigger, effect_refs=effects) | changes
        origins = [self.origin(ref) for ref in effects]
        values: dict[str, Any] = {
            "work_item_id": work_id,
            "current_document_id": f"work-doc:{work_id}:{body['observation_revision']}",
            "observation_revision": body["observation_revision"],
            "trigger_origin_id": self.origin(trigger),
            "manual_duty_id": body["manual_duty_id"],
            "action": body["action"],
            "first_detected_at": body["first_detected_at"],
            "owner_id": body["owner_id"],
            "owner_missing_reason": body["owner_missing_reason"],
            **(row or {}),
        }
        names, marks = ", ".join(values), ", ".join(["%s"] * len(values))
        with self.world.admin() as conn:
            self._document(conn, values["current_document_id"], "J1.WorkItem", body, digest)
            conn.execute(
                f"INSERT INTO j1_contract.work_item ({names}) VALUES ({marks})".encode(),
                tuple(values.values()),
            )
            for origin_id in origins:
                conn.execute(
                    "INSERT INTO j1_contract.work_effect VALUES (%s, %s)", (work_id, origin_id)
                )
        return body

    def effect(self, work_id: str, ref: dict[str, Any]) -> None:
        origin_id = self.origin(ref)
        with self.world.admin() as conn:
            conn.execute(
                "INSERT INTO j1_contract.work_effect VALUES (%s, %s)", (work_id, origin_id)
            )

    def entry(
        self,
        item_id: str,
        ref: dict[str, Any],
        *,
        row_active: int | None = 20,
        root: str | None = None,
        evidence: str | None = None,
        **changes: Any,
    ) -> dict[str, Any]:
        """An activity of ``item_id`` with its entry; ``row_active`` is the row's active time and
        ``changes`` the document's, so the two may disagree. ``root`` is the root ledger the row
        names; ``evidence`` an entry document already written (one interval, another row)."""
        body = {
            "work_id": item_id,
            "actor_id": "maintenance_operator",
            "role": "operations",
            "task_class": "native-check",
            "start": "2026-11-12T12:19:00Z",
            "end": "2026-11-12T12:19:20Z",
            "active_seconds": 20,
            "missing_reason": None,
            "phase": "admin",
            "source_ref": None,
            "product_ref": None,
            "budget_ref": "fixture-root",
            "incident_ref": None,
            "paid": False,
            "assisted": False,
            "failed": False,
            "rework": False,
            "allocation": [],
            **changes,
        }
        origin_id = self.origin(ref)
        activity = f"activity:{item_id}:{sha(repr((body, root, evidence)))[:8]}"
        with self.world.admin() as conn:
            if evidence is None:
                self._document(conn, activity, "J1.WorkEntry", body)
            conn.execute(
                "INSERT INTO j1_contract.work_activity (activity_id, work_item_id,"
                " authoritative_effect_ref, root_ledger_id, evidence_id, started_at, ended_at,"
                " active_seconds, wait_seconds) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1080)",
                (activity, item_id, origin_id, root, evidence or activity, body["start"],
                 body["end"], row_active),
            )  # fmt: skip
        return body | {"document_id": evidence or activity}

    def cash(
        self, entry_id: str, root: str | None, *, row: dict[str, Any] | None = None, **changes: Any
    ) -> dict[str, Any]:
        """A cash entry of the tenant whose budget is ``root``; ``row`` overrides row columns, so
        the row may disagree with its document."""
        body = {
            "entry_id": entry_id,
            "realm_id": None,
            "invoice_key": None,
            "line_id": f"line-{entry_id}",
            "payment_event_id": f"payment-{entry_id}",
            "direction": "outflow",
            "category": "source_fees",
            "amount_minor": 1234,
            "currency": "USD",
            "tax_status": "unknown",
            "service_start": "2026-11-01T00:00:00Z",
            "service_end": "2026-12-01T00:00:00Z",
            "paid_at": "2026-11-12T12:00:00Z",
            "status": "paid",
            "source_ref": None,
            "product_ref": None,
            "budget_ref": root,
            "allocation": [],
            "evidence_ref": "invoice:fixture",
            "refund_of": None,
            **changes,
        }
        names = ("entry_id", "realm_id", "invoice_key", "line_id", "payment_event_id",
                 "currency", "amount_minor", "paid_at", "status", "refund_of")  # fmt: skip
        values = {name: body[name] for name in names} | (row or {})
        columns, marks = ", ".join(values), ", ".join(["%s"] * len(values))
        with self.world.admin() as conn:
            self._document(conn, entry_id, "J1.CashEntry", body)
            conn.execute(
                f"INSERT INTO j1_contract.cash_entry ({columns}) VALUES ({marks})".encode(),
                tuple(values.values()),
            )
        return body

    def wait(self, work_id: str, number: int = 1, **changes: Any) -> dict[str, Any]:
        body = {
            "work_id": work_id,
            "first_detection": FIRST_DETECTED,
            "acknowledged_at": "2026-11-12T12:19:00Z",
            "containment_at": None,
            "commit_ref": None,
            "publication_ref": None,
            "transport_ref": None,
            "recovery_ref": None,
            "closed_at": None,
            "outcome": "open",
            "usefulness": "unknown",
            "wait_intervals": [
                {
                    "start": FIRST_DETECTED,
                    "end": "2026-11-12T12:19:00Z",
                    "reason": "awaiting owner inspection",
                    "evidence_ref": "job-A",
                }
            ],
            **changes,
        }
        with self.world.admin() as conn:
            self._document(conn, f"wait:{work_id}:{number}", "J1.WaitOutcome", body)
        return body

    def principal(self, principal_id: str, *, member: bool = True, state: str = "active") -> str:
        """An active (or ``state``) principal, by default an active member of the tenant."""
        verified = state == "active"
        with self.world.admin() as conn:
            mailbox = f"mailbox-{principal_id}"
            body: dict[str, Any] = {
                "principal_id": principal_id,
                "security_generation": 0,
                "state": state,
                "verified_email_ref": mailbox if verified else None,
            }
            document = self._document(conn, f"principal-doc-{principal_id}", "G3.Principal", body)
            proof = None
            if verified:
                proof = self._document(
                    conn,
                    f"mailbox-doc-{principal_id}",
                    "J1.MailboxVerification",
                    {
                        "principal_id": principal_id,
                        "mailbox_ref": mailbox,
                        "method": "single_use_mailbox_challenge",
                    },
                )
            conn.execute(
                "INSERT INTO j1_contract.principal VALUES (%s, %s, 0, %s, %s)",
                (principal_id, document, state, proof),
            )
            if member:
                membership = f"membership-{principal_id}"
                conn.execute(
                    "INSERT INTO j1_contract.membership VALUES (%s, %s, %s, 'tenant_owner',"
                    " 'active', 0, %s)",
                    (
                        membership,
                        principal_id,
                        self.world.tenant_id,
                        self._document(conn, f"{membership}-doc", "G3.Membership", {"id": "m"}),
                    ),
                )
        return principal_id

    def outbox(self, outbox_id: str, *, state: str, scope_id: str | None = None) -> dict[str, Any]:
        """An outbox effect of the tenant in ``state``; its ``OriginRef``."""
        scope = scope_id or self.world.scope_id
        with self.world.admin() as conn:
            conn.execute(
                "INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
                " dependency_id, state, fence, max_attempts, deadline) VALUES (%s, %s, %s,"
                " 'publish', %s, 'dep', %s, 0, 1, now())",
                (outbox_id, scope, self.world.tenant_id, sha(outbox_id), state),
            )
        return {"kind": "outbox", "outbox_id": outbox_id, "scope_id": scope,
                "tenant_id": self.world.tenant_id}  # fmt: skip


__all__ = ["FIRST_DETECTED", "WorkRows", "job_ref"]
