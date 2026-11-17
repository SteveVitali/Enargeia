"""The DATA00F1 reference resolver: complete-identity resolution across the five sources.

Per the E201 ``reference_resolution`` rule, a reference resolves against, in order:

a. the injected immutable accepted-C202 registry (a structural parameter: any object
   with ``resolve_json``/``resolve_native`` — SEM00F's ``FixtureRegistry`` in tests; this
   module never imports the semantics fixture);
b. ``D201-fixtures.json`` ``/registry_additions`` (``ref`` identity → ``body``);
c. ``D201-fixtures.json`` ``/correction_registry`` (``artifact`` identity → ``body``);
d. ``D201-fixtures.json`` ``/native_trace/validated_record_rows`` — registered native
   unversioned ids resolve only through their exact owner native relation: a
   ``{kind, id}`` ref matches a row when the row's ``body.id`` equals ``id`` and
   ``kind`` is the row's ``record_type`` or the subject kind ``source_record``;
e. ``D202-fixtures.json`` ``/accepted_c202_binding/scenario_registry_additions`` —
   the registry name is the id *and* the ref's ``kind`` must agree with every kind
   the id is already claimed under in the versioned layers (a ``{kind, id}`` ref
   cannot borrow an id owned by another kind; an id claimed nowhere else resolves
   under its own claim only);
f. E201 ``/records`` by whole-body hash: ``(kind, id, version)`` plus ``body_sha256``.

Every lookup is by complete identity and every layer is consulted before answering:
a ref naming an existing ``(kind, id, version)`` with a different digest in any
layer refuses as a conflict (``ref-digest`` when no layer matches, ``ref-conflict``
when a matching layer and a mismatching layer both claim the identity); the same
identity claimed with matching digests but different bodies refuses ``ref-ambiguous``;
identical claims resolve at the earliest layer. A miss everywhere is unresolved.
Resolution always returns the target body as a fresh deep copy.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from .problems import Problem
from .sources import D201F, D202F, E201

RefSource = Literal[
    "accepted-c202",
    "registry-addition",
    "correction",
    "native-row",
    "scenario-addition",
    "record",
]

_VERSIONED = frozenset({"kind", "id", "version", "digest"})
_NATIVE = frozenset({"kind", "id"})
_OWNER = frozenset({"contract_owner", "id", "evidence_locator"})
# Keys whose subtrees are recipes, not body data (same rule as SEM00F).
SKIPPED_KEYS = frozenset({"consistency_check", "consistency_recipe"})


class RefError(LookupError):
    """A reference that resolves to nothing, or ambiguously, or conflicts."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class AcceptedRegistryLike(Protocol):
    """The injected accepted-C202 registry (SEM00F's FixtureRegistry satisfies this)."""

    def resolve_json(self, value: Any) -> Any: ...

    def resolve_native(self, value: Any) -> Any: ...


@dataclass(frozen=True, slots=True)
class ResolvedRef:
    """One resolved reference: the ref, where it was found and where it points."""

    source: RefSource
    target: str  # e.g. "D201-fixtures.json/correction_registry/6" or a record label
    _value: Mapping[str, Any] = field(repr=False, compare=False)
    _body: Any = field(repr=False, compare=False)
    path: str = ""  # pointer inside the walked body ("" for a direct resolve)

    def value(self) -> Mapping[str, Any]:
        return copy.deepcopy(dict(self._value))

    def body(self) -> Any:
        """A fresh deep copy of the resolved body."""
        return copy.deepcopy(self._body)


@dataclass(frozen=True, slots=True)
class ResolutionReport:
    """Every resolved reference occurrence plus every failure, collected."""

    resolved: tuple[ResolvedRef, ...]
    problems: tuple[Problem, ...]

    @property
    def passed(self) -> bool:
        return not self.problems


