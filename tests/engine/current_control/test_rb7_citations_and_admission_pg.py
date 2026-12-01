"""RB7 admission binds to current decisions and to its own hold (ADR-117 §§4-5).

* A new scope's definition cites only *current* decision records of the right family: the F1/F6
  record must be the semantic head of its object, never superseded, corrected or closed, and its
  own body must permit now; a G3 document must be the current pointer of an active principal or
  membership. Superseded, revoked, denied, expired, foreign-tenant or wrongly typed citations are
  refused before anything is written.
* The definition is what T1 installs (policy epoch, semantic barrier) and the manifest binds it.
* Only the RB7 ``DeploymentMutation`` itself is a hold (type identity), and a per-scope step runs
  only that hold's own context and definition; T1 authenticates before any admission answer.

Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ABSENT_HEAD,
    ControlRefusal,
    DeploymentMutation,
    DeploymentRequest,
    Mutation,
    global_deny,
    readmission_record,
)
from tests.support.current_control import INCARNATION, ControlWorld, row

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"


@pytest.fixture
def world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "a", "b")


def _code(run: Callable[[], Any]) -> str:
    try:
        return f"ok:{run()}"
    except ControlRefusal as refusal:
        return refusal.code


def _rb7(w: ControlWorld, conn: Connection, **changes: Any) -> DeploymentMutation:
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    changes.setdefault("next_incarnation", NEW)
    request = w.deployment_request(operation=RB7, **changes)
    return DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)


def _record(admin: Connection, storage: str, kind: str, body: dict[str, Any], *,
            object_id: str | None = None, head: bool = True, tenant: str = "t1",
            revision: int = 0) -> None:  # fmt: skip
    admin.execute(
        b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
        b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
        b" body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
        b" VALUES (%s, %s, %s, '', %s, %s, 's1', 1, %s::jsonb, repeat('a', 64),"
        b" repeat('b', 64), now(), 'retention')",
        (storage, kind, object_id or storage, revision, tenant, json.dumps(body)),
    )
    if head:
        admin.execute(
            b"INSERT INTO g2_contract.semantic_head VALUES ('s1', %s, %s, '', %s)"
            b" ON CONFLICT (scope_id, record_type, object_id) DO UPDATE SET"
            b" storage_id = EXCLUDED.storage_id",
            (kind, object_id or storage, storage),
        )


FAR = "2999-01-01T00:00:00Z"
PAST = "2000-01-01T00:00:00Z"


def _admission(state: str = "effective", expires: str | None = None) -> dict[str, Any]:
    return {"record_state": state, "hard_expires_at": expires}


def _citations(admin: Connection, u: str) -> dict[str, tuple[str, bool]]:
    """Seed every citation case: name -> (storage or document ID, accepted)."""
    use = {"result": "permit", "valid_until": FAR}
    cases: dict[str, tuple[str, bool]] = {}

    def seed(name: str, kind: str, body: dict[str, Any], ok: bool, **kw: Any) -> None:
        storage = f"{name}-{u}"
        if kind == "F1.UseEvaluation":
            body = {"id": kw.get("object_id") or storage, **body}
        _record(admin, storage, kind, body, **kw)
        cases[name] = (storage, ok)

    seed("use", "F1.UseEvaluation", use, True)
    seed("admission", "F1.AdmissionDecision", _admission(), True)
    seed("admission_until", "F1.AdmissionDecision", _admission(expires=FAR), True)
    seed("retain", "F6.RetentionDisposition", {"decision": "restrict_retained",
                                               "hard_expiry": None}, True)  # fmt: skip
    seed("use_denied", "F1.UseEvaluation", {**use, "result": "deny"}, False)
    seed("use_review", "F1.UseEvaluation", {**use, "result": "needs_review"}, False)
    seed("use_expired", "F1.UseEvaluation", {**use, "valid_until": PAST}, False)
    seed("use_revoked", "F1.UseEvaluation", {"decision": "deny", "revoked": True}, False)
    seed("admission_suspended", "F1.AdmissionDecision", _admission("suspended"), False)
    seed("admission_superseded_state", "F1.AdmissionDecision", _admission("superseded"), False)
    seed("admission_expired", "F1.AdmissionDecision", _admission(expires=PAST), False)
    seed("delete", "F6.RetentionDisposition", {"decision": "delete", "hard_expiry": None}, False)
    seed("retain_expired", "F6.RetentionDisposition", {"decision": "retain",
                                                       "hard_expiry": PAST}, False)  # fmt: skip
    seed("not_head", "F1.UseEvaluation", use, False, head=False)
    seed("field_policy", "F1.FieldPolicy", {"decision_refs": []}, False)
    seed("barrier", "F6.ServingBarrier", {"state": "installed"}, False)
    # Superseded: v1 supersedes v0 and is the head; v0 is no longer current.
    obj = f"pol-{u}"
    seed("superseded", "F1.UseEvaluation", use, False, object_id=obj)
    seed("successor", "F1.UseEvaluation", use, True, object_id=obj, revision=1)
    admin.execute(b"INSERT INTO g2_contract.record_edge VALUES (%s, %s, 'supersedes')",
                  (f"successor-{u}", f"superseded-{u}"))  # fmt: skip
    # Corrected: a correction names it as the corrected parent (it stays the head).
    seed("corrected", "F1.UseEvaluation", use, False)
    seed("correction", "F1.UseEvaluation", use, True)
    admin.execute(b"INSERT INTO g2_contract.record_edge VALUES (%s, %s, 'corrects')",
                  (f"correction-{u}", f"corrected-{u}"))  # fmt: skip
    # Another tenant's record is not this deployment's decision (and not visible to it).
    admin.execute(b"INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (f"t2-{u}",))
    seed("foreign", "F1.UseEvaluation", use, False, tenant=f"t2-{u}")

    # G3: the current document of an active principal / membership; anything else refused.
    def document(name: str, kind: str, body: dict[str, Any]) -> str:
        identifier = f"{name}-{u}"
        admin.execute(
            b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
            b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
            b" SELECT %s, record_type, schema_uri, %s::jsonb, repeat('a', 64), NULL,"
            b" 'vr-policy', 'vr-retention', now() FROM j1_contract.schema_catalog"
            b" WHERE record_type = %s",
            (identifier, json.dumps(body), kind),
        )
        return identifier

    for name, state in (("principal", "active"), ("principal_suspended", "suspended")):
        pid = f"p-{name}-{u}"
        mailbox = document(
            f"mailbox-{name}",
            "J1.MailboxVerification",
            {"principal_id": pid, "mailbox_ref": "mb", "method": "single_use_mailbox_challenge"},
        )
        body = {"principal_id": pid, "security_generation": 0, "state": state,
                "verified_email_ref": "mb"}  # fmt: skip
        if name == "principal":  # an earlier version of the same principal, no longer current
            cases["principal_old"] = (document("principal_old", "G3.Principal", body), False)
        current = document(name, "G3.Principal", body)
        admin.execute(b"INSERT INTO j1_contract.principal VALUES (%s, %s, 0, %s, %s)",
                      (pid, current, state, mailbox))  # fmt: skip
        cases[name] = (current, state == "active")
    for name, state in (("membership", "active"), ("membership_revoked", "revoked")):
        current = document(name, "G3.Membership", {"state": state})
        admin.execute(
            b"INSERT INTO j1_contract.membership VALUES (%s, %s, 't1', 'tenant_owner', %s, 0, %s)",
            (f"m-{name}-{u}", f"p-principal-{u}" if state == "active" else
             f"p-principal_suspended-{u}", state, current),
        )  # fmt: skip
        cases[name] = (current, state == "active")
    metadata = document("metadata", "G3.CredentialMetadata", {"state": "active"})
    cases["metadata"] = (metadata, False)  # a G3 document, but not a decision type
    return cases


def test_only_current_decisions_of_the_right_family_may_be_cited(
    world: ControlWorld, pg_cluster: Any, control_db: Any, connect_writer: Callable[[], Connection],
    other_conn: Connection,
) -> None:  # fmt: skip
    """P07 and the review's citation mutants: each case is one admitted scope's only citation."""
    with pg_cluster.role_conn(control_db.name, None) as admin:
        cases = _citations(admin, world.uid)
        admin.commit()
    outcomes: dict[str, str] = {}
    for name, (ref, _) in cases.items():
        w = ControlWorld(connect_writer(), "x")
        # ADR-119 §4 (flagged): RB7 cites only decisions recorded after its fence, so each
        # world's fence is taken at ``world``'s instant, before the cases were recorded.
        w.clock.now = world.clock()
        ids = (f"{w.scopes[0]}.{NEW}",)
        dm = _rb7(w, connect_writer(), scopes=ids,
                  definitions=tuple(w.definition(i, refs=(ref,)) for i in ids))  # fmt: skip
        outcomes[name] = _code(dm.deny)
        dm.session.close()
    expected = {n: ("ok:denied" if ok else "citation_invalid") for n, (_, ok) in cases.items()}
    assert outcomes == expected


def test_the_definition_is_what_t1_installs_and_what_the_manifest_binds(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """P15/P05: a barriered definition is installed (never released despite control), its policy
    epoch is the row's, and a definition changed after the manifest was built is refused."""
    w = world
    ids = tuple(sorted(f"{s}.{NEW}" for s in w.scopes))
    defs = (w.definition(ids[0], barrier=True, policy_epoch=7), w.definition(ids[1]))
    dm = _rb7(w, control_conn, scopes=ids, definitions=defs)
    kept = dm.request
    dm.request = replace(kept, definitions=(replace(defs[0], barrier_installed=False), defs[1]))
    assert _code(dm.deny) == "context_invalid"  # the manifest no longer matches
    dm.request = kept
    assert dm.step() == "denied"
    dm.request = replace(kept, definitions=(replace(defs[0], policy_epoch=8), defs[1]))
    assert _code(dm.step) == "context_invalid"  # swapped after the deny
    dm.request = kept
    assert dm.run() == "completed"
    dm.session.close()
    installed = row(other_conn, "SELECT policy_epoch, barrier_installed, control_available"
                    " FROM g2_contract.control_scope WHERE scope_id=%s", ids[0])  # fmt: skip
    assert installed == (7, True, True)
    assert not w.released(other_conn, ids[0])  # its semantic barrier keeps it denied
    assert w.released(other_conn, ids[1])
    manifest = json.loads(kept.manifest)
    assert [d["barrier_installed"] for d in manifest["readmission"]["definitions"]] == [True, False]


