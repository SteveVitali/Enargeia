"""Price documentary role inputs on the current checkout. Never imports engine or executes tests.

Run at repo root with cached tiktoken, Python -B. JSON to stdout; no repository writes.
Use --role to emit the single role's receipts. --short prints totals only.
This snapshot prices existing bytes and explicit future allowances. It cannot admit a future head.
"""

import argparse
import ast
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import tiktoken

HERE = Path(__file__).resolve().parent.relative_to(Path.cwd())
V09 = HERE.parent
SPLIT = V09 / "admin01a-split"
R6 = Path("docs/build/reports/reviews/ADMIN01A1-r6")
R5 = Path("docs/build/reports/repairs/ADMIN01A1-r5-preflight")
SKILLS = Path("/Users/stevenvitali/agent-skills/skills")
INSTALL = "e981ec57d487a2c41d416672483b5a4df15b1233"
ORIGIN = "97cb4401"
PRODUCT = "28c5fdad1b9e39c798ced8efe8aa692602dc7166"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SPLIT))
import inputs as i
import current_inputs as c
import registry_inputs as r
import smaller_inputs as s

encoders = [tiktoken.get_encoding(n) for n in ("cl100k_base", "o200k_base")]
inventory = {}
groups = {}


def git(*args):
    return subprocess.check_output(["git", *map(str, args)])


def add(group, label, body):
    if not isinstance(body, bytes):
        body = (body if isinstance(body, str) else r.raw(body)).encode()
    counts = [len(enc.encode(body.decode(), disallowed_special=())) for enc in encoders]
    row = dict(
        bytes=len(body),
        sha256=hashlib.sha256(body).hexdigest(),
        cl100k=counts[0],
        o200k=counts[1],
        charge=max(counts),
    )
    if label in inventory and inventory[label] != row:
        raise ValueError("conflicting views of " + label)
    inventory[label] = row
    groups.setdefault(group, []).append(label)


def file(group, path):
    path = Path(path)
    add(group, str(path), path.read_bytes())


def files(group, paths):
    for path in sorted(set(map(Path, paths))):
        file(group, path)


def paths(group, directory, pattern):
    found = sorted(Path(directory).glob(pattern))
    if not found:
        raise ValueError(f"no files for {directory}/{pattern}")
    files(group, found)


def ticket(prefix):
    (p,) = Path("docs/tickets").glob(prefix + "_*.md")
    return p


def view(group, name, value):
    add(group, "view: " + name, value)


def names(group, *short):
    for stem in short:
        paths(group, R6 / "reviewer-probes", stem + ".*.txt")
        file(group, R6 / (stem + ".log"))


assert git("-C", SKILLS, "rev-parse", "HEAD").decode().strip() == INSTALL
head = git("rev-parse", "HEAD").decode().strip()
# Exact selectors for the plan snapshot. At release reclassify every new source and diff.
files(
    "recovery",
    [
        "AGENTS.md",
        V09 / "SETUP.md",
        V09 / "build-authorization-2026-11-16.md",
        V09 / "worker-context.md",
        ticket("115"),
        ticket("115a"),
    ],
)
for label, value in zip(
    (
        "ACTIVE_WORK original current selections",
        "EXECUTION_PROTOCOL current source/use and boundaries",
    ),
    c.authority(),
    strict=True,
):
    view("recovery", label, value)
file("debt", "docs/tickets/DEFERRALS.md")
if Path("docs/build/BACKLOG.csv").is_file():
    file("recovery", "docs/build/BACKLOG.csv")
