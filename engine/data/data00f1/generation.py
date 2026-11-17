"""The approved A3 binding: the complete E201 ``/records/150`` generation wrapper and its fixed
current fields, prepared statically for the synthetic A-stateful operation ``arch_c04_4``.

``GENERATION_BINDING`` is fixed by the fixture owner (this module) exactly as the operator-approved
A3 binding states it (``docs/design/engine-phase2/A3-fixture-consumption-binding.json``; a test
proves every value). ``prepare_generation(corpus, fixture, operation="arch_c04_4")`` takes no
selector, phase or scope: the caller cannot choose a field, downgrade, or ask for a historical
field as current input, and a caller-supplied binding that differs from the fixed one is refused.

Preparation, in order, every failure refusing (``GenerationPreparationError``, all problems):

1. the wrapper is the corpus record ``/records/150``, kept entire (every member and the
   historical ``/body/scope_vector`` unchanged), and its whole body hashes to the pinned
   ``body_sha256`` (``A3-WRAPPER-DIGEST``) before any field is mapped;
2. the four consumed fields exist (``/body/generation_id``, ``/body/release_candidate``,
   ``/body/knowledge_vector``, ``/body/component_receipts``) and every reference reachable from
   them resolves, transitively, to an exact verified body (``resolver``; ``A3-CURRENT-CLOSURE``);
3. the static identity equalities the binding lists hold: the candidate equals E201
   ``/records/149/body``, the E201-journeys A4 ``release_manifest`` and D201
   ``/schema_examples/13/instance`` exactly; its manifest digest, generation id, A:2/B:2 vector,
   scope-vector projection, ordered component receipts, the causal proof's vector
   (``/correction_registry/10``) agree, and each component's receipt resolves at the binding's
   receipt body (``/correction_registry/13``-``16``) whose ``snapshot_id``, ``component_digest``
   and ``vector`` equal that component's ``snapshot_id``, ``digest`` and the knowledge vector
   (static identity agreement; the receipt ``status`` and actual built data stay DATA03B's).
   Unversioned ``{id, version}`` references are not fixture identities: they are allowed only
   inside ``/body/release_candidate/publish_attempt`` (F1 request-scope, decision, lineage and
   retention versions: current authority, resolved by FUND04/OPS03 and checked by A4's TX-P),
   are listed in ``GenerationInput.policy_version_refs`` and never resolved here.
   The wrapper's ``state_after_validate`` and ``required_components_complete`` are retained
   oracle metadata and are never consulted.

``historical_resolution`` is the only path for ``/body/scope_vector``: it walks that field's
complete closure, whose only failure must be the missing ``ContentManifest/fixture-content@1``
body at the binding's four references; that body stays unavailable (``HistoricalUnavailable``),
with no current A2/B2 content substituted (``A3-HISTORICAL-UNAVAILABLE``).

A prepared ``GenerationInput`` identifies the exact static candidate only. It is not A3 success:
DATA03B's adapter still validates the original D201 vector/causal/component/schema/receipt and
current-authority invariants, and A4 still runs every TX-P policy, root, fence/cancel and
expected-prior-head check. No ready transition, receipt, publish head, outbox, approval token,
public field or selector mechanism is produced (D-DATA00F1-1).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, NoReturn

from engine.data.data00f0 import f0_validator, json_instance, require_fixture
from engine.data.data00j0.pointer import PointerError, escape, resolve_pointer, value_problems
from engine.foundation.fund02.cjson import Json
from engine.foundation.fund02.producers import BindingError
from engine.foundation.fund02.refs import VersionRef

from .factory import FixtureCorpus
from .resolver import C202RegistryLike, ClosureError, Resolved
from .resolver import fixture_identity as _fixture_identity
from .sources import D201_FIXTURES, E201_JOURNEYS, E201_STATE, FixtureDocument

QUALIFICATION: Final = (
    "static A3 fixture preparation only: the exact wrapper, its whole-body digest, the fixed "
    "current fields and their resolved reference closure; not A3 success, no ready transition, "
    "receipt, publish head, outbox, approval or current authority"
)


class GenerationBindingError(ValueError):
    """The operation or consumption binding is not the fixed A3 one."""


class GenerationPreparationError(ValueError):
    """The fixed A3 input cannot be prepared exactly; every problem is listed."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__("; ".join(self.problems[:8]))


