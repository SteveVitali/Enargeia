"""The fixture corpus factory: the 30 selected records, materialized from pinned bytes and checked.

The invariant: ``FixtureCorpus.passed`` is true only for the very object ``build_corpus`` built
from the module-pinned source documents with exactly ``schema_validator()``, unchanged since, with
no problem, whose records are exactly ``CORPUS`` in order, each without a problem and re-hashing to
its pinned node SHA-256. ``passed`` is derived, never stored: the build seals the object by
identity together with every field object it holds, so a copy, a constructed or
``dataclasses.replace``d corpus, a rewritten field or a caller's validator never passes, and no
caller value vouches for itself.

``build_corpus(journey)`` reads the four pinned source documents (``sources``), selects each
``CORPUS`` record at its exact selector and checks, per record:

* ``inventory``: the node exists (a missing fixture record is reported, never fabricated);
* ``body``: the node is the same JSON value in both parsed views (no rounded number) and its
  fixture-codec SHA-256 equals the pinned ``node_sha256`` (a changed body is named per record);
* ``identity``: the record's own digest verifies under its owner rule through the codec only
  (``specs.IdentityRule``), and an E201 wrapper's inner D201 ``/artifact`` where pinned;
* ``schema``: the assigned instance validates through exactly ``schema_validator()`` against the
  registered entry at its pinned document version and digest (a missing entry is reported);
* ``reference``: every reference occurrence resolves over the declared registries
  (``references``); a conflict is a problem, and so is any unresolved reference other than the
  pinned ``EXPECTED_UNRESOLVED`` set (each with its reason), or a pinned one that now resolves.

Handles are immutable and return deep copies. ``corpus_inventory_problems`` checks a caller's
expected selection list (for example the decoded planning companion) against the pinned corpus:
missing, extra, repeated, reordered or changed bodies, and a corpus that lacks a pinned record.

Static fixture conformance only (``CORPUS_QUALIFICATION``): no runtime eligibility, current
authority, source or human truth, or handler success. The current semantic owner of each record
stays its validator; nothing here is an approval or a cached authorization. See ADR-031, ADR-032,
ADR-033 and ADR-034.
"""

from __future__ import annotations

import copy
import weakref
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.codec import (
    FIXTURE_PYTHON_JSON_ASCII,
    BindingError,
    RefError,
    VersionRef,
    fixture_python_json_ascii_sha256,
    typed_problems,
    verify_fixture_identity,
    verify_logical_artifact,
)
from engine.schemas import (
    C202,
    SCHEMA_DOCUMENTS,
    InstanceError,
    SchemaValidator,
    ValidationResult,
    inventory_diff,
    json_instance,
    schema_validator,
)
from engine.synthetic import REALM

from . import sources as _sources
from .references import (
    C202Registry,
    ReferenceResolver,
    Resolution,
    ResolutionStatus,
    reference_occurrences,
    self_identity_pointers,
)
from .sources import (
    SOURCE_DOCUMENTS,
    CorpusPointerError,
    CorpusSourceError,
    LoadedSource,
    freeze,
    load,
    read_bytes,
    resolve_pointer,
    thaw,
)
from .specs import CORPUS, KEY_ORDER_RELAXED, CorpusSpec, IdentityRule

WRAPPER_REALM: Final = "synthetic_contract_fixture"
CORPUS_QUALIFICATION: Final = (
    "static fixture conformance only: exact bodies, identities, references and structural schema "
    "validation; no runtime eligibility, current authority, source truth, human truth or handler "
    "success"
)

# How a per-record check reports one problem: ``report(code, detail)``.
Report = Callable[[str, str], None]