# --- the hold is sealed and binds its own contexts and definitions -------------------------------


class _FakeHold:
    """Any object with the hold's shape, whose checks pass (P02/P03)."""

    def __init__(self, session: Any, scope_ids: tuple[str, ...], incs: tuple[str, str],
                 context: Any, definition: Any = None) -> None:  # fmt: skip
        self.session, self.scope_ids, self.incarnations = session, scope_ids, incs
        self._context, self._definition = context, definition

    def scope_context(self, scope_id: str) -> Any:
        return self._context

    def admission(self, scope_id: str) -> Any:
        return self._definition

    def require_held(self, conn: Connection) -> None:
        return None

    def require_direct_pending(self, nonces: Any) -> None:
        return None


class _SubclassedHold(DeploymentMutation):
    """A subclass is not the hold either (type identity)."""

    def require_held(self, conn: Connection) -> None:
        return None


def test_only_the_rb7_mutation_itself_is_a_hold_and_only_for_its_own_scopes(
    world: ControlWorld, control_conn: Connection, connect_writer: Callable[[], Connection],
    other_conn: Connection,
) -> None:  # fmt: skip
    w = world
    session = w.exclusive(connect_writer())
    assert global_deny(session, w.controller()) is not None
    scope = w.scopes[0]
    context = w.context(scope)
    fake = _FakeHold(session, (scope,), (INCARNATION, INCARNATION), context)
    assert _code(lambda: Mutation(session, w.controller(), context, w.claim,
                                  hold=fake)) == "invalid_hold"  # fmt: skip
    new = f"intruder-{w.uid}"
    admit_ctx = w.admission_context(new, coverage="0" * 64, old_incarnation=INCARNATION,
                                    next_incarnation="inc-x")  # fmt: skip
    definition = w.definition(new)
    intruder = _FakeHold(session, (new,), (INCARNATION, "inc-x"), admit_ctx, definition)
    assert _code(lambda: Mutation(session, w.controller(), admit_ctx, w.claim, hold=intruder,
                                  admit=definition)) == "invalid_hold"  # fmt: skip
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    sub = _SubclassedHold(session, w.controller(), rb7, w.claim, recovery_fence="f")
    own_ctx, own_def = rb7.scopes[0], rb7.definitions[0]
    assert _code(lambda: Mutation(session, w.controller(), own_ctx, w.claim, hold=sub,
                                  admit=own_def)) == "invalid_hold"  # fmt: skip
    real = DeploymentMutation(session, w.controller(), rb7, w.claim, recovery_fence="f")
    copy = replace(own_ctx.mutation)  # an equal context that is not the hold's own object
    other_ctx = type(own_ctx)(copy, own_ctx.intended, own_ctx.snapshot,
                              own_ctx.intended_control_available)  # fmt: skip
    assert _code(lambda: Mutation(session, w.controller(), other_ctx, w.claim, hold=real,
                                  admit=own_def)) == "invalid_hold"  # fmt: skip
    assert _code(lambda: Mutation(session, w.controller(), own_ctx, w.claim, hold=real,
                                  admit=replace(own_def))) == "invalid_mutation"  # fmt: skip
    assert _code(lambda: Mutation(session, w.controller(), own_ctx, w.claim, hold=real,
                                  admit=own_def)).startswith("ok:")  # fmt: skip
    unblock = w.deployment_request()
    plain = DeploymentMutation(session, w.controller(), unblock, w.claim)
    plain_ctx = unblock.scopes[0]
    assert _code(lambda: Mutation(session, w.controller(), plain_ctx, w.claim, hold=plain,
                                  admit=w.definition(plain_ctx.mutation.scope_id))) == (
        "invalid_mutation")  # fmt: skip
    same = w.deployment_request(operation=RB7)  # an RB7 shape that changes no incarnation
    flat = DeploymentMutation(session, w.controller(), same, w.claim, recovery_fence="f")
    assert _code(lambda: Mutation(session, w.controller(), same.scopes[0], w.claim, hold=flat,
                                  admit=same.definitions[0])) == "invalid_mutation"  # fmt: skip
    session.close()
    assert not w.released(other_conn, scope)


