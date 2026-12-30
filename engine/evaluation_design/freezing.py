"""The derivations of a split policy and of a frozen frame (pure functions, no state).

**Split policies.** ``derive_split`` makes the split's immutable assignment manifest, its three
partition manifests and its contamination check from the authored assignments alone: a group key
assigned to more than one partition is a violation, and the check is recorded ``failed`` with every
violating key (a failed check is kept, never refused: "preserves failed contamination results").
The refs are the server's: a submitted ref must equal the derived one, never replace it.

**Frozen frames** (E201 ``/x-command-protocols/freeze``). ``freeze_frame`` checks the complete
frame against its exact manifest, strata, rules, split and metric policy and returns the immutable
frozen document, or refuses with the protocol's failure (``overlap``, ``unaccounted_opportunities``,
``thresholds_undefined``) or a named precondition:

* eligibility: each opportunity is included when the inclusion rules hold and no exclusion rule
  does; each exclusion keeps its count, its reasons (every exclusion rule that held, by its
  reason; or ``inclusion_rules_not_met``) and the pointer of each rule that decided it; a rule
  set combining ``all`` over no rules is refused (``rules_empty``: it would include or exclude
  everything with no reason), as is a rule over an unknown member or a ``before``/``after`` that
  cannot be decided (post-hoc eligibility never rescues a result); a frame including no
  opportunity is refused (``denominator_undefined``: a zero denominator is undefined);
* the denominator is every opportunity of the manifest (included, excluded, and the omitted refs
  the manifest names), with ``frame_complete`` kept as authored: an incomplete frame is
  ``partial``, never reported complete;
* every included opportunity is assigned exactly once and every assignment names an opportunity
  of the manifest (else ``unaccounted_opportunities``);
* dependence: for each grouping dimension of the split, opportunities sharing a value (a source
  ref, a jurisdiction, a domain, a time window, an entity cluster, a document family) are in one
  partition (else ``overlap``); a dimension the manifest does not carry (``publisher``), or an
  included opportunity whose value of a grouping dimension is unknown (a null cluster or document
  family, no source refs), cannot be verified and refuses (``dependence_unverifiable:<dimension>``);
  a source is one dependence value whatever its version (two revisions stay in one partition);
* every gating metric (``at_most``/``at_least``) has an adopted threshold: a null threshold is
  undefined, keeps the policy a draft and refuses the freeze (``thresholds_undefined``; null is
  never filled with a default);
* the promotion predicate names only metrics the metric policy gives a threshold and strata the
  strata policy declares (else ``promotion_metric_undefined``/``promotion_stratum_unknown``);
* strata counts are computed over the included opportunities of every role (rows, never
  independent groups: ``untouched_groups`` counts those); a cell below its minimum count
  (the larger of the cell's and the minimum-sample policy's), or with no opportunity at all, is
  ``inconclusive``, never pooled;
* a value the confidence method or promotion predicate leaves null that its own act needs (a
  grouped bootstrap's ``resamples`` or ``seed``, the predicate's ``expires_after_seconds``) is
  kept null and named in ``undefined``: it blocks the readout or promotion that depends on it
  (their owners', D-EVAL01A-5), never the freeze, and is never filled.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any, Final

from .documents import content_digest, ref
from .records import DesignRefusal
from .vocabulary import (
    ASSIGNMENT_MANIFEST_KIND,
    CONTAMINATION_KIND,
    DIMENSION_MEMBER,
    GATING_DIRECTIONS,
    OPPORTUNITY_FIELDS,
    OPPORTUNITY_KIND,
    PARTITION_KIND,
    PARTITIONS,
    STRATUM_KIND,
    UNTOUCHED,
)

FROZEN_VERSION: Final = "frozen"


def derive_split(split_id: str, version: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """The E201 ``EvaluationSplitInspection`` of one recorded split policy version."""
    assignments = [dict(a) for a in body["assignments"]]
    seen: set[str] = set()
    for index, assignment in enumerate(assignments):
        if assignment["opportunity_id"] in seen:
            raise DesignRefusal(
                "invalid", "assignment_duplicated", f"/assignments/{index}/opportunity_id"
            )
        seen.add(assignment["opportunity_id"])
    partitions_of: dict[str, set[str]] = {}
    for assignment in assignments:
        partitions_of.setdefault(assignment["group_key"], set()).add(assignment["partition"])
    violating = sorted(key for key, parts in partitions_of.items() if len(parts) > 1)
    manifest = {"split": split_id, "version": version, "assignments": assignments}

    def derived(kind: str, suffix: str, content: Any) -> dict[str, str]:
        return ref(kind, f"{split_id}/{suffix}", version, content_digest(content))

    partition_refs = {
        name: derived(
            PARTITION_KIND,
            name,
            {
                "split": split_id,
                "partition": name,
                "members": [a["opportunity_id"] for a in assignments if a["partition"] == name],
            },
        )
        for name in PARTITIONS
    }
    assignment_ref = derived(ASSIGNMENT_MANIFEST_KIND, "assignments", manifest)
    state = "failed" if violating else "passed"
    check = {"assignments": assignment_ref, "state": state, "violating_group_keys": violating}
    return {
        "policy": dict(body),
        "assignment_manifest_ref": assignment_ref,
        "training_partition_ref": partition_refs["training"],
        "development_partition_ref": partition_refs["development"],
        "heldout_partition_ref": partition_refs["heldout"],
        "contamination_check_ref": derived(CONTAMINATION_KIND, "contamination", check),
        "contamination_state": state,
        "violating_group_keys": violating,
    }


def gating_thresholds_undefined(metric_policy: Mapping[str, Any]) -> list[str]:
    """The pointer of every gating metric whose threshold is null (undefined, never defaulted)."""
    return [
        f"/metrics/{index}/threshold"
        for index, metric in enumerate(metric_policy["metrics"])
        if metric["direction"] in GATING_DIRECTIONS and metric["threshold"] is None
    ]


def _moment(text: str) -> date | datetime | None:
    try:
        if "T" in text or "t" in text:
            moment = datetime.fromisoformat(text.replace("z", "Z").replace("Z", "+00:00"))
            return moment if moment.tzinfo is not None else None
        return date.fromisoformat(text)
    except ValueError:
        return None


def _compare(left: date | datetime, right: date | datetime) -> int | None:
    if type(left) is not type(right):
        return None
    if left < right:
        return -1
    return 1 if left > right else 0


def _rule_holds(rule: Mapping[str, Any], opportunity: Mapping[str, Any], pointer: str) -> bool:
    """Whether one eligibility rule holds of one opportunity (refuses what cannot be decided)."""
    field = rule["field"]
    if field not in OPPORTUNITY_FIELDS:
        raise DesignRefusal("invalid", "rule_field_unknown", f"{pointer}/field")
    value = opportunity[field]
    operator, values = rule["operator"], list(rule["values"])
    if operator in ("known", "unknown"):
        if values:
            raise DesignRefusal("invalid", "rule_values", f"{pointer}/values")
        return bool((value is not None) == (operator == "known"))
    if operator == "in":
        if not values:
            raise DesignRefusal("invalid", "rule_values", f"{pointer}/values")
        return bool(value in values)
    if len(values) != 1:
        raise DesignRefusal("invalid", "rule_values", f"{pointer}/values")
    if operator == "eq":
        return bool(value == values[0])
    left = None if value is None else _moment(value)
    right = _moment(values[0])
    order = None if left is None or right is None else _compare(left, right)
    if order is None:
        raise DesignRefusal("invalid", "eligibility_undetermined", pointer)
    return order < 0 if operator == "before" else order > 0


def _holding(
    rules: Mapping[str, Any], opportunity: Mapping[str, Any], member: str
) -> tuple[bool, list[bool]]:
    """Whether the rule set holds of ``opportunity`` and which of its rules held."""
    if rules["combination"] == "all" and not rules["rules"]:
        raise DesignRefusal("invalid", "rules_empty", f"/{member}/rules")
    held = [
        _rule_holds(rule, opportunity, f"/{member}/rules/{index}")
        for index, rule in enumerate(rules["rules"])
    ]
    return (all(held) if rules["combination"] == "all" else any(held)), held


def _reasons(
    rules: Mapping[str, Any], held: Sequence[bool], member: str, wanted: bool
) -> tuple[list[str], list[str]]:
    """The reason and pointer of every rule of ``rules`` whose outcome was ``wanted``."""
    chosen = [i for i, ok in enumerate(held) if ok is wanted]
    return (
        [rules["rules"][i]["reason"] for i in chosen],
        [f"/{member}/rules/{i}" for i in chosen],
    )


def confidence_undefined(confidence: Mapping[str, Any]) -> list[str]:
    """The members a grouped bootstrap needs and the method leaves null (never defaulted)."""
    if confidence["method"] != "bootstrap_grouped":
        return []
    return [f"/{name}" for name in ("resamples", "seed") if confidence[name] is None]


def promotion_undefined(promotion: Mapping[str, Any]) -> list[str]:
    """The predicate's null expiry: a claim it would promote has no expiry (never defaulted)."""
    return ["/expires_after_seconds"] if promotion["expires_after_seconds"] is None else []


