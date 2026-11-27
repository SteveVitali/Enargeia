"""Seals and sentinels exist once, in the module that owns them, after the move.

The context mint seal (``context._MINT``), the release-decision seal (``authorization._SEAL``),
the service-credential seal (``service_credentials._AUTHENTICATED``) and the deny-all
current-control witness (``engine.control.CONTROL_UNAVAILABLE``) are compared by identity, so a
second copy or an extra module binding would split or leak them. The scan first imports every
engine module (``pkgutil.walk_packages`` over ``engine``, entry-point ``__main__`` modules
excepted), so its verdict does not depend on which modules earlier tests happened to load, then
checks every loaded engine module for a module attribute bound to each seal: only its owner may
hold it (``tests.support.single_objects.holders``). See ADR-069 §8 and ADR-085.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

import engine
import engine.control
import engine.security
import engine.use_policy.evaluation
from engine.security import authorization, context, service_credentials
from engine.security.identity import authority
from tests.support.single_objects import holders

SEALS = {
    "context._MINT": (context._MINT, {"engine.security.context"}),
    "authorization._SEAL": (authorization._SEAL, {"engine.security.authorization"}),
    "service_credentials._AUTHENTICATED": (
        service_credentials._AUTHENTICATED,
        {"engine.security.service_credentials"},
    ),
}


@pytest.mark.parametrize("seal", sorted(SEALS))
def test_each_seal_is_bound_only_in_its_owner_module(seal: str) -> None:
    """No other engine module, including the package root, can reach a seal by import."""
    value, owners = SEALS[seal]
    assert holders(value, engine) == owners


def test_a_seeded_second_binding_of_a_seal_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """Seeded control: binding the mint seal in the package root makes the scan report it."""
    monkeypatch.setattr(engine.security, "_LEAKED_SEAL", context._MINT, raising=False)
    assert "engine.security" in holders(context._MINT, engine)


def test_a_seeded_binding_in_a_module_nobody_imported_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Seeded control: a seal imported by an engine module that no test has loaded is reported,
    because the scan imports every engine module itself (it passes even when run alone)."""
    (tmp_path / "seeded_seal_leak.py").write_text(
        "from engine.security.context import _MINT as LEAKED  # seeded\n", "utf-8"
    )
    monkeypatch.setattr(engine, "__path__", [*engine.__path__, str(tmp_path)])
    assert "engine.seeded_seal_leak" not in sys.modules
    try:
        assert "engine.seeded_seal_leak" in holders(context._MINT, engine)
    finally:
        sys.modules.pop("engine.seeded_seal_leak", None)
        # importing a submodule binds it on its package: unbind it so nothing leaks
        vars(engine).pop("seeded_seal_leak", None)
    assert not hasattr(engine, "seeded_seal_leak")


def test_the_deny_all_witness_and_its_protocol_are_single_objects() -> None:
    """The authority's default witness, the release check's protocol and the use-policy
    evaluator's protocol are the very objects ``engine.control`` defines."""
    default = inspect.signature(authority.IdentityAuthority.__init__).parameters["control"].default
    assert default is engine.control.CONTROL_UNAVAILABLE
    assert authority.CONTROL_UNAVAILABLE is engine.control.CONTROL_UNAVAILABLE
    assert authorization.CurrentControl is engine.control.CurrentControl
    assert engine.use_policy.evaluation.CurrentControl is engine.control.CurrentControl
    assert engine.control.CONTROL_UNAVAILABLE.available("any-tenant", None) is False  # type: ignore[arg-type]


def test_the_package_root_exposes_no_seal_or_minting_function() -> None:
    """Only the authenticator mints a context: the root re-exports neither ``_mint`` nor a seal."""
    public = set(engine.security.__all__)
    assert not {name for name in public if name.startswith("_")}
    for name in ("_mint", "_MINT", "_SEAL", "_AUTHENTICATED", "_sealed"):
        assert not hasattr(engine.security, name)
