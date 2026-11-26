"""Coordinator-only documentary selectors. Run from the repository root with Python -B."""

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.relative_to(Path.cwd())
V09 = HERE.parent
OLD = V09 / "admin01a1-repair-split"
SPLIT = V09 / "admin01a-split"
REVIEW = Path("docs/build/reports/reviews/ADMIN01A1-plan-r1")
R6 = REVIEW.with_name("ADMIN01A1-r6")
SKILLS = Path("/Users/stevenvitali/agent-skills/skills")
PR_RULE = Path("/Users/stevenvitali/.codex")
A = "engine/foundation/fund03/identity.py"
B = "engine/admin/admin01a1/"
U = "tests/engine/foundation/fund03/"
T = "tests/engine/admin/admin01a1/"
F = "frontend/src/"
FT = "frontend/tests/"
TESTS = "tests/engine/data/data00f0/"
X = TESTS + "test_e1_repairs.py"
Y = TESTS + "test_repair01c_second_audit.py"
VALIDATOR = "engine/data/data00f0/validator.py"
CONTRACT = str(HERE / "candidate-115d.md")
VERIFY = str(HERE / "verification.md")
ADOPT = str(HERE / "adoption.md")
ORIGIN = "97cb4401"
PRODUCT = "28c5fdad1b9e39c798ced8efe8aa692602dc7166"
DEBT = "docs/tickets/DEFERRALS.md"
LEDGER = "docs/build/LEDGER.md"
MANIFEST = "docs/tickets/00_MANIFEST.md"
P4 = str(REVIEW / "original-findings.md")
GATES = (
    1,
    3,
    14,
    21,
    22,
    23,
    24,
    26,
    32,
    33,
    34,
    35,
    36,
    37,
    38,
    39,
    40,
    41,
    42,
    43,
    44,
    45,
    46,
    47,
    48,
)
body = {}
groups = {}
provenance = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args])


def add(group, label, value):
    label = str(label)
    if not isinstance(value, bytes):
        value = (value if isinstance(value, str) else ns["r"].raw(value)).encode()
    if label in body and value != body[label]:
        raise ValueError("conflicting source " + label)
    body[label] = value
    groups.setdefault(group, set()).add(label)
    return label


def file(group, path):
    return add(group, path, Path(path).read_bytes())


def select(group, path, name, pieces):
    """Record byte ranges in the ORIGINAL source, preserving order and exact bytes."""
    raw = Path(path).read_bytes()
    spans = []
    for piece in pieces:
        if not piece:
            continue
        if isinstance(piece, (tuple, list)):
            start, end = piece
        else:
            piece = piece.encode() if isinstance(piece, str) else piece
            if raw.count(piece) != 1:
                raise ValueError(f"nonunique selection {path} {name}: {piece[:60]}")
            start = raw.index(piece)
            end = start + len(piece)
        spans.append([start, end])
    label = add(group, f"{path} [{name}]", b"\n".join(raw[a:z] for a, z in spans))
    provenance[label] = dict(path=str(path), source_sha256=sha(raw), byte_ranges=spans)
    return label


def symbols(group, path, names):
    raw = Path(path).read_bytes()
    lines = raw.splitlines(True)
    nodes = {}
    for n in ast.parse(raw).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            nodes[n.name] = n
        elif isinstance(n, ast.Assign):
            for target in n.targets:
                if isinstance(target, ast.Name):
                    nodes[target.id] = n
    chunks = []
    for name in names.split():
        n = nodes[name]
        start = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        chunks.append(b"".join(lines[start - 1 : n.end_lineno]))
    return select(group, path, names, chunks)


# Reuse just the previously frozen source extraction, replacing its receipt sink.
# No old role, evidence order, price or admission is inherited.
script = OLD / "measure.py"
original = script.read_bytes()
assert sha(original) == "b83572c6117001192d19a05381822d6a101d8b2b520059e4fe2fecdb1b47232c"
prefix = original.decode().split("# Compare the exact older prefixes", 1)[0]
module = ast.parse(prefix)
module.body = [n for n in module.body if not (isinstance(n, ast.FunctionDef) and n.name == "add")]
ns = {"__file__": str(script.resolve()), "__name__": "documentary_inputs", "add": add}
exec(compile(module, str(script), "exec"), ns)
c, r = ns["c"], ns["r"]
groups["r6"] = {str(R6 / "original-findings.md")}
for p in (CONTRACT, VERIFY, ADOPT):
    file("contract", p)
for p in (PR_RULE / "AGENTS.md", PR_RULE / "scripts/ticket-pr.py"):
    file("rules", p)
for name in (
    "original-findings.md",
    "coverage.md",
    "review.md",
    "one-ticket-prices.json",
    "closure-check.json",
):
    file("phase4", REVIEW / name)
for seq in ("115b", "115c"):
    file("routing", ns["ticket"](seq))
for p in (X, Y):
    file("whole-tests", p)
