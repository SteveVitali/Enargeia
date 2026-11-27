"""The composed registered-schema validator: a standards JSON Schema 2020-12 engine over the
registry's exact bodies, offline, with ECMA-262 ``pattern``.

Engine: ``jsonschema`` (``Draft202012Validator``, pinned in ``uv.lock``) with ``referencing`` for
``$ref``. No second registry or loader: the validator only *projects* the registered entries of a
``SchemaRegistry`` (``schema_registry()`` for ``schema_validator()``) into in-memory resources, one
per registered document, holding exactly that document's registered ``$defs`` (plain-``json``
copies of the exact codec bodies; every number is an integer, which the registry's stdlib-parity
rule guarantees). A
``$ref`` to anything not registered therefore fails: there is no partial or substituted body.

Each projection is reachable under two URIs: its original document URI (for absolute references,
e.g. D201 -> ``urn:enargeia:schema:F2:1.0.0#/$defs/PolicyBinding``) and an internal hierarchical
base ``file:///<repository path>`` (for relative references, e.g. C202 ->
``C201-contracts.json#/$defs/Digest``), so references resolve exactly as
``SchemaRegistry.resolve_ref`` does (ADR-017 §4); ``ref_agreement_problems`` proves it per
reference from each entry's internal base. (A projection entered by its URN resolves relative
file references against a URN, which has no hierarchy; today only D201 -> F2 enters by URN and
F2 bodies hold only local references, so every reference agrees. The URN-registered projection
is a synthesized document of registered ``$defs`` only.) Nothing is fetched or read: the
resource registry has no retrieval function, and projections are never handed out.

Semantics fixed here (ADR-019):

* ``pattern`` is ECMA-262 (``regress``, ``u`` flag), not Python ``re``: ``$`` does not match
  before a trailing line feed. A body that would need Python regular expressions elsewhere
  (``patternProperties``) is refused at construction.
* ``format`` is an annotation (the 2020-12 default; no format assertion).
* A registered body holding ``$schema`` anywhere is refused at construction: the engine would
  switch to the class it names, without the ECMA ``pattern`` or the ``$ref`` memo (ADR-029).
* Each ``ValidationIssue`` names the registered entry holding the failing keyword and the
  keyword's absolute location in the original document (``keyword_location``), found by object
  identity in the projections; the engine's own ``schema_path`` omits ``$ref`` steps (ADR-021).
* Instances are plain JSON values; ``json_instance`` converts an exact FUND02 value (refusing a
  number it cannot convert exactly) and raises ``InstanceError``. A string or member name holding
  a surrogate code point (a lone surrogate: not Unicode scalar text, so not JSON text), a cyclic
  container, a container object that appears more than once (shared by identity: a JSON value
  is a tree, and neither FUND02's parser nor stdlib ``json`` shares one), a ``str``/``dict``/
  ``list`` subclass and nesting deeper than ``cjson.MAX_NESTING_DEPTH`` containers are not plain
  JSON values: they are refused before any keyword (``pattern`` included) is applied, so neither
  a ``UnicodeEncodeError`` nor a hang (the walk visits each container once, and a refused
  instance never reaches the engine or the conversion) nor a ``RecursionError`` comes out of the
  walk (ADR-026, ADR-027).
* A plain ``int`` with more decimal digits than the interpreter's integer-string limit
  (``sys.get_int_max_str_digits()``, 4300 by default; the stdlib ``json`` parser refuses such a
  token itself) is refused by the walk, measured without ``str`` (ADR-028): the engine's
  messages repr the instance, which would raise ``ValueError``.
* Within one ``validate`` call each ``$ref`` evaluation is memoized per (instance node, resolved
  target, base URI, dynamic scope) and every hit returns fresh copies of the cached top-level
  errors (ADR-028). That is sound because a validated instance is a tree of exact types, so a
  node is reached by one path and never changes during the call. A ``ValidationIssue``'s
  ``alternatives`` are built on first access from the engine's errors (absolute paths computed
  from the parent issue's), so a recursive schema such as C202 ``IRExpression`` costs linear time
  to validate, while the issue tree of an invalid deep chain, whose size is exponential in its
  depth, is only expanded as far as a caller reads it. Results are those of the unmemoized engine
  exactly (a differential test compares them issue for issue).
* ``schema_validator()`` (like ``schema_registry()``) is built exactly once, also on concurrent
  first access (the package's locked-singleton helper; ADR-026), and its ``registry`` is
  ``schema_registry()``.
* The ``$ref`` memo and the error copies use the ``jsonschema``/``referencing`` private API
  (pinned in ``uv.lock``; ADR-028). That use is confined to the section marked "jsonschema
  private API" below, with its regression tests (the differential against the unmemoized engine
  and the pinned-version check).

A pass is structural only: never runtime eligibility, source truth, human truth or current
authorization (the semantic constraints C202 says JSON Schema does not prove stay their owners').
"""

