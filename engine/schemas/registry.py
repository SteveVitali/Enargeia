"""The single schema registry: exact original bodies under their original URI, version and digest.

``schema_registry()`` is the one registry of the complete registered set: every row of
``SELECTIONS`` (the 114 ``DATA00J0`` rows, then the 66 ``DATA00F0`` rows), read from the pinned
original bytes, built exactly once (also on concurrent first access). Its entries keep their
selection's ``provenance``.

``SchemaRegistry`` is immutable. ``register`` builds one from pinned documents and ordered
selections; ``SchemaRegistry.extend`` returns a new registry that keeps every existing entry
unchanged and adds another provenance's selections (the complete registry is the ``DATA00J0``
selections extended by the ``DATA00F0`` ones). Every build and extension is all-or-nothing and
refuses:

* a source whose bytes, parse, identity, version or URI differ from the pinned original;
* a selector outside the document's schema root, or naming no node;
* a selection already registered (by file and selector, or by URI), even with an equal body:
  a registered schema is registered exactly once; and a provenance that already registered;
* a document whose path or URI is already registered with a different identity;
* a body that fails the complete 2020-12 shape check, or differs from an expected body;
* any ``$ref`` in the resulting union that does not resolve to a registered entry (an
  unavailable imported body blocks the whole registration, never a partial one).

Lookups are read-only and return fresh copies. ``$ref`` resolution is offline only: a fragment
in the same document, a relative file path resolved against the referencing document's
repository directory, or an absolute registered document URI. Nothing is fetched. A target must
be a JSON Schema (an object or a boolean) at a schema position of its body (ADR-024), and a
relative file ``$ref`` may not name a nested-root document (F2 ``P01_contract.json``): RFC 3986
would resolve its fragment against the file root, while the projections resolve it against the
nested root, so a body reaches F2 by its URI (``urn:enargeia:schema:F2:1.0.0#...``) instead
(ADR-022). A nested-root document must carry exactly its declared URI
(``documents.NESTED_ROOT_URIS``).

``selection_problems``, ``selection_inventory_problems`` and ``composition_problems`` are the
complete oracles over a registry, and ``inventory_diff`` is the one ordered-inventory comparison
they (and other inventory oracles) share.

Static schema conformance only: no instance is validated here (``validator`` does that), and
nothing grants runtime eligibility, source truth or current authorization.
"""

from __future__ import annotations

import copy
import posixpath
from collections.abc import Hashable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Final, NoReturn

from engine.codec import Json, PointerError, resolve_pointer, unescape, value_problems

from .documents import (
    SCHEMA_DOCUMENTS,
    LoadedDocument,
    SchemaDocument,
    load_document,
    nested_root_problems,
    read_document,
)
from .selections import (
    _SHARED_FIXTURES,
    KEY_ORDER_RELAXED,
    SELECTION_INVENTORY,
    SELECTIONS,
    SelectionProvenance,
)
from .shape import (
    SUBSCHEMA_KEYWORDS,
    SUBSCHEMA_LIST_KEYWORDS,
    SUBSCHEMA_MAP_KEYWORDS,
    refs,
    shape_problems,
)
from .singleton import BuiltOnce

REGISTRATION_QUALIFICATION: Final = (
    "static schema registration only: exact original bodies, identities and $ref closure; no "
    "instance validation, runtime eligibility, source truth or current authorization"
)


class SchemaRegistrationError(ValueError):
    """A registration or extension was refused; nothing was registered."""

    def __init__(self, code: str, problems: Sequence[str]) -> None:
        super().__init__(f"{code}: {'; '.join(problems[:8])}")
        self.code = code
        self.problems = tuple(problems)


class SchemaLookupError(LookupError):
    """No registered entry has the requested identity (or the identity disagrees)."""


