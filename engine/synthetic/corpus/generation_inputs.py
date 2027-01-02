"""The generation inputs of the approved A3 fixed fixture-consumption binding (A3 is the design
contract that fixes how the synthetic generation fixture is consumed): the exact records/150
wrapper, its four current fields and their complete current reference closure, prepared
statically.

The binding is the operator-approved A3 source amendment
(``docs/design/engine-phase2/A3-fixture-consumption-binding.json``, SHA-256-pinned bytes; the
packet copy is the same JSON value). It is fixed by the fixture owner for exactly the synthetic
E201 A-stateful operation ``arch_c04_4`` and ``E201-backend-fixture-state.json#/records/150``:
nothing here takes a selector, phase, scope or binding from a caller.

``prepare_generation_inputs(corpus)``:

1. reads the pinned binding and checks it names exactly that record, operation, digest rule,
   four consumed selectors and historical field (an altered binding is refused);
2. requires a passed corpus (``FixtureCorpus.passed``, derived and sealed; ADR-033) whose
   records/150 record is the ``CORPUS`` spec, re-hashes to its pinned node SHA-256 and equals,
   with member order, the committed node it re-reads from the pinned bytes; the wrapper used is
   that committed node. It then verifies the entire immutable wrapper body against the binding's
   whole-body digest through the codec *before* mapping any field (A3-WRAPPER-DIGEST);
3. maps exactly the four consumed fields (generation identity, current candidate, required
   accepted vector, complete required validation receipts); a missing field fails preparation;
4. checks the binding's static candidate identities: generation id, manifest digest, the complete
   A:2/B:2 vector and the ordered receipt refs equal the wrapper's, and the candidate body equals
   every ``exact_candidate_equalities`` node (E201 records/149, the E201 journey A3 request, the
   D201 schema example) value for value;
5. resolves every reference reachable from the four fields, transitively, over the declared
   registries with its own ``ReferenceResolver`` over the committed pinned bytes (never the
   corpus's resolver; only the caller's C202 locator, whose every answer is verified, is taken
   from the sealed corpus); any unresolved or conflicting reference fails preparation
   (A3-CURRENT-CLOSURE). Receipt i must resolve to a body whose own ``/artifact`` is receipt i,
   the receipts must resolve to exactly the binding's receipt bodies (a multiset: the binding
   lists them in index order, the wrapper's order is checked by the candidate equality; ADR-033)
   and the vector proof to its causal proof.

The preserved ``/body/scope_vector`` (historical fixture-scope:1 material) is outside this
closure and never mapped: ``resolve_historical_scope_vector`` always raises
``HistoricalScopeUnavailable`` naming the missing ``ContentManifest fixture-content/1`` body, after
confirming no registry holds it (A3-HISTORICAL-UNAVAILABLE); no current AB body substitutes.

Prepared ``GenerationInputs`` are static preparation only: not a validation, an approval token or
a handler success. The scoped generation adapter validates the original D201 accepted-vector,
causal-proof, component, receipt and current-authority invariants; A4 separately executes TX-P.
These five names are the only ones a production module may import from the synthetic realm (the
one exception of the dependency rules). See ADR-031, ADR-033, ADR-070 and ADR-071; owed work:
D-DATA00F1-4.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.codec import (
    BindingError,
    RefError,
    VersionRef,
    fixture_python_json_ascii_sha256,
    typed_problems,
    verify_fixture_identity,
)

from .factory import FixtureCorpus
from .references import ReferenceResolver, Resolution, reference_occurrences
from .sources import (
    D201_FIXTURES,
    E201_JOURNEYS,
    E201_STATE,
    CorpusPointerError,
    CorpusSourceError,
    FixtureDocument,
    LoadedSource,
    committed_documents,
    freeze,
    load,
    read_bytes,
    resolve_pointer,
    thaw,
)
from .specs import CORPUS

A3_BINDING: Final = FixtureDocument(
    "docs/design/engine-phase2/A3-fixture-consumption-binding.json",
    "f7d8407c22505ef3eaf0909d37d6c5abfdd0e3c43c5fa06cf9be55d15d4a04e2",
)
OPERATION: Final = "arch_c04_4"
TARGET_SELECTOR: Final = "/records/150"
# The four consumed current fields, by the binding's own names (fixed; never caller-supplied).
CONSUMED_FIELDS: Final = (
    ("generation_identity", "/body/generation_id"),
    ("current_candidate", "/body/release_candidate"),
    ("required_accepted_vector", "/body/knowledge_vector"),
    ("complete_required_validation_receipts", "/body/component_receipts"),
)
HISTORICAL_SELECTOR: Final = "/body/scope_vector"
GENERATION_INPUTS_QUALIFICATION: Final = (
    "static A3 preparation only: exact wrapper, fixed binding and resolved current closure; not "
    "a validation, approval token, current authority or handler success (DATA03B validates; A4 "
    "executes TX-P)"
)


class GenerationInputsError(ValueError):
    """The generation inputs cannot be prepared exactly (code names the failed obligation)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class HistoricalScopeUnavailable(LookupError):
    """The historical scope_vector's original body is missing: that operation is unavailable."""

    def __init__(self, missing: Mapping[str, str]) -> None:
        super().__init__(
            f"historical {HISTORICAL_SELECTOR} is unavailable: the original "
            f"{missing['kind']}/{missing['id']}@{missing['version']} body is missing"
        )
        self.missing = dict(missing)


