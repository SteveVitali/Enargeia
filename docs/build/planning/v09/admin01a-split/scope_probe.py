"""Measure the two historical exploratory partitions against current inputs."""

import json
import math
import subprocess
from pathlib import Path

import current_inputs as cur
import inputs
import measure as base
import registry_inputs as reg

HERE = Path(__file__).parent
V09 = inputs.V09
PACK = inputs.PACKET
(PARENT,) = Path("docs/tickets").glob("115_ADMIN01A__*.md")
SKILLS = base.SKILLS
OWNER = inputs.read(inputs.OVERLAY)["proposed_owner_by_id"]
ID = {"REQ-P2-ADMIN-0004"}
REG = {k for k in OWNER if OWNER[k] == "ADMIN01A1"} - ID - {"REQ-P2-ADMIN-0021"}


def item(group, label, content, times=1):
    return base.size(group, label, content, times)


def common(ids, reviewer):
    rows = [
        base.full("current", p)
        for p in [
            "AGENTS.md",
            V09 / "SETUP.md",
            V09 / "worker-context.md",
            V09 / "build-authorization-2026-11-16.md",
            "docs/tickets/DEFERRALS.md",
        ]
    ]
    sk = ["self-review/SKILL.md", "self-review/checklists/general.md"]
    if not reviewer:
        sk.insert(0, "implement-spec/SKILL.md")
    rows.extend(base.full("skill", SKILLS / s) for s in sk)
    rows.extend(
        [
            item(
                "current", "current manifest headings and own/dependency/REQ IDs", cur.manifest(ids)
            ),
            item(
                "current",
                "current ledger, selected rulings, return + supersession and last three",
                cur.ledger(),
            ),
        ]
    )
    rows.extend(
        item("authority", name, body)
        for name, body in zip((cur.ACTIVE, cur.PROTOCOL), cur.authority(), strict=True)
    )
    return rows


def prose_subset(names):
    text = (PACK / "prose.md").read_text()
    chunks = text.split("<!-- exact ")[1:]
    out = []
    for name in names:
        block = cur.one((b for b in chunks if f"selector={name} -->" in b), name)
        out.append("<!-- exact " + block)
    return "".join(out)


def hard_inputs(scope, reviewer):
    if scope == "identity":
        ids = ID
        title = "Identity mount"
        prose_names = [
            "## 2. Architecture and technology choice",
            "## HTML bootstrap and browser behavior",
        ]
    else:
        ids = REG
        title = "Versioned registry"
        prose_names = [
            "## 1. Decision and boundaries",
            "### 17.7 Acceptance and implementation ordering",
        ]
    rows = common(OWNER, reviewer)
    rows += [
        base.full("authority", PARENT),
        item(
            "probe",
            title,
            cur.select(HERE / "partition-probes.md", ("", title)),
            1 if reviewer else 2,
        ),
        item("companion", "original prose named sections", prose_subset(prose_names)),
    ]
    rows += [
        item(
            "companion",
            d + " exact selected source roots",
            inputs.encoded(inputs.requirements_for_ids(ids, d)) + "\n",
        )
        for d in ("requirements.json", "requirements-owner.json")
    ]
    if scope == "identity":
        packet = inputs.read(PACK / "normative.json")
        rows.append(
            item(
                "companion",
                "normative root 1; Problem stable status & safe field shape",
                inputs.encoded(packet["roots"][1]) + "\n",
            )
        )
        rows.extend(item("ports", k, v) for k, v in cur.identity_inputs().items())
    else:
        rows.append(base.full("companion", PACK / "normative.json"))
        rows.append(
            item(
                "companion",
                "generic uninterpreted-data projection; full semantic/exception input",
                reg.raw(reg.semantic_registration()) + "\n",
            )
        )
        if reviewer:
            rows.append(
                base.full("independent equivalence oracle review", HERE / "registry_inputs.py")
            )
    return rows


def budget(rows, scope, reviewer):
    charged = sum(row["charged"] for row in rows)
    reread = math.ceil(0.10 * sum(r["charged"] for r in rows if r["group"] == "companion"))
    if reviewer:
        reserves = {
            "unexposed harness, coordinator brief & tools": 12000,
            "measured-at-dispatch new diff, tests, ADR": 6500 if scope == "identity" else 5000,
            "independent executable adverse probes + current run outputs": 6500
            if scope == "identity"
            else 5500,
            "current memory, environment, source delta & packet reread": 1600 + reread,
            "analysis, findings, report and handback": 3800,
        }
    else:
        reserves = {
            "unexposed harness, coordinator brief & tools": 12000,
            "implementation + reasoning": 5500 if scope == "identity" else 4500,
            "new tests, mounted execution, output + debugging": 6100
            if scope == "identity"
            else 4800,
            "diff/self-review, clause-gap pass & repairs": 5500 if scope == "identity" else 4300,
            "two independent handbacks, audit recheck and local fixes": 3600
            if scope == "identity"
            else 3200,
            "PR, CI, tree/history, ADR & append-only closeout": 3300,
            "current delta, applicable checklist/ports/closeout inputs": 2000,
            "estimated signer-current frontend or Django mount reads": 0
            if scope == "identity"
            else 2200,
            "projected final contract growth (twice), contributing source clauses": 2600,
            "companion reread": reread,
        }
    raw = charged + sum(reserves.values())
    return {
        "items": rows,
        "input": charged,
        "reserves": reserves,
        "reserve_sum": sum(reserves.values()),
        "margin8": math.ceil(raw * 0.08),
        "total": raw + math.ceil(raw * 0.08),
    }


