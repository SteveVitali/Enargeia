"""The join of a ``StudyProtocolV1`` with the frozen frame it names (EVAL01B, ADR-230).

``frame_problems`` is the SP-AUTHOR gate's frame half (E201 ``x-study-protocol`` ``guard_order``:
"every frame opportunity has exactly one role/sampling/exposure row; no duplicate or unaccounted
IDs; exact split and frame equality" and "matching physical partition per original split"). The
registry resolves the exact frozen frame, its manifest, strata policy, split policy and rubric
first (an unresolvable one is 404); this module compares the protocol with them and raises
``DesignRefusal("invalid", <code>, <pointer>)`` (422) at the first difference:

* the protocol names the frame's own manifest, split policy and frozen rubric;
* its rows are exactly the frozen frame's included opportunities, each once. An opportunity the
  frozen eligibility excluded is kept by the frozen frame the protocol binds exactly (its
  disposition, reasons and the denominator's excluded count), never lost; it is refused as a row
  of any role (``opportunity_excluded_by_frame``), so it never enters an estimand, a power ``n``
  or the equal-weights check, and needs no split assignment (ADR-231 §1, D-EVAL01B-3);
* each row's physical partition and dependence group are exactly its split assignment's
  partition and group key (an included opportunity always has one: the freeze requires it);
* an estimand's excluded-eligibility rule set is the frame's own exclusion rule set;
* each row's stratum is a strata cell of the frame whose dimension values the manifest
  opportunity holds (``freezing.cell_matches``). An included opportunity outside every cell
  (the frame's ``unstratified`` count) has no stratum a row can name: such a frame is refused
  ``frame_opportunity_unstratified`` at ``/frame_ref``, a named reason, never an unexplained
  refusal (D-EVAL01B-3);
* a power plan's ``n`` is at most the independent groups its estimand's rows really are
  (``freezing.dependence_groups``: rows under two split group keys that share a grouping value,
  also through a row the estimand does not read, are one). The protocol alone shows only the group
  keys, which ``study_methods`` counts first (ADR-262 §3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .documents import same
from .freezing import cell_matches, dependence_groups
from .records import DesignRefusal
from .study_methods import estimand_rows


def _fail(code: str, pointer: str) -> DesignRefusal:
    return DesignRefusal("invalid", code, pointer)


def frame_problems(
    body: Mapping[str, Any],
    frozen: Mapping[str, Any],
    frame_body: Mapping[str, Any],
    manifest: Mapping[str, Any],
    strata: Mapping[str, Any],
    split: Mapping[str, Any],
) -> None:
    """Raise at the first difference between the protocol and its frozen frame (module
    docstring); return when they join exactly."""
    if not same(body["opportunity_manifest_ref"], frame_body["opportunity_manifest_ref"]):
        raise _fail("manifest_not_frame_manifest", "/opportunity_manifest_ref")
    if not same(body["split_manifest_ref"], frame_body["split_policy_ref"]):
        raise _fail("split_not_frame_split", "/split_manifest_ref")
    if not same(body["truth_rubric_ref"], frozen["rubric_ref"]):
        raise _fail("rubric_not_frozen_with_frame", "/truth_rubric_ref")
    for index, estimand in enumerate(body["estimands"]):
        rule = estimand["excluded_eligibility_rule_ref"]
        if rule is not None and not same(rule, frame_body["exclusion_rules_ref"]):
            # The frozen eligibility is the frame's own exclusion rule set, never a later one.
            raise _fail(
                "exclusion_rule_not_frame_rule",
                f"/estimands/{index}/excluded_eligibility_rule_ref",
            )
    entries = {str(e["opportunity_id"]): e for e in frozen["opportunities"]}
    opportunities = {str(o["opportunity_id"]): o for o in manifest["opportunities"]}
    assignments = {str(a["opportunity_id"]): a for a in split["assignments"]}
    cells = {str(c["cell_id"]): c for c in strata["cells"]}
    for identifier, entry in entries.items():
        if entry["disposition"] == "included" and not any(
            cell_matches(cell, opportunities[identifier]) for cell in cells.values()
        ):
            # No row can name a stratum for it: the frame cannot be studied as frozen.
            raise _fail("frame_opportunity_unstratified", "/frame_ref")
    seen: set[str] = set()
    for index, row in enumerate(body["opportunities"]):
        pointer = f"/opportunities/{index}"
        identifier = row["opportunity_id"]
        if identifier not in entries:
            raise _fail("opportunity_not_in_frame", f"{pointer}/opportunity_id")
        if entries[identifier]["disposition"] != "included":
            raise _fail("opportunity_excluded_by_frame", f"{pointer}/opportunity_id")
        seen.add(identifier)
        assignment = assignments.get(identifier)
        if assignment is None:
            raise _fail("opportunity_unassigned", f"{pointer}/physical_partition")
        if row["physical_partition"] != assignment["partition"]:
            raise _fail("partition_not_split_assignment", f"{pointer}/physical_partition")
        if row["dependence_group_id"] != assignment["group_key"]:
            raise _fail("group_not_split_group", f"{pointer}/dependence_group_id")
        cell = cells.get(row["stratum_id"])
        opportunity = opportunities[identifier]
        if cell is None or not cell_matches(cell, opportunity):
            raise _fail("stratum_not_frame_stratum", f"{pointer}/stratum_id")
    missing = [
        identifier
        for identifier, entry in entries.items()
        if entry["disposition"] == "included" and identifier not in seen
    ]
    if missing:
        raise _fail("opportunity_unaccounted", "/opportunities")
    _power_groups(body, opportunities, split)


def _power_groups(
    body: Mapping[str, Any],
    opportunities: Mapping[str, Mapping[str, Any]],
    split: Mapping[str, Any],
) -> None:
    planned = [(i, p) for i, p in enumerate(body["power"]) if "planned_independent_n" in p]
    if not planned:
        return
    groups = dependence_groups(opportunities, split)
    estimands = {e["estimand_id"]: e for e in body["estimands"]}
    for index, plan in planned:
        rows = estimand_rows(body, estimands[plan["estimand_id"]])
        read = {str(row["opportunity_id"]) for row in rows}
        if plan["planned_independent_n"] > sum(1 for group in groups if group & read):
            pointer = f"/power/{index}/planned_independent_n"
            raise _fail("power_n_exceeds_independent_groups", pointer)
