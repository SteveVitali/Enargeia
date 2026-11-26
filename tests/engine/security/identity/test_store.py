"""The store's read-only inspection seam: ``snapshot`` copies every row map and index exactly.

Tests read store state through ``engine.security.identity.store.snapshot`` instead of naming
private attributes; these checks keep that seam honest (ADR-085).
"""

from __future__ import annotations

import json
import subprocess
import sys

from engine.security import IdentityAuthority
from engine.security.identity import store
from engine.security.identity.store import SNAPSHOT_STORES, snapshot
from tests.support.paths import REPO_ROOT

from ..support import T0
from .support import MAILBOX, PASSWORD, Owner


def test_snapshot_covers_every_row_map_and_index_of_the_store(authority: IdentityAuthority) -> None:
    """Every dict the store initialises is a snapshot key, and nothing else is (rate windows and
    the lock aside)."""
    fresh = store.IdentityStore()
    maps = {name.removeprefix("_") for name, value in vars(fresh).items() if type(value) is dict}
    assert maps == set(SNAPSHOT_STORES)
    assert list(snapshot(authority)) == list(SNAPSHOT_STORES)


def test_snapshot_is_a_deep_copy_of_the_recorded_fields(
    authority: IdentityAuthority, owner: Owner
) -> None:
    """Rows are copied as their recorded field dicts; changing the copy never changes the store,
    a deleted field stays absent and a foreign row value is copied as it is."""
    message = authority.begin_signup(MAILBOX, T0, "fixture")
    assert message is not None
    row = authority._proof_row(message.code, "verify_email")
    assert row is not None
    del row.public_request_id
    authority._challenges["foreign"] = {"not": "a row"}  # type: ignore[assignment]
    taken = snapshot(authority)
    copied = taken["challenges"][row.request_id]
    assert copied == {k: v for k, v in vars(row).items()} and "public_request_id" not in copied
    assert taken["challenges"]["foreign"] == {"not": "a row"}
    copied["state"] = "consumed"
    taken["principals"][owner.principal_id]["state"] = "suspended"
    taken["challenges"]["foreign"]["not"] = "changed"
    assert row.state == "pending"
    assert authority.principal_record(owner.principal_id)["state"] == "active"  # type: ignore[index]
    assert authority._challenges["foreign"] == {"not": "a row"}
    assert snapshot(authority) != taken


def test_snapshot_records_an_effect_once_committed(authority: IdentityAuthority) -> None:
    """A committed verification appears in the snapshot's effects, evidence and memberships."""
    message = authority.begin_signup(MAILBOX, T0, "fixture")
    assert message is not None
    before = snapshot(authority)
    ids = authority.verify_mailbox(message.code, PASSWORD, "verify", T0)
    after = snapshot(authority)
    assert not before["effects"] and len(after["effects"]) == 1
    assert list(after["memberships"]) == [ids["membership_id"]]
    assert after["principals"][ids["principal_id"]]["state"] == "active"


def test_the_store_module_imports_no_flow_and_no_django() -> None:
    """``store`` imports only the Django-free security modules it needs, never a flow module,
    ``passwords`` or ``middleware`` (ADR-071 §4); checked in a fresh interpreter."""
    code = (
        "import json, sys, engine.security.identity.store; "
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith(('engine', 'django')))))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=REPO_ROOT
    )
    loaded = set(json.loads(done.stdout))
    flows = {f"engine.security.identity.{m}" for m in (
        "authority", "signup", "sessions", "api_keys", "account_actions", "recovery",
        "email_change", "generations", "challenges",
    )}  # fmt: skip
    assert "engine.security.identity.store" in loaded
    assert not loaded & flows
    assert not {"engine.security.passwords", "engine.security.middleware"} & loaded
    assert not {m for m in loaded if m == "django" or m.startswith("django.")}
