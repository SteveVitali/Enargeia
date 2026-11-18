"""Adverse controls for planning selectors, original owner overlays and source views."""

import copy
import json
import tempfile
from functools import partial
from pathlib import Path
from unittest.mock import patch

import current_inputs as cur
import inputs
import registry_inputs as reg


def reject(label, call):
    try:
        call()
    except (KeyError, ValueError, IndexError):
        return label
    raise RuntimeError("control survived: " + label)


def check_read(source):
    reg.verify_adapter(source)


def main():
    labels = []
    inputs.check()
    source = json.loads(reg.raw(reg.registry_view()))
    reg.verify_registry(source)
    original_ids = [x["operation_id"] for x in reg.expand_table(source["operation_table"])]
    for label, table_key, index, field, replacement in [
        ("wrong method", "operation_table", 0, "method", "POST"),
        ("wrong route", "operation_table", 0, "route", "/wrong"),
        ("wrong request schema", "operation_table", 0, "request_schema", {"$ref": "urn:wrong"}),
        ("wrong response schema", "operation_table", 0, "response_schema", {"$ref": "urn:wrong"}),
        ("wrong permission", "operation_table", 0, "permission", "wrong"),
        ("wrong effect producer", "operation_table", 0, "effect_owner", "wrong"),
        ("wrong handler ticket", "operation_table", 0, "handler_ticket", "FUND03"),
        ("resource binding", "resource_registry", 0, "resource_families", ["/wrong"]),
        ("resource renderer", "resource_registry", 0, "renderers", ["wrong"]),
        ("resource operation ordinals", "resource_registry", 0, "operations", [2, 1]),
        ("same descriptor ID, wrong member", "descriptors", 0, "operation_ids", [2, 1]),
        ("wrong evidence binding", "descriptors", 0, "evidence", ["wrong"]),
    ]:
        mutant = copy.deepcopy(source)
        rows = reg.expand_table(mutant[table_key])
        rows[index][field] = replacement
        mutant[table_key] = reg.table(rows)
        assert [
            r["operation_id"] for r in reg.expand_table(mutant["operation_table"])
        ] == original_ids
        labels.append(reject(label, partial(reg.verify_registry, mutant)))
    for stage in ("original", "O207", "O208"):
        mutant = copy.deepcopy(source)
        mutant["milestone_guard_stages"][stage]["0"] = ["wrong"]
        labels.append(reject(stage + " capability guard", partial(reg.verify_registry, mutant)))
        mutant = copy.deepcopy(source)
        mutant["http_envelopes"][stage]["document"]["info"]["title"] = "wrong"
        labels.append(reject(stage + " HTTP guard", partial(reg.verify_registry, mutant)))
    for key in ("operation_aliases", "inherited_manual_duties"):
        mutant = copy.deepcopy(source)
        mutant["manifest"][key] = {}
        labels.append(reject(key, partial(reg.verify_registry, mutant)))
    adapter = reg.read_adapter()
    check_read(adapter)
    for label, mutate in [
        ("typed GET parameter", lambda x: x["operation"]["parameters"][0].update(name="wrong")),
        ("typed GET response", lambda x: x["operation"]["responses"].pop("200")),
        ("transitive typed schema", lambda x: x["definitions"].pop("VersionedRef")),
        ("typed route owner", lambda x: x.update(owner="ADMIN01A1")),
    ]:
        mutant = copy.deepcopy(adapter)
        mutate(mutant)
        labels.append(reject(label, partial(check_read, mutant)))
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "tamper.json"
        for label, edit in [
            ("missing owned ID", lambda x: x["proposed_owner_by_id"].pop("REQ-UX-0500")),
            (
                "inconsistent cross-contributor",
                lambda x: x["contribution_selectors"]["REQ-UX-0500"].update(
                    contributor="ADMIN01A2"
                ),
            ),
            (
                "absent contribution condition",
                lambda x: x["contribution_selectors"]["REQ-UX-0500"]["selectors"].pop(),
            ),
        ]:
            overlay = inputs.read(inputs.OVERLAY)
            edit(overlay)
            bad.write_text(json.dumps(overlay))
            with patch.object(inputs, "OVERLAY", bad):
                labels.append(reject(label, inputs.check))
        for label, path, old, new, action in [
            (
                "missing global heading",
                cur.MANIFEST,
                "## Operating rules",
                "## rules moved",
                lambda: cur.manifest([]),
            ),
            (
                "missing chain dependency",
                cur.MANIFEST,
                "108_FUND02__",
                "108_UNKNOWN__",
                lambda: cur.manifest([]),
            ),
            (
                "missing owed REQ",
                cur.MANIFEST,
                "- REQ-UX-0500 →",
                "- UNKNOWN →",
                lambda: cur.manifest(["REQ-UX-0500"]),
            ),
            ("missing ruling", cur.LEDGER, "| B22 |", "| missing |", cur.ledger),
            (
                "return-pass resolution dropped",
                cur.LEDGER,
                "resolved by B41",
                "removed",
                cur.ledger,
            ),
            (
                "new unclassified decision",
                cur.LEDGER,
                "## RETURN PASS",
                f"| B{max(cur.GATES) + 1} |\n## RETURN PASS",
                cur.ledger,
            ),
        ]:
            text = path.read_text()
            assert old in text
            bad.write_text(text.replace(old, new))
            attr = "MANIFEST" if path == cur.MANIFEST else "LEDGER"
            with patch.object(cur, attr, bad):
                labels.append(reject(label, action))
    print(f"{len(labels)} adverse controls rejected; all positive comparisons passed.")
    print("\n".join(labels))


if __name__ == "__main__":
    main()