class HistoricalUnavailable(LookupError):
    """A historical (non-current) body is unavailable; the requested operation is blocked."""

    def __init__(self, missing: VersionRef, references: Sequence[str]) -> None:
        self.missing = missing
        self.references = tuple(references)
        super().__init__(
            f"unavailable: {missing.kind}/{missing.id}@{missing.version} ({missing.digest}) has no "
            f"exact body; referenced at {', '.join(self.references)}; no substitute is used"
        )


def _ref(kind: str, id: str, digest: str) -> VersionRef:
    return VersionRef(kind, id, "1", digest)


@dataclass(frozen=True, slots=True)
class GenerationBinding:
    """The fixed A3 synthetic fixture-consumption binding (operator-approved values)."""

    operation: str
    document: FixtureDocument
    selector: str
    kind: str
    id: str
    version: str
    schema_ref: None
    digest_rule: str
    body_sha256: str
    consumed_fields: tuple[tuple[str, str], ...]
    historical_field: str
    missing_body: VersionRef
    historical_references: tuple[tuple[FixtureDocument, str], ...]
    manifest_digest: str
    generation_id: str
    vector: tuple[tuple[str, int], ...]
    component_receipts: tuple[VersionRef, ...]
    candidate_equalities: tuple[tuple[FixtureDocument, str], ...]
    causal_proof: tuple[FixtureDocument, str]
    receipt_bodies: tuple[tuple[FixtureDocument, str], ...]


GENERATION_BINDING: Final = GenerationBinding(
    operation="arch_c04_4",
    document=E201_STATE,
    selector="/records/150",
    kind="generation",
    id="fixture-generation",
    version="1",
    schema_ref=None,
    digest_rule="whole_body",
    body_sha256="5d66c8be9602078f44a3b1eb8806a12c572293856f160c4cf292399c85c5392c",
    consumed_fields=(
        ("generation_identity", "/body/generation_id"),
        ("current_candidate", "/body/release_candidate"),
        ("required_accepted_vector", "/body/knowledge_vector"),
        ("complete_required_validation_receipts", "/body/component_receipts"),
    ),
    historical_field="/body/scope_vector",
    missing_body=_ref(
        "ContentManifest",
        "fixture-content",
        "765b0b2f597ac24e1fb235994cecab9d1502a90287011d3a3c7a296da3d07a59",
    ),
    historical_references=tuple(
        (D201_FIXTURES, f"/registry_additions/{n}/body/canonical_manifest") for n in (9, 12, 15, 18)
    ),
    manifest_digest="1f8fec31f6d891be37453c680a259ab31a4c0255c21cce85da47402714dac411",
    generation_id="fixture-generation-1",
    vector=(("A", 2), ("B", 2)),
    component_receipts=(
        _ref(
            "ValidationReceipt",
            "AB2-canonical_manifest-validated",
            "c00d8e26b2926fd4ae10c7d889419e48ee53f9bdf99ccbdfa2f4c0f6e8ff532d",
        ),
        _ref(
            "ValidationReceipt",
            "AB2-key_index-validated",
            "a0c767cb7f2d9db84320d1fd7bc4e0d50f68e979a847b75458f92f7c9060c86d",
        ),
        _ref(
            "ValidationReceipt",
            "AB2-lineage_index-validated",
            "8ce5158122485741e0b297c17c0959181f9ae4225bb3a04e8e078ab185aaac9e",
        ),
        _ref(
            "ValidationReceipt",
            "AB2-pg_serving-validated",
            "fe832eb9e197af1af152bfb5d0e16f0b52f0062b26a71e259ad6939844e43095",
        ),
    ),
    candidate_equalities=(
        (E201_STATE, "/records/149/body"),
        (E201_JOURNEYS, "/stateful_slices/0/steps/5/request/body/input/release_manifest"),
        (D201_FIXTURES, "/schema_examples/13/instance"),
    ),
    causal_proof=(D201_FIXTURES, "/correction_registry/10"),
    receipt_bodies=tuple((D201_FIXTURES, f"/correction_registry/{n}") for n in (13, 14, 15, 16)),
)


