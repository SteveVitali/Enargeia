"""Registry history and served references never disclose or confirm another principal.

The ONT-REG history is read across tenants (the registry is tenantless within its realm). Another
principal is named by a pseudonym keyed with a process-local secret and scoped to the reader's
tenant and realm: not derivable from the principal ID, not linkable across tenants, and no
confirmation oracle for a guessed ID. Another principal's command identifier is withheld (the
reader's own retained receipt is served). A served review reference binds its review through the
review's command, never the reviewer's principal ID. ADR-124 §6.
"""

from __future__ import annotations

import hashlib
import json

from engine.codec import encode
from engine.security import DigestKey
from engine.workbench.registration import GrantScope
from engine.workbench.resources import actor_display
from tests.support.ontology import permits

MODULES = "/v1/engine/ontology/modules"


def _scope(principal_id, tenant_id):
    from datetime import UTC, datetime

    return GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref="scope",
        realm="synthetic",
        purpose="ontology registry",
        operations=frozenset(),
        permissions=frozenset(),
        policy_epoch="5",
        expires_at=datetime(2030, 1, 1, tzinfo=UTC),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )


def test_P07_a_pseudonym_is_keyed_tenant_scoped_and_no_confirmation_oracle():
    """Audit P07: the pseudonym was ``sha256(principal_id)[:12]`` (anyone confirms a guess
    offline, and it links the principal across every reader and tenant)."""
    key = DigestKey.generate()
    actor = "principal-reviewer"
    reader_a, other_a, reader_b = (
        _scope("p-a", "tenant-a"),
        _scope("p-a2", "tenant-a"),
        _scope("p-b", "tenant-b"),
    )
    shown = actor_display(actor, reader_a, key)
    assert shown.startswith("principal ") and actor not in shown
    assert shown != "principal " + hashlib.sha256(actor.encode()).hexdigest()[:12]
    assert actor_display(actor, other_a, key) == shown  # stable within a tenant
    assert actor_display(actor, reader_b, key) != shown  # unlinkable across tenants
    assert actor_display(actor, reader_a, DigestKey.generate()) != shown  # keyed
    assert actor_display("p-a", reader_a, key) == "you"


def test_R05_history_withholds_other_principals_ids_and_command_ids(ontology_world):
    """Audit R05: the history served another tenant's reader ``sha256(author)[:12]`` and the
    author's internal ``cmd`` identifier."""
    world = ontology_world
    created = world.command("ont_reg_4", permits())[0]
    history = world.json(f"{MODULES}/permits/history", "reviewer")  # another tenant's principal
    entry = history["items"][0]
    author = world.principal("author")
    assert entry["actor_display"] != "principal " + hashlib.sha256(author.encode()).hexdigest()[:12]
    assert author not in json.dumps(history)
    assert entry["operation_id"] == "withheld"
    assert entry["operation_id"] != json.loads(created.content)["operation_id"]
    own = world.json(f"{MODULES}/permits/history", "author")["items"][0]
    assert (own["actor_display"], own["operation_id"]) == (
        "you",
        json.loads(created.content)["operation_id"],
    )
    # Readers in different tenants see different pseudonyms for the same author.
    operator_view = world.json(f"{MODULES}/permits/history", "operator")
    assert operator_view["items"][0]["actor_display"] != entry["actor_display"]


def test_a_served_review_ref_does_not_confirm_a_guessed_reviewer(ontology_world):
    """Audit P07 (second oracle): the review ref's digest was over fields a reader sees plus the
    reviewer's principal ID, so a guess could be confirmed offline."""
    world = ontology_world
    world.command("ont_reg_4", permits())
    world.command(
        "ont_reg_6", world.review_input("permits", "ont_reg_6", "reviewer"), "permits",
        who="reviewer",
    )  # fmt: skip
    review = world.registry.module("synthetic", "permits").reviews[0]
    served = world.cited("permits", "ont_reg_7", "operator")[3]
    assert served["digest"] == review.ref.digest
    guess = {
        "review_id": review.review_id,
        "candidate": review.candidate.to_json(),
        "decision": review.decision,
        "reviewer_id": world.principal("reviewer"),  # the right guess
        "impact": review.impact_ref.to_json(),
    }
    assert hashlib.sha256(encode(guess)).hexdigest() != served["digest"]
    history = world.json(f"{MODULES}/permits/history", "operator")
    assert world.principal("reviewer") not in json.dumps(history)
