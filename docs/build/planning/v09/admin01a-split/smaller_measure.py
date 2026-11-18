"""Offline per-role budget for all seven actual contracts from the repo root; stdout only."""

import hashlib
import json
import math
import subprocess
from functools import lru_cache

import current_inputs as cur
import measure as m
import scope_probe
import smaller_inputs as s

BASELINE = "2df36d5f376e3cb5484a9e70d3acbaf97b58564b"
# Prospective port/test/ADR reads respectively, inferred from named existing analogues.
# Cash, runtime and actually metered usage are outside these input-token estimates.
PREDECESSOR = {
    1: {},
    2: {"A1 binder/view contract, mounted fixtures and rotation ADR": (2800, 2000, 700)},
    3: {},
    4: {
        "A1 shell template, fixed routes and auth tests/ADR": (2700, 1700, 650),
        "A3 structural catalog port, unavailable semantics, examples and ADR": (1200, 600, 400),
    },
    5: {
        "A1 routes, CSRF and authentication fixtures/ADR": (1600, 1000, 450),
        "A4 frontend entry/toolchain, browser harness and facilities ADR": (2600, 1800, 600),
    },
    6: {
        "A1 fixed authenticated production/test mounts and authorization cases/ADR": (
            2500,
            1800,
            550,
        ),
        "A3 catalog, exact identity and join oracle tests/ADR": (2900, 2200, 800),
        "A4 shell mounts and browser case helpers/ADR": (1500, 1000, 450),
        "A5 generated adapter, data lifetime and mounted test port/ADR": (2000, 1400, 550),
    },
    7: {
        "A1 binder/session and default forbidden transport cases/ADR": (1400, 1150, 400),
        "A2 identity forms and keyboard/error flow cases/ADR": (1300, 850, 400),
        "A3 identity/availability/metadata reader and regression examples/ADR": (1200, 650, 350),
        "A4 shared tokens, shell mounts and browser test infrastructure/ADR": (2600, 1800, 600),
        "A5 client/scheduler/current realm interfaces and timing tests/ADR": (2400, 1700, 550),
        "A6 disclosure guard/projection, mounted positive/negative seam tests/ADR": (
            2700,
            2000,
            700,
        ),
    },
}
# Distinct estimates by actual deliverables in ticket order, not a shared truncated target.
# Author: implementation, tests/execution, self-review/repair, review handbacks, closeout.
AUTHOR = (
    (6500, 7200, 5200, 4100, 3800),
    (5200, 6500, 4700, 3500, 3500),
    (6000, 7200, 5400, 4000, 3700),
    (9000, 11200, 7100, 5000, 4800),
    (6500, 7900, 5300, 4000, 3800),
    (7800, 9600, 6800, 5000, 4200),
    (11200, 13300, 8500, 5500, 4900),
)
# Reviewer: incoming changed production, changed tests, decision/closeout diff, independent
# adverse probes/analysis, recheck/report. Each fresh second auditor/rechecker sizes separately.
REVIEW = (
    (3500, 4400, 1500, 7200, 3300),
    (3000, 3700, 1300, 6200, 3000),
    (3600, 4800, 1500, 7800, 3800),
    (4800, 6200, 2000, 9800, 4200),
    (3900, 4500, 1500, 7800, 3500),
    (5000, 6000, 1750, 9800, 4100),
    (7200, 7700, 2100, 11300, 4750),
)


def clock():
    return subprocess.check_output(["date", "-u", "+%FT%TZ"], text=True).strip()


def dynamic_authority():
    for path in (cur.ACTIVE, cur.PROTOCOL):
        baseline = subprocess.check_output(["git", "show", f"{BASELINE}:{path}"])
        if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(baseline).digest():
            raise ValueError(
                f"Classify all changed authority in {path} and include the applicable current delta"
            )


@lru_cache(None)
def specific(n):
    rows = []
    for group, document in (("companion", s.portfolio(n)), ("existing ports/test/ADR", s.ports(n))):
        for path, content in document.items():
            # Charge the actual printed headings and terminal newline as read by the worker.
            rows.append(m.size(group, path, f"## {path}\n{content}\n"))
    return rows


