"""Project CODEORG01 input sizes. This report never admits a role to dispatch.

Run with the available offline tiktoken environment. The complete per-role
admission protocol lives in plan.md; these primary paths are not a coverage oracle.
"""

import hashlib
import json
import math
import subprocess
from pathlib import Path

import tiktoken

ROOT = Path(__file__).resolve().parents[5]
PLANNING = Path("docs/build/planning/v09/code-organization")
SKILLS = Path("/Users/stevenvitali/agent-skills/skills")
CEILING = 700_000
TOKENIZERS = [tiktoken.get_encoding(name) for name in ("cl100k_base", "o200k_base")]
PRIMARY_PATHS = [
    "engine", "frontend", "tests", "tools", ".github", "pyproject.toml",
    ".gitignore", ".node-version", ".python-version", "uv.lock", "Makefile",
    "AGENTS.md", "README.md", "docs/README.md", "docs/build/README.md",
    "docs/build/planning/v09/worker-context.md",
    "docs/build/planning/v09/SETUP.md",
    "docs/build/planning/v09/build-authorization-2026-11-16.md",
    "docs/tickets/DEFERRALS.md", "docs/adr",
]
CLASSIFIED_ASSETS = {
    "engine/foundation/fund04/schemas.json",
    "frontend/package-lock.json", "uv.lock", "frontend/src/wire.generated.ts",
}
ALLOWANCES = {
    "full_record_rules_and_referenced_skill_files": 25_000,
    "source_section_and_resource_integration_analysis": 35_000,
    "inventory_graphs_findings_target_layout": 40_000,
    "corrective_contracts_and_sizing": 35_000,
    "self_review_gap_analysis_and_repairs": 25_000,
    "tests_ci_and_closeout": 20_000,
    "system_tools_and_growth": 15_000,
    "full_test_audit_report": 15_000,
    "direct_tests_representatives_and_finding_contexts": 45_000,
}


def git(*arguments: str) -> bytes:
    return subprocess.check_output(
        ["git", *arguments], cwd=ROOT, stderr=subprocess.DEVNULL
    )


def measure(path: str, content: bytes) -> dict:
    counts = [len(encoder.encode(content.decode(), disallowed_special=()))
              for encoder in TOKENIZERS]
    return {
        "path": path,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "tokens": counts,
        "charged": max(counts),
    }


def main() -> None:
    base_head = git("rev-parse", "HEAD").decode().strip()
    paths = git("ls-files", *PRIMARY_PATHS).decode().splitlines()
    paths.extend(str(PLANNING / name) for name in (
        "directive.md", "contract-candidate.md", "plan.md", "measure.py"
    ))
    author_inputs = []
    test_inputs = []
    classified_assets = []
    for path in sorted(set(paths)):
        content = (ROOT / path).read_bytes()
        try:
            committed = git("show", f"{base_head}:{path}")
        except subprocess.CalledProcessError:
            committed = None
        identity = {
            "kind": "git-blob" if committed == content else "working-tree-overlay",
            "base_revision": base_head,
            "content_sha256": hashlib.sha256(content).hexdigest(),
        }
        if path.endswith(".sql") or path in CLASSIFIED_ASSETS:
            classified_assets.append({
                "path": path, "bytes": len(content), "identity": identity,
                "sha256": identity["content_sha256"],
                "read": "Inventory and loader/generator/packaging audit; pinned or generated body.",
            })
            continue
        entry = measure(path, content)
        entry["identity"] = identity
        destination = test_inputs if path.startswith(("tests/", "frontend/tests/")) else author_inputs
        destination.append(entry)
    for skill in ("implement-spec", "build-memory", "decompose-spec"):
        path = SKILLS / skill / "SKILL.md"
        entry = measure(str(path), path.read_bytes())
        entry["identity"] = {
            "kind": "immutable-installed-skill",
            "install_commit": "e981ec57d487a2c41d416672483b5a4df15b1233",
            "content_sha256": entry["sha256"],
        }
        author_inputs.append(entry)

    measured = sum(entry["charged"] for entry in author_inputs)
    subtotal = measured + sum(ALLOWANCES.values())
    author_projection = math.ceil(subtotal * 1.08)
    test_projection = math.ceil((sum(entry["charged"] for entry in test_inputs) + 100_000) * 1.08)
    report = {
        "at": subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip(),
        "head": base_head,
        "method": (
            "Provisional main-role primary handwritten production/frontend inputs, instructions "
            "and ADRs, with per-input maximum of two tokenizers. Test auditor has a separate "
            "full-test-body projection and provisional100k overlap/recovery/work reserve. "
            "Main report/direct-test reserve is60k. Pinned assets retain integration audit duties. "
            "Eight percent margin is added. Exact source/skill/edge/handback closures remain pending."
        ),
        "items": author_inputs,
        "test_auditor_items": test_inputs,
        "test_auditor_full_run_estimate": test_projection,
        "classified_assets": classified_assets,
        "measured": measured,
        "allowances": ALLOWANCES,
        "margin8": author_projection - subtotal,
        "total": author_projection,
        "ceiling": CEILING,
        "provisional_within_ceiling": max(author_projection, test_projection) < CEILING,
        "dispatch_admitted": False,
        "pending": (
            "Exact final per-role closures, overlap/source/skill inputs, actual handbacks, "
            "independent review and cumulative resumed author budgets; see plan.md. "
            "Base head plus identified working overlays is not an immutable final input set."
        ),
        "independent_review": "Separate fresh role requiring its own exact preflight.",
    }
    (ROOT / PLANNING / "fit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in (
        "measured", "total", "test_auditor_full_run_estimate", "dispatch_admitted"
    )}))


if __name__ == "__main__":
    main()