view(
    "recovery",
    "DEVIN_HANDOFF outstanding pre-dispatch duties",
    (V09 / "DEVIN_HANDOFF.md")
    .read_text()
    .split("### Resume changes", 1)[1]
    .split("### Measured context", 1)[0],
)
owners = i.owner_ids("A1") | i.owner_ids("A2") | {"REQ-SEC-0001", "REQ-SEC-0002"}
parts = c.sections(c.MANIFEST.read_text())
chain = [line for line in parts["The chain"].splitlines(True) if line.startswith("| ")]
wanted = [
    line
    for line in chain
    if any("_" + n + "__" in line for n in c.DEPENDENCIES)
    or line.split("|")[1].strip().rstrip("abcde").isdigit()
    and 113 <= int(line.split("|")[1].strip().rstrip("abcde")) <= 124
]
view(
    "recovery",
    "manifest intro + global sections + chain 113..124a/deps + literal owner rows",
    parts[""]
    + "".join(parts[k] for k in c.GLOBAL)
    + "".join(wanted)
    + "".join(
        l
        for l in parts["Requirement-ID → ticket index"].splitlines(True)
        if any(l.startswith("- " + k + " →") for k in owners)
    ),
)
lp = c.sections(c.LEDGER.read_text())
# These current claims are for authors and POST-freeze reconciliation. Never print to blind roles.
view(
    "livedoc",
    "LEDGER CURRENT STATE, findings, relevant rulings, RETURN PASS, last three entries",
    lp[""]
    + lp["CURRENT STATE"]
    + lp["OPEN FINDINGS"]
    + "".join(
        l
        for l in lp["GATE DECISIONS"].splitlines(True)
        if any(
            f"| B{k} |" in l for k in (22, 24, 26, 34, 35, 38, 41, 42, 43, 44, 45, 46)
        )
    )
    + lp["RETURN PASS"]
    + "\n- ".join(lp["PHASE LOG — Round 1"].rsplit("\n- ", 3)[-3:]),
)
view(
    "livedoc",
    "BUILD_INDEX header + exact A1 landing and annotations",
    "".join(
        l
        for l in Path("docs/build/BUILD_INDEX.md").read_text().splitlines(True)
        if l.startswith("| seq") or l.startswith("| 115") or l.startswith("2026-")
    ),
)
files(
    "source",
    [
        i.PACKET / "normative.json",
        i.PACKET / "prose.md",
        SPLIT / "reference-variants.md",
        SPLIT / "account-flow.md",
        SPLIT / "requirement-owner-overlay.json",
        SPLIT / "coverage.md",
        SPLIT / "inputs.py",
        SPLIT / "registry_inputs.py",
        SPLIT / "smaller_inputs.py",
        SPLIT / "current_inputs.py",
        SPLIT / "check_accounts.py",
        SPLIT / "check_envelopes.py",
    ],
)
for doc in ("requirements.json", "requirements-owner.json"):
    view("source", f"inputs.requirements(A1,{doc})", i.requirements("A1", doc))
view("source", "inputs.contribution_clauses(A1)", i.contribution_clauses("A1"))
for k, v in s.account_clauses().items():
    view("account", k, v)
view(
    "account",
    "smaller_inputs.account_shapes(ACCOUNT_OPS)",
    s.account_shapes(s.ACCOUNT_OPS),
)
for src, prefix, keys in [
    (
        "docs/research/J1_artifacts/P01_contract.json",
        "design_schema",
        ["MailboxVerification"],
    ),
    (
        "docs/research/J1_artifacts/P01_contract.json",
        "effective_security_schema",
        ["RecoveryRequest", "AccountAction"],
    ),
    (
        "docs/design/G3_artifacts/P01_contract.json",
        "design_schema",
        ["RecoveryRequest", "AccountAction"],
    ),
]:
    doc = json.loads(Path(src).read_bytes())
    for key in keys:
        view(
            "account", src + "#/" + prefix + "/$defs/" + key, doc[prefix]["$defs"][key]
        )
src = "docs/design/G3_artifacts/P01_contract.json"
view(
    "account",
    src + "#/proposed_limits",
    json.loads(Path(src).read_bytes())["proposed_limits"],
)
sem = r.semantic_registration()
for k, v in sem.items():
    view(
        "readrules"
        if k in ("http_source_associations_and_interpreted_rules", "bootstrap")
        else "projector",
        "registry_inputs.semantic_registration()[" + k + "]",
        v,
    )
