"""The fixture factory: the exact 30-record corpus from the pinned bytes, all-or-nothing.

``load_corpus(realm="synthetic-fixture")`` reads the four pinned documents, and for every
selection, in order:

* selects the original node (both views must agree value for value) and keeps it whole: an E201
  wrapper keeps every member (``body``, ``body_sha256``, ``available_after``, ``realm`` ...);
* checks the form's declared identity and digest rule (``selections``) with FUND02 only: the E201
  ``whole_body`` hash over ``body`` and its realm; a D201 registry addition's declared codec and
  subject; a D201/D202 owner record under D201's logical-artifact profile; the D202 example
  metadata;
* validates the schema subject (an E201 wrapper's ``body``, a registry addition's ``body``, an
  owner record itself) through DATA00F0's ``f0_validator`` against the pinned target (URI, version
  and document digest must be the registered ones), and requires a structural pass.

Any problem refuses the whole corpus (``FixtureFactoryError`` with every problem listed): there is
no partial corpus, and nothing is edited, normalized or re-serialized to pass. ``corpus_problems``
is the complete ordered oracle against an expected inventory (the decoded companion in tests).

Static fixture production only: a record here is never runtime eligibility, source truth, human
truth, current approval or authorization; the named current semantic owner of each record still
runs every current check in its own transaction.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Final

from engine.data.data00f0 import (
    InstanceError,
    SchemaValidator,
    ValidationResult,
    f0_validator,
    json_instance,
)
from engine.data.data00j0 import SchemaLookupError
from engine.data.data00j0.pointer import value_problems
from engine.foundation.fund02 import profiles
from engine.foundation.fund02.cjson import Json
from engine.foundation.fund02.producers import (
    FIXTURE_PYTHON_JSON_ASCII,
    BindingError,
    verify_logical_artifact,
)
from engine.foundation.fund02.refs import RefError, VersionRef

from .resolver import C202RegistryLike, FixtureResolver, fixture_identity
from .selections import (
    CORPUS_IDENTITIES,
    CORPUS_SELECTIONS,
    D202_EXAMPLE_METADATA,
    KEY_ORDER_RELAXED,
    FixtureSelection,
)
from .sources import (
    D201_FIXTURES,
    E201_STATE,
    FIXTURE_DOCUMENTS,
    REPO_ROOT,
    FixtureDocument,
    FixtureSourceError,
    ParsedDocument,
    parse_document,
    read_document,
)

SYNTHETIC_REALM: Final = "synthetic-fixture"
LOGICAL_ARTIFACT: Final = profiles.profile("logical-artifact/1").id
E201_REALM: Final = "synthetic_contract_fixture"
E201_WRAPPER_FIELDS: Final = frozenset(
    {"kind", "id", "version", "schema_ref", "body", "body_sha256", "realm", "digest_rule"}
)
ADDITION_FIELDS: Final = ("ref", "body", "codec", "digest_subject")
QUALIFICATION: Final = (
    "static fixture production only: exact original bodies, identity digests, registered-schema "
    "structure and reference identity; no runtime eligibility, source truth, human truth, current "
    "approval or authorization"
)


class FixtureRealmError(ValueError):
    """The corpus is synthetic fixture state and loads in no other realm."""


class FixtureFactoryError(ValueError):
    """The corpus cannot be produced exactly; every problem is listed."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__("; ".join(self.problems[:8]))


@dataclass(frozen=True, slots=True)
class FixtureRecord:
    """One produced record: its selection, exact identity and structural schema result."""

    selection: FixtureSelection
    identity: VersionRef  # the identity its own registry declares (digest verified)
    digest_rule: str
    schema_result: ValidationResult | None
    _exact: Json
    _plain: Any
    qualification: str = QUALIFICATION

    def value(self) -> Json:
        """A deep copy of the whole original node (the E201 wrapper is kept entire)."""
        return copy.deepcopy(self._exact)

    def plain(self) -> Any:
        """A deep copy of the stdlib ``json`` view of the same node."""
        return copy.deepcopy(self._plain)

    def subject(self) -> Json:
        """A deep copy of the schema subject: the wrapper/addition ``body``, else the node."""
        return copy.deepcopy(_subject(self.selection, self._exact))


_TOKEN: Final = object()  # only this module constructs a corpus


