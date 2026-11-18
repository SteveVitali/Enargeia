"""The approved A3 fixed fixture-consumption binding: the exact records/150 wrapper, its four
current fields and their complete current reference closure, prepared statically.

The binding is the operator-approved A3 source amendment
(``docs/design/engine-phase2/A3-fixture-consumption-binding.json``, SHA-256-pinned bytes; the
packet copy is the same JSON value). It is fixed by the fixture owner for exactly the synthetic
E201 A-stateful operation ``arch_c04_4`` and ``E201-backend-fixture-state.json#/records/150``:
nothing here takes a selector, phase, scope or binding from a caller.

``prepare_a3_inputs(corpus)``:

1. reads the pinned binding and checks it names exactly that record, operation, digest rule,
   four consumed selectors and historical field (an altered binding is refused);
2. verifies the entire immutable wrapper body against the binding's whole-body digest through
   FUND02 *before* mapping any field (A3-WRAPPER-DIGEST);
3. maps exactly the four consumed fields (generation identity, current candidate, required
   accepted vector, complete required validation receipts); a missing field fails preparation;
4. checks the binding's static candidate identities: generation id, manifest digest, the complete
   A:2/B:2 vector and the ordered receipt refs equal the wrapper's, and the candidate body equals
   every ``exact_candidate_equalities`` node (E201 records/149, the E201 journey A3 request, the
   D201 schema example) value for value;
5. resolves every reference reachable from the four fields, transitively, over the declared
   registries (``resolution``); any unresolved or conflicting reference fails preparation
   (A3-CURRENT-CLOSURE), and each receipt must resolve to the binding's receipt body and the
   vector proof to its causal proof.

The preserved ``/body/scope_vector`` (historical fixture-scope:1 material) is outside this
closure and never mapped: ``resolve_historical_scope_vector`` always raises
``A3HistoricalUnavailable`` naming the missing ``ContentManifest fixture-content/1`` body, after
confirming no registry holds it (A3-HISTORICAL-UNAVAILABLE); no current AB body substitutes.

A prepared ``A3GenerationInputs`` is static preparation only: it is not a validation, an approval
token or a handler success. DATA03B's scoped adapter validates the original D201 accepted-vector,
causal-proof, component, receipt and current-authority invariants; A4 separately executes TX-P
(D-DATA00F1-4).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from engine.foundation.fund02.producers import BindingError, verify_fixture_identity
from engine.foundation.fund02.refs import RefError, VersionRef

from .factory import FixtureCorpus
from .resolution import Resolution, reference_occurrences
from .sources import (
    D201_FIXTURES,
    E201_JOURNEYS,
    E201_STATE,
    FixtureDocument,
    FixtureSourceError,
    PointerError,
    freeze,
    load,
    read_bytes,
    resolve_pointer,
    thaw,
    typed_problems,
)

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
QUALIFICATION: Final = (
    "static A3 preparation only: exact wrapper, fixed binding and resolved current closure; not "
    "a validation, approval token, current authority or handler success (DATA03B validates; A4 "
    "executes TX-P)"
)


class A3PreparationError(ValueError):
    """The A3 inputs cannot be prepared exactly (code names the failed obligation)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class A3HistoricalUnavailable(LookupError):
    """The historical scope_vector's original body is missing: that operation is unavailable."""

    def __init__(self, missing: Mapping[str, str]) -> None:
        super().__init__(
            f"historical {HISTORICAL_SELECTOR} is unavailable: the original "
            f"{missing['kind']}/{missing['id']}@{missing['version']} body is missing"
        )
        self.missing = dict(missing)


@dataclass(frozen=True, slots=True)
class A3GenerationInputs:
    """The prepared A3 inputs (immutable handle: values held frozen, returned as fresh copies)."""

    wrapper_digest: str
    closure: tuple[Resolution, ...]
    _wrapper: Any = field(repr=False)
    _fields: Mapping[str, Any] = field(repr=False)
    qualification: str = QUALIFICATION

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
    """The pinned binding (stdlib view) from ``data`` or the committed file; any other bytes are
    refused with ``A3PreparationError('binding-altered')``."""
    raw = read_bytes(A3_BINDING) if data is None else data
    try:
        binding = load(A3_BINDING, raw).plain
    except FixtureSourceError as exc:
        raise A3PreparationError("binding-altered", str(exc)) from exc
    problems = _binding_problems(binding)
    if problems:
        raise A3PreparationError("binding-altered", "; ".join(problems))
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


