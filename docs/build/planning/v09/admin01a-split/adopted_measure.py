"""Measure the adopted generic pair with the actual conservative dispatch reads."""

import hashlib
import json
import math
import subprocess
from pathlib import Path

import measure as base
import reference_measure as reference
import registry_inputs as registry
from smaller_measure import clock, dynamic_authority


def main():
    original_size = base.size

    def sized(group, source, content, times=1):
        row = original_size(group, source, content, times)
        row["content_sha256"] = hashlib.sha256(content.encode()).hexdigest()
        return row

    base.size = sized
    dynamic_authority()
    rules = registry.consumer_bindings()
    semantic = registry.semantic_registration()
    del semantic["http_source_associations_and_interpreted_rules"], semantic["bootstrap"]
    output = {}
    for ticket in ("A1", "A2"):
        current = reference.estimate(ticket, "generic", base.estimate(ticket), rules, semantic)
        (live,) = Path("docs/tickets").glob(f"115?_ADMIN01{ticket}__*.md")
        for role, data in current.items():
            rows = []
            for row in data["items"]:
                if row["source"].startswith("current manifest headings"):
                    row = base.full("current", "docs/tickets/00_MANIFEST.md")
                elif row["source"].startswith("current ledger, selected rulings"):
                    row = base.full("current", "docs/build/LEDGER.md")
                elif row["group"] == "candidate":
                    row = base.full("live adopted contract", live, 2 if role == "author" else 1)
                elif row["group"] == "predecessor" and ticket == "A2":
                    (prior,) = Path("docs/tickets").glob("115a_ADMIN01A1__*.md")
                    row = base.full("live predecessor contract", prior)
                rows.append(row)
            rows.append(
                base.full(
                    "actual dispatch brief or conservative next-role placeholder",
                    "docs/build/planning/v09/dispatch/ADMIN01A1.md",
                )
            )
            allowances = dict(data["allowances"])
            allowances.pop("current harness/brief")
            allowances["headless system and tool envelope, excluding measured brief"] = 32000
            measured = sum(row["charged"] for row in rows)
            reserved = sum(allowances.values())
            margin = math.ceil((measured + reserved) * 0.08)
            total = measured + reserved + margin
            if total >= 700000 or total >= 828400:
                raise ValueError(f"{ticket}/{role} exceeds an applicable ceiling")
            current[role] = {
                "items": rows,
                "measured_input": measured,
                "allowances": allowances,
                "allowance_sum": reserved,
                "margin8": margin,
                "total": total,
            }
        output[ticket] = current
    print(
        json.dumps(
            {
                "at": clock(),
                "head_at_measurement": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], text=True
                ).strip(),
                "method": (
                    "max of two tokenizers per actual source; complete ledger and manifest; "
                    "live contract twice for author; measured dispatch brief; "
                    "32k additional system/tool allowance; "
                    "retained full work/repair/closeout reserves; 8% margin"
                ),
                "policy": {"B43_ceiling": 700000, "configured_effective_context": 828400},
                "runtime_attestation_pending": True,
                "future_roles_require_actual_remeasurement": True,
                "roles": output,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
