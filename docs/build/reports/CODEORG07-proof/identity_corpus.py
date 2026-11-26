"""Differential identity-flow corpus of CODEORG07 (results: differential.json).

Run: ``python -I identity_corpus.py <checkout root> <seed> <random steps> <out.json>``, once with
the base checkout and once with the split package, and compare ``trace`` and ``state``.

Deterministic (patched `secrets`), so the old single-module authority (base root) and the new
package (work tree) must produce identical traces and identical final store state.
"""

# ruff: noqa: E731, E402
import dataclasses
import json
import random
import sys
from datetime import UTC, datetime, timedelta, timezone

root, seed, steps, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
sys.path.insert(0, root)
import secrets

rng_secret = random.Random(seed * 7919 + 1)
secrets.token_bytes = lambda n=32: bytes(rng_secret.getrandbits(8) for _ in range(n))
secrets.token_hex = lambda n=32: secrets.token_bytes(n).hex()
secrets.choice = lambda seq: seq[rng_secret.randrange(len(seq))]
secrets.token_urlsafe = lambda n=32: "u" + secrets.token_hex(n)

from tests.support import django as test_django

test_django.configure()
import engine
from engine.security import (
    DigestKey,
    IdentityAuthority,
    ReleaseRequest,
    SafeFailure,
    SecurityContext,
    is_minted,
)
from engine.security.permissions import API_KEY_SCOPES

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
rng = random.Random(seed)
accepted = {("enrolled_recovery_code", "rc-good"), ("enrolled_second_factor", "sf-good")}


class Control:
    def available(self, tenant_id, now):
        return not tenant_id.endswith(("0", "1", "2"))


def verifier(pid, kind, ref):
    return (kind, ref) in accepted


key = DigestKey(b"k" * 32)
a = IdentityAuthority(
    key, origin="https://app.example.test", control=Control(), proof_verifier=verifier
)


def norm(x):
    if isinstance(x, datetime):
        return ["dt", x.isoformat()]
    if isinstance(x, SecurityContext):
        d = {f.name: norm(getattr(x, f.name)) for f in dataclasses.fields(x) if f.name != "_mint"}
        d["minted"] = is_minted(x)
        return d
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        fields = (
            vars(x)
            if hasattr(x, "__dict__")
            else {f.name: getattr(x, f.name) for f in dataclasses.fields(x)}
        )
        body = {k: ("<sentinel>" if type(v) is object else norm(v)) for k, v in fields.items()}
        if hasattr(type(x), "sealed"):
            sealed = x.sealed
            body["sealed"] = sealed() if callable(sealed) else sealed
        return [type(x).__name__, body]
    if isinstance(x, dict):
        return {
            str(k) if not isinstance(k, tuple) else json.dumps([norm(i) for i in k]): norm(v)
            for k, v in x.items()
        }
    if isinstance(x, (list, tuple)):
        return [norm(i) for i in x]
    if isinstance(x, (frozenset, set)):
        return sorted(norm(i) for i in x)
    return x if isinstance(x, (str, int, float, bool, type(None))) else repr(x)


mailboxes = [f"mbx{i}@example.invalid" for i in range(24)]
known = []
passwords_ = [
    "correct horse battery staple x",
    "another long synthetic password",
    "short",
    "polniypizdec0211",
    "x" * 129,
    "reset password long enough!!",
]
terms = [("privacy_terms", "fixture", "v1", "a" * 64), ("privacy_terms", "fixture", "v2", "b" * 64)]
codes, sessions, apikeys, contexts, pids, creds, reqs = [], [], [], [], [], [], []

clock = [T0]


def when():
    clock[0] += timedelta(seconds=rng.choice([0] * 30 + [1, 5, 60, 301, 1801]))
    r = rng.random()
    t = clock[0]
    if r < 0.02:
        return t.replace(tzinfo=None)
    if r < 0.04:
        return t.astimezone(timezone(timedelta(hours=1)))
    if r < 0.07:
        return t + timedelta(seconds=rng.choice([86399, 86400, 899, 900]))
    return t


def pick(pool, junk=("", "A" * 43, None)):
    r = rng.random()
    if pool and r < 0.6:
        return rng.choice(pool[-3:])
    if pool and r < 0.92:
        return rng.choice(pool)
    return rng.choice(junk)