# The reference occurrences of the committed corpus that do not resolve, each with its status and
# reason (ADR-031 §5; ADR-032). A frozen oracle over the pinned bytes: any other unresolved or
# conflicting reference, a pinned one that now resolves, or one with another status is a problem.
# Their resolution is owed by the records' semantic owners (D-DATA00F1-1, D-DATA00F1-3,
# D-DATA00F1-5).
_D201 = "docs/design/engine-phase2/D201-fixtures.json#"
_D202 = "docs/design/engine-phase2/D202-fixtures.json#"
_E201 = "docs/design/engine-phase2/E201-backend-fixture-state.json#"
_PLACEHOLDER = "all-zero schema-example placeholder digest: never an exact body"
_INNER = (
    "names an E201 wrapper body's own inner D201 /artifact identity; E201 fixture-state refs "
    "resolve only against records whole_body hashes (operator decision B33, ADR-032; the inner "
    "identity is a REC.2 candidate erratum, D-DATA00F1-5)"
)
_REPAIR_PLAN = (
    _INNER + "; also, RepairPlan repair-plan-control's own /artifact digest is reproduced by no "
    "registered FUND02 subject (D-DATA00F1-3)"
)
_RECORD_DIGEST = (
    "AssertionVersion named by an accepted envelope's record_digest; no declared registry holds "
    "a body under that identity"
)
_FORM = (
    "C202 artifact named in D201 VersionRef form; SEM00F refuses a form the C202 journey never "
    "uses (no C202 ref is built from it)"
)
EXPECTED_UNRESOLVED: Final[Mapping[str, tuple[ResolutionStatus, str]]] = MappingProxyType(
    {
        _D202 + "/schema_examples/25/instance/effect_ref": (
            ResolutionStatus.UNRESOLVED,
            _PLACEHOLDER,
        ),
        _D202 + "/schema_examples/25/instance/attempt_ref": (
            ResolutionStatus.UNRESOLVED,
            _PLACEHOLDER,
        ),
        _E201 + "/records/146/body/lineage_manifest_ref": (
            ResolutionStatus.UNRESOLVED,
            _PLACEHOLDER,
        ),
        _D201 + "/correction_registry/8/edges/0/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/0/parent": (ResolutionStatus.UNRESOLVED, _FORM),
        _D201 + "/correction_registry/8/edges/1/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/1/parent": (ResolutionStatus.UNRESOLVED, _FORM),
        _D201 + "/correction_registry/8/edges/2/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/3/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/4/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/5/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/5/parent": (ResolutionStatus.UNRESOLVED, _FORM),
        _D201 + "/correction_registry/8/edges/6/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/6/parent": (ResolutionStatus.UNRESOLVED, _FORM),
        _D201 + "/correction_registry/8/edges/7/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/8/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/9/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/10/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/11/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/12/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/13/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/edges/14/child": (
            ResolutionStatus.UNRESOLVED,
            _RECORD_DIGEST,
        ),
        _D201 + "/correction_registry/8/roots/0": (ResolutionStatus.UNRESOLVED, _RECORD_DIGEST),
        _D201 + "/correction_registry/8/roots/1": (ResolutionStatus.UNRESOLVED, _RECORD_DIGEST),
        # Operator decision B33 (ADR-032): these four were resolved (2) or conflicting (2)
        # through ADR-031 §5's E201 inner-artifact registry, which is removed.
        _E201 + "/records/178/body/plan_ref": (ResolutionStatus.UNRESOLVED, _REPAIR_PLAN),
        _E201 + "/records/177/body/plan_ref": (ResolutionStatus.UNRESOLVED, _REPAIR_PLAN),
        _E201 + "/records/216/body/delivery_ref": (ResolutionStatus.UNRESOLVED, _INNER),
        _E201 + "/records/178/body/last_transition_ref": (ResolutionStatus.UNRESOLVED, _INNER),
    }
)


class FixtureFactoryRefusal(ValueError):
    """A build input is refused: the review journey handed in is not the synthetic, authority-free,
    pinned one, or the corpus specs are not a sequence of ``CorpusSpec`` values."""


class _Source(Protocol):
    @property
    def path(self) -> str: ...
    @property
    def sha256(self) -> str: ...


class _Parsed(Protocol):
    @property
    def source(self) -> _Source: ...


class C202FixtureLike(Protocol):
    """What the factory reads from ``engine.synthetic.review_journey.PopulatedFixture`` (passed in;
    never imported)."""

    @property
    def realm(self) -> str: ...
    @property
    def runtime_authority(self) -> bool: ...
    @property
    def parsed(self) -> _Parsed: ...
    @property
    def registry(self) -> C202Registry: ...


@dataclass(frozen=True, slots=True)
class CorpusProblem:
    code: str  # inventory | body | identity | schema | reference
    record: str  # <file>#<selector> ('' for corpus-wide problems)
    detail: str