@dataclass(frozen=True, slots=True)
class GenerationInput:
    """The prepared static A3 input: the entire wrapper, the fixed fields and their closure."""

    binding: GenerationBinding
    wrapper_digest: str
    closure: tuple[tuple[str, Resolved], ...]
    policy_version_refs: tuple[str, ...]  # unversioned {id, version} refs, not resolved here
    _wrapper: Json = field(repr=False)
    qualification: str = QUALIFICATION

    def wrapper(self) -> Json:
        """A deep copy of the complete original wrapper (historical field included)."""
        return copy.deepcopy(self._wrapper)

    def consumed(self) -> dict[str, Json]:
        """Deep copies of exactly the four fixed current fields, by binding name."""
        return {
            name: copy.deepcopy(resolve_pointer(self._wrapper, pointer))
            for name, pointer in self.binding.consumed_fields
        }


def _differs(a: Json, b: Json, where: str) -> list[str]:
    """Strict typed difference (value, type, key and array order, null) of two exact values."""
    return [f"{where}: {p}" for p in value_problems(a, json_instance(b))]


def _against(exact: Json, plain: Any, where: str) -> list[str]:
    """Strict typed difference of an exact value from a plain value built here."""
    return [f"{where}: {p}" for p in value_problems(exact, plain)]


AUTHORITY_SCOPE: Final = "/body/release_candidate/publish_attempt/"


def _unversioned(root: Json, at: str) -> list[str]:
    """Locations of exact ``{id, version}`` objects (unversioned version refs) under ``root``."""
    found: list[str] = []
    stack: list[tuple[str, Json]] = [(at, root)]
    while stack:
        here, node = stack.pop()
        if isinstance(node, dict):
            if set(node) == {"id", "version"}:
                found.append(here)
                continue
            stack.extend((f"{here}/{escape(k)}", v) for k, v in node.items())
        elif isinstance(node, list):
            stack.extend((f"{here}/{i}", v) for i, v in enumerate(node))
    return sorted(found)


def generation_problems(
    wrapper: Json, corpus: FixtureCorpus, c202: C202RegistryLike
) -> tuple[list[str], tuple[tuple[str, Resolved], ...], tuple[str, ...]]:
    """Every reason ``wrapper`` is not exactly preparable as the fixed A3 input (steps 1-3 of the
    module doc, minus the provenance and pinned-digest checks ``prepare_generation`` does
    first), the resolved closure and the unversioned authority references."""
    b = GENERATION_BINDING
    problems: list[str] = []
    if not isinstance(wrapper, dict):
        return ["wrapper: not a JSON object"], (), ()
    expected = {"kind": b.kind, "id": b.id, "version": b.version, "schema_ref": b.schema_ref,
                "digest_rule": b.digest_rule}  # fmt: skip
    problems += [f"wrapper /{k}: {wrapper.get(k)!r} != {v!r}" for k, v in expected.items()
                 if wrapper.get(k, KeyError) != v]  # fmt: skip
    digest = wrapper.get("body_sha256")
    try:
        _fixture_identity(VersionRef(b.kind, b.id, b.version, str(digest)), wrapper.get("body"))
    except (BindingError, TypeError, ValueError) as exc:
        problems.append(f"wrapper digest: {exc}")
    values: dict[str, Json] = {}
    for name, pointer in b.consumed_fields:
        try:
            values[name] = resolve_pointer(wrapper, pointer)
        except PointerError:
            problems.append(f"consumed {name} {pointer}: missing")
    if len(values) != len(b.consumed_fields):
        return problems, (), ()

    roots = [(f"{b.selector}{pointer}", values[name]) for name, pointer in b.consumed_fields]
    authority = tuple(at for root, node in roots for at in _unversioned(node, root))
    problems += [f"unversioned reference outside the authority scope: {at}" for at in authority
                 if not at.startswith(f"{b.selector}{AUTHORITY_SCOPE}")]  # fmt: skip
    closure: tuple[tuple[str, Resolved], ...] = ()
    try:
        closure = corpus.resolver(c202).closure(roots)
    except ClosureError as exc:
        problems += [f"current closure {at}: {err}" for at, err in exc.failures]

    problems += [
        f"unversioned reference in a resolved body: {at}"
        for _, found in closure
        if found.source != "C202"
        for at in _unversioned(found.body(), found.location)
    ]
    candidate = values["current_candidate"]
    for document, selector in b.candidate_equalities:
        problems += _differs(candidate, corpus.node(document, selector),
                             f"candidate != {document.path}{selector}")  # fmt: skip
    problems += _candidate_identity_problems(candidate, values, corpus)
    if closure:
        problems += _receipt_problems(candidate, values, closure)
    return problems, closure, authority