def ctx():
    return pick(contexts, junk=(None,))


def gens(c):
    if c is None or rng.random() < 0.2:
        return {
            "expected_auth_generation": rng.choice([0, 1, 2, True, -1]),
            "expected_principal_generation": rng.choice([0, 1, 2, 3]),
        }
    return {
        "expected_auth_generation": c.auth_generation,
        "expected_principal_generation": c.principal_generation,
    }


def remember(result):
    if result is None:
        return
    if type(result).__name__ == "Delivery":
        codes.append(result.code)
    elif type(result).__name__ == "Grant":
        (sessions if result.metadata["kind"] == "session" else apikeys).append(result.secret)
        creds.append(result.metadata["credential_id"])
    elif isinstance(result, SecurityContext):
        contexts.append(result)
    elif isinstance(result, tuple):
        for r in result:
            remember(r)
    elif isinstance(result, dict):
        for k in ("principal_id",):
            if k in result and isinstance(result[k], str):
                pids.append(result[k])
        if "request_id" in result and isinstance(result["request_id"], str):
            reqs.append(result["request_id"])


OPS = {
    "begin_signup": lambda: a.begin_signup(rng.choice(mailboxes), when(), f"ip{rng.randrange(40)}"),
    "request_signup": lambda: a.request_signup(
        rng.choice(mailboxes),
        rng.choice(passwords_),
        rng.choice(terms),
        rng.choice(["rk1", "rk2"]),
        rng.choice(["pa", "pb"]),
        when(),
        "ip3",
    ),
    "verify_mailbox": lambda: verify(),
    "verify_mailbox_token": lambda: a.verify_mailbox_token(
        pick(codes), rng.choice(["rk1", "rk2"]), when()
    ),
    "login": lambda: login(),
    "reauthenticate": lambda: reauth(),
    "logout": lambda: a.logout(pick(sessions, junk=("A" * 43,)), when()),
    "authenticate_session": lambda: a.authenticate_session(pick(sessions + apikeys), when()),
    "authenticate_api_key": lambda: a.authenticate_api_key(pick(apikeys + sessions), when()),
    "issue_api_key": lambda: a.issue_api_key(
        ctx(),
        frozenset(rng.sample([*sorted(API_KEY_SCOPES), "credentials.manage"], rng.randint(0, 3))),
        when(),
        lifetime_seconds=rng.choice([1, 3600, 7776000, 7776001]),
    ),
    "rotate_api_key": lambda: a.rotate_api_key(
        ctx(), pick(creds), rng.choice([0, 0, 3600, 86401]), when()
    ),
    "list_credentials": lambda: a.list_credentials(ctx(), when()),
    "apply_account_action": lambda: (
        lambda c: a.apply_account_action(
            c,
            rng.choice(
                [
                    "revoke_key",
                    "change_password",
                    "change_email",
                    "suspend",
                    "close",
                    "request_erasure",
                    "issue_key",
                    "change_mfa",
                    "change_membership",
                    "grant_admin",
                ]
            ),
            idempotency_key=rng.choice(["k1", "k2", "k3", "", "\ud800"]),
            now=when(),
            target_credential_id=pick(creds, junk=(None, "crd_none")),
            new_password=rng.choice([*passwords_, None]),
            **gens(c),
        )
    )(ctx()),
    "suspend_principal": lambda: a.suspend_principal(
        pick(pids, junk=("prn_none",)), when(), basis=rng.choice(["policy", "compromise", "other"])
    ),
    "request_password_reset": lambda: a.request_password_reset(
        rng.choice(mailboxes), when(), rng.choice(["ip1", "ip5"])
    ),
    "request_ordinary_reset": lambda: a.request_ordinary_reset(
        rng.choice(mailboxes), when(), "ip6"
    ),
    "complete_password_reset": lambda: a.complete_password_reset(
        pick(codes), rng.choice(passwords_), rng.choice(["r1", "r2"]), when()
    ),
    "reset_password_token": lambda: a.reset_password_token(
        pick(codes), rng.choice(passwords_), rng.choice(["r1", "r2"]), when()
    ),
    "recover_compromise": lambda: a.recover_compromise(
        pick(pids, junk=("prn_none",)),
        rng.choice(["enrolled_recovery_code", "enrolled_second_factor", "existing_mailbox"]),
        rng.choice(["rc-good", "sf-good", "bad", ""]),
        when(),
        "ip7",
    ),
    "request_email_change": lambda: a.request_email_change(
        ctx(), rng.choice([*mailboxes, "new@example.invalid"]), when(), "ip8"
    ),
    "complete_email_change": lambda: a.complete_email_change(
        pick(codes), rng.choice(["e1", "e2"]), when()
    ),
    "authorize": lambda: a.authorize(
        ctx(),
        rng.choice(
            ["getUsage", "getCase", "cancelSubscription", "createReference", "listCredentials"]
        ),
        ReleaseRequest(
            rng.choice(["tnt_x"] + [c.tenant_id for c in contexts[-3:]]),
            ordinary_entitlement=rng.random() < 0.8,
            current_policy=rng.choice(["allowed", "denied"]),
            lineage_complete=True,
            retention_allowed=True,
        ),
        when(),
    ),
    "current_authority": lambda: a.current_authority(ctx()),
    "records": lambda: (
        a.principal_record(pick(pids, junk=("x",))),
        a.verified_mailbox(pick(pids, junk=("x",))),
        a.recovery_request(pick(reqs, junk=("x",))),
        a.tenant_generation(pick([c.tenant_id for c in contexts], junk=("x",))),
    ),
    "corrupt": None,
}