from __future__ import annotations

import math
import sys
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from types import MappingProxyType
from typing import Any, Final

import jsonschema
import regress
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from engine.codec import (
    MAX_NESTING_DEPTH,
    MAX_NUMERIC_TOKEN,
    CodecError,
    Json,
    JsonNumber,
    escape,
    resolve_pointer,
    unescape,
)

from .documents import SchemaDocument
from .registry import SchemaEntry, SchemaLookupError, SchemaRegistry, schema_registry
from .shape import SUBSCHEMA_KEYWORDS, SUBSCHEMA_LIST_KEYWORDS, SUBSCHEMA_MAP_KEYWORDS
from .singleton import BuiltOnce

DIALECT: Final = "https://json-schema.org/draft/2020-12/schema"
ECMA_FLAGS: Final = "u"
_PYTHON_REGEX_KEYWORDS: Final = frozenset({"patternProperties"})
VALIDATION_QUALIFICATION: Final = (
    "static schema conformance only: exact original bodies, identities, $ref closure and "
    "structural instance validation; no runtime eligibility, source truth, human truth or "
    "current authorization"
)


class SchemaValidatorError(ValueError):
    """The registry cannot be validated against faithfully (nothing is constructed)."""

    def __init__(self, code: str, problems: Iterable[str]) -> None:
        self.code = code
        self.problems = tuple(problems)
        super().__init__(f"{code}: {'; '.join(self.problems[:8])}")


class InstanceError(TypeError):
    """The instance is not a plain JSON value (exactly ``dict``/``list``/``str``/``int``/finite
    ``float``/``bool``/``None``, no subclass; a tree: no container object reached twice, so
    acyclic and unshared; at most ``MAX_NESTING_DEPTH`` containers deep; no surrogate code point
    in a string or member name; no ``int`` beyond the interpreter's integer-string limit); no
    validation result is produced for it."""


@cache
def _ecma(pattern: str) -> regress.Regex:
    return regress.Regex(pattern, ECMA_FLAGS)


