"""Base-vs-head differential for CODEORG10A: the review journey and the contract cases.

Run with ``PYTHONPATH=<tree> python -P differential.py <tree> <out.json>``. It works on the base
tree (engine.semantics.sem00f, engine.data.data00f0) and on the head tree
(engine.synthetic.review_journey, engine.synthetic.contract_cases) through a small name map, and
records: journey_problems on the adopted journey and on a deterministic mutation corpus (every
problem's code, path and detail, plus the report), registry resolution of every record and of
forged identities, every reference occurrence through resolve_json, schema assignments, the 83
contract-case outcomes and problems (real and forged fixtures), and the loader refusals.
"""

from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import sys
from pathlib import Path
from typing import Any

tree = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2])
engine = importlib.import_module("engine")
assert Path(engine.__file__).resolve().is_relative_to(tree), engine.__file__

try:
    journey_pkg = importlib.import_module("engine.synthetic.review_journey")
    integrity = importlib.import_module("engine.synthetic.review_journey.integrity")
    records = importlib.import_module("engine.synthetic.review_journey.records")
    source = importlib.import_module("engine.synthetic.review_journey.source")
    cases = importlib.import_module("engine.synthetic.contract_cases")
    REALM = importlib.import_module("engine.synthetic").REALM
    load = journey_pkg.load_journey
    load_bytes = journey_pkg.load_journey_bytes
    run_cases = cases.check_contract_cases
    ASSIGNMENTS = cases.CASE_ASSIGNMENTS
    MEMBER_ORDER = cases.CASE_MEMBER_ORDER
    layout = "head"
except ImportError:
    journey_pkg = importlib.import_module("engine.semantics.sem00f")
    integrity = importlib.import_module("engine.semantics.sem00f.journey")
    records = importlib.import_module("engine.semantics.sem00f.registry")
    source = importlib.import_module("engine.semantics.sem00f.source")
    cases = importlib.import_module("engine.data.data00f0")
    REALM = journey_pkg.REALM
    load = journey_pkg.load_fixture
    load_bytes = journey_pkg.load_fixture_bytes
    run_cases = cases.run_c202_adapter
    ASSIGNMENTS = cases.C202_ASSIGNMENTS
    MEMBER_ORDER = cases.C202_MEMBER_ORDER
    layout = "base"

codec = importlib.import_module("engine.codec")
result: dict[str, Any] = {"layout_is_not_compared": layout}


def problems_of(journey: Any) -> list[list[str]]:
    found, _report = integrity.journey_problems(journey)
    return [[p.code, p.path, p.detail] for p in found]


def report_of(journey: Any) -> dict[str, Any]:
    _found, report = integrity.journey_problems(journey)
    data = {f.name: getattr(report, f.name) for f in dataclasses.fields(report)}
    data["ref_forms"] = dict(data["ref_forms"])
    data["recipe_result"] = report.recipe_result()
    return data


fixture = load(realm=REALM)
adopted = fixture.journey()
result["adopted_problems"] = problems_of(adopted)
result["adopted_report"] = report_of(adopted)

# --- mutation corpus: every node of the journey up to depth 4, three mutations each ---------


def nodes(value: Any, path: tuple[Any, ...], depth: int) -> list[tuple[Any, ...]]:
    found = [path] if path else []
    if depth == 0:
        return found
    if isinstance(value, dict):
        for key, item in value.items():
            found += nodes(item, (*path, key), depth - 1)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += nodes(item, (*path, index), depth - 1)
    return found


def parent_of(root: Any, path: tuple[Any, ...]) -> Any:
    node = root
    for key in path[:-1]:
        node = node[key]
    return node


paths = nodes(adopted, (), 4)
mutations: dict[str, list[list[str]]] = {}
for path in paths:
    label = "/".join(map(str, path))
    for kind in ("delete", "string", "type"):
        mutated = copy.deepcopy(adopted)
        parent = parent_of(mutated, path)
        key = path[-1]
        if kind == "delete":
            if isinstance(parent, list):
                parent.pop(key)
            else:
                del parent[key]
        elif kind == "string":
            parent[key] = "mutated"
        else:
            parent[key] = {"mutated": [1]} if not isinstance(parent[key], dict) else [1]
        mutations[f"{kind}:{label}"] = problems_of(mutated)
# The inline-binding pointers the integrity module walks (journey.py:887 at base): each node on
# their paths deleted, made a list, made a dict keyed by index strings, and the leaf swapped.
inline = [
    ("execution_request", "current_policy_binding"),
    ("expected_emission", "current_policy_binding"),
    ("primary_native_observation", "policy_binding"),
    ("complementary_native_observation", "policy_binding"),
    *[
        ("expected_emission", "proposals", i, "current_policy_binding")
        for i in range(len(adopted["expected_emission"]["proposals"]))
    ],
    *[
        ("native_acceptance_sidecars", i, "policy_binding")
        for i in range(len(adopted["native_acceptance_sidecars"]))
    ],
]
for path in inline:
    for depth in range(1, len(path) + 1):
        prefix = path[:depth]
        label = "/".join(map(str, prefix))
        for kind in ("delete", "list", "index-dict", "scalar"):
            mutated = copy.deepcopy(adopted)
            parent = parent_of(mutated, prefix)
            key = prefix[-1]
            if kind == "delete":
                if isinstance(parent, list):
                    parent.pop(key)
                else:
                    del parent[key]
            elif kind == "list":
                parent[key] = [parent[key]]
            elif kind == "index-dict":
                value = parent[key]
                parent[key] = (
                    {str(i): v for i, v in enumerate(value)} if isinstance(value, list) else value
                )
            else:
                parent[key] = 7
            mutations[f"inline-{kind}:{label}"] = problems_of(mutated)
