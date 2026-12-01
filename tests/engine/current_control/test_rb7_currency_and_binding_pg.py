"""RB7's citations stay current to the end, its record is exact, and its fences bind exactly
(ADR-118 §§3, 4, 6-8; the round-4 review and audit of ADR-117).

* A cited decision superseded after every admission T1 and before the ready write or the finalize
  stops the run: the deployment stays denied and the new scope is never served.
* The citation currency rule separates every case (a closed record, an older version of an object
  whose head moved on without an edge, a head only in another scope, an active membership of a
  suspended principal and a revoked membership of an active one). A citation is bound by currency
  only, not by subject: the contract states no binding of a cited decision to the scope it admits
  (ADR-118 §4, D-OPS01-10).
* The readmission record is the finalize's own immutable record: a later cross-scope mutation
  that rewrites every mirror changes neither the admitted nor the kept scopes.
* A later RB7 finishes an RB7 lost after its ready write.
* RB7 refuses another deployment's retired scope as an extra before anything is written; a
  lost-context marker never binds a head recorded after it or a later written fence; a headless
  scope is fenced on the incarnation its mirror is on.

Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    fence_abandoned,
    global_deny,
    lost_context_fence,
    readmission_record,
)
from tests.support.current_control import INCARNATION, OPS_SCOPE, ControlWorld
from tests.support.postgres import PgCluster, RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"
FAR = "2999-01-01T00:00:00Z"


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
            object_id: str | None = None, head_scope: str | None = "s1",
            revision: int = 0) -> None:  # fmt: skip
    """One validated F1/F6 record in scope s1, and (unless ``head_scope`` is None) the semantic
    head of its object in ``head_scope``."""
    admin.execute(
        b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
        b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
        b" body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
        b" VALUES (%s, %s, %s, '', %s, 't1', 's1', 1, %s::jsonb, repeat('a', 64),"
        b" repeat('b', 64), now(), 'retention')",
        (storage, kind, object_id or storage, revision, json.dumps(body)),
    )
    if head_scope is not None:
        admin.execute(
            b"INSERT INTO g2_contract.semantic_head VALUES (%s, %s, %s, '', %s)"
            b" ON CONFLICT (scope_id, record_type, object_id) DO UPDATE SET"
            b" storage_id = EXCLUDED.storage_id",
            (head_scope, kind, object_id or storage, storage),
        )


# --- F3: a citation superseded before the ready write or the finalize ---------------------------


@pytest.mark.parametrize("superseded", ["never", "before_ready_write", "before_finalize"])
def test_a_citation_superseded_before_the_end_of_rb7_stops_it(
    pg_cluster: PgCluster, control_db: RowSecurityDb, connect_writer: Callable[[], Connection],
    superseded: str,
) -> None:  # fmt: skip
    """Audit A03: RB7 admits only from current decisions, so a cited F1 use evaluation that a
    successor supersedes (and replaces as the semantic head) after every admission T1 committed
    stops the run at the ready write or the finalize; the new scope is never served."""
    w = ControlWorld(connect_writer(), "x")
    u = w.uid
    cited, successor = f"cite-{u}", f"succ-{u}"
    with pg_cluster.role_conn(control_db.name, None) as admin:
        _record(admin, cited, "F1.UseEvaluation",
                {"id": f"obj-{u}", "result": "permit", "valid_until": FAR},
                object_id=f"obj-{u}")  # fmt: skip
        admin.commit()
    ids = (f"{w.scopes[0]}.{NEW}",)
    dm = _rb7(w, connect_writer(), scopes=ids,
              definitions=tuple(w.definition(i, refs=(cited,)) for i in ids))  # fmt: skip

    def supersede() -> None:
        with pg_cluster.role_conn(control_db.name, None) as admin:
            _record(admin, successor, "F1.UseEvaluation",
                    {"id": f"obj-{u}", "result": "deny", "valid_until": FAR},
                    object_id=f"obj-{u}", revision=1)  # fmt: skip
            admin.execute(b"INSERT INTO g2_contract.record_edge VALUES (%s, %s, 'supersedes')",
                          (successor, cited))  # fmt: skip
            admin.commit()

    while dm.state != "scopes_settled":
        dm.step()
    if superseded == "before_ready_write":
        supersede()
        assert (_code(dm.step), dm.state) == ("citation_invalid", "scopes_settled")
    else:
        assert dm.step() == "deployment_ready"
        if superseded == "before_finalize":
            supersede()
            assert (_code(dm.step), dm.state) == ("citation_invalid", "deployment_ready")
        else:
            assert dm.step() == "completed"
    dm.session.close()  # the exclusive session holds the deployment lock: release it first
    conn = connect_writer()
    assert w.released(conn, ids[0]) is (superseded == "never")


# --- K1-K5: every citation currency case is separated ----------------------------------------


def _currency_cases(admin: Connection, u: str) -> dict[str, tuple[str, bool]]:
    """Seed the cases: name -> (storage or document ID, accepted)."""
    use = {"result": "permit", "valid_until": FAR}
    cases: dict[str, tuple[str, bool]] = {}
    # An older version of an object whose semantic head moved on, with no supersedes edge.
    obj = f"o-{u}"
    _record(admin, f"old-{u}", "F1.UseEvaluation", {"id": obj, **use}, object_id=obj)
    _record(admin, f"new-{u}", "F1.UseEvaluation", {"id": obj, **use}, object_id=obj, revision=1)
    cases["older_version_no_edge"] = (f"old-{u}", False)
    cases["newer_version_head"] = (f"new-{u}", True)
    # A record that is a semantic head only in another scope, never in its own scope s1.
    _record(admin, f"elsewhere-{u}", "F1.UseEvaluation", {"id": f"e-{u}", **use},
            object_id=f"e-{u}", head_scope=f"x-{u}")  # fmt: skip
    cases["head_only_in_other_scope"] = (f"elsewhere-{u}", False)
    # A record closed by a knowledge closure.
    admin.execute(
        b"INSERT INTO g2_contract.commit_point (scope_id, sequence, commit_id, committed_at,"
        b" clock_basis, visibility_evidence, acknowledgement_state, effect_key)"
        b" VALUES ('s1', 7001, %s, now(),"
        b" 'measured_acceptance_point_inside_successful_transaction', 'unresolved', 'unknown',"
        b" %s) ON CONFLICT DO NOTHING",
        (f"cp-{u}", f"ek-{u}"),
    )
    _record(admin, f"closed-{u}", "F1.UseEvaluation", {"id": f"c-{u}", **use},
            object_id=f"c-{u}")  # fmt: skip
    _record(admin, f"closure-{u}", "F1.UseEvaluation", {"id": f"cl-{u}", **use},
            object_id=f"cl-{u}", head_scope=None)  # fmt: skip
    admin.execute(
        b"INSERT INTO g2_contract.knowledge_closure VALUES (%s, 's1', 1, 7001, %s)",
        (f"closed-{u}", f"closure-{u}"),
    )
    cases["closed"] = (f"closed-{u}", False)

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

    def principal(name: str, state: str) -> str:
        pid = f"{name}-{u}"
        mailbox = document(f"mb-{name}", "J1.MailboxVerification",
                           {"principal_id": pid, "mailbox_ref": "mb",
                            "method": "single_use_mailbox_challenge"})  # fmt: skip
        current = document(
            name,
            "G3.Principal",
            {
                "principal_id": pid,
                "security_generation": 0,
                "state": state,
                "verified_email_ref": "mb",
            },
        )
        admin.execute(b"INSERT INTO j1_contract.principal VALUES (%s, %s, 0, %s, %s)",
                      (pid, current, state, mailbox))  # fmt: skip
        return pid

    # Membership active, principal suspended; membership revoked, principal active; both active.
    for name, mstate, pstate, ok in (
        ("m_active_p_suspended", "active", "suspended", False),
        ("m_revoked_p_active", "revoked", "active", False),
        ("m_active_p_active", "active", "active", True),
    ):
        pid = principal(f"p-{name}", pstate)
        current = document(name, "G3.Membership", {"state": mstate})
        admin.execute(
            b"INSERT INTO j1_contract.membership VALUES (%s, %s, 't1', 'tenant_owner', %s, 0, %s)",
            (f"mid-{name}-{u}", pid, mstate, current),
        )
        cases[name] = (current, ok)
    return cases


def test_the_citation_rule_separates_closure_version_scope_and_membership_cases(
    pg_cluster: PgCluster, control_db: RowSecurityDb, connect_writer: Callable[[], Connection]
) -> None:
    """Audit K1-K5 / review X06, X07: each case is refused or accepted at the deny exactly by
    the clause that decides it (closure, the record being its object's head, the head being in
    the record's own scope, the membership's own state and its principal's)."""
    first = ControlWorld(connect_writer(), "y")
    with pg_cluster.role_conn(control_db.name, None) as admin:
        admin.execute(
            b"INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
            b" review_at, barrier_installed) VALUES (%s, 0, 'basis', now(), false)",
            (f"x-{first.uid}",),
        )
        cases = _currency_cases(admin, first.uid)
        admin.commit()
    outcomes: dict[str, str] = {}
    for name, (ref, _) in cases.items():
        w = ControlWorld(connect_writer(), "x")
        # ADR-119 §4 (flagged): RB7 cites only decisions recorded after its fence, so each
        # world's fence is taken at ``first``'s instant, before the cases were recorded.
        w.clock.now = first.clock()
        ids = (f"{w.scopes[0]}.{NEW}",)
        dm = _rb7(w, connect_writer(), scopes=ids,
                  definitions=tuple(w.definition(i, refs=(ref,)) for i in ids))  # fmt: skip
        outcomes[name] = _code(dm.deny)
        dm.session.close()
    assert outcomes == {n: ("ok:denied" if ok else "citation_invalid")
                        for n, (_, ok) in cases.items()}  # fmt: skip


def test_a_citation_is_bound_by_currency_not_by_subject(
    connect_writer: Callable[[], Connection],
) -> None:
    """Audit A05 (documented boundary, ADR-118 §4): the G5/F1/F6/G3 contracts bind no cited
    decision to the scope it admits, so one current F1 use evaluation of an unrelated object
    admits every new scope. The founder recovery owner's actual decisions are D-OPS01-10."""
    w = ControlWorld(connect_writer(), "x", "z")
    ids = tuple(f"{s}.{NEW}" for s in w.scopes)
    # ADR-119 §4 (flagged): the one cited use evaluation is the world's fresh one (recorded
    # after its fence), not the seeded ``CITED_USE``, which predates every fence.
    use = next(r for r in w.citations() if r.startswith("use-"))
    dm = _rb7(w, connect_writer(), scopes=ids,
              definitions=tuple(w.definition(i, refs=(use,)) for i in ids))  # fmt: skip
    assert dm.run() == "completed"
    dm.session.close()


# --- MINOR 3: the readmission record is exact and durable -----------------------------------------


def test_the_readmission_record_survives_a_later_cross_scope_mutation(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 4, MINOR 3: a later restriction over every scope rewrites every mirror's
    coverage digest; the record still names exactly the scopes that RB7 admitted."""
    w = ControlWorld(control_conn, "a", "b")
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert dm.run() == "completed"
    before = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert before is not None and before.admitted == request.scope_ids and before.kept == ()
    later = w.deployment_request(operation="restrict", available=False, old_incarnation=NEW)
    assert DeploymentMutation(session, w.controller(), later, w.claim).run() == "completed"
    session.close()
    after = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert after == before


# --- a later RB7 finishes an RB7 lost after its ready write ---------------------------------------


def test_an_rb7_lost_after_its_ready_write_is_finished_by_a_later_rb7(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    w = ControlWorld(control_conn, "a", "b")
    first_conn = connect_writer()
    session = w.exclusive(first_conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    first = DeploymentMutation(session, w.controller(),
                               w.deployment_request(next_incarnation=NEW, operation=RB7),
                               w.claim, recovery_fence=fence)  # fmt: skip
    while first.state != "deployment_ready":
        first.step()
    first_conn.close()  # lost before the finalize
    later = w.exclusive(connect_writer())
    again = global_deny(later, w.controller())
    assert again is not None
    retired = tuple(sorted({*w.inventory(), *w.scopes} - {OPS_SCOPE}))
    fresh = tuple(sorted(f"{s}.again" for s in retired))
    request = w.deployment_request(next_incarnation="inc-3", operation=RB7, retired=retired,
                                   scopes=fresh)  # fmt: skip
    dm = DeploymentMutation(later, w.controller(), request, w.claim, recovery_fence=again)
    assert _code(dm.run) == "ok:completed"
    later.close()
    old = (*w.scopes, *first.request.scope_ids)
    assert [s for s in old if w.released(other_conn, s)] == []
    assert all(w.released(other_conn, s) for s in fresh)


# --- binding: extras, markers and headless fences -------------------------------------------------


def test_another_deployments_retired_scope_is_refused_as_an_extra_before_the_deny(
    connect_writer: Callable[[], Connection],
) -> None:
    """Audit R1 / review X01: an extra (non-inventory) retired name must be retired *and*
    mirrored for this deployment on the old incarnation; another deployment's retired scope is
    ``coverage_incomplete`` with nothing written."""
    other = ControlWorld(connect_writer(), "o")
    done = _rb7(other, connect_writer())
    assert done.run() == "completed"
    done.session.close()
    w = ControlWorld(connect_writer(), "x")
    retired = tuple(sorted((*w.scopes, other.scopes[0])))
    dm = _rb7(w, connect_writer(), retired=retired,
              scopes=tuple(f"{s}.{NEW}" for s in w.scopes))  # fmt: skip
    writes = len(w.witness.writes)
    assert (_code(dm.deny), dm.state, len(w.witness.writes)) == (
        "coverage_incomplete", "new", writes)  # fmt: skip
    dm.session.close()


def test_a_marker_never_binds_a_head_recorded_after_it(
    connect_writer: Callable[[], Connection],
) -> None:
    """Audit L3 / review X03: after a later RB7 records its own pending deployment head (and
    stops), no older fence evidence is a lost-context marker for that head."""
    w = ControlWorld(connect_writer(), "x")
    dm = _rb7(w, connect_writer())
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    dm.session.close()
    etag, head = w.witness.head(HeadKey.deployment(w.deployment))
    assert head.phase == "pending"
    conn = connect_writer()
    with conn.transaction():
        assert lost_context_fence(conn, w.deployment, etag) is None


def test_rb7_cannot_bind_a_marker_superseded_by_a_written_fence(
    connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 4, MINOR 2 (X02): a marker taken over an unreadable head, then a readable
    fence written and recorded; an RB7 naming the superseded marker is ``fence_differs``."""
    w = ControlWorld(connect_writer(), "a")
    session = w.exclusive(connect_writer())
    w.witness.read_fault = lambda key, nonce: None
    assert global_deny(session, w.controller()) is None
    w.witness.read_fault = None
    etag = w.witness.head(HeadKey.deployment(w.deployment))[0]
    marker = lost_context_fence(other_conn, w.deployment, etag)
    other_conn.rollback()
    assert marker is not None
    written = global_deny(session, w.controller())
    assert written is not None and written != marker
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    stale = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=marker)
    assert (_code(stale.deny), stale.state) == ("fence_differs", "new")
    session.close()


def test_a_headless_scope_is_fenced_on_the_incarnation_its_mirror_is_on(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review X04: an admitted scope whose first create was dropped is fenced by a blocked
    first head on its mirror's incarnation (the old one: a mirror moves only at a finalize),
    never on the RB7's new incarnation."""
    w = ControlWorld(control_conn, "a")
    first = _rb7(w, connect_writer())
    assert [first.step(), first.step()] == ["denied", "deployment_pending"]
    for scope in first.request.retired:
        first.require_direct_pending(first._nonces)
        assert first._retire(scope) == "retired"
    context, definition = first.request.scopes[0], first.request.definitions[0]
    admission = Mutation(first.session, first.controller, context, w.claim, hold=first,
                         admit=definition)  # fmt: skip
    w.witness.drop_next()
    assert admission.run() == "pending_unknown"
    first.session.close()
    scope = context.mutation.scope_id
    session = w.exclusive(connect_writer())
    assert global_deny(session, w.controller()) is not None
    assert fence_abandoned(session, w.controller(), scope) == "blocked"
    session.close()
    head = w.witness.head(HeadKey(w.deployment, scope))[1]
    assert (head.phase, head.revision, head.incarnation) == ("blocked", 1, INCARNATION)