for path, headings in [
    (
        r.DESIGN / "10_admin_api.md",
        (
            "4. Permission and current-state model",
            "17. Grouped review correction: actual editable and inspectable domains",
        ),
    ),
    (
        r.DESIGN / "E201-corrections.md",
        (
            "R3 — capability discovery equality",
            "R4 — exact permission and independence closure",
        ),
    ),
]:
    view(
        "readrules", str(path) + " :: " + " / ".join(headings), c.select(path, headings)
    )
view("readrules", str(s.H6) + " §§2,4,5", c.select(s.H6, s.H6_HEADINGS))
for n in (8, 9, 14, 15, 28, 35, 36, 37, 38, 39, 40):
    paths("postadr" if n >= 35 else "adr", "docs/adr", f"ADR-{n:03}-*.md")
files(
    "tools",
    [
        SKILLS / "implement-spec/SKILL.md",
        SKILLS / "self-review/SKILL.md",
        SKILLS / "self-review/checklists/general.md",
        SKILLS / "build-memory/templates/ticket.md",
        "docs/adr/_TEMPLATE.md",
        "docs/adr/README.md",
    ],
)
files(
    "plan-tools",
    [SKILLS / "decompose-spec/SKILL.md", SKILLS / "build-memory/layout.md"],
)
files(
    "harness",
    [
        "Makefile",
        ".github/workflows/ci.yml",
        ".python-version",
        ".node-version",
        "pyproject.toml",
        "frontend/package.json",
        "frontend/playwright.config.ts",
        "tests/conftest.py",
        "tests/test_harness_config.py",
        "tests/test_pg_teardown.py",
        "tests/harness/anonymous_volume.py",
        "tools/generate_workbench_wire.py",
        "tests/engine/data/data00f0/child_output.py",
    ],
)
timing = "tests/engine/data/data00f0/test_repair01c_second_audit.py"
view(
    "harness",
    timing + " :: test_a_deep_invalid_ir_chain_completes_quickly",
    c.symbols(timing, "test_a_deep_invalid_ir_chain_completes_quickly"),
)
# Only the owning account ticket reads the whole identity implementation and its full
# verification suite. The consumer reads the actual public session/current-authority
# port and the complete transitive eligibility, session validation and context builders.
identity_dir = Path("engine/foundation/fund03")
identity_tests = Path("tests/engine/foundation/fund03")
files(
    "ports",
    [
        identity_dir / p
        for p in (
            "__init__.py",
            "context.py",
            "authorization.py",
            "browser.py",
            "catalog.py",
            "opaque.py",
        )
    ],
)
files(
    "ports",
    [
        identity_tests / p
        for p in ("conftest.py", "test_authorization.py", "test_browser.py")
    ],
)
files(
    "identity",
    [
        identity_dir / "identity.py",
        identity_dir / "passwords.py",
        *[
            identity_tests / p
            for p in (
                "test_identity.py",
                "test_account_effects.py",
                "test_generation_transitions.py",
                "test_mailbox_evidence.py",
            )
        ],
    ],
)
# Local self-calls are followed from AST in the current checkout without importing product code.
# Dynamic, new external, or persistent-store dependencies require separate classification at release.
identity_path = identity_dir / "identity.py"
identity_ast = ast.parse(identity_path.read_text())
owner = next(
    n
    for n in identity_ast.body
    if isinstance(n, ast.ClassDef) and n.name == "IdentityAuthority"
)
methods = {n.name: n for n in owner.body if isinstance(n, ast.FunctionDef)}
pending = ["current_authority", "authenticate_session", "verified_mailbox"]
seen = set()
while pending:
    name = pending.pop()
    if name in seen:
        continue
    seen.add(name)
    for call in ast.walk(methods[name]):
        if (
            isinstance(call, ast.Attribute)
            and isinstance(call.value, ast.Name)
            and call.value.id == "self"
            and call.attr in methods
        ):
            pending.append(call.attr)
