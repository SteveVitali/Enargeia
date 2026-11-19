"""Validate this proposed insert and the actual phase bodies. Never execute product code."""

import argparse
import ast
import json
import re
import shlex
from pathlib import Path

import measure as x
from measure import m


def require(test, why):
    if not test:
        raise ValueError(why)


def reject(label, fn):
    try:
        fn()
    except ValueError as err:
        require(str(err) == label, f"wrong refusal: {err}")
    else:
        raise ValueError("invalid copy accepted: " + label)


def contract_check(contract, adoption):
    declared = re.findall(r"^\d+\. \*\*[^\n]+?\(R6-0(\d)\)", contract, re.M)
    require(sorted(declared) == list("123456"), "six distinct substantive criteria")
    for title in (
        "Goal",
        "Load",
        "In scope",
        "Tests to write and run",
        "Acceptance criteria",
        "Out of scope",
        "Requirement IDs",
        "Cross-cutting invariants",
        "Operating clauses",
    ):
        require("\n## " + title in contract, "ticket section " + title)
    run = re.search(r"\*\*Run:\*\* `implement-spec spec=docs/tickets/([^\s`]+)`", contract)[1]
    require(re.fullmatch(r"115d_REPAIR01D__[a-z0-9-]+\.md", run), "actual identity/run line")
    chain = m.c.sections(Path(m.MANIFEST).read_text())["The chain"]
    rows = re.findall(r"^\| (\d+[a-z]?) \| `([^\s`]+)`", chain, re.M)
    ids = [name.split("_", 1)[1].split("__")[0] for _, name in rows]
    pos = ids.index("ADMIN01A1") + 1
    require(
        ids[pos : pos + 3] == ["CODEORG01", "ADMIN01A2", "ADMIN01B"],
        "predecessor and successors",
    )
    require(
        "REPAIR01D" not in ids
        and "115d" not in dict(rows)
        and not list(Path("docs/tickets").glob("115d_*")),
        "unused insert",
    )
    deps = re.search(r"\*\*Depends on:\*\* (.+)", contract)[1].split(", ")
    require(
        set(deps) <= set(ids[:pos]) and "ADMIN01A1" in deps,
        "all dependencies precede insert",
    )
    overlay = m.ns["i"].read(m.SPLIT / "requirement-owner-overlay.json")
    for key, owner in overlay["proposed_owner_by_id"].items():
        require(
            "- " + key + " → " + owner in Path(m.MANIFEST).read_text(),
            "unchanged parent ownership",
        )
    owners = json.loads((m.V09 / "operation-owners.json").read_bytes())
    require(len(owners) == 478 and "REPAIR01D" not in owners.values(), "handler ownership")
    index = Path("docs/build/BUILD_INDEX.md").read_text()
    require(
        len(re.findall(r"^\| 115a \| ADMIN01A1 \|", index, re.M)) == 1,
        "single parent index",
    )
    require(
        len(re.findall(r"^- [^ ]+ — ADMIN01A1 done —", Path(m.LEDGER).read_text(), re.M)) == 1,
        "single parent done",
    )
    commands = re.findall(r"^   (python3 [^\n]+)$", adoption, re.M)
    args = [shlex.split(v) for v in commands]
    require(
        [v[1:9] for v in args]
        == [
            [
                str(m.PR_RULE / "scripts/ticket-pr.py"),
                action,
                "--repo",
                "SteveVitali/Enargeia",
                "--ticket",
                "REPAIR01D",
                "--head",
                "$branch",
            ]
            for action in ("check", "create")
        ],
        "guarded PR creation",
    )
    require(
        args[1][9:]
        == [
            "--base",
            "$base",
            "--contract",
            "$tracked_contract",
            "--title",
            "$title",
            "--body-file",
            "$body_file",
        ],
        "tracked contract and correct target",
    )
    require("gh pr create" not in adoption + contract, "guarded PR creation")
    require(
        "from the verified local chainTip HEAD" in adoption
        and "use the actual default branch as PR target" in adoption,
        "distinct local fork and PR target",
    )
    require(
        "nextTicket=CODEORG01 **and** nonempty blockedOn=REVIEW ADMIN01A1" in adoption,
        "atomic parent hold",
    )
    require(
        "exactly one own done and BUILD_INDEX row" in adoption,
        "single provisional landing",
    )


def complete_bytes(path, names):
    raw = Path(path).read_bytes()
    lines = raw.splitlines(True)
    result = []
    for node in ast.parse(raw).body:
        name = getattr(node, "name", None)
        if isinstance(node, ast.Assign):
            name = getattr(node.targets[0], "id", None)
        if name in names:
            lo = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            result.append(b"".join(lines[lo - 1 : node.end_lineno]))
    require(len(result) == len(names), "resolved source definitions")
    return result