def _dependence_values(member: str, opportunity: Mapping[str, Any]) -> list[str]:
    """What an opportunity depends on in one grouping dimension (empty: not known). A source is
    one dependence value whatever its version or digest."""
    raw = opportunity[member]
    if member == "source_refs":
        return [f"{r['schema_uri']}|{r['kind']}|{r['id']}" for r in raw]
    return [] if raw is None else [str(raw)]


def _dependence(
    dimensions: Sequence[str],
    assigned: Mapping[str, str],
    opportunities: Mapping[str, Mapping[str, Any]],
) -> list[str]:
    """Every grouping-dimension value shared across partitions (``<dimension>:<value>``)."""
    violations: list[str] = []
    for dimension in dimensions:
        member = DIMENSION_MEMBER[dimension]
        if member is None:
            raise DesignRefusal(
                "invalid", f"dependence_unverifiable:{dimension}", "/split_policy_ref"
            )
        partitions_of: dict[str, set[str]] = {}
        for opportunity_id, partition in assigned.items():
            values = _dependence_values(member, opportunities[opportunity_id])
            if not values:
                raise DesignRefusal(
                    "invalid", f"dependence_unverifiable:{dimension}", "/split_policy_ref"
                )
            for value in values:
                partitions_of.setdefault(value, set()).add(partition)
        violations += [
            f"{dimension}:{value}"
            for value, parts in sorted(partitions_of.items())
            if len(parts) > 1
        ]
    return violations