@dataclass(frozen=True, slots=True)
class CorpusRecord:
    """One materialized corpus record (immutable: the node is held frozen, ``sources.freeze``,
    and ``body()`` returns a fresh plain copy)."""

    spec: CorpusSpec
    identity_digest: str  # the record's own digest, verified ('' when it failed)
    schema_result: ValidationResult | None
    references: tuple[Resolution, ...]
    problems: tuple[CorpusProblem, ...]
    _plain: Any = field(repr=False)

    @property
    def location(self) -> str:
        return self.spec.location

    def __post_init__(self) -> None:
        object.__setattr__(self, "_plain", freeze(self._plain))

    def body(self) -> Any:
        """A fresh copy of the exact selected node (stdlib view, source member order)."""
        return thaw(self._plain)


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class FixtureCorpus:
    """The built corpus. ``passed`` is derived (see the module doc); constructing one directly or
    copying one never yields a passed corpus."""

    records: tuple[CorpusRecord, ...]
    problems: tuple[CorpusProblem, ...]
    resolver: ReferenceResolver = field(repr=False)
    schema_validated: bool = True  # built with exactly ``schema_validator()``
    qualification: str = CORPUS_QUALIFICATION

    @property
    def passed(self) -> bool:
        sealed = _SEALED.get(self)
        return (
            sealed is not None
            and _same(sealed, _seal_content(self))
            and self.schema_validated is True
            and not self.problems
            and _exact_records(self.records)
        )

    def record(self, location: str) -> CorpusRecord:
        """The record at ``<file>#<selector>`` (exact; no other lookup)."""
        for record in self.records:
            if record.location == location:
                return record
        raise LookupError(f"{location} is not a corpus record")

    def unresolved(self) -> tuple[Resolution, ...]:
        return tuple(r for rec in self.records for r in rec.references if not r.resolved)


# Corpora ``build_corpus`` produced from the pinned sources -> every field object they were built
# with (identity; the use-policy gate's sealing pattern, ADR-033). Keyed by object identity
# (``eq=False``).
_SEALED: Final[weakref.WeakKeyDictionary[FixtureCorpus, tuple[object, ...]]] = (
    weakref.WeakKeyDictionary()
)


def _seal_content(corpus: FixtureCorpus) -> tuple[object, ...]:
    content: list[object] = [
        corpus.records,
        corpus.problems,
        corpus.resolver,
        corpus.schema_validated,
        corpus.qualification,
    ]
    for record in corpus.records if type(corpus.records) is tuple else ():
        content += (
            record.spec,
            record.identity_digest,
            record.schema_result,
            record.references,
            record.problems,
            record._plain,
        )
    return tuple(content)


def _same(a: tuple[object, ...], b: tuple[object, ...]) -> bool:
    return len(a) == len(b) and all(x is y for x, y in zip(a, b, strict=True))


def _exact_records(records: object) -> bool:
    """Exactly ``CORPUS`` in order (the same spec objects), each record without a problem and
    with a body that re-hashes to its pinned node SHA-256 under the declared fixture codec."""
    if type(records) is not tuple or len(records) != len(CORPUS):
        return False
    for record, spec in zip(records, CORPUS, strict=True):
        if type(record) is not CorpusRecord or record.spec is not spec or record.problems:
            return False
        try:
            if fixture_python_json_ascii_sha256(record.body()) != spec.node_sha256:
                return False
        except BindingError:
            return False
    return True


def require_fixture(fixture: C202FixtureLike, validator: SchemaValidator) -> None:
    """Refuse anything but the synthetic, authority-free journey of the pinned C202 bytes."""
    if fixture.realm != REALM:
        raise FixtureFactoryRefusal(f"realm {fixture.realm!r} is not {REALM!r}")
    if fixture.runtime_authority is not False:
        raise FixtureFactoryRefusal("a fixture claiming runtime authority is refused")
    source = fixture.parsed.source
    document = validator.registry.document(uri=C202.uri)
    if (source.path, source.sha256) != (document.path, document.sha256):
        raise FixtureFactoryRefusal(
            f"fixture source {source.path}@{source.sha256} is not the registered "
            f"{document.path}@{document.sha256}"
        )


def load_sources(
    sources: Mapping[str, bytes] | None = None, root: Path | None = None
) -> dict[str, LoadedSource]:
    """Every pinned source document, from ``sources`` (by path) or the committed files under
    ``root`` (default: the repository checkout); a missing or changed document refuses the whole
    build (``CorpusSourceError``)."""
    if sources is not None and not isinstance(sources, Mapping):
        raise CorpusSourceError("source-type", f"{type(sources).__name__} is not a mapping")
    loaded: dict[str, LoadedSource] = {}
    for document in SOURCE_DOCUMENTS:
        if sources is None:
            data = read_bytes(document, root)
        elif document.path in sources:
            data = sources[document.path]
        else:
            raise CorpusSourceError("source-missing", f"{document.path}: not in sources")
        loaded[document.path] = load(document, data)
    return loaded