def phase_check(role, row, lookup):
    # Test the actual delivered content. A neutral-looking filename confers no exemption.
    all_stages = {s: [lookup[k] for k in keys] for s, keys in row["stages"].items()}
    early = all_stages["before"]

    def present(body, part):
        return any(body in b for b in part)

    for path, start, end in (
        ("docs/2_canonical_design_spec_v0.9.1.md", "### 16.4 ", "### 16.5 "),
        (
            "docs/design/engine-phase2/10_admin_api.md",
            "## 3. Shared HTTP",
            "## 4. Permission",
        ),
        (
            "docs/design/engine-phase2/10_admin_api.md",
            "## 4. Permission",
            "## 5. Information",
        ),
    ):
        text = Path(path).read_bytes()
        lo = text.index(start.encode())
        hi = text.find(end.encode(), lo)
        if hi < 0:
            hi = (
                re.search(rb"^#{1,3} ", text[text.index(b"\n", lo) + 1 :], re.M).start()
                + text.index(b"\n", lo)
                + 1
            )
        require(
            present(text[lo:hi].strip(), early),
            "complete canonical and E201 status bodies",
        )
    for source, names in [
        (m.A, ("SafeFailure", "_refuse")),
        (
            m.X,
            (
                "SHARED_VALUE",
                "time_limit",
                "test_a_shared_container_value_is_refused_quickly",
            ),
        ),
        (
            m.Y,
            (
                "SHARED_ROW",
                "INVALID_LEAF",
                "IR",
                "_chain",
                "_entry",
                "test_a_deep_invalid_ir_chain_completes_quickly",
            ),
        ),
    ]:
        for b in complete_bytes(source, names):
            require(present(b, early), "complete caller and timed-test closure")
    require(present(Path(m.VALIDATOR).read_bytes(), early), "complete validator")
    require(
        present(Path(m.TESTS + "child_output.py").read_bytes(), early),
        "readiness and output helper",
    )
    for duty in (
        "No stacking on red".lower(),
        "Keep the ticket PR draft",
        "create only through its",
        "Minimum of actual F2 source plan",
        "minimum of 5 GB",
        "Future final suites still must pass.",
        "author/prior-review claims remain withheld",
        "Restore at least5,000,000,000",
        "Root accepts typed503",
        "CAP.1→CAP.2→CAP.3",
        "scope/policy ownership",
    ):
        require(
            any(duty.lower().encode() in value.lower() for value in early),
            "current normative duties before judgment",
        )
    for source in m.groups["consumer-routes"]:
        require(present(m.body[source], early), "all live consumer routing")
    if role == "blind-A1":
        # Read the original delegated interface and pin requirements at their source.
        # Concrete compatibility is observable in code/config; the author's accounts
        # of how those requirements were met belong to reconciliation.
        for path in (
            "AGENTS.md",
            str(m.ns["ticket"]("115")),
            str(m.ns["ticket"]("115a")),
            ".node-version",
            "frontend/package.json",
            "Makefile",
            m.B + "reader.py",
            m.F + "client.ts",
            m.F + "index.tsx",
        ):
            require(
                present(Path(path).read_bytes(), early),
                "original blind authority and interfaces",
            )
        for snippet in (
            b"A locked process singleton owns one FUND03 IdentityAuthority",
            b"The separate make test-pg-teardown proof captures the actual anonymous mount",
            b"The filtered reader records every distinct included operation",
            b"Login uses bounded dummy verification for an ineligible account",
            b"Ordinary mailbox verification and password reset share one purpose-bound lookup",
            b"A replacement during a stalled diagnostic cancels its reader.",
        ):
            require(
                any(snippet in m.body[p] for p in x.A1_ADRS),
                "screening source identity",
            )
            require(not present(snippet, early), "A1 author account before freeze")
        for name in (m.X, m.Y, "frontend/package-lock.json"):
            require(present(Path(name).read_bytes(), early), "whole original-to-final scope")
        for key in (m.CONTRACT, m.ADOPT, m.P4, str(m.R6 / "original-findings.md")):
            require(not present(m.body[key], early), "delayed rationale")
        require(
            not any(b"REPAIR01D" in b or b"R6-01" in b for b in early),
            "blind original first",
        )
    if role in (
        "blind-A1",
        "independent",
        "recheck",
        "whole-repair",
        "planning-recheck",
    ):
        for raw, (governing, rest) in x.split.items():
            if role == "blind-A1" and raw in x.A1_ADRS:
                require(present(m.body[raw], all_stages["after"]), "complete reconciliation")
                continue
            require(present(m.body[governing], early), "current governing clauses")
            require(present(m.body[rest], all_stages["after"]), "complete reconciliation")
        for path in m.groups["postadr"]:
            ctx = (
                m.c.sections(Path(path).read_text())["Context"].split("\n\n", 1)[1].strip().encode()
            )
            require(not present(ctx, early), "delayed rationale")
        require(not present(m.body[m.LED], early), "delayed rationale")
    if role == "planning-recheck":
        require(
            present(m.body[m.P4], early) and all(present(m.body[k], early) for k in x.contracts),
            "affected planning recheck",
        )
        require(
            not present(Path(m.HERE / "HANDOFF.md").read_bytes(), early),
            "delayed rationale",
        )
    for key in x.evidence:
        # Planning recheck receives the R6 original findings and observations as distinct
        # ranges; the following accepted repairs and exposure record are reconciled later.
        if role == "planning-recheck" and key == str(m.R6 / "original-findings.md"):
            require(
                present(m.body[key].split(b"## Six assigned repairs")[0], early),
                "R6 observations",
            )
        else:
            require(present(m.body[key], early + all_stages["after"]), "R6 observations")