def role(n, review):
    names = list(dict.fromkeys(s.ids(n, True) + s.ids(n, False)))
    # Prospective rows do not yet exist in the current manifest. Their final exact
    # wording/order must be present and measured at activation.
    rows = scope_probe.common(names, review)
    rows.extend(
        [
            m.full("full parent with dated corrections", s.PARENT),
            m.full("complete candidate", s.contract(n), 1 if review else 2),
            m.full("common contract", s.SMALL / "shared.md"),
        ]
    )
    rows.extend(specific(n))
    # A consuming worker reads the actual preceding port/test/ADR, itemized below.
    # The whole predecessor planning contract is unnecessary. Its Load and boundary
    # sections keep the transferred interface and remaining duties explicit.
    for index in sorted(set(s.PRIOR[n - 1])):
        path = s.contract(index)
        body = cur.select(path, ("Goal", "Out of scope"))
        rows.append(
            m.size("predecessor scope/ownership clauses", str(path) + " Goal + Out of scope", body)
        )
    # Don't count unrelated predecessor product code merely because its PR is the stack base.
    # Its current run and CI evidence are still mandatory to recover.
    reserves = {
        "unverified runtime instructions, dispatch brief, tools and harness": 12000,
        "current run/CI, debt/AGENTS/manifest deltas and derived language/checklist inputs": 2800,
        "new current chain/index rows, source authority amendments and acceptance decisions": 1000,
    }
    if n == 1:
        reserves["fixed account proof bindings and sole step-up form regressions"] = (
            1400 if review else 2200
        )
    if n == 2:
        reserves["token-only commit, independent reset proof, signed form intents and replay"] = (
            4200 if review else 6500
        )
        reserves["changed A1 binding, regression and decision reads"] = 1100
    if n == 7:
        reserves["changed A2 account form, tests and ADR at landing"] = 1500
    for label, (code, tests, adr) in PREDECESSOR[n].items():
        for suffix, count in (("code/port", code), ("tests", tests), ("ADR", adr)):
            reserves[label + " — " + suffix] = count
    if review:
        labels = (
            "actual incoming implementation diff",
            "actual incoming tests and controls",
            "actual decision and durable closeout diff",
            "independent original-first adverse probes/analysis",
            "actual recheck, boundary evidence and report/handback",
        )
        reserves.update(zip(labels, REVIEW[n - 1], strict=True))
    else:
        labels = (
            "implementation and reasoning",
            "test authoring, removal controls, execution logs and debug",
            "self-review, complete gap pass and repairs",
            "independent first and second audit handbacks, fixes and final recheck",
            "ADR/PR/CI/validator, tree/history and durable closeout",
        )
        reserves.update(zip(labels, AUTHOR[n - 1], strict=True))
    # Full ticket reread is explicit above. Re-read the highest-impact complete source units,
    # rather than assuming every single normative source will be re-read end-to-end.
    focus = {
        1: "original prose selection",
        2: "original prose selection",
        3: "immutable source projection semantics",
        4: "H6 exact sections",
        5: "typed bootstrap and seven schemas",
        6: "complete reader rules and stage associations",
        7: "H6 exact sections",
    }[n]
    key = next(r for r in rows if r["source"] == focus)
    reread = math.ceil(
        0.1
        * sum(r["charged"] for r in rows if r["group"] in ("companion", "existing ports/test/ADR"))
    )
    reserves["revisit complete designated source: " + focus] = key["charged"]
    reserves["other port/source rereads (10% measured port/companion pool)"] = reread
    budget = sum(r["charged"] for r in rows) + sum(reserves.values())
    margin = (budget * 8 + 99) // 100
    return {
        "items": rows,
        "measured_input": sum(r["charged"] for r in rows),
        "allowances": reserves,
        "allowance_sum": sum(reserves.values()),
        "margin8": margin,
        "total": budget + margin,
    }


if __name__ == "__main__":
    dynamic_authority()
    results = {
        t: {key: role(n, review) for key, review in (("author", False), ("reviewer", True))}
        for n, t in enumerate(s.TICKETS, 1)
    }
    print(
        json.dumps(
            {
                "at": clock(),
                "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "policy": {
                    "window": 256000,
                    "target": 89600,
                    "screen": 115200,
                    "half": 128000,
                    "outer": 153600,
                },
                "method": "tiktoken 0.12.0 max(cl100k_base,o200k_base) per item; "
                "projected allowances; ceiling-rounded 8% uncertainty",
                "actual_harness_window_and_usage_verified": False,
                "executable": False,
                "roles": results,
            },
            indent=2,
        )
    )