def build_corpus(
    fixture: C202FixtureLike,
    *,
    sources: Mapping[str, bytes] | None = None,
    validator: SchemaValidator | None = None,
    corpus: Sequence[CorpusSpec] = CORPUS,
) -> FixtureCorpus:
    """Materialize and check every corpus record (see the module doc).

    ``corpus`` is read exactly once (a snapshot); each entry must be exactly a ``CorpusSpec``
    (``FixtureFactoryRefusal`` otherwise). Anything but the ``CORPUS`` spec objects themselves, in
    order, is still materialized (so its per-record problems are reported) but never passes."""
    if validator is None:  # never ``or``: a caller's validator is used and recorded
        validator = schema_validator()
    try:
        specs = tuple(corpus)
    except TypeError as exc:
        raise FixtureFactoryRefusal(f"corpus is not a sequence of CorpusSpec: {exc}") from exc
    if any(type(spec) is not CorpusSpec for spec in specs):
        raise FixtureFactoryRefusal("corpus is not a sequence of exactly CorpusSpec values")
    exact = len(specs) == len(CORPUS) and all(a is b for a, b in zip(specs, CORPUS, strict=False))
    require_fixture(fixture, validator)
    documents = load_sources(sources)
    resolver = ReferenceResolver(documents, fixture.registry)
    records = tuple(_materialize(spec, documents, resolver, validator) for spec in specs)
    problems = [p for record in records for p in record.problems]
    if not exact:
        problems.append(
            CorpusProblem("inventory", "", "corpus specs are not exactly the pinned CORPUS")
        )
    seen: set[str] = set()
    for record in records:
        if record.location in seen:
            problems.append(CorpusProblem("inventory", record.location, "record repeated"))
        seen.add(record.location)
    built = FixtureCorpus(records, tuple(problems), resolver, validator is schema_validator())
    # Sealed only when every document is the module-pinned one (never a bypassed pin).
    pinned = _sources.SOURCE_DOCUMENTS
    if all(d.path in documents and documents[d.path].document is d for d in pinned):
        _SEALED[built] = _seal_content(built)
    return built


def _materialize(
    spec: CorpusSpec,
    documents: Mapping[str, LoadedSource],
    resolver: ReferenceResolver,
    validator: SchemaValidator,
) -> CorpusRecord:
    loaded = documents[spec.document.path]
    problems: list[CorpusProblem] = []

    def report(code: str, detail: str) -> None:
        problems.append(CorpusProblem(code, spec.location, detail))

    try:
        plain = copy.deepcopy(resolve_pointer(loaded.plain, spec.selector))
        exact = copy.deepcopy(resolve_pointer(loaded.exact, spec.selector))
    except CorpusPointerError as exc:
        report("inventory", f"missing fixture record: {exc}")
        return CorpusRecord(spec, "", None, (), tuple(problems), None)
    for detail in typed_problems(exact, plain):
        report("body", f"exact and plain views differ at {detail}")
    try:
        node_digest = fixture_python_json_ascii_sha256(plain)
    except BindingError as exc:
        node_digest = ""
        report("body", str(exc))
    if node_digest != spec.node_sha256:
        report("body", f"node sha256 {node_digest} != pinned {spec.node_sha256}")
    identity = _verify_identity(spec, plain, exact, report)
    schema_result = _validate_schema(spec, exact, validator, report)
    references = _resolve_references(spec, plain, resolver, report)
    return CorpusRecord(spec, identity, schema_result, references, tuple(problems), plain)


def _verify_identity(spec: CorpusSpec, plain: Any, exact: Any, report: Report) -> str:
    try:
        if spec.identity is IdentityRule.WRAPPER_WHOLE_BODY:
            if plain.get("digest_rule") != "whole_body":
                report("identity", f"digest_rule {plain.get('digest_rule')!r} is not whole_body")
                return ""
            if plain.get("realm") != WRAPPER_REALM:
                report("identity", f"realm {plain.get('realm')!r} is not {WRAPPER_REALM!r}")
            ref = VersionRef.from_json(
                {
                    "kind": plain["kind"],
                    "id": plain["id"],
                    "version": plain["version"],
                    "digest": plain["body_sha256"],
                }
            )
            digest = verify_fixture_identity(ref, plain["body"])
            if spec.inner_artifact:
                inner = exact["body"]
                verify_logical_artifact(VersionRef.from_json(inner["artifact"]), inner)
            return digest
        if spec.identity is IdentityRule.REGISTRY_ADDITION:
            if (plain.get("codec"), plain.get("digest_subject")) != (
                FIXTURE_PYTHON_JSON_ASCII.id,
                "body",
            ):
                report("identity", "registry addition is not declared fixture codec over body")
                return ""
            return verify_fixture_identity(VersionRef.from_json(plain["ref"]), plain["body"])
        ref = VersionRef.from_json(exact["artifact"])
        return verify_logical_artifact(ref, exact).hex
    except (BindingError, RefError, KeyError, TypeError, AttributeError) as exc:
        report("identity", f"{spec.identity}: {exc!r}")
        return ""


