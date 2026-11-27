"""Locate every `expect` statement of the old browser specs in the new specs (CODEORG14).

Usage (from the repository root): python3 docs/build/reports/CODEORG14-proof/inventory.py
Reads the old files at the base commit with git, the new specs from the tree, normalises
whitespace and the renamed variables, and prints a JSON inventory: each old statement with the
new files that contain it. Unmatched statements are listed for review.
"""

import json
import pathlib
import re
import subprocess
import sys

BASE = "320bcbba"
OLD = [
    "frontend/tests/browser/shell.spec.ts",
    "frontend/tests/browser/support/registration-presentation.ts",
    "frontend/tests/browser/support/registration-reload-race.ts",
    "frontend/tests/browser/response-body.spec.ts",
]
NEW = sorted(
    str(p)
    for p in pathlib.Path("frontend/tests/browser").rglob("*.ts")
)
RENAMES = [
    (r"\b(holder|start|form|page)\b", "P"),
    (r"\bfixture\b", "server"),
    (r"\b(visible|operation)\b", "OP"),
    (r"\b(holderReads!|holderReads|stepUpReads!|stepUpReads|reads|tracker)\b", "R"),
    (r"\b(registrationURL|endpoint|route)\b", "E"),
    (r"\b(chosen)\b", "PW"),
    (r"owner\.password", "PW"),
    (r'"X-CSRF-Token"', "capabilityRead.csrf"),
    (r'"application/problem\+json"', "capabilityRead.problem"),
    (r"!", ""),
    (r'fixture\.command\("([a-z_]+)"\)', r'server.command({ op: "\1" })'),
    (r'fixture\.command\("([a-z_]+)", \{', r'server.command({ op: "\1", '),
    (r'server\.command\("([a-z_]+)"\)', r'server.command({ op: "\1" })'),
    (r'"Current registration checked\."', "CHECKED"),
    (r"\bunverified\b", "UNVERIFIED"),
    (r'"/workbench/evaluation"', 'modulePage("evaluation")'),
    (r'"/signin"', "ROUTES.signin"),
    (r"\bguard\.outside\b", "outside"),
]


# Statements whose new form the normalisation cannot see, located by hand.
MANUAL = {
    "frontend/tests/browser/shell.spec.ts:232": (
        ["frontend/tests/browser/support/account-flows.ts"],
        "accountFlows.setPassword(..., generation) asserts data-generation; called with \"2\"",
    ),
    "frontend/tests/browser/shell.spec.ts:558": (
        ["frontend/tests/browser/support/account-flows.ts"],
        "accountFlows.setPassword via owner.resetPassword(\"3\") (session-end.spec.ts)",
    ),
    "frontend/tests/browser/shell.spec.ts:1578": (
        ["frontend/tests/browser/account-lifecycle.spec.ts"],
        "same assertion, typed command object reflowed",
    ),
    "frontend/tests/browser/response-body.spec.ts:255": (
        ["frontend/tests/browser/support/response-body/response-body.spec.ts"],
        "same rejection, through withStreamedBody(page, url, action)",
    ),
    "frontend/tests/browser/support/registration-reload-race.ts:95": (
        ["frontend/tests/browser/poll-refresh-races.spec.ts"],
        "records keyed by request ID: expect(newResponse![0]).not.toBe(oldRefusal![0])",
    ),
}


def statements(text: str) -> list[tuple[int, str]]:
    """Each `expect` statement (to its terminating semicolon) with its first line number."""
    out = []
    for match in re.finditer(r"(?:await\s+)?expect\b", text):
        start = match.start()
        # Skip expects nested in an already-collected statement.
        if out and start < out[-1][2]:
            continue
        end = text.index(";", start) + 1
        depth = 0
        i = start
        while i < len(text):
            c = text[i]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            elif c == ";" and depth <= 0:
                end = i + 1
                break
            i += 1
        out.append((text.count("\n", 0, start) + 1, text[start:end], end))
    return [(line, body) for line, body, _ in out]


def norm(s: str) -> str:
    s = re.sub(r"^await\s+", "", s)
    for a, b in RENAMES:
        s = re.sub(a, b, s)
    s = re.sub(r"\s+", "", s).rstrip(";").rstrip(",")
    return re.sub(r",([)\]}])", r"\1", s)


def main() -> int:
    new = {p: norm(pathlib.Path(p).read_text("utf-8")) for p in NEW}
    rows, missing = [], []
    for old in OLD:
        text = subprocess.run(
            ["git", "show", f"{BASE}:{old}"], capture_output=True, text=True, check=True
        ).stdout
        for line, body in statements(text):
            if not re.match(r"(await\s+)?expect\s*[(.]", body):
                continue  # an import list, not an assertion
            where = f"{old}:{line}"
            key = norm(body)
            homes = [p for p, t in new.items() if key in t]
            row = {"old": where, "statement": " ".join(body.split()), "new": homes}
            if not homes and where in MANUAL:
                row["new"], row["note"] = MANUAL[where]
            rows.append(row)
            if not row["new"]:
                missing.append(row)
    json.dump({"base": BASE, "statements": len(rows), "located": len(rows) - len(missing),
               "unlocated": missing, "rows": rows}, sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
