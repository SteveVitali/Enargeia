"""Every fault-injection patch target the identity and workbench tests name still intercepts.

Usage: python -I patch_targets.py <checkout> > patch-targets.json

Each target is replaced by a recorder that forwards to the original; the flow that must reach it
is driven, and the recorder must have been called (and, for ``_hash``, from every flow that sets
a password: signup, password reset and password change).
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, sys.argv[1])

from tests.support import django as test_django

test_django.configure()

import engine  # noqa: E402
from engine.security import DigestKey, IdentityAuthority, passwords  # noqa: E402
from engine.security.identity import challenges, sessions, store  # noqa: E402

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
ORIGIN = "https://app.example.test"


class Always:
    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


def owner() -> tuple[IdentityAuthority, str, str]:
    a = IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=Always())
    d = a.begin_signup("m@example.invalid", T0, "c")
    assert d is not None
    a.verify_mailbox(d.code, "a synthetic holder password", "k", T0)
    s = a.login("m@example.invalid", "a synthetic holder password", T0, "c").secret
    return a, "m@example.invalid", s


def recorder(module: object, name: str, calls: list[str], tag: list[str]) -> object:
    original = getattr(module, name)

    def record(*args: object, **kwargs: object) -> object:
        calls.append(tag[0])
        return original(*args, **kwargs)

    setattr(module, name, record)
    return original


def hash_target() -> dict[str, object]:
    calls: list[str] = []
    tag = ["signup"]
    original = recorder(sessions, "_hash", calls, tag)
    try:
        a, mailbox, _ = owner()
        tag[0] = "reset"
        reset = a.request_password_reset(mailbox, T0, "c")
        assert reset is not None
        a.complete_password_reset(reset.code, "another synthetic password", "r", T0)
        tag[0] = "change_password"
        s = a.login(mailbox, "another synthetic password", T0, "c").secret
        r = a.reauthenticate(s, "another synthetic password", T0, "c").secret
        ctx = a.authenticate_session(r, T0)
        a.apply_account_action(
            ctx,
            "change_password",
            expected_auth_generation=ctx.auth_generation,
            expected_principal_generation=ctx.principal_generation,
            idempotency_key="pw",
            now=T0,
            new_password="a third synthetic password",
        )
    finally:
        sessions._hash = original  # type: ignore[assignment]
    return {"calls": calls, "intercepted": calls == ["signup", "reset", "change_password"]}


def simple(module: object, name: str, drive: str) -> dict[str, object]:
    calls: list[str] = []
    original = recorder(module, name, calls, [name])
    try:
        a, mailbox, session = owner()
        if drive == "authenticate":
            a.authenticate_session(session, T0)
        elif drive == "login":
            calls.clear()
            a.login(mailbox, "a synthetic holder password", T0, "c")
        elif drive == "consume":
            calls.clear()
            reset = a.request_password_reset(mailbox, T0, "c")
            assert reset is not None
            a.complete_password_reset(reset.code, "another synthetic password", "r", T0)
    finally:
        setattr(module, name, original)
    return {"calls": len(calls), "intercepted": bool(calls)}


def credential_setattr() -> dict[str, object]:
    seen: list[str] = []
    original = store._Credential.__setattr__

    def before_write(obj: object, field: str, value: object) -> None:
        seen.append(field)
        original(obj, field, value)  # type: ignore[arg-type]

    store._Credential.__setattr__ = before_write  # type: ignore[method-assign,assignment]
    try:
        a, _, session = owner()
        seen.clear()
        a.authenticate_session(session, T0)
    finally:
        store._Credential.__setattr__ = original  # type: ignore[method-assign]
    return {"fields": seen, "intercepted": "last_seen_at" in seen}


results = {
    "engine": engine.__file__,
    "engine.security.identity.sessions._hash": hash_target(),
    "engine.security.identity.sessions._mint": simple(sessions, "_mint", "authenticate"),
    "engine.security.identity.store._Credential.__setattr__": credential_setattr(),
    "engine.security.identity.challenges.require_transition": simple(
        challenges, "require_transition", "consume"
    ),
    "engine.security.passwords.verify_password": simple(passwords, "verify_password", "login"),
}
results["all_intercepted"] = all(
    v["intercepted"] for k, v in results.items() if isinstance(v, dict)
)
print(json.dumps(results, indent=1))
sys.exit(0 if results["all_intercepted"] and Path(str(engine.__file__)).exists() else 1)