view(
    "D-public",
    str(identity_path) + " :: full current/authentication call closure",
    c.symbols(
        identity_path,
        " ".join(
            [
                "_utc",
                "_Principal",
                "_Tenant",
                "_Membership",
                "_Credential",
                "_Challenge",
                *["IdentityAuthority." + n for n in sorted(seen)],
            ]
        ),
    ),
)
for p in sorted(Path("engine/admin/admin01a1").glob("*.py")):
    file("reader" if p.name in ("reader.py", "catalog.py") else "mount-code", p)
paths("mount-code", "engine/admin/admin01a1/templates", "*.html")
tests_dir = Path("tests/engine/admin/admin01a1")
files(
    "mount-tests",
    [tests_dir / p for p in ("conftest.py", "browser_fixture.py", "test_mount.py")],
)
files("D-tests", [tests_dir / "test_owner_eligibility.py"])
files("reader", [tests_dir / "test_reader.py", tests_dir / "test_catalog.py"])
paths("client", "frontend/src", "*.*")
paths("client", "frontend/tests", "*.ts")
view(
    "ports",
    "AMEND01 complete public installation precondition",
    c.symbols("engine/foundation/amend01/installer.py", "require_amended_installation"),
)
view(
    "ports",
    "FUND04 actual policy and release ports",
    c.symbols(
        "engine/foundation/fund04/evaluate.py",
        "PolicySource UseRequest gate release_policy",
    ),
)
view(
    "ports",
    "FUND03 original independent review Major 2",
    c.account_ports()["FUND03 original independent review Major 2"],
)
files(
    "r6",
    [
        R6 / n
        for n in [
            "original-findings.md",
            "review.md",
            "coverage.md",
            "coordinator.md",
            "coordinator-custody.json",
            "reconciliation.md",
            "verification-summary.json",
        ]
    ],
)
names(
    "diags-D",
    "pending-preflight",
    "owner-boundaries",
    "session-preparation",
    "invalid-proof-shape",
    "fixed-reset-plan",
)
names(
    "diags-E",
    "owner-boundaries",
    "late-scope",
    "transport-disposal",
    "diagnostic-lifetime",
)
files(
    "oracle",
    [
        R6 / "reviewer-probes" / (n + ".py.txt")
        for n in (
            "reused-retained-source-compare",
            "reused-projection-substitutions",
            "reused-retained-source-negative-controls",
            "reused-retained-test_source_negatives_r3",
            "full-pg",
            "reused-retained-child-proof",
            "reused-toolchain",
            "provenance",
            "reused-ADMIN01A1-repair4-inventory-check",
        )
    ],
)
# Compare the exact older prefixes without exposing them to the role. Only the latest
# reconciled author claim suffix is a substantive input, and only post-freeze for reviewers.
for name in ("runs", "pr"):
    path = f"docs/build/{name}/ADMIN01A1.md"
    before = git("show", "4fa511c3:" + path)
    after = git("show", PRODUCT + ":" + path)
    assert after.startswith(before)
    view(
        "custody",
        f"{path} at {PRODUCT}, bytes [{len(before)},{len(after)})",
        after[len(before) :],
    )
file("custody", R5 / "pre-edit-custody.json")
hosted = json.loads((R6 / "pr30-body.json").read_bytes())["body"].encode()
archived = git("show", PRODUCT + ":docs/build/pr/ADMIN01A1.md")
prefix_custody = json.loads((R5 / "pre-edit-custody.json").read_bytes())
offset = prefix_custody["archived_pr_body_start"]
length = prefix_custody["archived_pr_match"]
assert archived[offset : offset + length] == hosted[:length]
assert len(hosted[length:]) == prefix_custody["hosted_close_suffix"]
view(
    "custody", "PR30 hosted suffix after exact archived PR body match", hosted[length:]
)
view(
    "harness",
    "F034 original timer and complete current assertion helpers",
    c.symbols("tests/engine/data/data00f0/test_e1_repairs.py", "time_limit")
    + c.symbols(timing, "_chain _entry"),
)
for n in ("candidate-115d.md", "candidate-115e.md", "verification.md", "adoption.md"):
    file("contract-" + n, HERE / n)