@dataclass(frozen=True, slots=True)
class SchemaEntry:
    """One registered schema: the exact original body under its original identity."""

    document: SchemaDocument
    selector: str  # RFC 6901 pointer in the file
    provenance: str  # the selection's provenance (``SelectionProvenance`` in ``SELECTIONS``)
    _body: Json = field(repr=False, compare=False)

    @property
    def fragment(self) -> str:
        """The pointer relative to the document's schema root (the URI fragment)."""
        return self.selector[len(self.document.root) :]

    @property
    def uri(self) -> str:
        return f"{self.document.uri}#{self.fragment}"

    @property
    def path(self) -> str:
        return self.document.path

    @property
    def version(self) -> str:
        return self.document.version

    @property
    def digest(self) -> str:
        """SHA-256 of the original document bytes (the catalog ``artifact_sha256``)."""
        return self.document.sha256

    def body(self) -> Json:
        """A fresh deep copy of the exact body (FUND02 view: numbers are ``JsonNumber``)."""
        return copy.deepcopy(self._body)

    def refs(self) -> tuple[tuple[str, str], ...]:
        """``(pointer-in-body, $ref)`` for every reference in the body, in document order."""
        return tuple(refs(self._body))

    def problems_against(self, value: object, *, key_order: bool = True) -> list[str]:
        """Typed differences (value, type, key order, array order, null) between the exact
        body and a plain ``json``-decoded ``value``; empty means equal. ``key_order=False``
        compares objects by JSON object equality (for a consumer whose own packet encoding
        reorders members); everything else stays exact."""
        return value_problems(self._body, value, key_order=key_order)


@dataclass(frozen=True, slots=True)
class ResolvedRef:
    """A ``$ref`` target: a registered entry and the pointer inside its body ('' = itself)."""

    entry: SchemaEntry
    pointer: str

    def target(self) -> Json:
        node: Json = resolve_pointer(self.entry._body, self.pointer)
        return copy.deepcopy(node)


def _schema_position(pointer: str) -> bool:
    """Whether ``pointer``, inside a registered schema body, names a schema position: the body
    itself, a member of a schema-map keyword (``$defs``, ``properties``, ...), an item of a
    schema-list keyword (``allOf``, ``prefixItems``, ...) or the value of a single-schema keyword
    (``items``, ``not``, ``additionalProperties``, ...). The vocabulary is ``shape``'s, so a
    ``$ref`` into ``examples``, ``const``, ``enum`` or a bare ``properties`` map is refused even
    when the value there happens to be an object or a boolean (ADR-024)."""
    state = "schema"
    for raw in pointer.split("/")[1:] if pointer else []:
        token = unescape(raw)
        # A member name or an array index under a map or list keyword, or a single-schema keyword.
        if state != "schema" or token in SUBSCHEMA_KEYWORDS:
            state = "schema"
        elif token in SUBSCHEMA_MAP_KEYWORDS:
            state = "map"
        elif token in SUBSCHEMA_LIST_KEYWORDS:
            state = "list"
        else:
            return False
    return state == "schema"


_NO_BODY: Final = object()


@dataclass(frozen=True, slots=True)
class Selection:
    """One selection a producer registers: a document, a file selector and, optionally, the
    exact body the producer's own contract expects there (plain ``json`` values; ``None`` is a
    JSON null, not "no expectation"). ``key_order=False`` compares that body by JSON object
    equality."""

    document: SchemaDocument
    selector: str
    expected: object = field(default=_NO_BODY, compare=False, kw_only=True)
    key_order: bool = field(default=True, kw_only=True)

    @property
    def has_expected(self) -> bool:
        return self.expected is not _NO_BODY

    @classmethod
    def expecting(
        cls, document: SchemaDocument, selector: str, body: object, *, key_order: bool = True
    ) -> Selection:
        return cls(document, selector, expected=body, key_order=key_order)


_BUILD: Final = object()  # only register()/extend() construct registries