def verify():
    code = pick(codes)
    pw = rng.choice(passwords_[:2] + passwords_ + [None])
    result = a.verify_mailbox(code, pw, rng.choice(["rk1", "rk2"]), when())
    mailbox = a.verified_mailbox(result["principal_id"])
    if mailbox and pw:
        known.append((mailbox, pw))
    return result


session_pw = {}


def login():
    mailbox, pw = (
        rng.choice(known)
        if known and rng.random() < 0.8
        else (rng.choice(mailboxes), rng.choice(passwords_))
    )
    grant = a.login(mailbox, pw, when(), f"ip{rng.randrange(40)}")
    session_pw[grant.secret] = pw
    return grant


def reauth():
    secret = pick(sessions)
    pw = session_pw.get(secret) if rng.random() < 0.8 else rng.choice(passwords_)
    grant = a.reauthenticate(secret, pw or "x", when(), f"ip{rng.randrange(40)}")
    session_pw[grant.secret] = pw
    contexts.append(a.authenticate_session(grant.secret, clock[0]))
    return grant


def corrupt():
    """Fault injection on the restricted rows (same private names in both versions)."""
    kind = rng.choice(["del_challenge_field", "principal_gen", "by_mailbox", "evidence"])
    if kind == "del_challenge_field" and a._challenges:
        ch = a._challenges[sorted(a._challenges)[rng.randrange(len(a._challenges))]]
        name = rng.choice(
            ["created_at", "expires_at", "public_request_id", "committed_generation", "proof_ref"]
        )
        if name in vars(ch):
            delattr(ch, name)
        return f"del {name}"
    if kind == "principal_gen" and a._principals:
        p = a._principals[sorted(a._principals)[rng.randrange(len(a._principals))]]
        p.security_generation += 1
        return "gen+1"
    if kind == "by_mailbox" and a._by_mailbox:
        m = sorted(a._by_mailbox)[rng.randrange(len(a._by_mailbox))]
        del a._by_mailbox[m]
        return f"unindex {m}"
    if kind == "evidence" and a._mailbox_evidence:
        ev = a._mailbox_evidence[
            sorted(a._mailbox_evidence)[rng.randrange(len(a._mailbox_evidence))]
        ]
        ev.pop("method", None)
        return "evidence"
    return "noop"


def run(op, fn):
    try:
        result = fn()
        remember(result)
        trace.append([op, "ok", norm(result)])
        return result
    except SafeFailure as exc:
        trace.append([op, "refused", exc.code, exc.status])
    except Exception as exc:
        trace.append([op, type(exc).__name__, str(exc)])
    return None