# For the whole blind audit show every NEW file as complete added bytes, including the
# lock and generator. For non-new files show actual patch, including removals, plus the
# full final file where an existing owner or harness is involved. Never show author logs.
diff_files = (
    git("diff", "--no-renames", "--name-status", ORIGIN, PRODUCT, "--", ":!docs")
    .decode()
    .splitlines()
)
for line in diff_files:
    status, path = line.split("\t", 1)
    if status == "A":
        # Already-read final files cost only once when they exactly equal the added blob.
        body = git("show", f"{PRODUCT}:{path}")
        label = path if Path(path).read_bytes() == body else f"{PRODUCT}:{path}"
        add("whole-diff", label, body)
    else:
        view(
            "whole-diff",
            f"git diff --full-index {ORIGIN} {PRODUCT} -- {path}",
            git(
                "diff",
                "--no-ext-diff",
                "--no-textconv",
                "--full-index",
                ORIGIN,
                PRODUCT,
                "--",
                path,
            ),
        )
        if status != "D":
            # In unchanged DATA00F0 test modules the full historical hunks (both sides)
            # plus every changed function are the actual F032 scope, not the whole
            # original validator ticket. The separate F034 timer is in group harness.
            if path.startswith("tests/engine/data/data00f0/"):
                before = git("show", f"{ORIGIN}:{path}").decode()
                after = git("show", f"{PRODUCT}:{path}").decode()
                old_nodes = {
                    n.name: ast.get_source_segment(before, n)
                    for n in ast.parse(before).body
                    if isinstance(n, (ast.ClassDef, ast.FunctionDef))
                }
                names_changed = [
                    n.name
                    for n in ast.parse(after).body
                    if isinstance(n, (ast.ClassDef, ast.FunctionDef))
                    and old_nodes.get(n.name) != ast.get_source_segment(after, n)
                ]
                if names_changed:
                    view(
                        "whole-diff",
                        path + " :: changed F032 functions",
                        c.symbols(path, " ".join(names_changed)),
                    )
            else:
                file("whole-diff", path)
file("whole-diff", "engine/data/data00f0/validator.py")
file("whole-diff", "frontend/package-lock.json")
# Phase 4 pricing reuses the *priced* mandatory planning set; replace the forward dispatch
# brief at release. Each metadata row is a receipt, never permission to skip a semantic read.
admission = V09 / "dispatch/ADMIN01A1-repair-split-author-admission.json"
original = json.loads(admission.read_bytes())
# Phase 4 uses the same substantive Phase 0 closure. Global recovery uses the exact
# current scoped sections rather than giving each reviewer the growing historical ledgers.
phase_views = {
    "requirements.json": i.requirements("A1", "requirements.json"),
    "requirements-owner.json": i.requirements("A1", "requirements-owner.json"),
    "contribution-A1": i.contribution_clauses("A1"),
    **{"account " + k: v for k, v in s.account_clauses().items()},
    "all seven account shapes": s.account_shapes(s.ACCOUNT_OPS),
    "http_source_associations_and_interpreted_rules": sem[
        "http_source_associations_and_interpreted_rules"
    ],
    "bootstrap": sem["bootstrap"],
}
for path, headings in [
    (
        r.DESIGN / "10_admin_api.md",
        (
            "4. Permission and current-state model",
            "17. Grouped review correction: actual editable and inspectable domains",
        ),
    ),
    (
        r.DESIGN / "E201-corrections.md",
        (
            "R3 — capability discovery equality",
            "R4 — exact permission and independence closure",
        ),
    ),
]:
    phase_views[str(path)] = c.select(path, headings)