class FixtureCorpus:
    """The immutable produced corpus: 30 records in selection order. Records hold their own deep
    copies; the parsed documents the A3 preparation and reference resolution read are private
    and never handed out. ``pinned`` is True only for a corpus produced from the SHA-256-pinned
    bytes (``load_corpus``/``load_corpus_bytes``); the A3 preparation requires it."""

    __slots__ = ("_by_key", "_documents", "_records", "pinned")
    _records: tuple[FixtureRecord, ...]
    _by_key: dict[tuple[str, str], FixtureRecord]
    _documents: dict[str, ParsedDocument]
    pinned: bool

    def __init__(
        self,
        records: Sequence[FixtureRecord],
        documents: Mapping[str, ParsedDocument],
        *,
        pinned: bool,
        _token: object = None,
    ) -> None:
        if _token is not _TOKEN:
            raise TypeError("a FixtureCorpus is produced by load_corpus, never constructed")
        init = object.__setattr__
        init(self, "_records", tuple(records))
        init(self, "_by_key", {r.selection.key: r for r in records})
        init(self, "_documents", dict(documents))
        init(self, "pinned", pinned)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"FixtureCorpus is immutable (cannot set {name})")

    @property
    def records(self) -> tuple[FixtureRecord, ...]:
        return self._records

    def __len__(self) -> int:
        return len(self._records)

    def record(self, path: str, selector: str) -> FixtureRecord:
        try:
            return self._by_key[(path, selector)]
        except KeyError:
            raise LookupError(f"{path}{selector} is not a corpus record") from None

    def node(self, document: FixtureDocument, selector: str) -> Json:
        """A deep copy of any node of a pinned corpus document (e.g. an A3 equality source)."""
        exact, _ = self._parsed(document).select(selector)
        return copy.deepcopy(exact)

    def resolver(self, c202: C202RegistryLike) -> FixtureResolver:
        """The reference resolver over this corpus's D201/E201 documents and a loaded C202
        fixture registry (SEM00F's, passed in)."""
        return FixtureResolver(self._parsed(D201_FIXTURES), self._parsed(E201_STATE), c202)

    def _parsed(self, document: FixtureDocument) -> ParsedDocument:
        parsed = self._documents.get(document.path)
        if parsed is None or parsed.document != document:
            raise LookupError(f"{document.path} is not a pinned corpus document")
        return parsed


def _subject(selection: FixtureSelection, exact: Json) -> Json:
    if selection.form in ("e201-record", "d201-registry-addition"):
        assert isinstance(exact, dict)
        return exact["body"]
    return exact


def _identity(selection: FixtureSelection, exact: Json) -> tuple[VersionRef, str]:
    """The declared identity and digest rule, verified (raises ``BindingError``/``RefError``)."""
    if not isinstance(exact, dict):
        raise BindingError("the selected node is not a JSON object")
    form = selection.form
    if form == "e201-record":
        missing = sorted(E201_WRAPPER_FIELDS - set(exact))
        if missing:
            raise BindingError(f"wrapper lacks {missing}")
        if exact["realm"] != E201_REALM:
            raise BindingError(f"realm {exact['realm']!r} is not {E201_REALM}")
        if exact["digest_rule"] != "whole_body":
            raise BindingError(f"digest_rule {exact['digest_rule']!r} is not whole_body")
        schema_ref = None if selection.schema is None else selection.schema.uri
        if exact["schema_ref"] != schema_ref:
            raise BindingError(f"schema_ref {exact['schema_ref']!r} is not {schema_ref!r}")
        ref = VersionRef.from_json(
            {k: exact[k] for k in ("kind", "id", "version")} | {"digest": exact["body_sha256"]}
        )
        fixture_identity(ref, exact["body"])
        return ref, f"whole_body {FIXTURE_PYTHON_JSON_ASCII.id}"
    if form == "d201-registry-addition":
        if list(exact) != list(ADDITION_FIELDS):
            raise BindingError(f"registry addition members {list(exact)} are not {ADDITION_FIELDS}")
        if exact["codec"] != FIXTURE_PYTHON_JSON_ASCII.id or exact["digest_subject"] != "body":
            raise BindingError(f"undeclared codec {exact['codec']!r}/{exact['digest_subject']!r}")
        ref = VersionRef.from_json(exact["ref"])
        fixture_identity(ref, exact["body"])
        return ref, f"declared {FIXTURE_PYTHON_JSON_ASCII.id} over body"
    ref = VersionRef.from_json(exact.get("artifact"))
    verify_logical_artifact(ref, exact)
    return ref, LOGICAL_ARTIFACT


def _record_problems(
    selection: FixtureSelection,
    parsed: ParsedDocument,
    validator: SchemaValidator,
) -> tuple[list[str], FixtureRecord | None]:
    where = f"{selection.document.path}{selection.selector}"
    try:
        exact, plain = parsed.select(selection.selector)
    except FixtureSourceError as exc:
        return [f"{where}: {exc}"], None
    try:
        identity, rule = _identity(selection, exact)
    except (BindingError, RefError, ValueError, KeyError) as exc:
        return [f"{where}: identity: {exc}"], None
    problems: list[str] = []
    if identity != CORPUS_IDENTITIES.get(selection.key):
        problems.append(f"{where}: identity {identity} is not the pinned record (substituted)")
    if selection.form == "d202-schema-example":
        parent, _, _ = selection.selector.rpartition("/")
        example, _example_plain = parsed.select(parent)
        assert isinstance(example, dict)
        metadata = {k: v for k, v in example.items() if k != "instance"}
        problems += [f"{where}: example metadata {p}" for p in value_problems(
            metadata, D202_EXAMPLE_METADATA)]  # fmt: skip
    result: ValidationResult | None = None
    if selection.schema is not None:
        target = selection.schema
        try:
            result = validator.validate(
                json_instance(_subject(selection, exact)),
                target.uri,
                version=target.version,
                digest=target.digest,
            )
        except (SchemaLookupError, InstanceError) as exc:
            problems.append(f"{where}: schema: {exc}")
        else:
            problems += [
                f"{where}: schema {target.uri}: {i.instance_path or '/'} {i.keyword}: {i.message}"
                for i in result.issues
            ]
    record = FixtureRecord(
        selection, identity, rule, result, copy.deepcopy(exact), copy.deepcopy(plain)
    )
    return problems, record


