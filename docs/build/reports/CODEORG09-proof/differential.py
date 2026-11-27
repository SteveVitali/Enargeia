"""Base-vs-head differential of the schema registry, validator, C202 cases and DATA00F1 corpus.

Usage: python -I differential.py {base|head} OUT.json   (run with the tree's own interpreter)
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

mode, out = sys.argv[1], sys.argv[2]

import engine  # noqa: E402
from engine.codec import JsonNumber, encode  # noqa: E402
from engine.data import data00f1  # noqa: E402
from engine.data.data00f0 import run_c202_adapter  # noqa: E402
from engine.semantics import sem00f  # noqa: E402

if mode == "base":
    from engine.data.data00f0.validator import instance_problems, pattern_inventory
    from engine.data.data00j0 import j0_registry

    from engine.data.data00f0 import InstanceError, f0_registry, f0_validator, json_instance

    registry, validator = f0_registry(), f0_validator()
    j0 = j0_registry()
    j0_same = all(a is b for a, b in zip(registry.entries()[: len(j0)], j0.entries(), strict=True))
    provenance = lambda e: e.registrar  # noqa: E731
else:
    from engine.schemas import (
        InstanceError,
        instance_problems,
        json_instance,
        schema_registry,
        schema_validator,
    )
    from engine.schemas.validator import pattern_inventory

    registry, validator = schema_registry(), schema_validator()
    j0_same = True
    provenance = lambda e: e.provenance  # noqa: E731

result: dict[str, Any] = {"engine_file": engine.__file__}
result["identity"] = {
    "validator.registry is registry": validator.registry is registry,
    "registry singleton": registry is (f0_registry() if mode == "base" else schema_registry()),
    "validator singleton": validator is (f0_validator() if mode == "base" else schema_validator()),
    "j0 entries identical": j0_same,
}


def h(value: Any) -> str:
    return hashlib.sha256(encode(value)).hexdigest()


result["registry"] = {
    "len": len(registry),
    "provenances": list(dict.fromkeys(provenance(e) for e in registry)),
    "documents": [[d.path, d.uri, d.version, d.sha256, d.root] for d in registry.documents],
    "entries": [
        [
            e.uri,
            e.path,
            e.selector,
            e.version,
            e.digest,
            provenance(e),
            e.fragment,
            h(e.body()),
            list(map(list, e.refs())),
        ]
        for e in registry
    ],
    "closure": registry.closure_problems(),
    "refs": [
        [e.uri, ref, (t := registry.resolve_ref(e, ref)).entry.uri, t.pointer]
        for e in registry
        for _, ref in e.refs()
    ],
}
result["validator"] = {
    "meta": validator.meta_schema_problems(),
    "ref_agreement": validator.ref_agreement_problems(),
    "patterns": [list(p) for p in pattern_inventory(registry)],
}


def issue_tree(issue: Any) -> list[Any]:
    return [
        issue.instance_path,
        issue.schema_path,
        issue.keyword,
        issue.message,
        issue.entry_uri,
        issue.keyword_location,
        [issue_tree(a) for a in issue.alternatives],
    ]


def outcome(callable_: Any) -> Any:
    try:
        r = callable_()
    except Exception as exc:  # recorded as data
        return ["raised", type(exc).__name__, str(exc)]
    return [
        "result",
        r.schema_uri,
        r.version,
        r.digest,
        r.qualification,
        [issue_tree(i) for i in r.issues],
    ]


GENERIC: list[Any] = [
    None,
    True,
    0,
    -1,
    1.5,
    "x",
    "",
    [],
    [1, "a"],
    {},
    {"kind": "x"},
    {"id": "", "version": 1},
    {"algorithm": "sha256", "hex": "0" * 64},
]
memo_diffs = 0
generic: list[Any] = []
for entry in registry:
    for instance in GENERIC:
        generic.append(
            [entry.uri, outcome(lambda i=instance, e=entry: validator.validate_entry(i, e))]
        )
        if validator.validate_entry(instance, entry) != validator._unmemoized_result(
            instance, entry
        ):
            memo_diffs += 1
result["generic"] = generic


class S(str):
    pass


class D(dict):  # type: ignore[type-arg]
    pass


cyclic: list[Any] = []
cyclic.append(cyclic)
shared = {"a": 1}
deep: Any = []
for _ in range(129):
    deep = [deep]
ADVERSARIAL: dict[str, Any] = {
    "lone-surrogate": "\ud800",
    "surrogate-key": {"\udfff": 1},
    "str-subclass": S("x"),
    "dict-subclass": D(a=1),
    "depth-129": deep,
    "int-over-limit": 10**4400,
    "int-at-limit": 10**4299,
    "cycle": cyclic,
    "shared": [shared, shared],
    "nan": float("nan"),
    "inf": float("inf"),
    "tuple": (1, 2),
    "bytes": b"x",
    "jsonnumber": JsonNumber(negative=False, digits="1", exponent=0),
    "nonstr-key": {1: 2},
}
targets = [registry.entries()[i] for i in (0, 25, 60, 114, 150, 179)]
result["adversarial"] = [
    [
        name,
        t.uri,
        outcome(lambda v=value, t=t: validator.validate_entry(v, t)),
        instance_problems(value) if name != "x" else None,
    ]
    for name, value in ADVERSARIAL.items()
    for t in targets
]
CONVERT = {
    "0.1": JsonNumber(False, "1", -1),
    "0.5": JsonNumber(False, "5", -1),
    "1e4200": JsonNumber(False, "1", 4200),
    "1e5000": JsonNumber(False, "1", 5000),
    "7": JsonNumber(False, "7", 0),
    "1e-5000": JsonNumber(False, "1", -5000),
    "list": [JsonNumber(False, "2", 0), "\ud800"],
}


def convert(value: Any) -> Any:
    try:
        return ["ok", repr(json_instance(value))[:200]]
    except InstanceError as exc:
        return ["InstanceError", str(exc)]
    except Exception as exc:
        return ["raised", type(exc).__name__, str(exc)]


result["json_instance"] = {k: convert(v) for k, v in CONVERT.items()}
fixture = sem00f.load_fixture(realm=sem00f.REALM)
report = run_c202_adapter(fixture)
cases = []
for o in report.outcomes:
    cases.append(
        [
            o.assignment.case_id,
            o.passed,
            o.valid,
            o.expected_valid,
            [list(map(str, (p.code, p.case, p.detail))) for p in o.problems],
            None if o.result is None else outcome(lambda o=o: o.result),
        ]
    )
    if o.result is not None and o.assignment is not None:
        pass
result["c202"] = {
    "passed": report.passed,
    "count": len(report.outcomes),
    "cases": cases,
    "problems": [list(map(str, (p.code, p.case, p.detail))) for p in report.problems],
}
corpus = data00f1.build_corpus(fixture)
result["corpus"] = {
    "passed": corpus.passed,
    "problems": [str(p) for p in corpus.problems],
    "records": [
        [
            r.spec.document.path,
            r.spec.selector,
            None
            if getattr(r, "schema_result", None) is None
            else outcome(lambda r=r: r.schema_result),
        ]
        for r in corpus.records
    ],
}
result["memo_diffs"] = memo_diffs
with open(out, "w") as handle:
    json.dump(result, handle, indent=0, sort_keys=True, default=repr)
print(
    mode,
    "entries",
    len(registry),
    "generic",
    len(generic),
    "cases",
    len(cases),
    "memo_diffs",
    memo_diffs,
    "engine",
    engine.__file__,
)