def stratum_ref(frame_id: str, cell: Mapping[str, Any]) -> dict[str, str]:
    """The server's ref of one frozen stratum cell (its count and state as frozen)."""
    identifier = f"stratum-{content_digest([frame_id, cell['cell_id']])[:24]}"
    return ref(STRATUM_KIND, identifier, FROZEN_VERSION, content_digest([frame_id, cell]))


def cell_matches(cell: Mapping[str, Any], opportunity: Mapping[str, Any]) -> bool:
    """Whether a manifest opportunity holds every dimension value of a strata cell (the one
    cell rule: the freeze counts by it, a study protocol's stratum join reuses it)."""
    return all(opportunity[p["dimension"]] == p["value"] for p in cell["dimension_values"])


def dependence_groups(
    opportunities: Mapping[str, Mapping[str, Any]], split: Mapping[str, Any]
) -> list[frozenset[str]]:
    """The independent groups of a whole frame: two of the manifest's ``opportunities`` are in one
    group when they share the ``split`` policy's group key or any value of its grouping dimensions,
    directly or through others. Every opportunity links, whatever its role, exposure, stratum or
    disposition: leaving a linking one out would count the ones it links as independent (ADR-262
    §2). This is the one grouping; what counts independent groups selects from it."""
    keys = {str(a["opportunity_id"]): str(a["group_key"]) for a in split["assignments"]}
    values: dict[str, list[tuple[str, str]]] = {}
    holders: dict[tuple[str, str], list[str]] = {}
    for name, opportunity in opportunities.items():
        held = [("group_key", keys[name])] if name in keys else []
        for dimension in split["grouping_dimensions"]:
            member = DIMENSION_MEMBER[dimension]
            if member is not None:
                held += [(dimension, v) for v in _dependence_values(member, opportunity)]
        values[name] = held
        for value in held:
            holders.setdefault(value, []).append(name)
    groups: list[frozenset[str]] = []
    placed: set[str] = set()
    for name in opportunities:
        if name in placed:
            continue
        group, waiting = {name}, [name]
        while waiting:
            for value in values[waiting.pop()]:
                linked = [n for n in holders.pop(value, ()) if n not in group]
                group.update(linked)
                waiting += linked
        placed |= group
        groups.append(frozenset(group))
    return groups