class SchemaRegistry:
    """Immutable ordered registry of schema entries with read-only lookups.

    Built only by ``register``/``extend`` (which run every check); attributes cannot be set
    after construction and the internal maps are read-only views."""

    __slots__ = ("_by_file", "_by_uri", "_documents", "_entries", "_provenances")
    _documents: tuple[SchemaDocument, ...]
    _entries: tuple[SchemaEntry, ...]
    _by_file: Mapping[tuple[str, str], SchemaEntry]
    _by_uri: Mapping[str, SchemaEntry]
    _provenances: tuple[str, ...]

    def __init__(
        self,
        documents: tuple[SchemaDocument, ...],
        entries: tuple[SchemaEntry, ...],
        *,
        _build: object = None,
    ) -> None:
        if _build is not _BUILD:
            raise TypeError("a SchemaRegistry is built only by register() or extend()")
        init = object.__setattr__
        init(self, "_documents", tuple(documents))
        init(self, "_entries", tuple(entries))
        init(self, "_by_file", MappingProxyType({(e.path, e.selector): e for e in entries}))
        init(self, "_by_uri", MappingProxyType({e.uri: e for e in entries}))
        init(self, "_provenances", tuple(dict.fromkeys(e.provenance for e in entries)))

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError(f"SchemaRegistry is immutable (cannot set {name})")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError(f"SchemaRegistry is immutable (cannot delete {name})")

    def __copy__(self) -> SchemaRegistry:
        return self  # immutable: a copy is the same registry

    def __deepcopy__(self, memo: dict[int, object]) -> SchemaRegistry:
        return self

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self) -> Iterator[SchemaEntry]:
        return iter(self._entries)

    @property
    def documents(self) -> tuple[SchemaDocument, ...]:
        return self._documents

    @property
    def provenances(self) -> tuple[str, ...]:
        """Every provenance with an entry, in registration order."""
        return self._provenances

    def entries(self, provenance: str | None = None) -> tuple[SchemaEntry, ...]:
        """All entries in registration order, or only one provenance's."""
        if provenance is None:
            return self._entries
        return tuple(e for e in self._entries if e.provenance == provenance)

    def inventory(self) -> tuple[tuple[str, str], ...]:
        """Ordered ``(file, selector)`` of every entry."""
        return tuple((e.path, e.selector) for e in self._entries)

    def document(self, *, path: str | None = None, uri: str | None = None) -> SchemaDocument:
        """The registered document with exactly this repository path or document URI."""
        if (path is None) == (uri is None):
            raise ValueError("name exactly one of path and uri")
        for document in self._documents:
            if document.path == path or document.uri == uri:
                return document
        raise SchemaLookupError(f"no registered document path={path!r} uri={uri!r}")

    def lookup_file(self, path: str, selector: str) -> SchemaEntry:
        """The entry at ``selector`` (pointer in the file) of the file at ``path``."""
        try:
            return self._by_file[(path, selector)]
        except KeyError:
            raise SchemaLookupError(f"no schema registered at {path}{selector}") from None

    def lookup_uri(self, uri: str, selector: str | None = None) -> SchemaEntry:
        """The entry named by a full schema URI (``doc#/$defs/X``), or by a document URI and the
        selector relative to that document's schema root (the URI fragment)."""
        full = uri if selector is None else f"{uri}#{selector}"
        try:
            return self._by_uri[full]
        except KeyError:
            raise SchemaLookupError(f"no schema registered under {full}") from None

    def require(
        self,
        uri: str,
        selector: str | None = None,
        *,
        version: str,
        digest: str,
    ) -> SchemaEntry:
        """``lookup_uri`` that also refuses an entry whose version or digest is not the one the
        caller pinned."""
        entry = self.lookup_uri(uri, selector)
        if entry.version != version or entry.digest != digest:
            raise SchemaLookupError(
                f"{entry.uri} is version {entry.version} digest {entry.digest}, "
                f"not version {version} digest {digest}"
            )
        return entry

    def resolve_ref(self, entry: SchemaEntry, ref: str) -> ResolvedRef:
        """Resolve ``ref`` (as written in ``entry``'s body) to a registered entry, offline."""
        target_uri, _, fragment = ref.partition("#")
        if fragment and not fragment.startswith("/"):
            raise SchemaLookupError(f"{entry.uri}: $ref {ref!r} fragment is not a JSON pointer")
        if not target_uri:
            document = entry.document
        elif ":" in target_uri.split("/", 1)[0]:  # an absolute URI (scheme present)
            document = self._registered(uri=target_uri, ref=ref, owner=entry)
        else:
            joined = posixpath.normpath(
                posixpath.join(posixpath.dirname(entry.document.path), target_uri)
            )
            document = self._registered(path=joined, ref=ref, owner=entry)
            if document.root:
                raise SchemaLookupError(
                    f"{entry.uri}: $ref {ref!r} is a file reference into the nested-root document "
                    f"{document.path} (schema root {document.root}); its fragment is ambiguous "
                    f"between the file root and the schema root: use {document.uri}#..."
                )
        # The longest registered entry at or above the target pointer.
        candidate = fragment
        while True:
            found = self._by_uri.get(f"{document.uri}#{candidate}")
            if found is not None:
                rest = fragment[len(candidate) :]
                try:
                    target = resolve_pointer(found._body, rest)
                except PointerError as exc:
                    raise SchemaLookupError(f"{entry.uri}: $ref {ref!r}: {exc}") from None
                if not isinstance(target, dict | bool):
                    raise SchemaLookupError(
                        f"{entry.uri}: $ref {ref!r} lands on a {type(target).__name__}, "
                        "not a JSON Schema (object or boolean)"
                    )
                if not _schema_position(rest):
                    raise SchemaLookupError(
                        f"{entry.uri}: $ref {ref!r} lands inside {found.uri} at {rest!r}, "
                        "which is not a schema position (ADR-024)"
                    )
                return ResolvedRef(found, rest)
            if not candidate:
                raise SchemaLookupError(f"{entry.uri}: $ref {ref!r} names no registered schema")
            candidate = candidate.rpartition("/")[0]

    def _registered(
        self, *, ref: str, owner: SchemaEntry, path: str | None = None, uri: str | None = None
    ) -> SchemaDocument:
        try:
            return self.document(path=path, uri=uri)
        except SchemaLookupError:
            raise SchemaLookupError(
                f"{owner.uri}: $ref {ref!r} names an unregistered document"
            ) from None

    def closure_problems(self) -> list[str]:
        """Every ``$ref`` of every entry that does not resolve to a registered entry."""
        problems: list[str] = []
        for entry in self._entries:
            for at, ref in refs(entry._body):
                try:
                    self.resolve_ref(entry, ref)
                except SchemaLookupError as exc:
                    problems.append(f"{entry.uri} {at}: {exc}")
        return problems

    def extend(
        self,
        provenance: str,
        selections: Sequence[Selection],
        *,
        root: Path | None = None,
        sources: Mapping[str, bytes] | None = None,
    ) -> SchemaRegistry:
        """A new registry with every existing entry unchanged plus ``provenance``'s selections.

        ``self`` is never modified; any refusal raises ``SchemaRegistrationError`` and
        registers nothing. A provenance registers once (the refusal code and message keep their
        original ``registrar`` wording). Files are read under ``root`` (default: the repository
        checkout); ``sources`` (path → bytes) replaces reading the committed file, for callers
        that already hold the exact bytes; they are hash-checked all the same.
        """
        if not provenance or provenance in self._provenances:
            raise SchemaRegistrationError(
                "registrar", [f"registrar {provenance!r} is empty or has already registered"]
            )
        if not selections:
            raise SchemaRegistrationError("selections", ["no selection to register"])
        problems: list[str] = []
        documents = list(self._documents)
        known = {d.path: d for d in documents}
        known_uri = {d.uri: d for d in documents}
        for selection in selections:
            document = selection.document
            same = known.get(document.path) or known_uri.get(document.uri)
            if same is None:
                documents.append(document)
                known[document.path] = known_uri[document.uri] = document
            elif same != document:
                problems.append(
                    f"{document.path}: identity {document} differs from registered {same}"
                )
        for document in documents[len(self._documents) :]:
            problems.extend(nested_root_problems(document))
        if problems:
            raise SchemaRegistrationError("document-identity", problems)

        loaded: dict[str, LoadedDocument] = {}
        for document in dict.fromkeys(s.document for s in selections):
            try:
                data = (
                    sources[document.path]
                    if sources is not None and document.path in sources
                    else read_document(document, root)
                )
                loaded[document.path] = load_document(document, data)
            except ValueError as exc:
                problems.append(str(exc))
        if problems:
            raise SchemaRegistrationError("source", problems)

        new: list[SchemaEntry] = []
        seen: set[tuple[str, str]] = set()
        for selection in selections:
            document, selector = selection.document, selection.selector
            key = (document.path, selector)
            if key in self._by_file or key in seen:
                problems.append(f"{document.path}{selector}: already registered")
                continue
            seen.add(key)
            if not selector.startswith(f"{document.root}/") or selector == document.root:
                problems.append(f"{document.path}{selector}: outside schema root {document.root!r}")
                continue
            views = loaded[document.path]
            try:
                body: Json = resolve_pointer(views.exact, selector)
                plain = resolve_pointer(views.plain, selector)
            except PointerError as exc:
                problems.append(f"{document.path}: missing node {exc}")
                continue
            entry = SchemaEntry(document, selector, provenance, copy.deepcopy(body))
            problems.extend(f"{entry.uri} typed value: {p}" for p in value_problems(body, plain))
            if entry.uri in self._by_uri:  # defensive: implied by path/identity uniqueness
                problems.append(f"{entry.uri}: URI already registered")
                continue
            problems.extend(f"{entry.uri} {p}" for p in shape_problems(body))
            if selection.has_expected:
                problems.extend(
                    f"{entry.uri} expected body: {p}"
                    for p in entry.problems_against(
                        selection.expected, key_order=selection.key_order
                    )
                )
            new.append(entry)
        if problems:
            raise SchemaRegistrationError("selection", problems)

        result = SchemaRegistry(tuple(documents), (*self._entries, *new), _build=_BUILD)
        unresolved = result.closure_problems()
        if unresolved:
            raise SchemaRegistrationError("closure", unresolved)
        return result