def split_inputs(scope, reviewer):
    identity = scope == "binder"
    ids = ID if identity else {"REQ-P2-ADMIN-0002", "REQ-P2-EPI-0001"}
    rows = common(OWNER, reviewer)
    title = "Session binder only" if identity else "Pure source projection only"
    rows.extend(
        [
            base.full("authority", PARENT),
            item(
                "probe",
                title,
                cur.select(HERE / "partition-probes.md", ("", title)),
                1 if reviewer else 2,
            ),
        ]
    )
    for d in ("requirements.json", "requirements-owner.json"):
        rows.append(
            item(
                "companion",
                d + " exact " + str(sorted(ids)),
                inputs.encoded(inputs.requirements_for_ids(ids, d)) + "\n",
            )
        )
    if identity:
        rows.append(
            item(
                "companion",
                "HTML bootstrap + architecture",
                prose_subset(
                    [
                        "## 2. Architecture and technology choice",
                        "## HTML bootstrap and browser behavior",
                    ]
                ),
            )
        )
        d = cur.identity_inputs()
        # Adjacent unchanged transport is exercised in full by the existing suite. Read exact
        # classifiers, maintained settings, dispatcher and resolved integration tests being wired.
        browser = "engine/foundation/fund03/browser.py"
        code = cur.symbols(
            browser, "RequestClass Route RouteTable settings_problems BrowserSecurityMiddleware"
        )
        import ast

        text = Path(browser).read_text()
        module = ast.parse(text)
        (settings,) = [
            n
            for n in module.body
            if isinstance(n, ast.AnnAssign)
            and getattr(n.target, "id", None) == "DJANGO_SECURITY_SETTINGS"
        ]
        code += ast.get_source_segment(text, settings)
        d["browser transport (entire middleware and settings)"] = code
        d["identity.py mounted methods"] = cur.symbols(
            "engine/foundation/fund03/identity.py",
            "Grant IdentityAuthority.login IdentityAuthority.reauthenticate "
            "IdentityAuthority.logout IdentityAuthority.authenticate_session "
            "IdentityAuthority.authorize IdentityAuthority.current_authority",
        )
        d["test_identity authentication/reauth/recovery/realm"] = cur.symbols(
            "tests/engine/foundation/fund03/test_identity.py",
            "test_reauthentication_rotates_the_session_and_logout_revokes "
            "test_secrets_from_another_realm_never_authenticate",
        )
        for k, v in d.items():
            rows.append(item("ports", k + " (binder variant)", v))
    else:
        rows.append(
            item(
                "companion",
                "original decision and acceptance ordering",
                prose_subset(
                    [
                        "## 1. Decision and boundaries",
                        "### 17.7 Acceptance and implementation ordering",
                    ]
                ),
            )
        )
        packet = reg.semantic_registration()
        del packet["bootstrap"]  # generic GET generator and operative reader have a separate owner
        rows.append(
            item(
                "companion",
                "all non-client exceptional semantics (generic source projection)",
                reg.raw(packet),
            )
        )
        rows.append(base.full("companion", PACK / "normative.json"))
        if reviewer:
            rows.append(
                base.full("independent equivalence oracle review", HERE / "registry_inputs.py")
            )
    return rows


def smaller(scope, reviewer):
    rows = split_inputs(scope, reviewer)
    charged = sum(r["charged"] for r in rows)
    reread = math.ceil(0.10 * sum(r["charged"] for r in rows if r["group"] == "companion"))
    # Separate later forms / authorization projection reduces each estimate; do not
    # budget for implementing those later features inside the smaller first PR.
    if reviewer:
        reserves = {
            "current harness/brief/tools": 12000,
            "diff/tests/ADR": 4000,
            "fresh independent negative probes/findings": 4500,
            "recheck/report": 2200,
            "changed applicable sources": 1000,
            "companion reread": reread,
        }
    else:
        reserves = {
            "current harness/brief/tools": 12000,
            "implementation/reasoning": 3600 if scope == "binder" else 3000,
            "test authoring, removal controls, execution/debug": 4300
            if scope == "binder"
            else 3700,
            "self-review/repairs/gap pass": 3500 if scope == "binder" else 3200,
            "independent reviewer and second-audit handbacks/recheck": 2900,
            "PR/CI/ADR/closure": 2800,
            "current delta and final-ticket growth twice": 1800,
            "applicable contribution clauses (replace with exact dispatch text)": 1200,
            "companion reread": reread,
        }
    raw = charged + sum(reserves.values())
    return {
        "items": rows,
        "input": charged,
        "reserves": reserves,
        "reserve_sum": sum(reserves.values()),
        "margin8": math.ceil(raw * 0.08),
        "total": raw + math.ceil(raw * 0.08),
    }


def evaluate():
    return {
        s: {
            r: budget(hard_inputs(s, r == "reviewer"), s, r == "reviewer")
            for r in ("author", "reviewer")
        }
        for s in ("identity", "registry")
    } | {
        s: {r: smaller(s, r == "reviewer") for r in ("author", "reviewer")}
        for s in ("binder", "pure_registry")
    }


if __name__ == "__main__":
    results = evaluate()
    print(
        json.dumps(
            {
                "at": subprocess.check_output(["date", "-u", "+%FT%TZ"], text=True).strip(),
                "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "thresholds": [89600, 115200, 128000, 153600],
                "estimate_only": True,
                "trials": results,
            },
            indent=2,
        )
    )
