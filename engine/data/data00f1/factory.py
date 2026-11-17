"""The DATA00F1 fixture factory: exact 30-record materialization over pinned bytes.

The factory reads each selection's entry verbatim from the SHA-256-pinned fixture
documents through the sole FUND02 codec, recomputes every declared digest under the
fixtures' own declared digest scheme — ``fixture-python-json-ascii/1``:
``sha256(json.dumps(body, sort_keys=True, separators=(",", ":")))`` over a plain-JSON
view — and binds each body to its schema in DATA00F0's composed registry.

Entry shapes (the companion's dispatch):

* ``record`` (``/records/N``, E201): ``{kind, id, version, schema_ref, body,
  body_sha256, …}``; the wrapper's ``schema_ref`` names the bound schema URI, ``null``
  (only ``/records/150``, the generation wrapper) is unbound; ``body_sha256`` is the
  declared whole-body digest and is verified.
* ``registry-addition`` (``/registry_additions/N``, D201F): ``{ref, body, codec,
  digest_subject}``; the body is bound by its ``contract_type``; ``ref.digest`` is the
  declared body digest (``digest_subject == "body"``) and is verified.
* ``correction`` (``/correction_registry/N``, D201F): the correction body itself,
  carrying its ``artifact`` self-identity; ``artifact.digest`` is the artifact's
  declared identity digest — declared, not derivable from the entry, so it is recorded
  but not recomputed; the body is bound by ``artifact.kind``.
* ``schema-example`` (``/schema_examples/N/instance``, D202F): the instance is the
  body; it is bound by its ``artifact.kind`` and its digest is computed fresh.

Def-name binding: among registered defs carrying the name, the bound schema is the
sole candidate the body validates against; several validating candidates is an
ambiguity problem; zero binds the first candidate by URI and records the failure (a
canonical defect, never silently repaired). Artifact kinds with no registered def
(``EffectAllocationManifest``, ``Coverage``, ``ValidationReceipt``, ``ResolutionView``,
``Schema``) are *unbound*: bodies are still produced verbatim with computed digests
and no schema claim is made.

All failures are collected as typed ``Problem``s; nothing is dropped mid-collection.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final, Literal, cast

from engine.data.data00f0 import f0_registry, f0_validator
from engine.data.data00f0.validator import InstanceError, SchemaValidator, ValidationResult
from engine.data.data00j0 import SchemaEntry, SchemaLookupError, SchemaRegistry
from engine.data.data00j0.pointer import resolve_pointer
from engine.foundation.fund02 import cjson

from .problems import FixtureError, Problem
from .resolver import FixtureResolver
from .selections import A3_SELECTOR, F1_SELECTIONS, Selection
from .sources import E201, F1_DOCUMENTS, REPO_ROOT, FixtureDocument

EntryKind = Literal["record", "registry-addition", "correction", "schema-example"]

_RECORD_KEYS: Final = {"kind", "id", "version", "schema_ref", "body", "body_sha256"}
# The fixtures' declared codec/digest scheme (D201F ``digest_vectors``,
# ``registry_additions[].codec``): stdlib JSON, sorted keys, compact separators.
FIXTURE_CODEC: Final = "fixture-python-json-ascii/1"


def _plain(value: Any) -> Any:
    """A plain-JSON view of a FUND02 value (``JsonNumber`` → ``int``/``float``)."""
    return json.loads(cjson.encode(value))


def _fixture_sha256(value: Any) -> str:
    """SHA-256 under the fixtures' declared ``fixture-python-json-ascii/1`` scheme
    (``json.dumps`` sorted/compact over the stdlib-parsed value — ``1`` stays ``1``)."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
    ).hexdigest()


def _entry_kind(selector: str) -> EntryKind:
    """The entry kind named by the selection's selector (the companion's dispatch)."""
    if selector.startswith("/records/"):
        return "record"
    if selector.startswith("/registry_additions/"):
        return "registry-addition"
    if selector.startswith("/correction_registry/"):
        return "correction"
    return "schema-example"