@dataclass(frozen=True, slots=True)
class GenerationInputs:
    """The prepared generation inputs (an immutable handle: values held frozen, returned as fresh
    copies)."""

    wrapper_digest: str
    closure: tuple[Resolution, ...]
    _wrapper: Any = field(repr=False)
    _fields: Mapping[str, Any] = field(repr=False)
    qualification: str = GENERATION_INPUTS_QUALIFICATION

    def __post_init__(self) -> None:
        object.__setattr__(self, "_wrapper", freeze(self._wrapper))
        object.__setattr__(self, "_fields", freeze(self._fields))

    def wrapper(self) -> Any:
        """The entire original records/150 wrapper, unchanged (historical fields included)."""
        return thaw(self._wrapper)

    def current(self, name: str) -> Any:
        """One of the four consumed current fields by its binding name (``CONSUMED_FIELDS``)."""
        return thaw(self._fields[name])


def load_binding(data: bytes | None = None) -> Any:
    """The pinned binding (stdlib view) from ``data`` or the committed file; any other bytes, and a
    file that cannot be read, are refused with ``GenerationInputsError('binding-altered')``."""
    try:
        raw = read_bytes(A3_BINDING) if data is None else data
        binding = load(A3_BINDING, raw).plain
    except CorpusSourceError as exc:
        raise GenerationInputsError("binding-altered", str(exc)) from exc
    problems = _binding_problems(binding)
    if problems:
        raise GenerationInputsError("binding-altered", "; ".join(problems))
    return binding


def _binding_problems(binding: Any) -> list[str]:
    """The binding must fix exactly this record, operation and field set (a bypassed hash pin
    still cannot change what is consumed)."""
    try:
        target = binding["target"]
        problems = [
            f"target {name} {target.get(name)!r} != {want!r}"
            for name, want in (
                ("path", E201_STATE.path),
                ("selector", TARGET_SELECTOR),
                ("operation", OPERATION),
                ("digest_rule", "whole_body"),
                ("kind", "generation"),
                ("id", "fixture-generation"),
                ("version", "1"),
            )
            if target.get(name) != want
        ]
        if list(binding["consumed_fields"].items()) != list(CONSUMED_FIELDS):
            problems.append("consumed fields are not exactly the four fixed selectors")
        if binding["historical_field"]["selector"] != HISTORICAL_SELECTOR:
            problems.append("historical field selector differs")
        if binding["historical_field"]["no_substitution"] is not True:
            problems.append("historical field allows substitution")
    except (KeyError, TypeError, AttributeError) as exc:
        return [f"binding shape: {exc!r}"]
    return problems