def test_admission_t1_authenticates_before_any_admission_answer(
    world: ControlWorld, control_conn: Connection, connect_writer: Callable[[], Connection],
    other_conn: Connection,
) -> None:  # fmt: skip
    """An ID taken between the deny and T1 would answer ``scope_reused``; an unauthenticated
    actor never learns that: T1 answers ``authority_not_current`` first."""
    w = world
    dm = _rb7(w, control_conn)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    for scope in dm.request.retired:  # every retirement done: the next step is admission T1
        dm.require_direct_pending(dm._nonces)
        assert dm._retire(scope) == "retired"
    taken = dm.request.scope_ids[0]
    writer = connect_writer()
    writer.execute(
        b"INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
        b" review_at) VALUES (%s, 0, 'basis', now())",
        (taken,),
    )
    writer.commit()
    w.authority.answer = False
    assert _code(dm.step) == "authority_not_current"
    w.authority.answer = True
    assert _code(dm.step) == "scope_reused"
    dm.session.close()


def test_a_non_readmission_request_never_carries_a_first_head(world: ControlWorld) -> None:
    """D13: an ordinary cross-scope request naming an absent head is refused as a request."""
    w = world
    unblock = w.deployment_request()
    first = unblock.scopes[0]
    absent = replace(first, mutation=replace(first.mutation, expected_etag=ABSENT_HEAD,
                                             expected_revision=0))  # fmt: skip
    forged = DeploymentRequest(unblock.deployment, (absent, *unblock.scopes[1:]))
    assert "retirement_outside_readmission" in forged.problems(w.clock())


# --- one code-point order: the record and the frontier ----------------------------------------


def test_the_readmission_record_lists_scopes_in_code_point_order(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = ControlWorld(control_conn, "a", "B")
    ids = ("Z.new", "a.new", "b.new")
    dm = _rb7(w, connect_writer(), scopes=ids)
    assert dm.run() == "completed"
    dm.session.close()
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None and record.admitted == ids