@dataclass(frozen=True, slots=True)
class InventoryDiff[K: Hashable]:
    """How a candidate ordered inventory differs from a reference one (keys compared by equality).

    ``missing``: reference keys absent from the candidate, in reference order. ``unexpected``:
    candidate keys absent from the reference, in candidate order. ``first_difference``: when both
    hold exactly the same keys, each once, the first index at which their orders differ (``None``
    when they are equal, or when a key is missing, unexpected or repeated on either side)."""

    missing: tuple[K, ...]
    unexpected: tuple[K, ...]
    first_difference: int | None


def inventory_diff[K: Hashable](reference: Sequence[K], candidate: Sequence[K]) -> InventoryDiff[K]:
    """The one ordered-inventory comparison (see ``InventoryDiff``). Callers report repeats and
    word the messages; this decides membership and order only."""
    reference_set, candidate_set = set(reference), set(candidate)
    missing = tuple(key for key in reference if key not in candidate_set)
    unexpected = tuple(key for key in candidate if key not in reference_set)
    first: int | None = None
    unique = len(reference_set) == len(reference) and len(candidate_set) == len(candidate)
    if not missing and not unexpected and unique:
        first = next(
            (i for i, (a, b) in enumerate(zip(reference, candidate, strict=True)) if a != b), None
        )
    return InventoryDiff(missing, unexpected, first)