def prepare_generation_inputs(
    corpus: FixtureCorpus, *, binding_bytes: bytes | None = None
) -> GenerationInputs:
    """Prepare the four current A3 fields from the exact wrapper (see the module doc)."""
    binding = load_binding(binding_bytes)
    target = binding["target"]
    if type(corpus) is not FixtureCorpus:
        raise GenerationInputsError("corpus", f"{type(corpus).__name__} is not a FixtureCorpus")
    location = f"{E201_STATE.path}#{TARGET_SELECTOR}"
    try:
        record = corpus.record(location)
    except LookupError as exc:
        raise GenerationInputsError("wrapper", str(exc)) from exc
    if record.problems:
        raise GenerationInputsError("wrapper", "; ".join(p.detail for p in record.problems))
    if not corpus.passed:  # unsealed, any problem, a caller's validator (ADR-032, ADR-033)
        detail = (
            "; ".join(p.detail for p in corpus.problems) or "not a sealed schema-validated build"
        )
        raise GenerationInputsError("corpus", f"the corpus did not pass: {detail}")
    documents = _pinned_documents()
    wrapper = _committed_wrapper(record, documents)
    # A3-WRAPPER-DIGEST: the entire wrapper body under the binding's whole-body digest, first.
    try:
        ref = VersionRef(target["kind"], target["id"], target["version"], target["body_sha256"])
        if wrapper.get("body_sha256") != target["body_sha256"]:
            raise BindingError("wrapper body_sha256 is not the binding's whole-body digest")
        digest = verify_fixture_identity(ref, wrapper["body"])
    except (BindingError, RefError, KeyError, TypeError, AttributeError) as exc:
        raise GenerationInputsError("wrapper-digest", str(exc)) from exc

    fields: dict[str, Any] = {}
    for name, selector in CONSUMED_FIELDS:
        try:
            fields[name] = copy.deepcopy(resolve_pointer(wrapper, selector))
        except CorpusPointerError as exc:
            raise GenerationInputsError("current-closure", f"missing current field: {exc}") from exc

    try:
        _check_candidate(binding["current_resolution"], fields, documents)
        resolver = _own_resolver(corpus, documents)
        closure = _current_closure(resolver, binding["current_resolution"], fields, documents)
    except (KeyError, TypeError, AttributeError) as exc:  # a binding without its declared shape
        raise GenerationInputsError("binding-altered", f"current_resolution: {exc!r}") from exc
    return GenerationInputs(digest, closure, wrapper, fields)


def _pinned_documents() -> dict[str, LoadedSource]:
    """The pinned source documents, read here from their committed bytes (no caller input)."""
    try:
        return committed_documents()
    except CorpusSourceError as exc:
        raise GenerationInputsError("wrapper", f"pinned sources: {exc}") from exc


def _committed_wrapper(record: Any, documents: Mapping[str, LoadedSource]) -> Any:
    """The committed records/150 node, after checking the corpus record is its ``CORPUS`` spec
    and is the committed node (member order included), and that node re-hashes to the pinned
    node SHA-256 (so the record does too: typed-equal values have one fixture-codec hash)."""
    spec = next(s for s in CORPUS if s.document is E201_STATE and s.selector == TARGET_SELECTOR)
    committed = copy.deepcopy(resolve_pointer(documents[E201_STATE.path].plain, TARGET_SELECTOR))
    body = record.body()
    problems: list[str] = []
    if record.spec is not spec:
        problems.append("the record is not the pinned CORPUS records/150 spec")
    try:
        if fixture_python_json_ascii_sha256(committed) != spec.node_sha256:
            problems.append("the committed node does not hash to the pinned node sha256")
    except BindingError as exc:
        problems.append(str(exc))
    differ = typed_problems(committed, body)
    if differ:
        problems.append(f"the record is not the committed node: {differ}")
    if problems:
        raise GenerationInputsError("wrapper", "; ".join(problems))
    return committed


def _own_resolver(
    corpus: FixtureCorpus, documents: Mapping[str, LoadedSource]
) -> ReferenceResolver:
    """A3's own resolver over the committed pinned bytes. Only the sealed corpus's C202 locator
    is taken, and the resolver verifies every one of its answers (ADR-032). It reads the pinned C202
    document itself."""
    try:
        return ReferenceResolver(documents, corpus.resolver.c202_locator)
    except CorpusSourceError as exc:
        raise GenerationInputsError("wrapper", f"pinned sources: {exc}") from exc