for row in original["inputs"]:
    name = row["source"]
    if name in (
        str(c.LEDGER),
        str(c.MANIFEST),
        "docs/build/BUILD_INDEX.md",
        str(V09 / "DEVIN_HANDOFF.md"),
    ):
        continue  # Exact "recovery"/"livedoc" selections below.
    if name.startswith("scoped source view: "):
        label = name.removeprefix("scoped source view: ")
        if label.startswith("research-ledger section headings"):
            continue  # Actual §Q in planning-extra.
        data = phase_views[label]
        raw = (data if isinstance(data, str) else r.raw(data)).encode()
        assert hashlib.sha256(raw).hexdigest() == row["sha256"], name
        add("planning-set", name, raw)
    elif name.startswith("/tmp/"):
        # Root's own historic prompt is not a reviewer's brief. Both the baseline cost
        # and the replacement neutral brief are included under future delivery.
        continue
    else:
        file("planning-set", name)
files("measure", [HERE / "measure.py", HERE / "check_plan.py", HERE / "sizing.md"])
view(
    "neutral",
    "manifest current How to build, Human prerequisites, milestone/phase gates, invariants, operating rules and out of scope",
    "".join(
        parts[k]
        for k in c.GLOBAL
        if k
        not in ("Spec amendments applied", "Decomposition decisions", "Plan extensions")
    ),
)
view(
    "neutral",
    "pre-author startup restrictions from original baseline AGENTS (first 160 lines)",
    b"".join(git("show", ORIGIN + ":AGENTS.md").splitlines(True)[:160]),
)


# The current debt text is priced in full. Before the freeze release exact obligation columns;
# afterward release complete evidence-bearing rows with the same underlying byte receipts.
# Charge the pre-freeze copy as well whenever an obligation is delivered twice.
def debt_obligations():
    result = []
    for line in Path("docs/tickets/DEFERRALS.md").read_text().splitlines():
        if line.startswith("| D-"):
            cells = line.split(" | ")
            result.append(" | ".join(cells[:5]))
    return "\n".join(result)


view(
    "neutral",
    "current DEFERRALS id/item/why/unblocker/verification; screen embedded author claims",
    debt_obligations(),
)
for group in ("account", "ports", "readrules", "plan-tools"):
    for key in groups[group]:
        if key not in groups["planning-set"]:
            groups["planning-extra"] = groups.get("planning-extra", []) + [key]
view(
    "planning-extra",
    "research-ledger §Q",
    Path("docs/research-ledger.md")
    .read_text()
    .split("## Q. Operator decisions register", 1)[1]
    .split("\n## ", 1)[0],
)
roles = {}
D = "contract-candidate-115d.md"
E = "contract-candidate-115e.md"
V = "contract-verification.md"
A = "contract-adoption.md"
common = [
    "recovery",
    "debt",
    "livedoc",
    "source",
    "tools",
    "harness",
    "adr",
    "postadr",
    "ports",
    "mount-code",
    "mount-tests",
]


# Recheckers receive the original contract and final code first. The allocation includes
# the reconciliation inputs even when a coordinator delivers them only after findings freeze.
def role(name, group_names, repeat_groups, allowances):
    refs = sorted({k for g in group_names for k in groups[g]})
    repeated = sorted({k for g in repeat_groups for k in groups[g]})
    amount = sum(inventory[k]["charge"] for k in refs)
    reread = sum(inventory[k]["charge"] for k in repeated)
    # Budget displaying the role's own list of paths, identities, receipt and totals.
    # Bulk identity rows stay machine-verified; charge the actual visible path/selector
    # list (including repeated paths) and an explicit 1k for its human-facing header/totals.
    list_text = "\n".join(refs + repeated)
    packing = 1000 + max(
        len(e.encode(list_text, disallowed_special=())) for e in encoders
    )
    subtotal = amount + reread + packing + sum(allowances.values())
    margin = math.ceil(subtotal * 0.08)
    roles[name] = dict(
        first_reads=refs,
        mandatory_repeat=repeated,
        measured=amount,
        reread=reread,
        delivery_list=packing,
        allowances=allowances,
        margin8=margin,
        total=subtotal + margin,
        provisional=subtotal + margin < 700000,
        dispatch_admitted=False,
    )