def _ecma_pattern(
    validator: Any, pattern: str, instance: object, schema: Mapping[str, Any]
) -> Iterator[ValidationError]:
    """2020-12 ``pattern`` with ECMA-262 semantics (unanchored search)."""
    if isinstance(instance, str) and _ecma(pattern).find(instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


# --- jsonschema private API -------------------------------------------------------------------
# The only use of jsonschema/referencing internals (pinned jsonschema 4.26.0, referencing 0.37.0;
# ADR-028): ``Validator._validate_reference``, ``Validator._resolver``,
# ``jsonschema.exceptions._WrappedReferencingError``, ``Resolver._base_uri`` and
# ``Resolver.dynamic_scope()`` in ``_memoized_ref``, and the error copy in ``_fresh``. An upgrade
# must re-run the memo differential (results equal to the unmemoized engine, issue for issue).

# The ``$ref`` memo of the ``validate`` call running in this context (``None``: unmemoized, the
# engine's own ``$ref``). Key: (id of the instance node, id of the resolved target, base URI,
# dynamic scope); value: (the node, the target, the pristine top-level errors). Holding the node
# and the target keeps both alive, so an id is never reused within the call (ADR-028).
_RefKey = tuple[int, int, str, tuple[str, ...]]
_RefMemo = dict[_RefKey, tuple[object, object, tuple[ValidationError, ...]]]
_REF_MEMO: Final[ContextVar[_RefMemo | None]] = ContextVar(
    "schema_validation_ref_memo", default=None
)


def _fresh(error: ValidationError) -> ValidationError:
    """A copy of a top-level ``$ref`` error that its new consumers may mutate: own relative paths
    (the engine prepends to them as the error propagates) and no parent; the ``context`` list and
    its errors, which the engine never touches again once an error is built, are shared."""
    new = BaseException.__new__(type(error))
    new.__dict__.update(vars(error))
    new.path = new.relative_path = deque(error.relative_path)
    new.schema_path = new.relative_schema_path = deque(error.relative_schema_path)
    new.parent = None
    new.__cause__ = error.__cause__
    return new


def _memoized_ref(
    validator: Any, ref: str, instance: object, schema: Mapping[str, Any]
) -> Iterator[ValidationError]:
    """2020-12 ``$ref``, memoized for the running ``validate`` call (see ``_REF_MEMO``)."""
    memo = _REF_MEMO.get()
    if memo is None:
        yield from validator._validate_reference(ref=ref, instance=instance)
        return
    try:
        resolved = validator._resolver.lookup(ref)
    except Unresolvable as err:
        raise jsonschema.exceptions._WrappedReferencingError(err) from err
    resolver = resolved.resolver
    key = (
        id(instance),
        id(resolved.contents),
        str(resolver._base_uri),
        tuple(str(uri) for uri, _ in resolver.dynamic_scope()),
    )
    hit = memo.get(key)
    if hit is not None and hit[0] is instance and hit[1] is resolved.contents:
        for error in hit[2]:
            yield _fresh(error)
        return
    errors = list(validator._validate_reference(ref=ref, instance=instance))
    memo[key] = (instance, resolved.contents, tuple(_fresh(e) for e in errors))
    yield from errors


_Engine: Final[Any] = jsonschema.validators.extend(
    jsonschema.Draft202012Validator, {"pattern": _ecma_pattern, "$ref": _memoized_ref}
)
_META: Final[Any] = jsonschema.Draft202012Validator(jsonschema.Draft202012Validator.META_SCHEMA)

# --- end of the jsonschema private API ---------------------------------------------------------


def internal_uri(document: SchemaDocument) -> str:
    """The hierarchical in-memory base of a projection (never read or fetched)."""
    return f"file:///{document.path}"


def plain(value: Json) -> Any:
    """A plain ``json`` copy of an exact FUND02 value; refuses a non-integral number."""
    if isinstance(value, JsonNumber):
        number = value.as_decimal()
        if number != number.to_integral_value():
            raise SchemaValidatorError("number", [f"{value.canonical()} is not an integer"])
        return int(number)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [plain(item) for item in value]
    return value


def json_instance(value: Json) -> Any:
    """The plain JSON instance of an exact FUND02 value (as the FUND02 parser returns it), for
    ``validate``: a ``JsonNumber`` becomes an ``int`` when integral, else a ``float`` only when
    that float is exactly the same number (so ``0.5`` converts and ``0.1`` is refused: a rounded
    number could pass ``type``, ``minimum`` or ``multipleOf`` checks the exact value fails).

    Raises ``InstanceError`` (never ``SchemaValidatorError``) for an inexact or out-of-range
    number, a non-string member name, a surrogate code point, a cyclic, shared or over-deep
    value, a ``str``/``dict``/``list`` subclass or any other non-JSON value. Values are copied."""
    problems = _structure_problems(value, "", exact_numbers=True)
    if problems:
        raise InstanceError("; ".join(problems[:8]))
    return _converted(value)


def _converted(value: Json) -> Any:
    """``json_instance`` after the structural check (a plain tree, bounded, so each container is
    converted once and the recursion depth is at most ``MAX_NESTING_DEPTH``)."""
    if type(value) is JsonNumber:
        if not -MAX_NUMERIC_TOKEN < value.exponent < MAX_NUMERIC_TOKEN:
            # Refused beyond either bound (as parsed FUND02 numbers there always were). Below
            # -4096 no float or int exists (a float's exact decimal expansion has an exponent
            # above -1100). Above 4096 no float exists, but exact ints within the 4300-digit
            # limit do (exponents 4096-4299, e.g. ``1e4200``): those are refused too (ADR-029
            # corrects ADR-028 §3, which said none existed; behaviour unchanged).
            raise InstanceError(f"exponent {value.exponent} is out of range to convert exactly")
        try:
            number = value.as_decimal()
        except CodecError as exc:
            raise InstanceError(f"not convertible exactly: {exc}") from exc
        if number == number.to_integral_value():
            integral = int(number)
            if _too_many_digits(integral):
                raise InstanceError(f"integer of {value.exponent + 1} digits {_DIGITS_LIMIT_TEXT}")
            return integral
        converted = float(number)
        if not math.isfinite(converted) or Decimal(converted) != number:
            raise InstanceError(f"{value.canonical()} has no exactly equal JSON float")
        return converted
    if type(value) is dict:
        return {key: _converted(item) for key, item in dict.items(value)}
    if type(value) is list:
        return [_converted(item) for item in value]
    return value


def instance_problems(instance: object, at: str = "") -> list[str]:
    """Why ``instance`` is not a plain JSON value (empty: it is one). Iterative and terminating:
    each container is walked once: met again on its own path it is reported as a cycle, met
    again on another path as shared (a JSON value is a tree); nesting deeper than
    ``MAX_NESTING_DEPTH`` containers is reported where it occurs; a ``str``/``dict``/``list``
    subclass is not a plain JSON value (ADR-027)."""
    return _structure_problems(instance, at, exact_numbers=False)


_DIGITS_LIMIT_TEXT: Final = "exceeds the interpreter's integer-string limit"
_POWERS: dict[int, int] = {}


def _too_many_digits(value: int) -> bool:
    """More decimal digits than ``sys.get_int_max_str_digits()`` (0: no limit), so ``repr``
    (in the engine's messages) would raise; measured by ``bit_length`` and one comparison,
    never ``str``."""
    limit = sys.get_int_max_str_digits()
    if not limit or value.bit_length() * 0.30103 < limit - 1:  # log10(2) < 0.30103
        return False
    bound = _POWERS.get(limit)
    if bound is None:
        bound = _POWERS[limit] = 10**limit
    return abs(value) >= bound


def _has_surrogate(text: str) -> bool:
    """A surrogate code point (U+D800..U+DFFF): a lone surrogate, never Unicode scalar text."""
    try:
        str.encode(text, "utf-8")  # never an override: the caller passes an exact ``str``
    except UnicodeEncodeError:
        return True
    return False


_TYPE_NAME: Final[Any] = type.__dict__["__name__"]


def _type_name(value: object) -> str:
    """The name of ``value``'s type, read through ``type`` itself: a metaclass may override
    ``__name__`` (even to raise), so neither it nor the value's ``repr`` is consulted (ADR-029)."""
    try:
        name = _TYPE_NAME.__get__(type(value), type)
    except Exception:  # defence in depth: the getset of a real type does not raise
        return "an unnamed type"
    return name if type(name) is str else "an unnamed type"


def _structure_problems(instance: object, at: str, *, exact_numbers: bool) -> list[str]:
    """``instance_problems``; with ``exact_numbers`` a FUND02 ``JsonNumber`` is also accepted
    (the input of ``json_instance``, which converts it)."""
    problems: list[str] = []
    on_path: set[int] = set()  # the containers enclosing the current node
    walked: set[int] = set()  # every container already entered (the instance keeps it alive)
    # (node, pointer, containers enclosing it, leaving): a ``leaving`` item closes a container.
    stack: list[tuple[object, str, int, bool]] = [(instance, at, 0, False)]
    while stack:
        node, here, depth, leaving = stack.pop()
        where = here or "/"
        if leaving:
            on_path.discard(id(node))
            continue
        if node is None or type(node) is bool:
            continue
        if type(node) is str:
            if _has_surrogate(node):
                problems.append(f"{where}: string holds a lone surrogate (not JSON text)")
            continue
        if type(node) is int:
            if _too_many_digits(node):
                problems.append(f"{where}: integer {_DIGITS_LIMIT_TEXT} (ADR-028)")
            continue
        if exact_numbers and type(node) is JsonNumber:
            continue
        if type(node) is float:
            if not math.isfinite(node):
                problems.append(f"{where}: {float.__repr__(node)} is not a JSON number")
            continue
        # Exactly ``dict``/``list`` (also for ``json_instance``): a subclass may override
        # iteration, so what was checked need not be what is validated or converted (ADR-027).
        if type(node) is not dict and type(node) is not list:
            problems.append(f"{where}: {_type_name(node)} is not a plain JSON value")
            continue
        if id(node) in on_path:
            problems.append(f"{where}: cyclic reference to an enclosing container")
            continue
        if id(node) in walked:
            # Shared by identity: not a JSON tree, and expanding it again (here, in the engine
            # or in the conversion) is exponential in the number of shared levels (ADR-027).
            problems.append(f"{where}: container already reached by another path (shared)")
            continue
        if depth >= MAX_NESTING_DEPTH:
            problems.append(f"{where}: nested deeper than {MAX_NESTING_DEPTH} containers")
            continue
        walked.add(id(node))
        on_path.add(id(node))
        stack.append((node, here, depth, True))
        children: list[tuple[object, str, int, bool]] = []
        if type(node) is dict:
            for key, item in dict.items(node):
                if type(key) is not str:
                    # The type name only: a foreign key's ``repr`` may raise (ADR-028).
                    problems.append(
                        f"{where}: member name of type {_type_name(key)} is not a string"
                    )
                    continue
                if _has_surrogate(key):
                    problems.append(f"{where}: member name holds a lone surrogate (not JSON text)")
                    continue
                children.append((item, f"{here}/{escape(key)}", depth + 1, False))
        else:
            children.extend((item, f"{here}/{i}", depth + 1, False) for i, item in enumerate(node))
        stack.extend(reversed(children))
    return problems


def _pointer(parts: Iterable[object]) -> str:
    return "".join(f"/{escape(str(part))}" for part in parts)


_Locate = Callable[[object], tuple[str, str] | None]
_Pending = tuple[
    tuple[ValidationError, ...], tuple[object, ...], tuple[object, ...], "_Locate | None"
]


class ValidationIssue:
    """One standards-engine error: where in the instance, which schema keyword, and, for an
    ``anyOf``/``oneOf`` failure, the errors of each alternative.

    Immutable, compared and hashed by value like the frozen dataclass it replaces (ADR-028). The
    ``alternatives`` of an issue built by ``validate`` are converted from the engine's errors on
    first access (each with its absolute paths, computed from this issue's), so an exponentially
    large issue tree is expanded only as far as a caller reads it; the values are exactly those of
    an eager conversion."""

    __slots__ = (
        "_alternatives",
        "_pending",
        "entry_uri",
        "instance_path",
        "keyword",
        "keyword_location",
        "message",
        "schema_path",
    )
    instance_path: str  # RFC 6901 pointer into the instance ('' = the instance itself)
    # The engine's evaluation path from the validation root, as jsonschema reports it: it OMITS
    # every ``$ref`` step, so across nested references it is ambiguous (the keywords of a
    # referring schema and of its target interleave). Use ``keyword_location`` to locate.
    schema_path: str
    keyword: str
    message: str
    # The registered entry whose body holds the failing keyword (its original URI, e.g.
    # ``urn:enargeia:phase2:c201:candidate:1#/$defs/Digest``), and the keyword's absolute
    # location in the original document (``<entry_uri><pointer within the body>/<keyword>``,
    # the 2020-12 "absoluteKeywordLocation"). From ``validate`` both are ``None`` only for an
    # error of a boolean ``false`` subschema (no registered body holds one where the engine
    # descends: ADR-021).
    entry_uri: str | None
    keyword_location: str | None
    _alternatives: tuple[ValidationIssue, ...]
    _pending: _Pending | None

    def __init__(
        self,
        instance_path: str,
        schema_path: str,
        keyword: str,
        message: str,
        entry_uri: str | None = None,
        keyword_location: str | None = None,
        alternatives: Iterable[ValidationIssue] = (),
    ) -> None:
        init = object.__setattr__
        init(self, "instance_path", instance_path)
        init(self, "schema_path", schema_path)
        init(self, "keyword", keyword)
        init(self, "message", message)
        init(self, "entry_uri", entry_uri)
        init(self, "keyword_location", keyword_location)
        init(self, "_alternatives", tuple(alternatives))
        init(self, "_pending", None)

    # The frozen dataclass's positional pattern order (ADR-029).
    __match_args__ = (
        "instance_path",
        "schema_path",
        "keyword",
        "message",
        "entry_uri",
        "keyword_location",
        "alternatives",
    )

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"ValidationIssue is immutable (cannot set {name})")

    def __reduce__(self) -> tuple[type[ValidationIssue], tuple[object, ...]]:
        """``copy``, ``deepcopy`` and ``pickle`` rebuild through ``__init__`` with every field,
        the ``alternatives`` converted (the pending engine errors are never copied): an equal
        value, as with the frozen dataclass (ADR-029)."""
        return (ValidationIssue, self._fields())

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"ValidationIssue is immutable (cannot delete {name})")

    @property
    def alternatives(self) -> tuple[ValidationIssue, ...]:
        pending = self._pending
        if pending is not None:
            context, path, schema_path, locate = pending
            converted = tuple(
                _issue(
                    e, locate, (*path, *e.relative_path), (*schema_path, *e.relative_schema_path)
                )
                for e in context
            )
            # The value first, then the marker: a concurrent reader sees one of two equal tuples.
            object.__setattr__(self, "_alternatives", converted)
            object.__setattr__(self, "_pending", None)
            return converted
        return self._alternatives

    def _fields(self) -> tuple[object, ...]:
        return (
            self.instance_path,
            self.schema_path,
            self.keyword,
            self.message,
            self.entry_uri,
            self.keyword_location,
            self.alternatives,
        )

    def __eq__(self, other: object) -> bool:
        if type(other) is not ValidationIssue:
            return NotImplemented
        return self._fields() == other._fields()

    def __hash__(self) -> int:
        return hash(self._fields())

    def __repr__(self) -> str:
        names = ("instance_path", "schema_path", "keyword", "message", "entry_uri",
                 "keyword_location", "alternatives")  # fmt: skip
        body = ", ".join(f"{n}={v!r}" for n, v in zip(names, self._fields(), strict=True))
        return f"ValidationIssue({body})"

    @classmethod
    def from_error(
        cls,
        error: ValidationError,
        locate: _Locate | None = None,
    ) -> ValidationIssue:
        """``locate(schema)`` maps the schema object holding the failing keyword to its
        ``(entry_uri, pointer within the entry body)``; without it no location is given. The
        error's own absolute paths are used; its alternatives' are this issue's plus their
        relative paths (the same values for a tree of errors, which is what the engine
        produces without the memo)."""
        return _issue(error, locate, tuple(error.absolute_path), tuple(error.absolute_schema_path))

    def walk(self) -> Iterator[ValidationIssue]:
        """This issue and, depth first, every nested alternative issue."""
        yield self
        for alternative in self.alternatives:
            yield from alternative.walk()