file("timing", VALIDATOR)
symbols(
    "timing",
    X,
    "SHARED SHARED_VALUE time_limit test_ready_child_output_is_preserved_when_the_writer_finishes_first test_a_shared_container_value_is_refused_quickly test_child_timeout_starts_at_readiness_and_reaps_a_stall",
)
symbols(
    "timing",
    Y,
    "SHARED_ROW test_a_shared_container_row_is_refused_quickly_through_the_adapter test_shared_row_writer_can_finish_before_parent_reads IR INVALID_LEAF _entry _chain test_a_deep_invalid_ir_chain_completes_quickly",
)
symbols("timing", TESTS + "conftest.py", "ROOT validator")
symbols("timing", TESTS + "test_adapter.py", "FakeFixture")
select(
    "status",
    r.DESIGN / "10_admin_api.md",
    "E201 §3",
    [c.select(r.DESIGN / "10_admin_api.md", ("3. Shared HTTP contract and ownership",))],
)
canon = Path("docs/2_canonical_design_spec_v0.9.1.md")
clause = re.search(rb"^### 16\.4 .*?(?=^#{1,3} |\Z)", canon.read_bytes(), re.M | re.S)[0]
select("status", canon, "§16.4", [clause])
# Complete originals for the two upstream comparators' actual rejection helper.
symbols("tools", SPLIT / "check_repair.py", "reject")
for p in ("frontend/tsconfig.json", "frontend/eslint.config.js"):
    file("tools", p)

# Recreate current recovery directly, never from historical success/keyword grep.
old_manifest = next(k for k in groups["recovery"] if k.startswith("view: manifest "))
groups["recovery"].remove(old_manifest)
md = body[old_manifest].decode().splitlines(True)
mansrc = Path(MANIFEST).read_bytes()


def line_ranges(path, selected):
    raw = Path(path).read_bytes()
    offset = 0
    result = []
    for line in raw.splitlines(True):
        if selected(line):
            if result and result[-1][1] == offset:
                result[-1] = (result[-1][0], offset + len(line))
            else:
                result.append((offset, offset + len(line)))
        offset += len(line)
    return result


parts = c.sections(Path(MANIFEST).read_text())
segments = [parts[""].split("companions:")[0], *parts[""].split("req_id_pattern:", 1)[1:]]
segments[1] = "req_id_pattern:" + segments[1]
segments.extend(parts[k] for k in c.GLOBAL)
wanted_entries = set(
    line.encode()
    for line in md
    if re.match(r"^\| \d+[a-z]? \| `", line) or line.startswith("- REQ-")
)
selections = [
    (mansrc.index(s.encode()), mansrc.index(s.encode()) + len(s.encode())) for s in segments
]
selections.extend(line_ranges(MANIFEST, wanted_entries.__contains__))
MAN = select("recovery", MANIFEST, "current globals and affected rows", sorted(selections))
lp = c.sections(Path(LEDGER).read_text())
gate_rows = [
    next(l for l in lp["GATE DECISIONS"].splitlines(True) if f"| B{g} |" in l) for g in GATES
]
events = list(
    re.finditer(
        r"(?ms)^- \d{4}-\d{2}-\d{2}(?:T[^ ]+)? .*?(?=^- \d{4}-\d{2}-\d{2}(?:T[^ ]+)? |\Z)",
        lp["PHASE LOG — Round 1"],
    )
)
LED = select(
    "current",
    LEDGER,
    "current, findings, governing rulings, returns, last three events",
    [
        lp[""],
        lp["CURRENT STATE"],
        lp["OPEN FINDINGS"],
        *gate_rows,
        lp["RETURN PASS"],
        *[e[0] for e in events[-3:]],
    ],
)
for g in (14, 21, 39, 40, 47, 48):
    assert f"| B{g} |".encode() in body[LED]

# Full installed checker sources are build inputs only when their code is interpreted.
# Product workers consume the produced views; keep selecting/checking logic actually relied on.
historical_tools = {
    str(SPLIT / n) for n in ("current_inputs.py", "smaller_inputs.py", "registry_inputs.py")
}
groups["source"] -= historical_tools
symbols(
    "source",
    SPLIT / "registry_inputs.py",
    "indexed parent stages check_wire original_http_oracle verify_http verify_registry read_adapter source_contract_bytes verify_adapter consumer_bindings verify_consumer_bindings semantic_registration",
)
symbols("source", SPLIT / "smaller_inputs.py", "account_clauses account_shapes")
symbols("source", SPLIT / "current_inputs.py", "one sections select authority symbols")
# A current recovery set retains the original amendments, even though settled discovery is not repeated.
for p in sorted(groups["adr"]):
    if "ADR-008" not in p:
        sections = c.sections(Path(p).read_text())
        groups["adr"].remove(p)
        select(
            "adr",
            p,
            "operative sections",
            [v for k, v in sections.items() if k not in ("Context", "Alternatives considered")],
        )

# These seven live consumers share routing only. Keep all identities even where the
# dated text is identical and consequently displayed once in a given pass.
successors = ("116", "117a", "126", "134", "138", "146", "203")
heading = "2026-11-18T18:10:07Z — ADMIN01A reviewed successor routing (B42/B43)"
for seq in successors:
    path = ns["ticket"](seq)
    select("consumer-routes", path, "B42/B43 routing", [c.select(path, (heading,))])
later = {k for k in successors if k not in ("116", "117a")}
select(
    "consumer-routes",
    MANIFEST,
    "remaining affected consumer rows",
    line_ranges(MANIFEST, lambda line: any(line.startswith(f"| {n} |".encode()) for n in later)),
)