for side, owned, diag, primary in (
    ("D", D, "diags-D", ["identity", "account", "D-tests"]),
    ("E", E, "diags-E", ["reader", "client", "D-public", "readrules", "projector"]),
):
    base = common + [owned, V, A, "r6", diag, "oracle", "custody"] + primary
    # Both ends of the normal interface join are included. Targeted contract re-read is
    # separate from whole changed-file/source rereads and from unforeseen new test bytes.
    repeats = (
        [owned, V, "account", "identity"]
        if side == "D"
        else [owned, V, "readrules", "reader", "client"]
    )
    for job in ("author", "independent", "repair", "recheck", "primitive-audit"):
        work = {
            "startup / tooling / visible paging loss": 105000,
            "new port, adopted contract and exact diff / prompt growth": 16000,
            "baseline and full final suites, real teardown, interactive / source checks": 22000,
            "focused assertions, single removals, debug and fixes": 20000,
            "implementation or independent original-first analysis": 20000,
            "changed/new tests and source reread above fixed repeated list": 18000,
            "new ADR, run, reviewer handback and reconciliation": 12000,
            "PR, both heads, validators, custody, root handoff": 10000,
        }
        if job != "author":
            work["actual authored patch, findings, corrections and final drift"] = 22000
        role(
            side + "-" + job,
            base + ([] if job in ("author", "repair") else ["neutral"]),
            repeats,
            work,
        )
# Original 97cb..final is covered in one fresh context. The already priced 97cb..28c5
# product diff is the historical input; the full future repair delta is an extra charge.
# An independent whole audit freezes findings before any handback. Integration owns
# comparison to six-finding author/reviewer rationale. No R6 archive is required to
# discover original product behavior. All product paths are still priced.
for path in ["AGENTS.md", "docs/tickets/DEFERRALS.md"]:
    add("blind-orient", ORIGIN + ":" + path, git("show", ORIGIN + ":" + path))
role(
    "A1-blind-whole",
    common
    + [
        "account",
        "identity",
        "reader",
        "client",
        "readrules",
        "projector",
        "whole-diff",
        "blind-orient",
        "neutral",
    ],
    [],
    {
        "startup / paging / tool growth": 105000,
        "full future D/E patches, new tests and interfaces": 34000,
        "independent original-first audit and safe controls": 32000,
        "full verification, interactive and source/teardown checks": 24000,
        "new role decisions, post-freeze reconciliation, AC walk and handoff": 19000,
    },
)
role(
    "integration",
    common
    + [
        D,
        E,
        V,
        A,
        "account",
        "readrules",
        "reader",
        "identity",
        "client",
        "r6",
        "D-tests",
        "diags-D",
        "diags-E",
        "custody",
        "oracle",
    ],
    [],
    {
        "startup / paging / tool growth": 105000,
        "complete new evidence, frozen findings, diffs and fresh ADRs": 45000,
        "cross-repair normal entry verification and full suite on integrated head": 30000,
        "parent gap matrix, exact-head CI, current obligations, corrections handback": 17000,
    },
)
for job in ["phase4", "planning-correction", "planning-recheck"]:
    role(
        job,
        [
            "planning-set",
            "planning-extra",
            "recovery",
            "livedoc",
            "tools",
            D,
            E,
            V,
            A,
            "measure",
        ],
        [],
        {
            "startup, paging and bookkeeping": 105000,
            "actual added input selections and handbacks": 18000,
            "independent remeasurement, plan challenge or revision": 25000,
            "final checks and custody": 12000,
        },
    )