def _issue(
    error: ValidationError,
    locate: _Locate | None,
    path: tuple[object, ...],
    schema_path: tuple[object, ...],
) -> ValidationIssue:
    """The issue of ``error`` at the given absolute paths; its alternatives are pending."""
    found = locate(error.schema) if locate is not None else None
    keyword = None if error.validator is None else str(error.validator)
    issue = ValidationIssue(
        instance_path=_pointer(path),
        schema_path=_pointer(schema_path),
        keyword=str(error.validator),
        message=error.message,
        entry_uri=None if found is None else found[0],
        keyword_location=(
            None if found is None or keyword is None else f"{found[0]}{found[1]}/{escape(keyword)}"
        ),
    )
    if error.context:
        object.__setattr__(issue, "_pending", (tuple(error.context), path, schema_path, locate))
    return issue


def _eager_issue(error: ValidationError, locate: _Locate | None) -> ValidationIssue:
    """The pre-memo conversion (tests only: the differential's reference). Every issue takes the
    error's own absolute paths through jsonschema's parent chain, converted eagerly."""
    found = locate(error.schema) if locate is not None else None
    keyword = None if error.validator is None else str(error.validator)
    return ValidationIssue(
        instance_path=_pointer(error.absolute_path),
        schema_path=_pointer(error.absolute_schema_path),
        keyword=str(error.validator),
        message=error.message,
        entry_uri=None if found is None else found[0],
        keyword_location=(
            None if found is None or keyword is None else f"{found[0]}{found[1]}/{escape(keyword)}"
        ),
        alternatives=tuple(_eager_issue(e, locate) for e in error.context or ()),
    )


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """The structural outcome of validating one instance against one registered schema."""

    schema_uri: str
    version: str
    digest: str
    issues: tuple[ValidationIssue, ...]
    qualification: str = VALIDATION_QUALIFICATION

    @property
    def valid(self) -> bool:
        return not self.issues

    def instance_paths(self) -> frozenset[str]:
        """Every instance location named by an issue or a nested alternative."""
        return frozenset(i.instance_path for issue in self.issues for i in issue.walk())