def _candidate_identity_problems(
    candidate: Json, values: Mapping[str, Json], corpus: FixtureCorpus
) -> list[str]:
    b = GENERATION_BINDING
    vector_now = values["required_accepted_vector"]
    receipts_now = values["complete_required_validation_receipts"]
    if not isinstance(candidate, dict):
        return ["candidate: not a JSON object"]
    plain = json_instance(candidate)
    problems: list[str] = []
    if plain.get("contract_type") != "EngineReleaseManifest":
        problems.append("candidate: contract_type is not EngineReleaseManifest")
    if plain.get("manifest_digest") != b.manifest_digest:
        problems.append(f"candidate manifest_digest {plain.get('manifest_digest')!r} != pinned")
    if values["generation_identity"] != b.generation_id:
        problems.append(f"generation_id {values['generation_identity']!r} != {b.generation_id}")
    if plain.get("generation_id") != values["generation_identity"]:
        problems.append("candidate generation_id disagrees with the wrapper generation_id")
    vector = [{"scope_id": s, "sequence": n} for s, n in b.vector]
    problems += _against(vector_now, vector, "knowledge_vector != pinned A:2/B:2")
    projection = [
        {"scope_id": cut.get("scope_id"), "sequence": cut.get("knowledge_sequence")}
        for cut in _list(plain.get("scope_vector"))
        if isinstance(cut, dict)
    ]
    problems += _against(vector_now, projection, "candidate scope-vector projection != vector")
    receipts = [r.to_json() for r in b.component_receipts]
    problems += _against(receipts_now, receipts, "component_receipts != pinned ordered receipts")
    listed = [c.get("validation_receipt") for c in _list(plain.get("components"))
              if isinstance(c, dict)]  # fmt: skip
    problems += _against(receipts_now, listed, "candidate component receipts != receipts")
    proof = json_instance(corpus.node(*b.causal_proof))
    problems += _against(vector_now, proof.get("vector"), "causal proof vector != knowledge_vector")
    if proof.get("artifact") != plain.get("vector_validation_ref"):
        problems.append("causal proof is not the candidate's vector_validation_ref")
    return problems


def _receipt_problems(
    candidate: Json, values: Mapping[str, Json], closure: Sequence[tuple[str, Resolved]]
) -> list[str]:
    """Each candidate component's receipt resolved at a binding receipt body whose snapshot,
    component digest and vector are that component's (static identity agreement only)."""
    b = GENERATION_BINDING
    allowed = {f"{d.path}{s}" for d, s in b.receipt_bodies}
    vector = json_instance(values["required_accepted_vector"])
    by_ref = {_key(r.reference): r for _, r in closure}
    problems: list[str] = []
    components = _list(json_instance(candidate).get("components"))
    for n, component in enumerate(components):
        if not isinstance(component, dict):
            problems.append(f"component {n}: not a JSON object")
            continue
        found = by_ref.get(_key(component.get("validation_receipt")))
        if found is None:
            problems.append(f"component {n}: its receipt is not in the resolved closure")
            continue
        if found.location not in allowed:
            problems.append(f"component {n}: receipt resolved at {found.location}, not a binding "
                            "receipt body")  # fmt: skip
        body = found.body()
        if not isinstance(body, dict):
            problems.append(f"component {n}: its receipt body is not a JSON object")
            continue
        for field_name, want in (("snapshot_id", component.get("snapshot_id")),
                                 ("component_digest", component.get("digest")),
                                 ("vector", vector)):  # fmt: skip
            if field_name not in body or value_problems(body[field_name], want):
                problems.append(f"component {n}: receipt {field_name} != the component's")
    if len(components) != len(allowed):
        problems.append(f"{len(components)} components for {len(allowed)} binding receipts")
    return problems