def selection_problems(
    registry: SchemaRegistry,
    expected: Sequence[Mapping[str, object]],
    *,
    provenance: str,
) -> list[str]:
    """The complete inventory oracle of one provenance: ``provenance``'s entries must be exactly
    ``expected`` (``{"path", "selector", "body"}`` items, plain ``json`` values), in the same
    order, with typed-equal bodies. Reports every missing, unexpected, reordered and changed
    selection."""
    entries = registry.entries(provenance)
    have = [(e.path, e.selector) for e in entries]
    want = [(str(x["path"]), str(x["selector"])) for x in expected]
    diff = inventory_diff(want, have)
    problems = [f"missing {p}{s}" for p, s in diff.missing]
    problems += [f"unexpected {p}{s}" for p, s in diff.unexpected]
    if len(set(want)) != len(want):
        problems.append("expected inventory repeats a selection")
    if not problems and diff.first_difference is not None:
        first = diff.first_difference
        problems.append(
            f"order differs at {first}: registered {have[first]} expected {want[first]}"
        )
    by_key = {(e.path, e.selector): e for e in entries}
    for item, key in zip(expected, want, strict=True):
        entry = by_key.get(key)
        if entry is not None:
            problems.extend(f"{entry.uri}: {p}" for p in entry.problems_against(item["body"]))
    return problems


EMPTY: Final = SchemaRegistry((), (), _build=_BUILD)


def register(
    provenance: str,
    selections: Sequence[Selection],
    *,
    root: Path | None = None,
    sources: Mapping[str, bytes] | None = None,
) -> SchemaRegistry:
    """A fresh registry holding exactly ``provenance``'s selections (complete closure required)."""
    return EMPTY.extend(provenance, selections, root=root, sources=sources)


def _build_registry() -> SchemaRegistry:
    """``SELECTIONS`` registered provenance by provenance, in table order: the first
    provenance's selections by ``register``, each later provenance's by ``extend``."""
    slices: dict[str, list[Selection]] = {}
    for row in SELECTIONS:
        slices.setdefault(row.provenance, []).append(Selection(row.document, row.selector))
    (first, selections), *later = slices.items()
    registry = register(first, selections)
    for provenance, more in later:
        registry = registry.extend(provenance, more)
    return registry


# The one registry (test seam: ``_REGISTRY.reset_for_tests``).
_REGISTRY: Final[BuiltOnce[SchemaRegistry]] = BuiltOnce(lambda: _build_registry())


def schema_registry() -> SchemaRegistry:
    """The complete registered set: every ``SELECTIONS`` row (114 ``DATA00J0`` entries, then 66
    ``DATA00F0`` entries; 180 with a closed ``$ref`` union), read from the pinned original bytes
    and built exactly once (also on concurrent first access)."""
    return _REGISTRY.get()