def _validate_schema(
    spec: CorpusSpec, exact: Any, validator: SchemaValidator, report: Report
) -> ValidationResult | None:
    assignment = spec.schema
    if assignment is None:
        return None
    uri = assignment.uri.split("#", 1)[0]
    document = next((d for d in SCHEMA_DOCUMENTS if d.uri == uri), None)
    if document is None:
        report("schema", f"{assignment.uri}: no registered document")
        return None
    try:
        instance = json_instance(resolve_pointer(exact, assignment.target))
        result = validator.validate(
            instance, assignment.uri, version=document.version, digest=document.sha256
        )
    except (LookupError, InstanceError) as exc:  # SchemaLookupError is a LookupError
        report("schema", f"{assignment.uri}: {exc}")
        return None
    for issue in result.issues:
        report("schema", f"{assignment.uri} {issue.instance_path or '/'}: {issue.message}")
    return result


def _resolve_references(
    spec: CorpusSpec, plain: Any, resolver: ReferenceResolver, report: Report
) -> tuple[Resolution, ...]:
    out: list[Resolution] = []
    for pointer, ref in reference_occurrences(plain, skip=self_identity_pointers(plain)):
        resolution, _ = resolver.resolve(ref, f"{spec.location}{pointer}")
        out.append(resolution)
        pinned = EXPECTED_UNRESOLVED.get(resolution.at)
        if pinned is None:
            if not resolution.resolved:
                report("reference", f"{resolution.at}: {resolution.status}: {resolution.detail}")
        elif resolution.status is not pinned[0]:
            report(
                "reference",
                f"{resolution.at}: {resolution.status}, pinned {pinned[0]} ({pinned[1]})",
            )
    return tuple(out)


def corpus_inventory_problems(
    expected: Sequence[Mapping[str, Any]], corpus: FixtureCorpus
) -> list[str]:
    """A caller's ``{"path", "selector", "body"}`` list (plain ``json`` values) must be exactly the
    pinned corpus, in order, each body typed-equal to the materialized one (value, type, member
    and array order, null; members as a set only at a ``KEY_ORDER_RELAXED`` pointer). The corpus
    must hold exactly the ``CORPUS`` records in order: a record it lacks is reported, never
    skipped. Input that is not a selection list or a corpus is reported, not raised."""
    if type(corpus) is not FixtureCorpus or type(corpus.records) is not tuple:
        return [f"{type(corpus).__name__} is not a FixtureCorpus"]
    if isinstance(expected, str | bytes) or not isinstance(expected, Sequence):
        return [f"expected selections: {type(expected).__name__} is not a list of selections"]
    expected = tuple(expected)  # read once
    if not all(isinstance(x, Mapping) for x in expected):
        return ["expected selections: an entry is not a selection object"]
    problems: list[str] = []
    want = [(str(x.get("path")), str(x.get("selector"))) for x in expected]
    have = [(s.document.path, s.selector) for s in CORPUS]
    diff = inventory_diff(have, want)  # the one ordered-inventory comparison (engine.schemas)
    if len(set(want)) != len(want):
        problems.append("expected selections repeat a record")
    problems += [f"missing {p}#{s}" for p, s in diff.missing]
    problems += [f"unexpected {p}#{s}" for p, s in diff.unexpected]
    if not problems and diff.first_difference is not None:
        first = diff.first_difference
        problems.append(f"order differs at {first}: pinned {have[first]} expected {want[first]}")
    specs = [r.spec for r in corpus.records]
    if len(specs) != len(CORPUS) or any(a is not b for a, b in zip(specs, CORPUS, strict=False)):
        problems.append("corpus records are not exactly the pinned CORPUS")
    by_key = {(r.spec.document.path, r.spec.selector): r for r in corpus.records}
    problems += [f"missing in corpus {p}#{s}" for p, s in have if (p, s) not in by_key]
    for item, key in zip(expected, want, strict=True):
        record = by_key.get(key)
        if record is None:  # reported above (a pinned record) or as unexpected
            continue
        unordered = KEY_ORDER_RELAXED.get(key, frozenset())
        problems += [
            f"{key[0]}#{key[1]}: {p}"
            for p in typed_problems(record.body(), item.get("body"), unordered=unordered)
        ]
    return problems