def _key(value: Any) -> str:
    return repr(json_instance(value)) if value is not None else "None"


def _list(value: object) -> list[Any]:
    return value if isinstance(value, list) else []


def _require(corpus: FixtureCorpus, fixture: Any) -> None:
    if not corpus.pinned:
        raise GenerationBindingError("the A3 input is prepared only from the pinned corpus")
    require_fixture(fixture, f0_validator())


def prepare_generation(
    corpus: FixtureCorpus,
    fixture: Any,
    *,
    operation: str,
    binding: GenerationBinding | None = None,
) -> GenerationInput:
    """The fixed A3 input for ``operation`` (only ``arch_c04_4``), from the pinned ``corpus`` and
    SEM00F's loaded C202 ``fixture`` (realm ``synthetic-fixture``, no runtime authority)."""
    b = GENERATION_BINDING
    if binding is not None and binding != b:
        raise GenerationBindingError("a caller-supplied or altered consumption binding is refused")
    if operation != b.operation:
        raise GenerationBindingError(f"operation {operation!r} has no consumption binding")
    _require(corpus, fixture)
    wrapper = corpus.record(b.document.path, b.selector).value()
    if not isinstance(wrapper, dict) or wrapper.get("body_sha256") != b.body_sha256:
        raise GenerationPreparationError(
            ["wrapper body_sha256 is not the pinned whole-body digest"]
        )
    problems, closure, authority = generation_problems(wrapper, corpus, fixture.registry)
    if problems:
        raise GenerationPreparationError(problems)
    return GenerationInput(b, b.body_sha256, closure, authority, wrapper)


def historical_problems(corpus: FixtureCorpus, c202: C202RegistryLike) -> list[str]:
    """Why the historical closure of ``/body/scope_vector`` is not exactly "unavailable for the
    missing ``fixture-content/1`` body at the binding's four references" (empty: it is)."""
    b = GENERATION_BINDING
    wrapper = corpus.record(b.document.path, b.selector).value()
    root = resolve_pointer(wrapper, b.historical_field)
    expected = {f"{d.path}{s}" for d, s in b.historical_references}
    try:
        corpus.resolver(c202).closure([(f"{b.selector}{b.historical_field}", root)])
    except ClosureError as exc:
        problems: list[str] = []
        seen: set[str] = set()
        for at, err in exc.failures:
            seen.add(at)
            if err.code != "missing" or at not in expected:
                problems.append(f"{at}: {err}")
            elif json_instance(corpus.node(D201_FIXTURES, at[len(D201_FIXTURES.path) :])) != (
                b.missing_body.to_json()
            ):
                problems.append(f"{at}: not the binding's missing body reference")
        problems += [f"{at}: the missing body is not reported here" for at in expected - seen]
        return problems
    return ["the historical closure resolved; its missing body was expected unavailable"]


def historical_resolution(corpus: FixtureCorpus, fixture: Any, *, selector: str) -> NoReturn:
    """Resolve the historical closure of ``selector`` (only ``/body/scope_vector``): always
    ``HistoricalUnavailable`` for the missing exact ``fixture-content/1`` body. Any other selector
    is refused; any other outcome of the walk fails closed (``GenerationPreparationError``)."""
    b = GENERATION_BINDING
    if selector != b.historical_field:
        raise GenerationBindingError(f"{selector!r} is not a historical field of this binding")
    _require(corpus, fixture)
    problems = historical_problems(corpus, fixture.registry)
    if problems:
        raise GenerationPreparationError(problems)
    raise HistoricalUnavailable(
        b.missing_body, tuple(f"{d.path}{s}" for d, s in b.historical_references)
    )