class FixtureResolver:
    """Complete-identity resolution over the fixture documents and an injected registry."""

    def __init__(
        self,
        documents: Mapping[Any, Any],
        *,
        accepted: AcceptedRegistryLike | None = None,
    ) -> None:
        self._accepted = accepted
        d201 = documents[D201F]
        d202 = documents[D202F]
        e201 = documents[E201]
        self._ra: dict[tuple[str, str, str], dict[str, Any]] = {}
        for i, entry in enumerate(d201["registry_additions"]):
            ref = entry["ref"]
            self._ra[(ref["kind"], ref["id"], ref["version"])] = {
                "digest": ref["digest"],
                "body": entry["body"],
                "target": f"{D201F.path}/registry_additions/{i}",
            }
        self._cr: dict[tuple[str, str, str], dict[str, Any]] = {}
        for i, entry in enumerate(d201["correction_registry"]):
            art = entry["artifact"]
            self._cr[(art["kind"], art["id"], art["version"])] = {
                "digest": art["digest"],
                "body": entry,  # the correction entry IS the body (artifact→body)
                "target": f"{D201F.path}/correction_registry/{i}",
            }
        self._records: dict[tuple[str, str, str], dict[str, Any]] = {}
        for i, record in enumerate(e201["records"]):
            self._records[(record["kind"], record["id"], record["version"])] = {
                "digest": record["body_sha256"],
                "body": record["body"],
                "target": f"{E201.path}/records/{i}",
            }
        self._native: dict[str, dict[str, Any]] = {}
        for i, row in enumerate(d201["native_trace"]["validated_record_rows"]):
            self._native[row["body"]["id"]] = {
                "body": row["body"],
                "record_type": row["record_type"],
                "target": f"{D201F.path}/native_trace/validated_record_rows/{i}",
            }
        self._scenario: dict[str, dict[str, Any]] = {}
        for name, body in d202["accepted_c202_binding"]["scenario_registry_additions"].items():
            self._scenario[name] = {
                "body": body,
                "target": f"{D202F.path}/accepted_c202_binding/scenario_registry_additions/{name}",
            }
        # Every kind an id is claimed under in the versioned layers: a scenario ref
        # may not borrow an id owned by another kind (complete identity, not id-only).
        self._claimed: dict[str, set[str]] = {}
        for index in (self._ra, self._cr, self._records):
            for kind, ident, _version in index:
                self._claimed.setdefault(ident, set()).add(kind)

    # -- direct resolution ---------------------------------------------------

    def resolve(self, value: Mapping[str, Any], *, path: str = "") -> ResolvedRef:
        keys = set(value)
        if keys >= _VERSIONED and isinstance(value.get("digest"), str):
            return self._versioned(value, path)
        if keys == _NATIVE:
            return self._native_ref(str(value["kind"]), str(value["id"]), value, path)
        if keys == _OWNER:
            return self._owner_ref(value, path)
        raise RefError("ref-shape", f"{sorted(keys)} is no reference shape")

    def _versioned(self, value: Mapping[str, Any], path: str) -> ResolvedRef:
        key = (value["kind"], value["id"], value["version"])
        if self._accepted is not None:
            try:
                record = self._accepted.resolve_json(dict(value))
            except Exception as exc:  # SEM00F FixtureResolutionError carries .code
                code = getattr(exc, "code", "")
                if code in {"digest", "schema-version", "ref-form"}:
                    raise RefError(
                        "ref-conflict", f"accepted-C202 registry refuses the ref: {exc}"
                    ) from exc
            else:
                return ResolvedRef(
                    source="accepted-c202",
                    target=(
                        f"accepted-c202:{record.identity.kind}/{record.identity.id}"
                        f"@{record.identity.version}"
                    ),
                    _value=dict(value),
                    _body=record.body(),
                    path=path,
                )
        indexes: tuple[tuple[RefSource, dict[tuple[str, str, str], dict[str, Any]]], ...] = (
            ("registry-addition", self._ra),
            ("correction", self._cr),
            ("record", self._records),
        )
        # Every layer is consulted before answering: a matching identity beside a
        # mismatching claim is a conflict, and equal-digest claims with different
        # bodies are ambiguous — never a first-hit win.
        hits = [(source, index[key]) for source, index in indexes if key in index]
        matched = [(source, t) for source, t in hits if t["digest"] == value["digest"]]
        if matched:
            if "schema_version" in value:
                raise RefError(
                    "ref-form",
                    f"{key}: schema_version names a C202 artifact, not {matched[0][0]}",
                )
            conflicting = [
                f"{source} {t['target']}: digest {value['digest']} != {t['digest']}"
                for source, t in hits
                if t["digest"] != value["digest"]
            ]
            if conflicting:
                raise RefError("ref-conflict", "; ".join(conflicting))
            source, target = matched[0]
            ambiguous = [
                f"{other_source} {other['target']}"
                for other_source, other in matched[1:]
                if other["body"] != target["body"]
            ]
            if ambiguous:
                raise RefError(
                    "ref-ambiguous",
                    f"{key}: {source} {target['target']} and "
                    + "; ".join(ambiguous)
                    + " claim different bodies",
                )
            return ResolvedRef(
                source=source,
                target=target["target"],
                _value=dict(value),
                _body=target["body"],
                path=path,
            )
        if hits:
            conflicts = [
                f"{source} {t['target']}: digest {value['digest']} != {t['digest']}"
                for source, t in hits
            ]
            raise RefError("ref-digest", "; ".join(conflicts))
        raise RefError("unresolved", f"{key} names no fixture or accepted body")

    def _native_ref(
        self, kind: str, ident: str, value: Mapping[str, Any], path: str
    ) -> ResolvedRef:
        if self._accepted is not None:
            try:
                record = self._accepted.resolve_native({"kind": kind, "id": ident})
            except Exception:
                pass
            else:
                return ResolvedRef(
                    source="accepted-c202",
                    target=f"accepted-c202:{kind}/{ident}",
                    _value=dict(value),
                    _body=record.body(),
                    path=path,
                )
        row = self._native.get(ident)
        if row is not None and kind in {row["record_type"], "source_record"}:
            return ResolvedRef(
                source="native-row",
                target=row["target"],
                _value=dict(value),
                _body=row["body"],
                path=path,
            )
        scenario = self._scenario.get(ident)
        if scenario is not None:
            claimed = self._claimed.get(ident)
            if claimed is not None and kind not in claimed:
                raise RefError(
                    "ref-conflict",
                    f"{ident} is claimed under {sorted(claimed)}, not kind {kind!r}",
                )
            return ResolvedRef(
                source="scenario-addition",
                target=scenario["target"],
                _value=dict(value),
                _body=scenario["body"],
                path=path,
            )
        raise RefError("unresolved", f"{kind}/{ident} names no registered native body")

    def _owner_ref(self, value: Mapping[str, Any], path: str) -> ResolvedRef:
        if self._accepted is None:
            raise RefError("unresolved", "no accepted-C202 registry injected")
        try:
            record = self._accepted.resolve_native(
                {"kind": value["contract_owner"], "id": value["id"]}
            )
        except Exception as exc:
            raise RefError("unresolved", f"{value['contract_owner']}/{value['id']}: {exc}") from exc
        return ResolvedRef(
            source="accepted-c202",
            target=f"accepted-c202:{value['contract_owner']}/{value['id']}",
            _value=dict(value),
            _body=record.body(),
            path=path,
        )

    # -- walk ----------------------------------------------------------------

    def check(self, body: Any, *, skip_keys: frozenset[str] = SKIPPED_KEYS) -> ResolutionReport:
        """Resolve every reference occurrence inside ``body``; collect, never abort."""
        resolved: list[ResolvedRef] = []
        problems: list[Problem] = []
        for path, value in _refs(body, skip_keys):
            try:
                resolved.append(self.resolve(value, path=path))
            except RefError as exc:
                problems.append(Problem(exc.code, exc.detail, path))
        return ResolutionReport(tuple(resolved), tuple(problems))


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _refs(
    value: Any, skip_keys: frozenset[str], path: str = ""
) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """Every reference occurrence (versioned, native or owner ref), document order."""
    if isinstance(value, list):
        for i, item in enumerate(value):
            yield from _refs(item, skip_keys, f"{path}/{i}")
    elif isinstance(value, dict):
        keys = set(value)
        if (
            (keys >= _VERSIONED and isinstance(value.get("digest"), str))
            or keys in (_NATIVE, _OWNER)
        ) and "body" not in keys:
            yield path or "/", value
        for key, item in value.items():
            if key not in skip_keys:
                yield from _refs(item, skip_keys, f"{path}/{_escape(str(key))}")
