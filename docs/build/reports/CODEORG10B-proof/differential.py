"""Base-vs-head differential of the fixture corpus and generation inputs (CODEORG10B evidence).

Usage: python differential.py <checkout root> <base|head> <out.json>
Runs from the given checkout (inserted first on sys.path; engine.__file__ is recorded).
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib
import json
import sys
from pathlib import Path
from typing import Any

root = Path(sys.argv[1]).resolve()
layout = sys.argv[2]
out = Path(sys.argv[3])
sys.path.insert(0, str(root))

import engine  # noqa: E402

assert Path(engine.__file__).resolve() == root / "engine" / "__init__.py", engine.__file__

if layout == "base":
    pkg = importlib.import_module("engine.data.data00f1")
    factory = importlib.import_module("engine.data.data00f1.factory")
    specs = importlib.import_module("engine.data.data00f1.corpus")
    gen = importlib.import_module("engine.data.data00f1.a3")
    refs = importlib.import_module("engine.data.data00f1.resolution")
    sources = importlib.import_module("engine.data.data00f1.sources")
    N = {
        "prepare": gen.prepare_a3_inputs,
        "historical": gen.resolve_historical_scope_vector,
        "inventory": factory.inventory_problems,
        "validated": "f0_validated",
        "Error": gen.A3PreparationError,
        "Unavailable": gen.A3HistoricalUnavailable,
        "SourceError": sources.FixtureSourceError,
        "QUAL": factory.QUALIFICATION,
        "GQUAL": gen.QUALIFICATION,
    }
else:
    pkg = importlib.import_module("engine.synthetic.corpus")
    factory = importlib.import_module("engine.synthetic.corpus.factory")
    specs = importlib.import_module("engine.synthetic.corpus.specs")
    gen = importlib.import_module("engine.synthetic.corpus.generation_inputs")
    refs = importlib.import_module("engine.synthetic.corpus.references")
    sources = importlib.import_module("engine.synthetic.corpus.sources")
    N = {
        "prepare": pkg.prepare_generation_inputs,
        "historical": pkg.resolve_historical_scope_vector,
        "inventory": pkg.corpus_inventory_problems,
        "validated": "schema_validated",
        "Error": pkg.GenerationInputsError,
        "Unavailable": pkg.HistoricalScopeUnavailable,
        "SourceError": pkg.CorpusSourceError,
        "QUAL": pkg.CORPUS_QUALIFICATION,
        "GQUAL": pkg.GENERATION_INPUTS_QUALIFICATION,
    }

from engine.synthetic import review_journey  # noqa: E402

journey = review_journey.load_journey(realm="synthetic-fixture")
result: dict[str, Any] = {"engine_file": engine.__file__, "layout": layout}


def sha(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=False).encode()).hexdigest()


def res(r: Any) -> list[Any]:
    return [r.at, list(r.ref), r.form, str(r.status), r.registry, r.location, r.detail]


def outcome(call: Any) -> Any:
    try:
        value = call()
    except Exception as exc:  # recorded as data
        return {
            "raised": type(exc).__name__,
            "code": getattr(exc, "code", None),
            "message": str(exc),
            "missing": getattr(exc, "missing", None),
        }
    return {"returned": repr(value)[:200]}


def corpus_view(c: Any) -> dict[str, Any]:
    return {
        "passed": c.passed,
        "validated": getattr(c, N["validated"]),
        "qualification": c.qualification,
        "problems": [[p.code, p.record, p.detail] for p in c.problems],
        "records": [
            {
                "location": r.location,
                "identity_digest": r.identity_digest,
                "schema": None
                if r.schema_result is None
                else [r.schema_result.valid, [i.message for i in r.schema_result.issues]],
                "references": [res(x) for x in r.references],
                "problems": [[p.code, p.record, p.detail] for p in r.problems],
                "body": sha(r.body()),
            }
            for r in c.records
        ],
        "unresolved": [res(x) for x in c.unresolved()],
    }


result["CORPUS"] = [
    {
        "location": s.location,
        "node_sha256": s.node_sha256,
        "identity": str(s.identity),
        "semantic_owner": getattr(s, "semantic_owner", None) or s.semantic_owner_provenance,
        "consumers": list(getattr(s, "consumers", None) or s.consumers_provenance),
        "schema": None if s.schema is None else [s.schema.uri, s.schema.target, s.schema.basis],
        "note": s.note,
        "inner_artifact": s.inner_artifact,
    }
    for s in specs.CORPUS
]
result["EXPECTED_UNRESOLVED"] = {k: [str(v[0]), v[1]] for k, v in factory.EXPECTED_UNRESOLVED.items()}
result["KEY_ORDER_RELAXED"] = {
    f"{k[0]}#{k[1]}": sorted(v) for k, v in specs.KEY_ORDER_RELAXED.items()
}
result["REGISTRY_ORDER"] = list(refs.REGISTRY_ORDER)
result["SOURCE_DOCUMENTS"] = [[d.path, d.sha256] for d in sources.SOURCE_DOCUMENTS]
result["A3_BINDING"] = [gen.A3_BINDING.path, gen.A3_BINDING.sha256]
result["qualifications"] = [N["QUAL"], N["GQUAL"]]

corpus = factory.build_corpus(journey)
result["corpus"] = corpus_view(corpus)

# A3 inputs
inputs = N["prepare"](corpus)
result["generation_inputs"] = {
    "wrapper_digest": inputs.wrapper_digest,
    "closure": [res(x) for x in inputs.closure],
    "closure_registries": sorted(
        {r: sum(1 for x in inputs.closure if x.registry == r) for r in refs.REGISTRY_ORDER}.items()
    ),
    "wrapper": sha(inputs.wrapper()),
    "fields": {name: sha(inputs.current(name)) for name, _ in gen.CONSUMED_FIELDS},
    "qualification": inputs.qualification,
}
result["historical"] = outcome(lambda: N["historical"](corpus))

# Refusals
binding = (root / gen.A3_BINDING.path).read_bytes()
copied = dataclasses.replace(corpus)
result["refusals"] = {
    "prepare-copy": outcome(lambda: N["prepare"](copied)),
    "prepare-not-corpus": outcome(lambda: N["prepare"](object())),
    "prepare-altered-binding": outcome(lambda: N["prepare"](corpus, binding_bytes=binding + b" ")),
    "historical-copy": outcome(lambda: N["historical"](copied)),
    "historical-not-corpus": outcome(lambda: N["historical"]("x")),
    "historical-altered-binding": outcome(
        lambda: N["historical"](corpus, binding_bytes=binding[:-2])
    ),
    "build-not-a-mapping": outcome(lambda: factory.build_corpus(journey, sources=[])),
    "build-missing-source": outcome(lambda: factory.build_corpus(journey, sources={})),
    "build-not-specs": outcome(lambda: factory.build_corpus(journey, corpus=[object()])),
    "build-not-sequence": outcome(lambda: factory.build_corpus(journey, corpus=3)),
}
docs = {d.path: (root / d.path).read_bytes() for d in sources.SOURCE_DOCUMENTS}
for d in sources.SOURCE_DOCUMENTS:
    changed = {**docs, d.path: docs[d.path] + b"\n"}
    result["refusals"][f"build-changed-{d.path}"] = outcome(
        lambda changed=changed: factory.build_corpus(journey, sources=changed)
    )
    result["refusals"][f"build-bytearray-{d.path}"] = outcome(
        lambda d=d: factory.build_corpus(journey, sources={**docs, d.path: bytearray(docs[d.path])})
    )


class Fake:
    def __init__(self, **kw: Any) -> None:
        self.realm = kw.get("realm", journey.realm)
        self.runtime_authority = kw.get("runtime_authority", journey.runtime_authority)
        self.parsed = kw.get("parsed", journey.parsed)
        self.registry = journey.registry


result["refusals"]["build-realm"] = outcome(lambda: factory.build_corpus(Fake(realm="x")))
result["refusals"]["build-authority"] = outcome(
    lambda: factory.build_corpus(Fake(runtime_authority=True))
)

# Non-pinned builds (materialized, never pass)
from engine.schemas import SchemaValidator, schema_registry  # noqa: E402

result["caller-validator"] = corpus_view(
    factory.build_corpus(journey, validator=SchemaValidator(schema_registry()))
)
result["subset"] = corpus_view(factory.build_corpus(journey, corpus=specs.CORPUS[:3]))
result["repeated"] = corpus_view(
    factory.build_corpus(journey, corpus=(*specs.CORPUS, specs.CORPUS[0]))
)

# Inventory oracle
companion = json.loads(
    (root / "docs/build/planning/v09/packets/DATA00F1/companion.json").read_bytes()
)
selections = [
    {"path": s.document.path, "selector": s.selector, "body": r.body()}
    for s, r in zip(specs.CORPUS, corpus.records, strict=True)
]
cases: dict[str, Any] = {
    "exact": selections,
    "drop": selections[1:],
    "extra": [*selections, {"path": "x", "selector": "/y", "body": 1}],
    "repeat": [*selections, selections[0]],
    "swap": [selections[1], selections[0], *selections[2:]],
    "body": [{**selections[0], "body": {"changed": True}}, *selections[1:]],
    "string": "not a list",
    "entry": [1, 2],
}
result["inventory"] = {k: N["inventory"](v, corpus) for k, v in cases.items()}
result["inventory"]["not-corpus"] = N["inventory"](selections, copied.__class__.__name__)

# Per-record mutation with the file pin bypassed (like the tests' ``rebuild``)
mutations: dict[str, Any] = {}
original_documents = factory.SOURCE_DOCUMENTS
try:
    for spec in specs.CORPUS:
        doc = json.loads(docs[spec.document.path])
        node = doc
        parts = [p for p in spec.selector.split("/")[1:]]
        for p in parts:
            node = node[int(p)] if isinstance(node, list) else node[p]
        key = next(iter(node))
        node["x_mutated"] = 1
        data = json.dumps(doc, indent=2).encode() + b"\n"
        bypass = tuple(
            sources.FixtureDocument(d.path, hashlib.sha256(data).hexdigest())
            if d.path == spec.document.path
            else d
            for d in original_documents
        )
        factory.SOURCE_DOCUMENTS = bypass
        built = factory.build_corpus(journey, sources={**docs, spec.document.path: data})
        mutations[spec.location] = {
            "passed": built.passed,
            "problems": [[p.code, p.record, p.detail] for p in built.problems],
        }
        factory.SOURCE_DOCUMENTS = original_documents
finally:
    factory.SOURCE_DOCUMENTS = original_documents
result["mutations"] = mutations

# Resolver on sample references
resolver = corpus.resolver
samples = [
    {"kind": "x", "id": "y", "version": "1", "digest": "0" * 64},
    {"kind": "x"},
    "not-a-ref",
] + [ref for _, ref in refs.reference_occurrences(corpus.records[0].body())][:5]
result["resolver"] = [res(resolver.resolve(s, "sample")[0]) for s in samples]

from engine.synthetic import contract_cases  # noqa: E402

report = contract_cases.check_contract_cases(journey)
result["contract_cases"] = {
    "passed": report.passed,
    "outcomes": [repr(o)[:400] for o in report.outcomes],
    "count": len(report.outcomes),
}
out.write_text(json.dumps(result, indent=1, sort_keys=True))
print("wrote", out, "engine", engine.__file__)