def untouched_groups(
    rows: Sequence[Mapping[str, Any]],
    opportunities: Mapping[str, Mapping[str, Any]],
    split: Mapping[str, Any],
) -> list[frozenset[str]]:
    """The study protocol's ``rows`` in each of the frame's ``dependence_groups`` that is untouched
    evidence: every row of the group is ``untouched_representative`` and stated unexposed. One
    exposed or development row spoils its whole group. An opportunity the frame excluded links but
    has no row, so it neither spoils a group nor is evidence. How many of these reach a strata cell,
    never the cell's frozen ``count``/``state`` (all included opportunities, whatever their role),
    is what a claim compares with its ``minimum_count`` (ADR-261 §1, ADR-262 §2)."""
    untouched = {
        str(row["opportunity_id"]): (
            row["analytic_role"] == UNTOUCHED and row["exposure"]["state"] == "unexposed"
        )
        for row in rows
    }
    studied = [group & untouched.keys() for group in dependence_groups(opportunities, split)]
    return [group for group in studied if group and all(untouched[name] for name in group)]


def _strata(
    frame_id: str,
    strata: Mapping[str, Any],
    minimum: Mapping[str, Any],
    included: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    cells = list(strata["cells"])
    cell_ids = [c["cell_id"] for c in cells]
    declared = set(strata["dimensions"])
    for index, cell in enumerate(cells):
        for position, pair in enumerate(cell["dimension_values"]):
            if pair["dimension"] not in declared or pair["dimension"] not in OPPORTUNITY_FIELDS:
                raise DesignRefusal(
                    "invalid",
                    "stratum_dimension_unknown",
                    f"/strata_policy_ref/cells/{index}/dimension_values/{position}",
                )
    floors: dict[str, int] = {}
    for index, entry in enumerate(minimum["per_stratum"]):
        if entry["stratum_id"] not in cell_ids:
            raise DesignRefusal(
                "invalid", "minimum_sample_stratum_unknown", f"/per_stratum/{index}/stratum_id"
            )
        floors[entry["stratum_id"]] = max(
            floors.get(entry["stratum_id"], 0), entry["minimum_count"]
        )

    matches = cell_matches

    counted = []
    for cell in cells:
        count = sum(1 for o in included if matches(cell, o))
        floor = max(cell["minimum_count"], floors.get(cell["cell_id"], 0))
        # ``count`` and ``state`` count opportunities of every role, never independent groups
        # (``untouched_groups``). A cell with none has a zero denominator: undefined, so
        # inconclusive.
        counted_cell = {
            "cell_id": cell["cell_id"],
            "count": count,
            "minimum_count": floor,
            "required": cell["required"],
            "state": "sufficient" if count >= floor and count > 0 else "inconclusive",
        }
        counted.append(counted_cell | {"ref": stratum_ref(frame_id, counted_cell)})
    unstratified = sum(1 for o in included if not any(matches(c, o) for c in cells))
    return counted, unstratified


def opportunity_ref(frame_id: str, entry: Mapping[str, Any]) -> dict[str, str]:
    """The server's ref of one frozen opportunity (what a label cites)."""
    identifier = f"opportunity-{content_digest([frame_id, entry['opportunity_id']])[:24]}"
    return ref(OPPORTUNITY_KIND, identifier, FROZEN_VERSION, content_digest([frame_id, entry]))


def freeze_frame(
    frame_id: str,
    frame: Mapping[str, Any],
    manifest: Mapping[str, Any],
    strata: Mapping[str, Any],
    inclusion: Mapping[str, Any],
    exclusion: Mapping[str, Any],
    split: Mapping[str, Any],
    metric_policy: Mapping[str, Any],
    minimum_sample: Mapping[str, Any],
    promotion: Mapping[str, Any],
    confidence: Mapping[str, Any],
) -> dict[str, Any]:
    """The frozen content of ``frame`` (module docstring); refuses before anything is recorded."""
    undefined = gating_thresholds_undefined(metric_policy)
    if undefined:
        raise DesignRefusal("invalid", "thresholds_undefined", undefined[0])
    _promotion_bound(promotion, metric_policy, strata)
    if split["contamination_state"] != "passed":
        raise DesignRefusal("invalid", "overlap", "/split_policy_ref")
    opportunities: dict[str, Mapping[str, Any]] = {}
    for index, opportunity in enumerate(manifest["opportunities"]):
        if opportunity["opportunity_id"] in opportunities:
            raise DesignRefusal(
                "invalid", "opportunity_duplicated", f"/opportunities/{index}/opportunity_id"
            )
        opportunities[opportunity["opportunity_id"]] = opportunity
    dispositions: dict[str, tuple[str, list[str]]] = {}
    rules_of: dict[str, list[str]] = {}
    for opportunity_id, opportunity in opportunities.items():
        included, inclusion_held = _holding(inclusion, opportunity, "inclusion_rules_ref")
        excluded, exclusion_held = _holding(exclusion, opportunity, "exclusion_rules_ref")
        if not included:
            _, rules = _reasons(inclusion, inclusion_held, "inclusion_rules_ref", False)
            dispositions[opportunity_id] = ("excluded", ["inclusion_rules_not_met"])
        elif excluded:
            reasons, rules = _reasons(exclusion, exclusion_held, "exclusion_rules_ref", True)
            dispositions[opportunity_id] = ("excluded", reasons)
        else:
            rules = []
            dispositions[opportunity_id] = ("included", [])
        rules_of[opportunity_id] = rules
    assignments = {a["opportunity_id"]: a["partition"] for a in split["policy"]["assignments"]}
    unaccounted = sorted(
        [o for o, (d, _) in dispositions.items() if d == "included" and o not in assignments]
        + [o for o in assignments if o not in opportunities]
    )
    if unaccounted:
        raise DesignRefusal("invalid", "unaccounted_opportunities", "/split_policy_ref")
    included_ids = [o for o, (d, _) in dispositions.items() if d == "included"]
    if not included_ids:
        raise DesignRefusal("invalid", "denominator_undefined", "/opportunity_manifest_ref")
    assigned = {o: assignments[o] for o in included_ids}
    violations = _dependence(split["policy"]["grouping_dimensions"], assigned, opportunities)
    if violations:
        raise DesignRefusal("invalid", "overlap", "/split_policy_ref")
    cells, unstratified = _strata(
        frame_id, strata, minimum_sample, [opportunities[o] for o in included_ids]
    )
    entries = []
    for opportunity_id, opportunity in opportunities.items():
        disposition, reasons = dispositions[opportunity_id]
        entry = {
            "opportunity_id": opportunity_id,
            "disposition": disposition,
            "exclusion_reasons": reasons,
            "exclusion_rules": rules_of[opportunity_id],
            "partition": assignments.get(opportunity_id),
            "source_refs": [dict(r) for r in opportunity["source_refs"]],
            "evidence_refs": [dict(r) for r in opportunity["evidence_refs"]],
        }
        entries.append(entry | {"ref": opportunity_ref(frame_id, {**opportunity, **entry})})
    omitted = len(manifest["omitted_opportunity_refs"])
    complete = manifest["frame_complete"] and omitted == 0
    return {
        "denominator": {
            "opportunities": len(opportunities) + omitted,
            "enumerated": len(opportunities),
            "included": len(included_ids),
            "excluded": len(opportunities) - len(included_ids),
            "omitted": omitted,
            "frame_complete": manifest["frame_complete"],
            "completeness": "complete_in_frame" if complete else "partial",
        },
        "partitions": {name: sum(1 for p in assigned.values() if p == name) for name in PARTITIONS},
        "strata": cells,
        "unstratified": unstratified,
        "independence": {
            "grouping_dimensions": list(split["policy"]["grouping_dimensions"]),
            "must_be_disjoint": True,
            "violating_group_keys": [],
        },
        "opportunities": entries,
        "query_ids": list(frame["query_ids"]),
        "correction_ids": list(frame["correction_ids"]),
        "omitted_opportunity_refs": [dict(r) for r in manifest["omitted_opportunity_refs"]],
        "undefined": [f"/confidence_method_ref{p}" for p in confidence_undefined(confidence)]
        + [f"/promotion_predicate_ref{p}" for p in promotion_undefined(promotion)],
    }


def _promotion_bound(
    promotion: Mapping[str, Any], metric_policy: Mapping[str, Any], strata: Mapping[str, Any]
) -> None:
    """Every metric the promotion predicate requires has an adopted threshold in the metric
    policy, and every stratum it requires is a cell of the strata policy (``all_thresholds_
    required`` is const true: a required metric without a threshold is undefined)."""
    adopted = {m["metric"] for m in metric_policy["metrics"] if m["threshold"] is not None}
    for index, metric_id in enumerate(promotion["required_metric_ids"]):
        if metric_id not in adopted:
            raise DesignRefusal(
                "invalid",
                "promotion_metric_undefined",
                f"/promotion_predicate_ref/required_metric_ids/{index}",
            )
    cells = {c["cell_id"] for c in strata["cells"]}
    for index, stratum_id in enumerate(promotion["required_strata_ids"]):
        if stratum_id not in cells:
            raise DesignRefusal(
                "invalid",
                "promotion_stratum_unknown",
                f"/promotion_predicate_ref/required_strata_ids/{index}",
            )
