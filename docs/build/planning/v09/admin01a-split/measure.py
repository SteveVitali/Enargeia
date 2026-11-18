"""Measure documentary handoff from the repository root; stdout only, no remote calls."""

import json
import math
import subprocess
from pathlib import Path

import tiktoken
from inputs import PACKET, check, encoded, registry, requirements

ROOT = Path.cwd()
HERE = Path(__file__).parent
SKILLS = Path("/Users/stevenvitali/agent-skills/skills")
ENCODERS = [tiktoken.get_encoding(name) for name in ("cl100k_base", "o200k_base")]


def size(group, source, content, times=1):
    counts = [times * len(e.encode(content, disallowed_special=())) for e in ENCODERS]
    return {
        "group": group,
        "source": str(source),
        "reads": times,
        "bytes": times * len(content.encode()),
        "cl100k_base": counts[0],
        "o200k_base": counts[1],
        "charged": max(counts),
    }


def full(group, path, times=1):
    return size(group, path, Path(path).read_text(), times)


def lines(group, path, *spans):
    doc = Path(path).read_text().splitlines(keepends=True)
    content = "".join("".join(doc[start - 1 : end]) for start, end in spans)
    return size(group, f"{path} {spans}", content)


def file_args(group, paths):
    return [full(group, path) for path in paths]


def fixed(reviewer=False):
    from inputs import OVERLAY, read
    from scope_probe import common

    return common(read(OVERLAY)["proposed_owner_by_id"], reviewer)


def estimate(ticket):
    from current_inputs import identity_inputs, select
    from inputs import contribution_clauses
    from registry_inputs import read_adapter

    (candidate,) = HERE.glob(f"115?_ADMIN01{ticket}__*.md")
    (parent,) = Path("docs/tickets").glob("115_ADMIN01A__*.md")
    h6 = Path("docs/design/H6_design-system-accessibility-and-prototypes.md")
    h6_names = ["2. Deliberate visual language and reusable components"]
    if ticket == "A2":
        h6_names += [
            "4. Accessibility acceptance and honest observed results",
            "5. Performance, security boundaries and build placement",
        ]
    other = [
        full("parent", parent),
        full("packet", PACKET / "normative.json"),
        full("packet", PACKET / "prose.md"),
        size("packet", "H6 exact headings", select(h6, h6_names)),
    ]
    other.extend(
        size("packet", f"{ticket} {d}", encoded(requirements(ticket, d)) + "\n")
        for d in ("requirements.json", "requirements-owner.json")
    )
    other.append(
        size(
            "packet",
            "non-owner exact contributing clauses",
            encoded(contribution_clauses(ticket)) + "\n",
        )
    )
    if ticket == "A1":
        other += [
            size(
                "registration",
                "complete decoded-from-source indexed registry",
                encoded(registry()) + "\n",
            ),
            size(
                "registration",
                "complete mounted typed GET adapter source",
                encoded(read_adapter()) + "\n",
            ),
        ]
        other.extend(size("integration", lbl, v) for lbl, v in identity_inputs().items())
        other.extend(
            full("integration", p)
            for p in (
                "Makefile",
                ".github/workflows/ci.yml",
                "pyproject.toml",
                "tests/conftest.py",
                "tests/test_harness_config.py",
                "engine/foundation/fund03/authorization.py",
            )
        )
    else:
        (a1,) = HERE.glob("115a_ADMIN01A1__*.md")
        other += [
            full("predecessor", a1),
            full("integration", "Makefile"),
            full("integration", "engine/foundation/fund03/__init__.py"),
        ]
    roles = {}
    for role in ("author", "reviewer"):
        review = role == "reviewer"
        rows = [*fixed(review), full("candidate", candidate, 1 if review else 2), *other]
        if review and ticket == "A1":
            rows.append(full("independent source comparison", HERE / "registry_inputs.py"))
        count = sum(r["charged"] for r in rows)
        reread = math.ceil(
            0.1 * sum(r["charged"] for r in other if r["group"] in ("packet", "registration"))
        )
        future = 18000 if ticket == "A2" else 0
        if review:
            reserves = {
                "current harness/brief": 12000,
                "implemented diff/tests/ADR": 18000,
                "prior code at dispatch": future,
                "independent adverse tests and review": 21000,
                "current inputs and output growth": 4000,
                "recheck+report": 7000,
                "companion reread": reread,
            }
        else:
            reserves = {
                "current harness/brief": 12000,
                "new and relevant source/ADR/checklist/CI inputs": 4000,
                "implementation/reasoning": 18000 if ticket == "A1" else 15000,
                "tests/debug": 18000 if ticket == "A1" else 14000,
                "self-review/gap/repairs": 15000 if ticket == "A1" else 13000,
                "independent review and second audit handback": 4000,
                "PR/CI/closeout": 6000,
                "prospective landed A1 ports": future,
                "remaining effective binding/version evidence": 3000,
                "companion reread": reread,
            }
        raw = count + sum(reserves.values())
        roles[role] = {
            "items": rows,
            "input": count,
            "reserves": reserves,
            "reserve_sum": sum(reserves.values()),
            "margin8": math.ceil(0.08 * raw),
            "total": raw + math.ceil(0.08 * raw),
        }
    return roles


if __name__ == "__main__":
    check()
    print(
        json.dumps(
            {
                "at": subprocess.check_output(["date", "-u", "+%FT%TZ"], text=True).strip(),
                "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "method": "tiktoken 0.12.0, per-input larger of cl100k_base and "
                "o200k_base, 10% companion reread, 8% margin",
                "thresholds": [89600, 115200, 128000, 153600],
                "reviewed_split_executable": False,
                "candidates": {t: estimate(t) for t in ("A1", "A2")},
            },
            indent=2,
        )
    )