def _produce(
    documents: Mapping[str, ParsedDocument],
    *,
    selections: Sequence[FixtureSelection] = CORPUS_SELECTIONS,
    validator: SchemaValidator | None = None,
    pinned: bool = False,
) -> FixtureCorpus:
    """Produce the corpus from parsed documents. Internal: ``load_corpus_bytes`` passes the
    hash-checked documents (``pinned=True``); tests use it unpinned for adverse cases."""
    validator = f0_validator() if validator is None else validator
    problems: list[str] = []
    records: list[FixtureRecord] = []
    keys = [s.key for s in selections]
    if len(set(keys)) != len(keys):
        problems.append("a selection is repeated")
    for selection in selections:
        parsed = documents.get(selection.document.path)
        if parsed is None or parsed.document != selection.document:
            problems.append(f"{selection.document.path}: not a pinned parsed document")
            continue
        found, record = _record_problems(selection, parsed, validator)
        problems += found
        if record is not None:
            records.append(record)
    if problems:
        raise FixtureFactoryError(problems)
    pinned = pinned and selections is CORPUS_SELECTIONS and validator is f0_validator()
    return FixtureCorpus(records, documents, pinned=pinned, _token=_TOKEN)


def require_realm(realm: str) -> None:
    if realm != SYNTHETIC_REALM:
        raise FixtureRealmError(f"the fixture corpus loads only in realm {SYNTHETIC_REALM!r}")


def load_corpus_bytes(blobs: Mapping[str, bytes], *, realm: str) -> FixtureCorpus:
    """Produce the corpus from bytes that must be the exact pinned documents."""
    require_realm(realm)
    missing = [d.path for d in FIXTURE_DOCUMENTS if d.path not in blobs]
    if missing:
        raise FixtureSourceError("source-missing", ", ".join(missing))
    documents = {d.path: parse_document(d, blobs[d.path]) for d in FIXTURE_DOCUMENTS}
    return _produce(documents, pinned=True)


def load_corpus(*, realm: str, root: Path = REPO_ROOT) -> FixtureCorpus:
    """The corpus from the committed pinned documents (realm ``synthetic-fixture`` only)."""
    require_realm(realm)
    if root == REPO_ROOT:
        return _committed()
    return load_corpus_bytes(
        {d.path: read_document(d, root) for d in FIXTURE_DOCUMENTS}, realm=realm
    )


@cache
def _committed() -> FixtureCorpus:
    return load_corpus_bytes(
        {d.path: read_document(d) for d in FIXTURE_DOCUMENTS}, realm=SYNTHETIC_REALM
    )


def corpus_problems(corpus: FixtureCorpus, expected: Sequence[Mapping[str, Any]]) -> list[str]:
    """The complete ordered oracle: ``expected`` items ``{path, selector, body,
    current_semantic_owner, consumers}`` (plain ``json`` values) must be exactly the corpus in
    order (no missing, extra, repeated or reordered record), each body typed-equal to the produced
    node (value, type, key order, array order, null; ``KEY_ORDER_RELAXED`` by object equality) and
    each owner and consumer list equal."""
    problems: list[str] = []
    have = [r.selection.key for r in corpus.records]
    want = [(str(x["path"]), str(x["selector"])) for x in expected]
    if len(set(want)) != len(want):
        problems.append("expected inventory repeats a record")
    problems += [f"missing {p}{s}" for p, s in have if (p, s) not in set(want)]
    problems += [f"unexpected {p}{s}" for p, s in want if (p, s) not in set(have)]
    if not problems and have != want:
        first = next(i for i, (a, b) in enumerate(zip(have, want, strict=True)) if a != b)
        problems.append(f"order differs at {first}: produced {have[first]} expected {want[first]}")
    if problems:
        return problems
    for record, item in zip(corpus.records, expected, strict=True):
        key = record.selection.key
        where = f"{key[0]}{key[1]}"
        relaxed = key in KEY_ORDER_RELAXED
        problems += [
            f"{where}: {p}"
            for p in value_problems(record.value(), item["body"], key_order=not relaxed)
        ]
        if item.get("current_semantic_owner") != record.selection.current_semantic_owner:
            problems.append(f"{where}: current semantic owner differs")
        if list(item.get("consumers", ())) != list(record.selection.consumers):
            problems.append(f"{where}: consumers differ")
    return problems