def _shape_ok(kind: EntryKind, entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    keys = set(entry)
    if kind == "record":
        return keys >= _RECORD_KEYS
    if kind == "registry-addition":
        return {"ref", "body"} <= keys and isinstance(entry["ref"], dict)
    if kind == "correction":
        return isinstance(entry.get("artifact"), dict)
    return True


def _entry_body(kind: EntryKind, entry: Mapping[str, Any]) -> Any:
    if kind in {"record", "registry-addition"}:
        return entry["body"]
    return entry  # corrections and schema examples: the selected value is the body


def _entry_identity(kind: EntryKind, entry: Mapping[str, Any]) -> Mapping[str, Any]:
    if kind == "record":
        return {
            "kind": entry["kind"],
            "id": entry["id"],
            "version": entry["version"],
            "digest": entry["body_sha256"],
        }
    if kind == "registry-addition":
        return cast("Mapping[str, Any]", entry["ref"])
    return cast("Mapping[str, Any]", entry["artifact"])


def _declared_digest(kind: EntryKind, entry: Mapping[str, Any]) -> str | None:
    if kind == "record":
        return str(entry["body_sha256"])
    if kind == "registry-addition":
        return str(entry["ref"]["digest"])
    if kind == "correction":
        return str(entry["artifact"]["digest"])
    return None


def _schema_name(kind: EntryKind, entry: Mapping[str, Any]) -> str | None:
    """The artifact/def name the dispatch binds the entry's body to."""
    if kind == "registry-addition":
        name = entry["body"].get("contract_type")
    elif kind == "record":
        return None  # bound by the wrapper schema_ref, not a def name
    else:
        name = entry["artifact"]["kind"] if isinstance(entry.get("artifact"), dict) else None
    return name if isinstance(name, str) else None


def _candidates(registry: SchemaRegistry, def_name: str) -> list[SchemaEntry]:
    """Registered entries whose fragment names ``def_name`` (``...#/$defs/<name>``)."""
    return sorted(
        (e for e in registry.entries() if e.fragment.rsplit("/", 1)[-1] == def_name),
        key=lambda e: e.uri,
    )


@dataclass(frozen=True, slots=True)
class FixtureRecord:
    """One fixture record: its verbatim entry plus typed views. Never exposes internals."""

    selection: Selection
    kind: EntryKind
    schema: SchemaEntry | None
    body_digest: str | None
    computed_body_digest: str | None
    problems: tuple[Problem, ...]
    _entry: Any = field(repr=False, compare=False)

    def entry(self) -> Any:
        """A deep copy of the complete selected entry (wrapper included), verbatim."""
        return copy.deepcopy(self._entry)

    def body(self) -> Any:
        """A deep copy of the entry's *body* — never the shared stored value."""
        return copy.deepcopy(_entry_body(self.kind, self._entry))

    def identity(self) -> Any:
        """A deep copy of the record's identity (wrapper identity, ``ref`` or ``artifact``)."""
        return copy.deepcopy(_entry_identity(self.kind, self._entry))

    @property
    def document(self) -> FixtureDocument:
        return self.selection.document

    @property
    def selector(self) -> str:
        return self.selection.selector

    @property
    def semantic_owner(self) -> str:
        return self.selection.semantic_owner

    @property
    def consumers(self) -> tuple[str, ...]:
        return self.selection.consumers


@dataclass(frozen=True, slots=True)
class FixtureCorpus:
    """The 30 materialized records in companion order plus every collected problem."""

    records: tuple[FixtureRecord, ...]
    problems: tuple[Problem, ...]

    def __len__(self) -> int:
        return len(self.records)

    def __iter__(self) -> Iterator[FixtureRecord]:
        return iter(self.records)

    def __getitem__(self, index: int) -> FixtureRecord:
        return self.records[index]

    @property
    def passed(self) -> bool:
        return not self.problems

    def require_clean(self) -> FixtureCorpus:
        """This corpus, or ``FixtureError`` carrying every collected problem."""
        if self.problems:
            raise FixtureError("not-clean", self.problems)
        return self

    def record(self, selector: str, document: FixtureDocument | None = None) -> FixtureRecord:
        """The one record selected at ``selector`` (optionally pinned to a document)."""
        for record in self.records:
            if record.selector == selector and (document is None or record.document is document):
                return record
        raise FixtureError(
            "missing-record",
            [Problem("missing-record", f"no record at {selector}", selector)],
        )

    def generation(self) -> FixtureRecord:
        """The A3 generation record (E201 ``/records/150``): complete wrapper, exact digest."""
        return self.record(A3_SELECTOR, E201)


class FixtureFactory:
    """Builds the exact 30-record corpus from the pinned fixture documents."""

    def __init__(
        self,
        registry: SchemaRegistry,
        validator: SchemaValidator,
        documents: Mapping[FixtureDocument, Any],
        plain_documents: Mapping[FixtureDocument, Any] | None = None,
    ) -> None:
        self._registry = registry
        self._validator = validator
        self._documents = dict(documents)
        # Stdlib-JSON views of the same pinned bytes: only used to recompute the
        # fixtures' declared ``fixture-python-json-ascii/1`` digests (whose scheme is
        # defined on stdlib number tokens, e.g. ``1`` vs ``1e0``) and to feed the
        # validator (which requires plain-JSON instances). Corpus values always
        # travel as the FUND02 view.
        self._plain_documents = dict(plain_documents or {})

    @classmethod
    def load(
        cls,
        *,
        root: Path = REPO_ROOT,
        registry: SchemaRegistry | None = None,
        validator: SchemaValidator | None = None,
        documents: tuple[FixtureDocument, ...] = F1_DOCUMENTS,
    ) -> FixtureFactory:
        """Read and pin every fixture document; wrong bytes refuse before any record."""
        problems: list[Problem] = []
        parsed: dict[FixtureDocument, Any] = {}
        plain: dict[FixtureDocument, Any] = {}
        for document in documents:
            try:
                data = document.bytes(root)
            except OSError as exc:
                problems.append(Problem("source-missing", f"{document.path}: {exc}"))
                continue
            digest = hashlib.sha256(data).hexdigest()
            if digest != document.sha256:
                problems.append(
                    Problem(
                        "source-digest",
                        f"{document.path}: {digest} != {document.sha256}",
                    )
                )
                continue
            parsed[document] = cjson.parse(data)
            plain[document] = json.loads(data)
        if problems:
            raise FixtureError("source-digest", problems)
        return cls(
            registry if registry is not None else f0_registry(),
            validator if validator is not None else f0_validator(),
            parsed,
            plain,
        )

    @property
    def registry(self) -> SchemaRegistry:
        return self._registry

    @property
    def validator(self) -> SchemaValidator:
        return self._validator

    def document(self, document: FixtureDocument) -> Any:
        """A deep copy of the pinned parsed fixture document — never shared state."""
        return copy.deepcopy(self._documents[document])

    def corpus(self) -> FixtureCorpus:
        records: list[FixtureRecord] = []
        problems: list[Problem] = []
        for selection in F1_SELECTIONS:
            record, record_problems = self._record(selection)
            records.append(record)
            problems.extend(record_problems)
        return FixtureCorpus(tuple(records), tuple(problems))

    def require_clean(self) -> FixtureCorpus:
        return self.corpus().require_clean()

    def resolver(self, accepted: Any = None) -> FixtureResolver:
        """A ``FixtureResolver`` over this factory's pinned documents.

        ``accepted`` is the injected immutable accepted-C202 registry (any object with
        ``resolve_json``/``resolve_native`` — SEM00F's ``FixtureRegistry`` in tests;
        the layer is structural, this module never imports the semantics fixture).
        """
        return FixtureResolver(dict(self._documents), accepted=accepted)

    # -- one selection ------------------------------------------------------

    def _record(self, selection: Selection) -> tuple[FixtureRecord, tuple[Problem, ...]]:
        problems: list[Problem] = []
        entry = resolve_pointer(self._documents[selection.document], selection.selector)
        kind = _entry_kind(selection.selector)
        if not _shape_ok(kind, entry):
            problems.append(
                Problem(
                    "entry-shape",
                    f"selected value is not a {kind} entry",
                    selection.selector,
                )
            )
        plain_entry = (
            resolve_pointer(self._plain_documents[selection.document], selection.selector)
            if self._plain_documents
            else _plain(entry)
        )
        plain_body = _entry_body(kind, plain_entry) if isinstance(plain_entry, Mapping) else None
        computed = _fixture_sha256(plain_body)

        declared = _declared_digest(kind, entry) if _shape_ok(kind, entry) else None
        # Correction artifact digests are identity claims, not derivable hashes.
        verifiable = kind != "correction"
        if declared is not None and verifiable and declared != computed:
            problems.append(
                Problem(
                    "body-digest",
                    f"declared {declared} != computed {computed}",
                    selection.selector,
                )
            )
        if kind == "registry-addition":
            if entry.get("codec") != FIXTURE_CODEC:
                problems.append(
                    Problem(
                        "entry-codec",
                        f"codec {entry.get('codec')!r} != {FIXTURE_CODEC!r}",
                        selection.selector,
                    )
                )
            if entry.get("digest_subject") != "body":
                problems.append(
                    Problem(
                        "entry-codec",
                        f"digest_subject {entry.get('digest_subject')!r} != 'body'",
                        selection.selector,
                    )
                )

        schema = self._bind(kind, plain_entry, plain_body, selection, problems)
        record = FixtureRecord(
            selection=selection,
            kind=kind,
            schema=schema,
            body_digest=declared if declared is not None else computed,
            computed_body_digest=computed if verifiable else None,
            problems=tuple(problems),
            _entry=entry,
        )
        return record, tuple(problems)

    def _bind(
        self,
        kind: EntryKind,
        entry: Any,
        body: Any,
        selection: Selection,
        problems: list[Problem],
    ) -> SchemaEntry | None:
        if kind == "record":
            ref = entry.get("schema_ref")
            if ref is None:
                return None
            try:
                schema = self._registry.lookup_uri(ref)
            except SchemaLookupError:
                problems.append(
                    Problem("schema-unbound", f"{ref} is not registered", selection.selector)
                )
                return None
            self._check(body, schema, selection, problems)
            return schema
        name = _schema_name(kind, entry)
        if name is None:
            return None
        candidates = _candidates(self._registry, name)
        if not candidates:
            return None  # unbound artifact kind: no registered def exists
        results = [(c, self._result(body, c, selection)) for c in candidates]
        validating = [(c, r) for c, r in results if isinstance(r, ValidationResult) and r.valid]
        if len(validating) == 1:
            return validating[0][0]
        if len(validating) > 1:
            problems.append(
                Problem(
                    "schema-ambiguous",
                    f"{name}: {len(validating)} registered defs validate this body",
                    selection.selector,
                )
            )
            return None
        # Zero validating candidates: the body fails every def carrying its name. Bind
        # deterministically (first candidate by URI) and surface its failure — a
        # recorded defect, never a silent repair.
        bound, outcome = results[0]
        self._record_outcome(outcome, selection, problems)
        return bound

    def _result(
        self, body: Any, schema: SchemaEntry, selection: Selection
    ) -> ValidationResult | Problem:
        try:
            return self._validator.validate_entry(body, schema)
        except InstanceError as exc:
            return Problem("instance", str(exc), selection.selector)

    def _check(
        self,
        body: Any,
        schema: SchemaEntry,
        selection: Selection,
        problems: list[Problem],
    ) -> None:
        self._record_outcome(self._result(body, schema, selection), selection, problems)

    @staticmethod
    def _record_outcome(
        outcome: ValidationResult | Problem,
        selection: Selection,
        problems: list[Problem],
    ) -> None:
        if isinstance(outcome, Problem):
            problems.append(outcome)
            return
        for issue in outcome.issues:
            problems.append(
                Problem(
                    "schema-validation",
                    f"{outcome.schema_uri}: {issue.instance_path or '/'}: {issue.message}",
                    selection.selector,
                )
            )


def f1_fixture(**kwargs: Any) -> FixtureCorpus:
    """The materialized corpus: ``FixtureFactory.load(**kwargs).corpus()``."""
    return FixtureFactory.load(**kwargs).corpus()