class SchemaValidator:
    """Validates plain JSON instances against entries of one ``SchemaRegistry``."""

    __slots__ = ("_engines", "_locations", "_projections", "_registry", "_resources")
    _engines: dict[str, Any]
    _locations: Mapping[int, tuple[str, str]]
    _projections: Mapping[SchemaDocument, dict[str, Any]]
    _registry: SchemaRegistry
    _resources: Registry[Any]

    def __init__(self, registry: SchemaRegistry) -> None:
        problems: list[str] = []
        projections: dict[SchemaDocument, dict[str, Any]] = {}
        locations: dict[int, tuple[str, str]] = {}
        for entry in registry:
            root_defs = f"{entry.document.root}/$defs/"
            name = entry.selector[len(root_defs) :]
            if not entry.selector.startswith(root_defs) or not name or "/" in name:
                problems.append(f"{entry.uri}: not a top-level $defs entry; cannot project")
                continue
            projection = projections.setdefault(entry.document, {"$schema": DIALECT, "$defs": {}})
            body = plain(entry.body())
            projection["$defs"][unescape(name)] = body
            locations.update((id(node), (entry.uri, at)) for at, node in _objects("", body))
        for document, contents in projections.items():
            problems.extend(_dialect_problems(document, contents["$defs"]))
            problems.extend(_unsupported_keyword_problems(document, contents["$defs"]))
            problems.extend(_ecma_problems(document, contents["$defs"]))
        if problems:
            raise SchemaValidatorError("registry", problems)
        resources: list[tuple[str, Resource[Any]]] = []
        for document, contents in projections.items():
            resource = DRAFT202012.create_resource(contents)
            resources += [(internal_uri(document), resource), (document.uri, resource)]
        init = object.__setattr__
        init(self, "_registry", registry)
        init(self, "_projections", projections)
        init(self, "_locations", MappingProxyType(locations))
        init(self, "_resources", Registry().with_resources(resources))
        init(self, "_engines", {})

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"SchemaValidator is immutable (cannot set {name})")

    @property
    def registry(self) -> SchemaRegistry:
        return self._registry

    def validate(
        self,
        instance: object,
        uri: str,
        fragment: str | None = None,
        *,
        version: str,
        digest: str,
    ) -> ValidationResult:
        """Validate against the entry named by its original URI (``doc#/$defs/X``, or document
        URI plus fragment), refusing an entry whose version or digest is not the pinned one."""
        entry = self._registry.require(uri, fragment, version=version, digest=digest)
        return self.validate_entry(instance, entry)

    def validate_entry(self, instance: object, entry: SchemaEntry) -> ValidationResult:
        """Validate against a registered entry (it must be an entry of this registry)."""
        try:
            registered = self._registry.lookup_file(entry.path, entry.selector)
        except SchemaLookupError:
            registered = None
        if registered is not entry:
            raise SchemaLookupError(f"{entry.uri} is not an entry of this validator's registry")
        problems = instance_problems(instance)
        if problems:
            raise InstanceError("; ".join(problems[:8]))
        engine = self._engine(entry)
        token = _REF_MEMO.set({})  # one memo per call: instance ids are only stable within it
        try:
            issues = tuple(
                _issue(e, self._location, tuple(e.relative_path), tuple(e.relative_schema_path))
                for e in engine.iter_errors(instance)
            )
        finally:
            _REF_MEMO.reset(token)
        return ValidationResult(entry.uri, entry.version, entry.digest, issues)

    def _engine(self, entry: SchemaEntry) -> Any:
        engine = self._engines.get(entry.uri)
        if engine is None:
            schema = {"$ref": f"{internal_uri(entry.document)}#{entry.fragment}"}
            engine = _Engine(schema, registry=self._resources)
            self._engines[entry.uri] = engine
        return engine

    def _unmemoized_result(self, instance: object, entry: SchemaEntry) -> ValidationResult:
        """Tests only: the differential's reference. The same checks and engine with the
        ``$ref`` memo off and the eager, parent-chain conversion of every issue (exponential on
        an invalid deep recursive chain)."""
        registered = self._registry.lookup_file(entry.path, entry.selector)
        if registered is not entry:
            raise SchemaLookupError(f"{entry.uri} is not an entry of this validator's registry")
        problems = instance_problems(instance)
        if problems:
            raise InstanceError("; ".join(problems[:8]))
        token = _REF_MEMO.set(None)
        try:
            issues = tuple(
                _eager_issue(e, self._location) for e in self._engine(entry).iter_errors(instance)
            )
        finally:
            _REF_MEMO.reset(token)
        return ValidationResult(entry.uri, entry.version, entry.digest, issues)

    def meta_schema_problems(self) -> list[str]:
        """Every registered body that the official 2020-12 meta-schema rejects."""
        problems: list[str] = []
        for entry in self._registry:
            body = plain(entry.body())
            problems.extend(
                f"{entry.uri} {_pointer(e.absolute_path)}: {e.message}"
                for e in _META.iter_errors(body)
            )
        return problems

    def ref_agreement_problems(self) -> list[str]:
        """Every ``$ref`` whose standards-engine target is not the very node that
        ``SchemaRegistry.resolve_ref`` names (compared by object identity in the projection)."""
        problems: list[str] = []
        for entry in self._registry:
            resolver = self._resources.resolver(base_uri=internal_uri(entry.document))
            for at, ref in entry.refs():
                try:
                    expected = self._registry.resolve_ref(entry, ref)
                    target = self._projected(expected.entry)
                    node = resolve_pointer(target, expected.pointer)
                except (SchemaLookupError, LookupError) as exc:
                    problems.append(f"{entry.uri} {at}: registry: {exc}")
                    continue
                try:
                    found = resolver.lookup(ref).contents
                except Unresolvable as exc:
                    problems.append(f"{entry.uri} {at}: engine cannot resolve {ref!r}: {exc}")
                    continue
                if found is not node:
                    problems.append(f"{entry.uri} {at}: {ref!r} resolves to another node")
        return problems

    def _location(self, schema: object) -> tuple[str, str] | None:
        """``(entry URI, pointer in its body)`` of a projected schema object, by identity (the
        projections are fresh objects that live as long as this validator, so ids are stable).
        A boolean subschema is a shared singleton and has no location."""
        return self._locations.get(id(schema)) if isinstance(schema, dict) else None

    def _projected(self, entry: SchemaEntry) -> Any:
        """The live projection node the engine validates against (never handed out)."""
        name = unescape(entry.selector.rpartition("/")[2])
        return self._projections[entry.document]["$defs"][name]