# Route individual receipts BEFORE a role is dispatched. The whole directory and master
# JSON would reveal rationale. Prefix checks on current evidence are machine-only.
for name, row in roles.items():
    actual_reads = row["first_reads"]
    if (
        name.endswith(("independent", "recheck", "primitive-audit"))
        or name == "A1-blind-whole"
    ):
        sealed = set(
            groups["postadr"]
            + groups["livedoc"]
            + groups["debt"]
            + groups["custody"]
            + groups["r6"]
            + groups["diags-D"]
            + groups["diags-E"]
            + groups["oracle"]
        )
        sealed.update({"AGENTS.md", "docs/adr/README.md"})
        # The original-first reviewer sees current normative rules via a checked neutral
        # copy. Raw current manifest can contain review claims in subsequent amendments.
        sealed.update(k for k in actual_reads if k.startswith("view: manifest "))
        sealed.add(str(HERE / "adoption.md"))
        if name == "A1-blind-whole":
            sealed.add(str(SPLIT / "coverage.md"))
            sealed.update(
                k
                for k in actual_reads
                if k.startswith("view: git diff ") and k.endswith(" -- AGENTS.md")
            )
        row["after_freeze"] = [k for k in actual_reads if k in sealed]
    else:
        row["after_freeze"] = []
    row["before_freeze"] = [k for k in actual_reads if k not in row["after_freeze"]]
    # These inputs do not exist at the planning snapshot. Exact names, range, bytes,
    # per-phase delivery and repeated-read costs replace allowances at actual preflight.
    row["future_inputs"] = [
        "Root neutral dispatch, capacity telemetry, updated governing clauses, exact new tracked input/output manifest",
        "Actual predecessor tip/merge/branch evidence and F033 boundary + provider head + workflow headSha for open stack",
    ]
    if name[0] in ("D", "E") or name in ("A1-blind-whole", "integration"):
        row["future_inputs"] += [
            "Produced own test matrix, self-review, gap reread, command output, interactive controls, failure/fix output and final fresh CI/handback",
            "Current complete D-rows, dated amendments and original proof/source clauses; exact screened byte ranges of any current normative delta are mandatory before blind freeze",
        ]
    if name.startswith("E-"):
        row["future_inputs"] += [
            "D final ADR, complete landed public owner port and new helpers, relevant compatibility tests, D independent clearance; confirm their source bodies at actual D head"
        ]
    if name.endswith(("independent", "repair", "recheck", "primitive-audit")):
        row["future_inputs"] += [
            "Every changed product/test/config blob and exact patch from actual pre-ticket base to reviewed head, every newly changed caller/port",
            "Assigned latest independent original findings and actual probe text/results, earlier dated claim/CI custody and corrections",
            "After independent freeze: complete new ticket ADRs and current run/PR, all substantive new proof outputs, prior byte prefix hashes",
        ]
    if name in ("A1-blind-whole", "integration"):
        row["future_inputs"] += [
            "Full new D/E product/test/config delta from 28c5fdad through final; classify every drift from the 97cb4401 original diff",
            "All new intervening normative obligations and phase/CI/custody results; blind author rationale remains sealed until independent findings",
            "Integration reads both final ticket reports, each independent review/fix/recheck/second audit, blind A1 findings, actual scoped run/PR appends, latest ADRs and source/cross-repair verification",
        ]
    if name.startswith(("planning", "phase4")):
        row["future_inputs"] += [
            "Exact frozen candidate and neutral task, actual source/port discoveries, measured inputs/claims and affected corrections/recheck"
        ]
parser = argparse.ArgumentParser()
parser.add_argument("--short", action="store_true")
parser.add_argument("--role", choices=tuple(roles))
parser.add_argument(
    "--paths", choices=["before_freeze", "after_freeze", "mandatory_repeat"]
)
args = parser.parse_args()
if args.paths:
    if not args.role:
        parser.error("--paths requires --role")
    print("\\n".join(roles[args.role][args.paths]))
    raise SystemExit(0)
if args.short:
    out = {k: v["total"] for k, v in roles.items()}
elif args.role:
    row = roles[args.role]
    out = dict(
        role=args.role,
        profile=row,
        inputs={k: inventory[k] for k in row["first_reads"]},
    )
else:
    out = dict(
        revision=head,
        product=PRODUCT,
        original=ORIGIN,
        install=INSTALL,
        encodings=["cl100k_base", "o200k_base"],
        inventory=inventory,
        roles=roles,
        ceiling=700000,
    )
print(json.dumps(out, indent=2, ensure_ascii=False))