def journey(j):
    """A scripted owner journey through every flow, with seeded good/bad variations."""
    t = T0 + timedelta(hours=j)
    mb, pw, pw2 = (
        f"journey{j}@example.invalid",
        f"journey password number {j:04}",
        f"second journey password {j:04}",
    )
    bad = lambda: rng.random() < 0.25
    d = run("j.begin_signup", lambda: a.begin_signup(mb, t, f"jip{j}"))
    if d is None:
        return
    if bad():
        run("j.verify_bad", lambda: a.verify_mailbox("A" * 43, pw, "rk", t))
    if rng.random() < 0.5:
        ids = run("j.verify", lambda: a.verify_mailbox(d.code, pw, "rk", t))
        run("j.verify_replay", lambda: a.verify_mailbox(d.code, pw, "rk", t + timedelta(seconds=5)))
    else:
        run("j.verify_token", lambda: a.verify_mailbox_token(d.code, "rk", t))
        ids = run("j.verify_after_token", lambda: a.verify_mailbox(d.code, pw, "rk", t))
        r = run("j.reset_req", lambda: a.request_ordinary_reset(mb, t, f"jip{j}"))
        if r and r[1]:
            run("j.reset_token", lambda: a.reset_password_token(r[1].code, pw, "rs", t))
    if not ids:
        return
    s1 = run("j.login", lambda: a.login(mb, pw if not bad() else pw2, t, f"jip{j}"))
    s1 = s1 or run("j.login2", lambda: a.login(mb, pw, t, f"jip{j}"))
    if not s1:
        return
    plain = run("j.auth", lambda: a.authenticate_session(s1.secret, t))
    if bad() and plain:
        run("j.issue_plain", lambda: a.issue_api_key(plain, frozenset({"data.read"}), t))
    s2 = run(
        "j.reauth", lambda: a.reauthenticate(s1.secret, pw, t + timedelta(seconds=1), f"jip{j}")
    )
    if not s2:
        return
    c = run("j.auth_reauth", lambda: a.authenticate_session(s2.secret, t + timedelta(seconds=2)))
    if not c:
        return
    now = t + timedelta(seconds=3)
    scopes = frozenset(rng.sample(sorted(API_KEY_SCOPES), rng.randint(1, 3)))
    k = run("j.issue", lambda: a.issue_api_key(c, scopes, now))
    run("j.list", lambda: a.list_credentials(c, now))
    if k:
        kc = run("j.auth_key", lambda: a.authenticate_api_key(k.secret, now))
        if kc:
            run(
                "j.authorize_key",
                lambda: a.authorize(
                    kc,
                    rng.choice(["getUsage", "getCase", "cancelSubscription"]),
                    ReleaseRequest(
                        kc.tenant_id,
                        ordinary_entitlement=True,
                        current_policy="allowed",
                        lineage_complete=True,
                        retention_allowed=True,
                    ),
                    now,
                ),
            )
        k2 = run(
            "j.rotate",
            lambda: a.rotate_api_key(c, k.metadata["credential_id"], rng.choice([0, 3600]), now),
        )
        if k2 and rng.random() < 0.5:
            run(
                "j.revoke_key",
                lambda: a.apply_account_action(
                    c,
                    "revoke_key",
                    expected_auth_generation=a.tenant_generation(c.tenant_id),
                    expected_principal_generation=a.principal_record(c.principal_id)[
                        "security_generation"
                    ],
                    idempotency_key="rv",
                    now=now,
                    target_credential_id=k2.metadata["credential_id"],
                ),
            )
    c = run("j.auth_again", lambda: a.authenticate_session(s2.secret, now)) or c
    run(
        "j.authorize",
        lambda: a.authorize(
            c,
            rng.choice(["getUsage", "cancelSubscription", "createReference"]),
            ReleaseRequest(
                c.tenant_id,
                ordinary_entitlement=True,
                current_policy="allowed",
                lineage_complete=True,
                retention_allowed=True,
            ),
            now,
        ),
    )
    step = rng.choice(
        ["change_password", "email", "reset", "recover", "suspend", "close", "erasure", "stale"]
    )
    gens = lambda ctx: dict(
        expected_auth_generation=ctx.auth_generation,
        expected_principal_generation=ctx.principal_generation,
    )
    if step == "change_password":
        run(
            "j.change_password",
            lambda: a.apply_account_action(
                c, "change_password", idempotency_key="cp", now=now, new_password=pw2, **gens(c)
            ),
        )
        run(
            "j.change_password_replay",
            lambda: a.apply_account_action(
                c, "change_password", idempotency_key="cp", now=now, new_password=pw2, **gens(c)
            ),
        )
        run("j.login_new", lambda: a.login(mb, pw2, now, f"jip{j}"))
    elif step == "email":
        e = run(
            "j.email_req",
            lambda: a.request_email_change(c, f"new{j}@example.invalid", now, f"jip{j}"),
        )
        if e:
            run("j.email_done", lambda: a.complete_email_change(e.code, "ec", now))
            run(
                "j.email_replay",
                lambda: a.complete_email_change(e.code, "ec", now + timedelta(days=2)),
            )
            run(
                "j.login_new_mailbox",
                lambda: a.login(f"new{j}@example.invalid", pw, now, f"jip{j}"),
            )
    elif step == "reset":
        r = run("j.reset", lambda: a.request_password_reset(mb, now, f"jip{j}"))
        if r:
            run("j.reset_done", lambda: a.complete_password_reset(r.code, pw2, "rr", now))
            run(
                "j.reset_replay_token",
                lambda: a.reset_password_token(r.code, pw2, "rr", now + timedelta(days=1)),
            )
            run("j.old_session", lambda: a.authenticate_session(s2.secret, now))
    elif step == "recover":
        run(
            "j.suspend_compromise",
            lambda: a.suspend_principal(ids["principal_id"], now, basis="compromise"),
        )
        run(
            "j.recover",
            lambda: a.recover_compromise(
                ids["principal_id"],
                "enrolled_recovery_code",
                rng.choice(["rc-good", "bad"]),
                now,
                f"jip{j}",
            ),
        )
        run("j.login_after", lambda: a.login(mb, pw, now, f"jip{j}"))
    elif step == "stale":
        run(
            "j.stale",
            lambda: a.apply_account_action(
                c,
                "suspend",
                idempotency_key="st",
                now=now,
                expected_auth_generation=c.auth_generation + 1,
                expected_principal_generation=c.principal_generation,
            ),
        )
    else:
        action = {"suspend": "suspend", "close": "close", "erasure": "request_erasure"}[step]
        run(
            "j." + action,
            lambda: a.apply_account_action(c, action, idempotency_key="ac", now=now, **gens(c)),
        )
        run("j.after_" + action, lambda: a.authenticate_session(s2.secret, now))
    run(
        "j.records",
        lambda: (
            a.principal_record(ids["principal_id"]),
            a.membership_record(ids["membership_id"]),
            a.tenant_generation(ids["tenant_id"]),
            a.verified_mailbox(ids["principal_id"]),
        ),
    )


