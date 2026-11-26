"""Seals and sentinels exist once, in the module that owns them, after the move.

The context mint seal (``context._MINT``), the release-decision seal (``authorization._SEAL``),
the service-credential seal (``service_credentials._AUTHENTICATED``) and the deny-all
current-control witness (``engine.control.CONTROL_UNAVAILABLE``) are compared by identity, so a
second copy or an extra module binding would split or leak them. Every engine module loaded in
this process is scanned for a module attribute bound to each seal: only its owner may hold it.
See ADR-069 §8.
"""

from __future__ import annotations

import inspect
import sys
from types import ModuleType

import pytest

import engine.control
import engine.foundation.fund04.evaluate
import engine.security
from engine.security import authorization, context, identity, service_credentials

SEALS = {
    "context._MINT": (context._MINT, {"engine.security.context"}),
    "authorization._SEAL": (authorization._SEAL, {"engine.security.authorization"}),
    "service_credentials._AUTHENTICATED": (
        service_credentials._AUTHENTICATED,
        {"engine.security.service_credentials"},
    ),
}


def holders(value: object) -> set[str]:
    """Names of loaded engine modules with a module attribute bound to exactly ``value``."""
    return {
        name
        for name, module in list(sys.modules.items())
        if isinstance(module, ModuleType)
        and (name == "engine" or name.startswith("engine."))
        and any(attribute is value for attribute in vars(module).values())
    }


@pytest.mark.parametrize("seal", sorted(SEALS))
def test_each_seal_is_bound_only_in_its_owner_module(seal: str) -> None:
    """No other engine module, including the package root, can reach a seal by import."""
    value, owners = SEALS[seal]
    assert holders(value) == owners


def test_a_seeded_second_binding_of_a_seal_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """Seeded control: binding the mint seal in the package root makes the scan report it."""
    monkeypatch.setattr(engine.security, "_LEAKED_SEAL", context._MINT, raising=False)
    assert "engine.security" in holders(context._MINT)


def test_the_deny_all_witness_and_its_protocol_are_single_objects() -> None:
    """The authority's default witness, the release check's protocol and the use-policy
    evaluator's protocol are the very objects ``engine.control`` defines."""
    default = inspect.signature(identity.IdentityAuthority.__init__).parameters["control"].default
    assert default is engine.control.CONTROL_UNAVAILABLE
    assert identity.CONTROL_UNAVAILABLE is engine.control.CONTROL_UNAVAILABLE
    assert authorization.CurrentControl is engine.control.CurrentControl
    assert engine.foundation.fund04.evaluate.CurrentControl is engine.control.CurrentControl
    assert engine.control.CONTROL_UNAVAILABLE.available("any-tenant", None) is False  # type: ignore[arg-type]


def test_the_package_root_exposes_no_seal_or_minting_function() -> None:
    """Only the authenticator mints a context: the root re-exports neither ``_mint`` nor a seal."""
    public = set(engine.security.__all__)
    assert not {name for name in public if name.startswith("_")}
    for name in ("_mint", "_MINT", "_SEAL", "_AUTHENTICATED", "_sealed"):
        assert not hasattr(engine.security, name)
