"""Strict current heading, ID and Python symbol selection. Invoke from the checkout root."""

import ast
import re
from pathlib import Path

GATES = (14, 22, 35, 38, 39, 40, 41, 42, 43)
DEPENDENCIES = (
    "FUND01.2",
    "FUND02.1",
    "FUND02",
    "FUND03",
    "FUND04",
    "AMEND01",
    "DATA00F1",
    "ADMIN01A",
    "ADMIN01A1",
    "ADMIN01A2",
)
MANIFEST = Path("docs/tickets/00_MANIFEST.md")
LEDGER = Path("docs/build/LEDGER.md")
ACTIVE = Path("docs/planning/ACTIVE_WORK.md")
PROTOCOL = Path("docs/planning/EXECUTION_PROTOCOL.md")
GLOBAL = (
    "How to build",
    "Human prerequisites",
    "Milestone gates",
    "Phase gates & ownership notes",
    "Cross-cutting invariants",
    "Operating rules",
    "Out of scope",
    "Spec amendments applied",
    "Decomposition decisions",
    "Plan extensions",
)
AUTHORITY = (
    "Current state and next action",
    "Bounded recovery and reliance",
    "Admitted design artifacts and temporary environments",
    "Remaining source claims and dependencies",
    "Exact holds, pending decisions and retention",
    "Retained source evidence at reliance",
    "Additional exact source stops and completed access state",
)


def one(matches, label):
    matches = list(matches)
    if len(matches) != 1:
        raise ValueError(f"{label}: expected one match, found {len(matches)}")
    return matches[0]


def sections(text):
    found = list(re.finditer(r"^## (.+)$", text, re.M))
    if len({m[1] for m in found}) != len(found):
        raise ValueError("duplicate section")
    return {
        "": text[: found[0].start()],
        **{
            m[1]: text[m.start() : found[i + 1].start() if i + 1 < len(found) else None]
            for i, m in enumerate(found)
        },
    }


def select(path, names):
    parts = sections(path.read_text())
    return "".join(parts[k] for k in names)


def manifest(ids, dependencies=DEPENDENCIES):
    parts = sections(MANIFEST.read_text())
    intro = "".join(
        line for line in parts[""].splitlines(True) if not line.startswith("companions: ")
    )
    chain = parts["The chain"].splitlines(True)
    reqs = parts["Requirement-ID → ticket index"].splitlines(True)
    return (
        intro
        + "".join(parts[k] for k in GLOBAL)
        + "".join(
            one((line for line in chain if re.search(rf"_{re.escape(dep)}" + r"__", line)), dep)
            for dep in dependencies
        )
        + "".join(one((line for line in reqs if line.startswith("- " + k + " → ")), k) for k in ids)
    )


def ledger(gates=GATES):
    parts = sections(LEDGER.read_text())
    rulings = parts["GATE DECISIONS"].splitlines(True)
    if any(int(i) > max(gates) for line in rulings for i in re.findall(r"\| B(\d+) \|", line)):
        raise ValueError("new decision since selection: classify relevant gates before measurement")
    decisions = "".join(
        one((line for line in rulings if f"| B{gate} |" in line), gate) for gate in gates
    )
    rtn = parts["RETURN PASS"]
    if "resolved by B41" not in rtn or "ADMIN01A" not in rtn:
        raise ValueError("refresh return-pass row and its resolution")
    phase = [s for name, s in parts.items() if name.startswith("PHASE LOG — Round ")]
    events = [
        m[0]
        for block in phase
        for m in re.finditer(r"(?ms)^- \d{4}-\d{2}-\d{2} .*?(?=^- \d{4}-\d{2}-\d{2} |\Z)", block)
    ]
    if len(events) < 3:
        raise ValueError("missing current phase entries")
    return (
        parts[""]
        + parts["CURRENT STATE"]
        + parts["OPEN FINDINGS"]
        + decisions
        + rtn
        + "".join(events[-3:])
    )


def authority():
    active_headings = list(sections(ACTIVE.read_text()))
    known_last = "2026-11-12T21:48:34Z — authorized phase2 research/design operationalization"
    if active_headings[-1] != known_last:
        raise ValueError(
            "new ACTIVE_WORK authority: classify and include amendment before measurement"
        )
    protocol = sections(PROTOCOL.read_text())
    boundary = "Boundaries surviving every recovery"
    # Include all later same-document amendments to the protocol boundaries.
    return (
        select(ACTIVE, ("", *AUTHORITY)),
        protocol["2. Assess a source/use once; execute the supported envelope"]
        + "".join(list(protocol.values())[list(protocol).index(boundary) :]),
    )