trace = []
for j in range(60):
    journey(j)

names = sorted(OPS)
weights = [
    0.2
    if n in ("corrupt", "suspend_principal", "logout")
    else 0.5
    if n
    in (
        "records",
        "recover_compromise",
        "request_password_reset",
        "request_ordinary_reset",
        "begin_signup",
        "request_signup",
    )
    else (
        3
        if n
        in ("begin_signup", "verify_mailbox", "login", "reauthenticate", "authenticate_session")
        else 1.5
        if n
        in (
            "issue_api_key",
            "apply_account_action",
            "request_email_change",
            "complete_email_change",
            "complete_password_reset",
            "reset_password_token",
            "verify_mailbox_token",
        )
        else 1
    )
    for n in names
]
for _i in range(steps):
    op = rng.choices(names, weights)[0]
    try:
        result = corrupt() if op == "corrupt" else OPS[op]()
        remember(result)
        entry = [op, "ok", norm(result)]
    except SafeFailure as exc:
        entry = [op, "refused", exc.code, exc.status]
    except Exception as exc:
        entry = [op, type(exc).__name__, str(exc)]
    trace.append(entry)
state = {
    name: norm(getattr(a, name))
    for name in sorted(vars(a))
    if name.startswith("_") and name not in ("_key", "_lock", "_proof_verifier")
}
state["rate"] = {
    n: {k: norm(list(v)) for k, v in getattr(a, n)._hits.items()}
    for n in ("_login_account", "_login_ip", "_send_account", "_send_ip")
}
with open(out, "w") as handle:
    json.dump({"engine": engine.__file__, "trace": trace, "state": state}, handle, sort_keys=True)
from collections import Counter

print(engine.__file__, len(trace), Counter(e[1] for e in trace))