def _objects(at: str, node: Any) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every JSON object in a plain value with its pointer (schema or not: an index by
    identity only ever meets the schema objects)."""
    if isinstance(node, dict):
        yield at, node
        for key, value in node.items():
            yield from _objects(f"{at}/{escape(key)}", value)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _objects(f"{at}/{i}", value)


def _walk_schemas(defs: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    for name, body in defs.items():
        yield from _subschemas(f"/$defs/{escape(name)}", body)


def _subschemas(at: str, node: Any) -> Iterator[tuple[str, Mapping[str, Any]]]:
    if not isinstance(node, dict):
        return
    yield at, node
    for key, value in node.items():
        here = f"{at}/{escape(key)}"
        if key in SUBSCHEMA_MAP_KEYWORDS and isinstance(value, dict):
            for name, child in value.items():
                yield from _subschemas(f"{here}/{escape(name)}", child)
        elif key in SUBSCHEMA_LIST_KEYWORDS and isinstance(value, list):
            for i, child in enumerate(value):
                yield from _subschemas(f"{here}/{i}", child)
        elif key in SUBSCHEMA_KEYWORDS:
            # ``contentSchema`` is an annotation in 2020-12, but its patterns are still checked.
            yield from _subschemas(here, value)


def _dialect_problems(document: SchemaDocument, defs: Mapping[str, Any]) -> list[str]:
    """Every object in a registered body holding ``$schema``. Bodies are projected as ``$defs``
    entries under the projection's own root (which alone names 2020-12), so none may: wherever
    the engine descends into an object holding ``$schema``, jsonschema's ``evolve`` switches to
    the validator class that ``$schema`` names, dropping the ECMA ``pattern`` and the ``$ref``
    memo. Every object, schema position or not, since a ``$ref`` may point at any node
    (ADR-029; the registry's shape check already refuses it in a schema position)."""
    return [
        f"{document.uri}#/$defs/{escape(name)}{at}: $schema in a registered body would switch "
        "the engine's dialect class (its ECMA pattern and $ref memo); not supported"
        for name, body in defs.items()
        for at, node in _objects("", body)
        if "$schema" in node
    ]


def _unsupported_keyword_problems(document: SchemaDocument, defs: Mapping[str, Any]) -> list[str]:
    return [
        f"{document.uri}#{at}: {keyword} would use Python regular expressions; not supported"
        for at, schema in _walk_schemas(defs)
        for keyword in _PYTHON_REGEX_KEYWORDS
        if keyword in schema
    ]


def _ecma_problems(document: SchemaDocument, defs: Mapping[str, Any]) -> list[str]:
    problems: list[str] = []
    for at, schema in _walk_schemas(defs):
        pattern = schema.get("pattern")
        if isinstance(pattern, str):
            try:
                _ecma(pattern)
            except regress.RegressError as exc:
                problems.append(f"{document.uri}#{at}: pattern {pattern!r} is not ECMA-262 ({exc})")
    return problems


def pattern_inventory(registry: SchemaRegistry) -> tuple[tuple[str, str], ...]:
    """``(schema location, pattern)`` of every ``pattern`` in the registered bodies."""
    found: list[tuple[str, str]] = []
    for entry in registry:
        for at, schema in _subschemas("", plain(entry.body())):
            pattern = schema.get("pattern")
            if isinstance(pattern, str):
                found.append((f"{entry.uri}{at}", pattern))
    return tuple(found)


# The one validator (test seam: ``_VALIDATOR.reset_for_tests``).
_VALIDATOR: Final[BuiltOnce[SchemaValidator]] = BuiltOnce(
    lambda: SchemaValidator(schema_registry())
)


def schema_validator() -> SchemaValidator:
    """The validator over the complete registry (``schema_registry()``, 180 entries), built
    exactly once (also on concurrent first access; ADR-026)."""
    return _VALIDATOR.get()
