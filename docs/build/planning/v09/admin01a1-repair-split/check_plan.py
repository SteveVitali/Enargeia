"""Read-only checks of the candidate against the pre-adoption tree. Never runs product code."""

import hashlib
import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TICKETS = Path("docs/tickets")
BUILD = Path("docs/build")
R6 = BUILD / "reports/reviews/ADMIN01A1-r6"
R5 = BUILD / "reports/repairs/ADMIN01A1-r5-preflight"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_bookkeeping():
    view = json.loads(
        (
            HERE.parent / "dispatch/ADMIN01A1-repair-split-accounting-view.json"
        ).read_bytes()
    )
    original = Path(view["input"]).read_bytes()
    assert sha(original) == view["input_sha256"]
    detail = json.loads(original)
    assert {k: v for k, v in detail.items() if k != "coverage"} == view["fit"]
    assert (
        len(detail["coverage"])
        == len(view["coverage"])
        == view["all_coverage_rows_checked"]
        == 273
    )
    for row, compact in zip(detail["coverage"], view["coverage"], strict=True):
        cursor = 0
        for start, end in sorted(row["covered"] + row["owed"]):
            assert start == cursor < end <= row["length"], row["path_or_view"]
            cursor = end
        assert cursor == row["length"]
        assert compact == dict(
            source=row["path_or_view"],
            bytes=cursor,
            covered_bytes=sum(b - a for a, b in row["covered"]),
            owed_bytes=sum(b - a for a, b in row["owed"]),
            owed_tokens=row["owed_tokens"],
        )
    assert (
        sum(row["owed_tokens"] for row in view["coverage"])
        == detail["owed_existing_tokens"]
    )


def check_custody():
    for directory in (R6, R5):
        records = json.loads((directory / "artifacts.json").read_bytes())["artifacts"]
        if directory == R6:
            records += json.loads((R6 / "coordinator-custody.json").read_bytes())[
                "extras"
            ]
        assert len({r["path"] for r in records}) == len(records)
        for row in records:
            path = directory / row["path"]
            assert path.resolve().is_relative_to(directory.resolve())
            raw = path.read_bytes()
            assert (len(raw), sha(raw)) == (row["bytes"], row["sha256"]), path
    assert (
        sha((R6 / "original-findings.md").read_bytes())
        == "71bfda1125fcffdaafd16e92928d97d0a683829031e14178d34392ac12f203cb"
    )
    custody = json.loads((R5 / "pre-edit-custody.json").read_bytes())
    for path, expected in custody["seven_pins_at_code_close_working_head"].items():
        assert sha(Path(path).read_bytes()) == expected
        for ref in ("c4855885", "28c5fdad"):
            assert (
                sha(subprocess.check_output(["git", "show", ref + ":" + path]))
                == expected
            )


def check_chain():
    manifest = (TICKETS / "00_MANIFEST.md").read_text()
    chain = manifest.split("## The chain", 1)[1].split("## Milestone gates", 1)[0]
    rows = re.findall(r"^\| (\d+[a-z]?) \| `([^`]+)`", chain, re.M)
    ids = [file.split("_", 1)[1].split("__", 1)[0] for _, file in rows]
    assert len(ids) == len(set(ids))
    idx = ids.index("ADMIN01A1") + 1
    assert ids[idx : idx + 3] == ["CODEORG01", "ADMIN01A2", "ADMIN01B"]
    assert (
        len(
            re.findall(
                r"^\| 115a \| ADMIN01A1 \|",
                (BUILD / "BUILD_INDEX.md").read_text(),
                re.M,
            )
        )
        == 1
    )
    completed = set(ids[:idx])
    findings = set()
    for seq, name, expected in (
        ("115d", "REPAIR01D", {1, 2, 5, 6}),
        ("115e", "REPAIR01E", {3, 4}),
    ):
        assert name not in ids and seq not in dict(rows)
        assert not list(TICKETS.glob(seq + "_*")) and not list(
            TICKETS.glob("*_" + name + "__*")
        )
        body = (HERE / ("candidate-" + seq + ".md")).read_text()
        assert body.startswith("# " + name + " ")
        run = re.search(r"\*\*Run:\*\* `implement-spec spec=docs/tickets/(.*?)`", body)[
            1
        ]
        assert re.fullmatch(seq + "_" + name + r"__[a-z0-9-]+\.md", run)
        deps = re.search(r"\*\*Depends on:\*\* (.+)", body)[1].split(", ")
        assert set(deps) <= completed
        local = {int(n) for n in re.findall(r"^\d+\. R6-0(\d)\.", body, re.M)}
        assert local == expected and not findings.intersection(local)
        findings.update(local)
        completed.add(name)
        for section in (
            "Goal",
            "Load",
            "In scope",
            "Out of scope",
            "Tests to write and run",
            "Acceptance criteria",
            "Requirement IDs",
            "Cross-cutting invariants",
            "Operating clauses",
        ):
            assert "\n## " + section in body
        assert (
            "universal phase-gate AC" in body and "Production mutations:** none" in body
        )
    assert findings == set(range(1, 7))
    sim = ids[:idx] + ["REPAIR01D", "REPAIR01E"] + ids[idx:]
    assert [n for n in sim if n not in ("REPAIR01D", "REPAIR01E")] == ids
    assert sim[idx - 1 : idx + 5] == [
        "ADMIN01A1",
        "REPAIR01D",
        "REPAIR01E",
        "CODEORG01",
        "ADMIN01A2",
        "ADMIN01B",
    ]


def check_fit():
    result = json.loads((HERE / "fit.json").read_bytes())
    roles = result["roles"]
    verbs = {"author", "independent", "repair", "recheck", "primitive-audit"}
    assert set(roles) == {s + "-" + v for s in ("D", "E") for v in verbs} | {
        "A1-blind-whole",
        "integration",
        "phase4",
        "planning-correction",
        "planning-recheck",
    }
    for name, row in roles.items():
        assert row["dispatch_admitted"] is False and row["total"] < result["ceiling"]
        for k, target in [("first_reads", "measured"), ("mandatory_repeat", "reread")]:
            assert sum(result["inventory"][p]["charge"] for p in row[k]) == row[target]
        assert sorted(row["before_freeze"] + row["after_freeze"]) == row["first_reads"]
        assert (
            row["total"]
            == row["measured"]
            + row["reread"]
            + row["delivery_list"]
            + sum(row["allowances"].values())
            + row["margin8"]
        )
    blind = roles["A1-blind-whole"]["before_freeze"]
    assert not any(
        "/reports/reviews/" in p
        or "/pr/" in p
        or "/runs/ADMIN01A1" in p
        or "/ADR-03" in p
        or "/ADR-040" in p
        or "candidate-115" in p
        for p in blind
    )


if __name__ == "__main__":
    check_bookkeeping()
    check_custody()
    check_chain()
    check_fit()
    print(
        "PASS: candidate insert order and six uniquely assigned findings; 273 accounting partitions; "
        "R6 and R5 custody, seven product pins; role costs and blind delivery checks."
    )