result["mutations"] = mutations
result["mutation_count"] = len(mutations)

# --- registry resolution ------------------------------------------------------------------

registry = fixture.registry
resolutions: list[Any] = []
for record in registry:
    ident = record.identity
    got = registry.resolve(ident)
    resolutions.append([ident.kind, ident.id, ident.version, got.pointer, got.origin])
    for field, value in (
        ("digest", "0" * 64),
        ("version", ident.version + "x"),
        ("schema_version", (ident.schema_version or "") + "x"),
        ("id", ident.id + "x"),
    ):
        try:
            registry.resolve(dataclasses.replace(ident, **{field: value}))
            resolutions.append([ident.id, field, "accepted"])
        except Exception as exc:  # recorded as data
            resolutions.append([ident.id, field, type(exc).__name__, getattr(exc, "code", "")])
result["resolutions"] = resolutions


def ref_occurrences(value: Any, path: str) -> list[tuple[str, Any]]:
    found = []
    if isinstance(value, dict):
        if {"id", "kind", "version", "digest"} <= set(value) and "body" not in value:
            found.append((path, value))
        for key, item in value.items():
            found += ref_occurrences(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found += ref_occurrences(item, f"{path}/{index}")
    return found


json_resolutions = []
for path, value in ref_occurrences(adopted, ""):
    try:
        json_resolutions.append([path, registry.resolve_json(value).pointer])
    except Exception as exc:
        json_resolutions.append([path, type(exc).__name__, str(exc)])
result["json_resolutions"] = json_resolutions
result["schema_assignments"] = [
    [
        a.artifact_id,
        a.schema_def,
        a.schema_source,
        getattr(a, "schema_validation_provenance", getattr(a, "schema_validation_owner", None)),
        getattr(a, "semantic_body_provenance", getattr(a, "semantic_body_owner", None)),
    ]
    for a in registry.schema_assignments()
]
result["record_count"] = len(registry)

# --- contract cases -----------------------------------------------------------------------


def report_rows(report: Any) -> dict[str, Any]:
    return {
        "passed": report.passed,
        "outcomes": [
            [
                o.assignment.case_selector,
                None if o.result is None else [o.result.schema_uri, o.result.version],
                o.expected_valid,
                o.valid,
                o.passed,
                o.f0_validated,
                [p.detail for p in o.problems],
                [
                    [i.instance_path, i.entry_uri, i.keyword_location, i.message]
                    for i in getattr(o.result, "issues", ())
                ],
            ]
            for o in report.outcomes
        ],
        "problems": [[p.code, p.case, p.detail] for p in report.problems],
    }


result["cases_real"] = report_rows(run_cases(fixture))
result["assignments"] = [
    [a.case_selector, a.case_id, a.row_sha256, a.body_selector, a.group] for a in ASSIGNMENTS
]
result["member_order"] = sorted(MEMBER_ORDER.items())


class Forged:
    """The real fixture with one attribute replaced (realm, runtime authority, source)."""

    def __init__(self, real: Any, **changes: Any) -> None:
        self._real, self._changes = real, changes

    def __getattr__(self, name: str) -> Any:
        return self._changes.get(name, getattr(self._real, name))


forged: dict[str, Any] = {}
for label, changes in (
    ("realm", {"realm": "production"}),
    ("runtime", {"runtime_authority": True}),
):
    try:
        forged[label] = report_rows(run_cases(Forged(fixture, **changes)))
    except Exception as exc:
        forged[label] = [type(exc).__name__, str(exc)]
result["cases_forged"] = forged

# --- loader refusals ----------------------------------------------------------------------

raw = source.read_source(source.C202_SOURCE)
refusals: dict[str, Any] = {}
for realm in ("production", "staging", "", "Synthetic-Fixture", "live"):
    for label, call in (
        ("bytes", lambda r=realm: load_bytes(raw, realm=r)),
        ("load", lambda r=realm: load(realm=r, root=Path("/nonexistent"))),
    ):
        try:
            call()
            refusals[f"{label}:{realm}"] = "accepted"
        except Exception as exc:
            refusals[f"{label}:{realm}"] = [type(exc).__name__, exc.code, str(exc)]
for label, data in (
    ("corrupted", raw.replace(b'"0007"', b'"0008"', 1)),
    ("empty", b""),
):
    try:
        load_bytes(data, realm=REALM)
        refusals[label] = "accepted"
    except Exception as exc:
        refusals[label] = [type(exc).__name__, exc.code, str(exc)]
try:
    load(realm=REALM, root=Path("/nonexistent"))
except Exception as exc:
    refusals["wrong-root"] = [type(exc).__name__, exc.code, str(exc)]
result["refusals"] = refusals
result["source"] = [
    source.C202_SOURCE.path,
    source.C202_SOURCE.sha256,
    source.C202_SOURCE.schema_id,
    list(source.C202_SOURCE.selectors),
]
result["evidence_class"] = [fixture.realm, fixture.evidence_class, fixture.runtime_authority]

out.write_text(json.dumps(result, indent=0, default=repr, sort_keys=True))
print(layout, "mutations", len(mutations), "outcomes", len(result["cases_real"]["outcomes"]))
