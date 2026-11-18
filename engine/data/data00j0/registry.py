"""The single schema registry: exact original bodies under their original URI, version and digest.

``SchemaRegistry`` is immutable. ``register`` builds one from pinned documents and ordered
selections; ``SchemaRegistry.extend`` returns a new registry that keeps every existing entry
unchanged and adds a later producer's own selections (DATA00F0 extends DATA00J0's registry this
way). Every build and extension is all-or-nothing and refuses:

* a source whose bytes, parse, identity, version or URI differ from the pinned original;
* a selector outside the document's schema root, or naming no node;
* a selection already registered (by file and selector, or by URI), even with an equal body:
  a registered schema is registered exactly once;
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
(``sources.NESTED_ROOT_URIS``).

Static schema conformance only: no instance is validated here (the composed validator is
DATA00F0's), and nothing grants runtime eligibility, source truth or current authorization.
"""

from __future__ import annotations

import copy
import posixpath
import threading
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Final, NoReturn

from engine.foundation.fund02.cjson import Json

from .pointer import PointerError, resolve_pointer, value_problems
from .shape import _SCHEMA, _SCHEMA_LIST, _SCHEMA_MAP, refs, shape_problems
from .sources import (
    REPO_ROOT,
    LoadedDocument,
    SchemaDocument,
    load_document,
    nested_root_problems,
    read_document,
)

REGISTRAR: Final = "DATA00J0"
QUALIFICATION: Final = (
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
    registrar: str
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
        token = raw.replace("~1", "/").replace("~0", "~")
        # A member name or an array index under a map or list keyword, or a single-schema keyword.
        if state != "schema" or token in _SCHEMA:
            state = "schema"
        elif token in _SCHEMA_MAP:
            state = "map"
        elif token in _SCHEMA_LIST:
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

    __slots__ = ("_by_file", "_by_uri", "_documents", "_entries", "_registrars")
    _documents: tuple[SchemaDocument, ...]
    _entries: tuple[SchemaEntry, ...]
    _by_file: Mapping[tuple[str, str], SchemaEntry]
    _by_uri: Mapping[str, SchemaEntry]
    _registrars: tuple[str, ...]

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
        init(self, "_registrars", tuple(dict.fromkeys(e.registrar for e in entries)))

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
    def registrars(self) -> tuple[str, ...]:
        return self._registrars

    def entries(self, registrar: str | None = None) -> tuple[SchemaEntry, ...]:
        """All entries in registration order, or only one registrar's."""
        if registrar is None:
            return self._entries
        return tuple(e for e in self._entries if e.registrar == registrar)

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
        registrar: str,
        selections: Sequence[Selection],
        *,
        root: Path = REPO_ROOT,
        sources: Mapping[str, bytes] | None = None,
    ) -> SchemaRegistry:
        """A new registry with every existing entry unchanged plus ``registrar``'s selections.

        ``self`` is never modified; any refusal raises ``SchemaRegistrationError`` and
        registers nothing. ``sources`` (path → bytes) replaces reading the committed file, for
        callers that already hold the exact bytes; they are hash-checked all the same.
        """
        if not registrar or registrar in self._registrars:
            raise SchemaRegistrationError(
                "registrar", [f"registrar {registrar!r} is empty or has already registered"]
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
            entry = SchemaEntry(document, selector, registrar, copy.deepcopy(body))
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


def selection_problems(
    registry: SchemaRegistry,
    expected: Sequence[Mapping[str, object]],
    *,
    registrar: str = REGISTRAR,
) -> list[str]:
    """The complete inventory oracle: ``registrar``'s entries must be exactly ``expected``
    (``{"path", "selector", "body"}`` items, plain ``json`` values), in the same order, with
    typed-equal bodies. Reports every missing, unexpected, reordered and changed selection."""
    entries = registry.entries(registrar)
    have = [(e.path, e.selector) for e in entries]
    want = [(str(x["path"]), str(x["selector"])) for x in expected]
    have_set, want_set = set(have), set(want)
    problems = [f"missing {p}{s}" for p, s in want if (p, s) not in have_set]
    problems += [f"unexpected {p}{s}" for p, s in have if (p, s) not in want_set]
    if len(set(want)) != len(want):
        problems.append("expected inventory repeats a selection")
    if not problems and have != want:
        first = next(i for i, (a, b) in enumerate(zip(have, want, strict=True)) if a != b)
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
    registrar: str,
    selections: Sequence[Selection],
    *,
    root: Path = REPO_ROOT,
    sources: Mapping[str, bytes] | None = None,
) -> SchemaRegistry:
    """A fresh registry holding exactly ``registrar``'s selections (complete closure required)."""
    return EMPTY.extend(registrar, selections, root=root, sources=sources)


_J0_LOCK: Final = threading.Lock()
_j0: SchemaRegistry | None = None


def j0_registry() -> SchemaRegistry:
    """DATA00J0's registry of its 114 selections, built exactly once (also on concurrent first
    access: the build runs under a lock) from the pinned original bytes."""
    global _j0
    registry = _j0
    if registry is None:
        with _J0_LOCK:
            registry = _j0
            if registry is None:
                from .selections import J0_SELECTIONS

                registry = register(REGISTRAR, [Selection(d, s) for d, s in J0_SELECTIONS])
                _j0 = registry
    return registry


def _reset_for_tests() -> None:
    """Forget the built J0 registry so a test can observe a first build (tests only)."""
    global _j0
    with _J0_LOCK:
        _j0 = None