def selection_inventory_problems(
    registry: SchemaRegistry,
    expected: Sequence[Mapping[str, object]],
    *,
    inventory: Sequence[tuple[SchemaDocument, str, str]] = SELECTION_INVENTORY,
) -> list[str]:
    """The complete ordered oracle over the DATA00F0 companion selections (``{"path",
    "selector", "body"}`` items, plain ``json`` values) across both provenances.

    * ``expected`` must be exactly ``inventory`` in order (no missing, extra, repeated or
      reordered selection);
    * each selection is registered, under exactly the provenance the inventory names;
    * the ``DATA00F0`` entries are exactly that provenance's selections, in order (nothing more);
    * every body is typed-equal to the expected one: strictly (value, type, key order, array
      order, null), except the ``KEY_ORDER_RELAXED`` bodies, compared by JSON object equality.
    """
    problems: list[str] = []
    want = [(str(x["path"]), str(x["selector"])) for x in expected]
    pinned = [(d.path, s) for d, s, _ in inventory]
    if len(set(want)) != len(want):
        problems.append("expected inventory repeats a selection")
    if len(set(pinned)) != len(pinned):
        problems.append("pinned inventory repeats a selection")
    diff = inventory_diff(pinned, want)
    problems += [f"missing {p}{s}" for p, s in diff.missing]
    problems += [f"unexpected {p}{s}" for p, s in diff.unexpected]
    if not problems and diff.first_difference is not None:
        first = diff.first_difference
        problems.append(f"order differs at {first}: pinned {pinned[first]} expected {want[first]}")

    own_provenance = _SHARED_FIXTURES
    own = [
        (p, s) for (p, s), (_, _, r) in zip(pinned, inventory, strict=True) if r == own_provenance
    ]
    registered_own = [(e.path, e.selector) for e in registry.entries(own_provenance)]
    if registered_own != own:
        problems.append(f"{own_provenance} entries are not exactly its {len(own)} own selections")

    provenance_of = {(p, s): r for (p, s), (_, _, r) in zip(pinned, inventory, strict=True)}
    for item, key in zip(expected, want, strict=True):
        try:
            entry = registry.lookup_file(*key)
        except SchemaLookupError:
            problems.append(f"not registered {key[0]}{key[1]}")
            continue
        provenance = provenance_of.get(key)
        if provenance is not None and entry.provenance != provenance:
            problems.append(f"{entry.uri}: registered by {entry.provenance}, not {provenance}")
        relaxed = key in KEY_ORDER_RELAXED
        problems.extend(
            f"{entry.uri}: {p}" for p in entry.problems_against(item["body"], key_order=not relaxed)
        )
    return problems


def composition_problems(registry: SchemaRegistry) -> list[str]:
    """Invariants of the complete registry, for a consumer that receives one from elsewhere: the
    two provenances in table order, the ``DATA00J0`` entries the very (unchanged) entries of
    ``schema_registry()``, the ``DATA00F0`` entries exactly that provenance's ``SELECTIONS`` rows,
    the five pinned documents and a closed ``$ref`` union. (A whole-document URI cannot be
    registered at all: ``extend`` refuses the schema root.)"""
    problems: list[str] = []
    one = schema_registry()
    order: tuple[SelectionProvenance, ...] = tuple(
        dict.fromkeys(row.provenance for row in SELECTIONS)
    )
    first = order[0]
    entries = registry.entries()
    if registry.provenances != order:
        problems.append(f"registrars {registry.provenances} are not ({', '.join(order)})")
    closure = one.entries(first)
    if len(entries) < len(closure) or any(
        a is not b for a, b in zip(entries[: len(closure)], closure, strict=True)
    ):
        problems.append(f"the {first} entries are not the unchanged J0 registry entries")
    own = [(e.document, e.selector) for e in registry.entries(_SHARED_FIXTURES)]
    if own != [(r.document, r.selector) for r in SELECTIONS if r.provenance == _SHARED_FIXTURES]:
        problems.append(f"{_SHARED_FIXTURES} entries are not exactly its pinned selections")
    if len(registry.documents) != len(SCHEMA_DOCUMENTS) or set(registry.documents) != set(
        SCHEMA_DOCUMENTS
    ):
        problems.append("registered documents are not exactly the five pinned documents")
    problems.extend(registry.closure_problems())
    return problems