def verify_directory(role, phase, directory, release=None, approved=None):
    require(release is not None, "verification requires actual release")
    row = x.release_plan(role, release)
    keys, names = x.approved_phase(role, phase, row, approved or m.HERE / "fit.json")
    want = {"inputs.txt"} | {f"{i:03d}.txt" for i in range(1, len(keys) + 1)}
    require({p.name for p in directory.iterdir()} == want, "unexpected delivery file")
    require((directory / "inputs.txt").read_bytes() == names, "phase listing")
    for i, key in enumerate(keys, 1):
        require(
            (directory / f"{i:03d}.txt").read_bytes() == m.body[key],
            "delivered body differs",
        )


def run():
    contract = Path(m.CONTRACT).read_text()
    adoption = Path(m.ADOPT).read_text()
    contract_check(contract, adoption)
    reject(
        "six distinct substantive criteria",
        lambda: contract_check(contract.replace("(R6-02)", "(R6-01)"), adoption),
    )
    reject(
        "guarded PR creation",
        lambda: contract_check(
            contract, adoption.replace("ticket-pr.py create", "ticket-pr.py check")
        ),
    )
    reject(
        "atomic parent hold",
        lambda: contract_check(contract, adoption.replace("nonempty blockedOn=", "blockedOn=")),
    )
    rows = {role: x.plan(role) for role in x.ROLES}
    for role, row in rows.items():
        phase_check(role, row, m.body)
        subtotal = row["packing"] + sum(row["work"].values())
        for phase, keys in row["stages"].items():
            require(
                row["measured"][phase] == sum(x.cost(m.body[k]) for k in keys),
                "measured phase",
            )
            subtotal += row["measured"][phase]
            for key, (owner, start, length) in row["aliases"][phase].items():
                require(
                    owner in keys and m.body[owner][start : start + length] == m.body[key],
                    "same-phase containment",
                )
        require(row["total"] == subtotal + (subtotal * 8 + 99) // 100, "full-run margin")
        require(row["total"] < 700000 and not row["dispatch_admitted"], "conditional fit")
    copy = m.body.copy()
    k = next(iter(m.groups["status"]))
    copy[k] = copy[k][:10]
    reject(
        "complete canonical and E201 status bodies",
        lambda: phase_check("independent", rows["independent"], copy),
    )
    copy = m.body.copy()
    source = next(iter(m.groups["postadr"]))
    victim = rows["independent"]["stages"]["before"][0]
    copy[victim] += b"\n" + m.c.sections(Path(source).read_text())["Context"].encode()
    reject(
        "delayed rationale",
        lambda: phase_check("independent", rows["independent"], copy),
    )
    for p in (
        m.T + "test_mount.py",
        m.T + "test_owner_eligibility.py",
        m.U + "test_identity.py",
    ):
        expanded = x.plan("author", [p])
        require(
            p in expanded["stages"]["repeat"] and expanded["total"] > rows["author"]["total"],
            "full conditional reread",
        )
    for path in (m.X, m.Y, m.VALIDATOR):
        if path == m.VALIDATOR:
            require(
                m.git("show", m.ORIGIN + ":" + path) == Path(path).read_bytes(),
                "validator conservation",
            )
        else:
            prior = m.git("show", m.ORIGIN + ":" + path)
            for b in complete_bytes(
                path,
                ("SHARED_VALUE",) if path == m.X else ("SHARED_ROW", "INVALID_LEAF"),
            ):
                require(b in prior, "original test program conservation")
    # Only the legacy byte/custody checks apply to this corrected contract.
    import runpy

    original = runpy.run_path(str(m.OLD / "check_plan.py"))
    original["check_bookkeeping"]()
    original["check_custody"]()
    print(
        "PASS: one insert and guarded close, all role/phase closures and arithmetic, independent content screening, conditional rereads, source/custody conservation and five invalid plan/packet copies. Product checks unrun."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path)
    parser.add_argument("--approved-receipts", type=Path)
    parser.add_argument("--delivery", nargs=3, metavar=("ROLE", "PHASE", "DIRECTORY"))
    args = parser.parse_args()
    if args.delivery:
        verify_directory(
            args.delivery[0],
            args.delivery[1],
            Path(args.delivery[2]),
            args.release,
            args.approved_receipts,
        )
    else:
        run()