def prepare_a3_inputs(
    corpus: FixtureCorpus, *, binding_bytes: bytes | None = None
) -> A3GenerationInputs:
    """Prepare the four current A3 fields from the exact wrapper (see the module doc)."""
    binding = load_binding(binding_bytes)
    target = binding["target"]
    record = corpus.record(f"{E201_STATE.path}#{TARGET_SELECTOR}")
    if record.problems:
        raise A3PreparationError("wrapper", "; ".join(p.detail for p in record.problems))
    if not corpus.passed:  # a corpus with any problem or a caller's validator (ADR-032)
        detail = "; ".join(p.detail for p in corpus.problems) or "not validated by f0_validator()"
        raise A3PreparationError("corpus", f"the corpus did not pass: {detail}")
    wrapper = record.body()
    # A3-WRAPPER-DIGEST: the entire wrapper body under the binding's whole-body digest, first.
    try:
        ref = VersionRef(target["kind"], target["id"], target["version"], target["body_sha256"])
        if wrapper.get("body_sha256") != target["body_sha256"]:
            raise BindingError("wrapper body_sha256 is not the binding's whole-body digest")
        digest = verify_fixture_identity(ref, wrapper["body"])
    except (BindingError, RefError, KeyError, TypeError, AttributeError) as exc:
        raise A3PreparationError("wrapper-digest", str(exc)) from exc

    fields: dict[str, Any] = {}
    for name, selector in CONSUMED_FIELDS:
        try:
            fields[name] = copy.deepcopy(resolve_pointer(wrapper, selector))
        except PointerError as exc:
            raise A3PreparationError("current-closure", f"missing current field: {exc}") from exc

    try:
        _check_candidate(binding["current_resolution"], fields)
        closure = _current_closure(corpus, binding["current_resolution"], fields)
    except (KeyError, TypeError, AttributeError) as exc:  # a binding without its declared shape
        raise A3PreparationError("binding-altered", f"current_resolution: {exc!r}") from exc
    return A3GenerationInputs(digest, closure, wrapper, fields)


def _check_candidate(resolution: Any, fields: Mapping[str, Any]) -> None:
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
    documents = {d.path: d for d in (E201_STATE, E201_JOURNEYS, D201_FIXTURES)}
    for equality in resolution["exact_candidate_equalities"]:
        path, selector = equality["path"], equality["selector"]
        document = documents.get(path)
        if document is None:
            problems.append(f"{path}: not a pinned source")
            continue
        try:
            node = resolve_pointer(load(document, read_bytes(document)).plain, selector)
        except (PointerError, FixtureSourceError) as exc:
            problems.append(f"{path}#{selector}: {exc}")
            continue
        if typed_problems(node, manifest):
            problems.append(f"candidate != {path}#{selector}")
    if problems:
        raise A3PreparationError("candidate", "; ".join(problems))


def _get(value: Any, name: str) -> Any:
    return value.get(name) if type(value) is dict else None


def _current_closure(
    corpus: FixtureCorpus, resolution: Any, fields: Mapping[str, Any]
) -> tuple[Resolution, ...]:
    at = f"{E201_STATE.path}#{TARGET_SELECTOR}"
    start = [
        (f"{at}{selector}{pointer}", ref)
        for name, selector in CONSUMED_FIELDS
        for pointer, ref in reference_occurrences(fields[name])
    ]
    closure = corpus.resolver.closure(start)
    failed = [f"{r.at}: {r.status}: {r.detail}" for r in closure if not r.resolved]
    if failed:
        raise A3PreparationError("current-closure", "; ".join(failed))
    receipts_at = f"{at}/body/component_receipts/"
    receipt_locations = [
        r.location
        for r in closure
        if r.at.startswith(receipts_at) and r.at.count("/") == receipts_at.count("/")
    ]
    expected = [f"{s['path']}#{s['selector']}" for s in resolution["receipt_body_selectors"]]
    if sorted(receipt_locations) != sorted(expected) or len(receipt_locations) != len(expected):
        raise A3PreparationError(
            "current-closure", f"receipts resolve to {receipt_locations}, not {expected}"
        )
    proof = resolution["causal_proof"]
    if not any(r.location == f"{proof['path']}#{proof['selector']}" for r in closure):
        raise A3PreparationError("current-closure", "the causal vector proof is not in closure")
    return closure


def resolve_historical_scope_vector(
    corpus: FixtureCorpus, *, binding_bytes: bytes | None = None
) -> None:
    """Historical replay or interpretation of ``/body/scope_vector``: always unavailable."""
    binding = load_binding(binding_bytes)
    missing = binding["historical_field"]["missing_body"]
    resolution, _ = corpus.resolver.resolve(missing, "A3 historical scope_vector")
    if resolution.resolved:  # a body under that identity would be an unpinned substitution
        raise A3PreparationError(
            "historical-substitution", f"{resolution.location} holds the missing body identity"
        )
    raise A3HistoricalUnavailable(missing)