def symbols(path, names):
    text = Path(path).read_text()
    lines = text.splitlines(True)
    top = ast.parse(text)

    def match(body, name):
        return one(
            (node for node in body if getattr(node, "name", None) == name), f"{path}::{name}"
        )

    selected = []
    for name in names.split():
        node = top
        for part in name.split("."):
            node = match(node.body, part)
        start = min([node.lineno] + [a.lineno for a in node.decorator_list])
        selected.append("".join(lines[start - 1 : node.end_lineno]))
    return "".join(selected)


def account_ports():
    root = "engine/foundation/fund03/"
    tests = "tests/engine/foundation/fund03/"
    methods = [
        "__init__",
        "verified_mailbox",
        "_reserve_attempt",
        "_release_attempt",
        "_challenge",
        "_cancel_challenges",
        "_sends_exceeded",
        "_effect_key",
        "_redeemable",
        "_consume",
        "_advance",
        "_revoke_everything",
        "_sole_membership",
        "_new_session",
        "_recovery_record",
        "principal_record",
        "membership_record",
        "tenant_generation",
    ]
    names = [
        "_Principal",
        "_Challenge",
        "_Tenant",
        "_Membership",
        "RateWindow",
        "_hash",
        *("IdentityAuthority." + name for name in methods),
    ]
    return {
        "FUND03 current challenge, effect, authority and generation mechanisms": symbols(
            root + "identity.py", " ".join(names)
        ),
        "FUND03 maintained password policy and absent-verifier authentication": Path(
            root + "passwords.py"
        ).read_text(),
        "FUND03 no-preclaim, race, garbage, replay, throttling and policy regressions": symbols(
            tests + "test_identity.py",
            "test_signup_cannot_be_pre_claimed_or_squatted "
            "test_concurrent_verification_creates_exactly_one_tenant "
            "test_verification_code_expires_and_is_purpose_bound "
            "test_replay_needs_the_same_code_and_request_key "
            "test_login_failures_are_uniform_and_throttled_without_permanent_lock "
            "test_recovery_sends_are_bounded_with_identical_responses "
            "test_garbage_codes_never_reach_the_password_hasher "
            "test_production_password_hasher_and_policy "
            "test_compromise_recovery_never_accepts_mailbox_only_proof",
        ),
        "FUND03 original independent review Major 2": one(
            (
                line
                for line in Path("docs/build/runs/FUND03.md").read_text().splitlines(True)
                if line.startswith("    2. A signup could be pre-claimed")
            ),
            "FUND03 major 2",
        ),
    }


def identity_inputs():
    root = "engine/foundation/fund03/"
    tests = "tests/engine/foundation/fund03/"
    identity = " ".join(
        "IdentityAuthority." + x
        for x in [
            "begin_signup",
            "verify_mailbox",
            "login",
            "reauthenticate",
            "logout",
            "authenticate_session",
            "request_password_reset",
            "complete_password_reset",
            "neutral_link",
            "authorize",
            "current_authority",
        ]
    )
    return {
        **account_ports(),
        "identity.py mounted methods": symbols(root + "identity.py", "Delivery Grant " + identity),
        "browser transport (entire middleware and settings)": Path(root + "browser.py").read_text(),
        "FUND03 fixture mount and identity bootstrap": Path(tests + "conftest.py").read_text(),
        "test_browser mounted positive/adverse cases": symbols(
            tests + "test_browser.py",
            "client bootstrap "
            "test_route_table_refuses_mutating_safe_methods_and_class_mismatch "
            "test_unsafe_json_and_form_post_need_csrf_and_same_origin "
            "test_login_rotates_session_and_old_tokens_fail "
            "test_session_cookie_and_settings_are_exact "
            "test_csrf_meta_token_is_html_escaped_and_not_in_url",
        ),
        "test_identity authentication/reauth/recovery/realm": symbols(
            tests + "test_identity.py",
            "refused test_signup_is_generic_and_verification_is_single_use "
            "test_pending_principal_has_no_session_or_tenant "
            "test_reauthentication_rotates_the_session_and_logout_revokes "
            "test_password_reset_is_single_use_concurrent_safe_and_never_logs_in "
            "test_reset_rejects_expired_wrong_user_and_superseded_codes "
            "test_secrets_from_another_realm_never_authenticate",
        ),
        "test_authorization refused/current/tenant": symbols(
            tests + "test_authorization.py",
            "test_default_witness_denies_every_check_until_ops01 "
            "test_other_tenant_and_absent_object_are_the_same_not_found "
            "test_revocation_takes_effect_at_the_gate_not_at_expiry "
            "test_stale_generation_context_is_reset_not_widened",
        ),
        "amend01 database precondition": symbols(
            "engine/foundation/amend01/installer.py", "require_amended_installation"
        ),
        "ADR-008 effective decision/consequences": select(
            next(Path("docs/adr").glob("ADR-008-*")), ("Decision", "Consequences")
        ),
    }