def _check_candidate(
    resolution: Any, fields: Mapping[str, Any], documents: Mapping[str, LoadedSource]
) -> None:
    candidate = resolution["candidate"]
    manifest = fields["current_candidate"]
    checks = (
        (
            "generation id (wrapper and candidate)",
            [fields["generation_identity"], _get(manifest, "generation_id")],
            [candidate["generation_id"]] * 2,
        ),
        ("manifest digest", _get(manifest, "manifest_digest"), candidate["manifest_digest"]),
        ("knowledge vector", fields["required_accepted_vector"], candidate["vector"]),
        (
            "receipts",
            fields["complete_required_validation_receipts"],
            candidate["component_receipts"],
        ),
    )
    problems = [
        f"{name}: {typed_problems(want, have)}"
        for name, have, want in checks
        if typed_problems(want, have)
    ]
    allowed = {d.path for d in (E201_STATE, E201_JOURNEYS, D201_FIXTURES)}
    for equality in resolution["exact_candidate_equalities"]:
        path, selector = equality["path"], equality["selector"]
        if path not in allowed:
            problems.append(f"{path}: not a pinned source")
            continue
        try:
            node = resolve_pointer(documents[path].plain, selector)
        except CorpusPointerError as exc:
            problems.append(f"{path}#{selector}: {exc}")
            continue
        if typed_problems(node, manifest):
            problems.append(f"candidate != {path}#{selector}")
    if problems:
        raise GenerationInputsError("candidate", "; ".join(problems))


def _get(value: Any, name: str) -> Any:
    return value.get(name) if type(value) is dict else None


def _current_closure(
    resolver: ReferenceResolver,
    resolution: Any,
    fields: Mapping[str, Any],
    documents: Mapping[str, LoadedSource],
) -> tuple[Resolution, ...]:
    at = f"{E201_STATE.path}#{TARGET_SELECTOR}"
    start = [
        (f"{at}{selector}{pointer}", ref)
        for name, selector in CONSUMED_FIELDS
        for pointer, ref in reference_occurrences(fields[name])
    ]
    closure = resolver.closure(start)
    failed = [f"{r.at}: {r.status}: {r.detail}" for r in closure if not r.resolved]
    if failed:
        raise GenerationInputsError("current-closure", "; ".join(failed))
    receipts_at = f"{at}/body/component_receipts/"
    by_at = {r.at: r for r in reversed(closure)}  # the first resolution of each occurrence
    receipt_locations: list[str] = []
    for i, receipt in enumerate(fields["complete_required_validation_receipts"]):
        found = by_at.get(f"{receipts_at}{i}")
        problem = "" if found is not None else f"receipt {i} is not in the closure"
        if found is not None:
            receipt_locations.append(found.location)
            problem = _own_artifact_problem(found.location, receipt, documents)
        if problem:
            raise GenerationInputsError("current-closure", f"receipt {i}: {problem}")
    expected = [f"{s['path']}#{s['selector']}" for s in resolution["receipt_body_selectors"]]
    if sorted(receipt_locations) != sorted(expected):  # a multiset (ADR-032 §6, ADR-033)
        raise GenerationInputsError(
            "current-closure", f"receipts resolve to {receipt_locations}, not {expected}"
        )
    proof = resolution["causal_proof"]
    if not any(r.location == f"{proof['path']}#{proof['selector']}" for r in closure):
        raise GenerationInputsError("current-closure", "the causal vector proof is not in closure")
    return closure


def _own_artifact_problem(
    location: str, receipt: Any, documents: Mapping[str, LoadedSource]
) -> str:
    """'' when the committed node at ``location`` carries exactly ``receipt`` as its own
    ``/artifact`` (the explicit receipt-i-to-body-i identity, ADR-033)."""
    path, _, pointer = location.partition("#")
    if path not in documents:
        return f"{location} is not a pinned source location"
    try:
        artifact = resolve_pointer(documents[path].plain, f"{pointer}/artifact")
    except CorpusPointerError as exc:
        return f"{location} has no own /artifact: {exc}"
    differ = typed_problems(artifact, receipt)
    return f"{location}/artifact is not the receipt: {differ}" if differ else ""


def resolve_historical_scope_vector(
    corpus: FixtureCorpus, *, binding_bytes: bytes | None = None
) -> None:
    """Historical replay or interpretation of ``/body/scope_vector``: always unavailable. The
    absence is confirmed with A3's own resolver, so a corpus that did not pass is refused
    (``GenerationInputsError('corpus')``)."""
    binding = load_binding(binding_bytes)
    missing = binding["historical_field"]["missing_body"]
    if type(corpus) is not FixtureCorpus or not corpus.passed:
        raise GenerationInputsError("corpus", "the corpus did not pass")
    resolver = _own_resolver(corpus, _pinned_documents())
    resolution, _ = resolver.resolve(missing, "A3 historical scope_vector")
    if resolution.resolved:  # a body under that identity would be an unpinned substitution
        raise GenerationInputsError(
            "historical-substitution", f"{resolution.location} holds the missing body identity"
        )
    raise HistoricalScopeUnavailable(missing)
