"""Every member of every semantic body, and the other schema-valid values tried for it.

A path names members only (a list's items share theirs) and ends at a reference, a list of plain
values or a part another member states whole (``WHOLE``). ``changes_of`` gives, for the last body
and the last item that has the member, every other value of each C202 enumeration that holds the
stated one, the other truth value, another plausible text, instant, number or reference (one held
of the same kind first), and a list emptied, shortened, repeated, reordered and added to; a whole
part is changed at each of its members. Only what the C202 schema accepts is kept."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from typing import Any, Final

from engine.schemas import C202, SchemaValidator
from engine.semantic_programs import exact_key, is_artifact_ref
from engine.synthetic.semantic_artifacts import ARTIFACT_ROWS
from engine.synthetic.semantic_artifacts.bodies import references
from tests.engine.synthetic.mutations import Selection
from tests.engine.synthetic.semantic_artifacts.support import place, ref_of
from tests.support.paths import REPO_ROOT

Path = tuple[str | int, ...]
Member = tuple[str, str]
# The parts held as one value: every body states the same scope, evidence item and binding.
WHOLE: Final = frozenset(
    {"scope", "eligible_scope", "support", "evidence", "namespace_evidence", "workload_binding",
     "start", "end", "meaning_applicability"}
)  # fmt: skip
_INSTANTS: Final = ("2001-01-01T00:00:00Z", "2026-11-12T12:11:30Z", "2126-01-01T00:00:00Z")


def is_ref(value: Any) -> bool:
    return isinstance(value, dict) and {"kind", "digest"} <= value.keys()


def members(value: Any, path: Path = ()) -> Iterator[Path]:
    """Every member of a body: into objects and lists of objects, to a reference or a whole."""
    whole = bool(path) and path[-1] in WHOLE
    if isinstance(value, dict) and not is_ref(value) and not whole:
        for name, member in value.items():
            yield from members(member, (*path, name))
    elif (isinstance(value, list) and value and isinstance(value[0], dict)
          and not is_ref(value[0]) and not whole):  # fmt: skip
        for index, item in enumerate(value):
            yield from members(item, (*path, index))
    else:
        yield path


def name_of(path: Path) -> str:
    return "/".join(step for step in path if isinstance(step, str))


def kind_of(body: dict[str, Any]) -> str:
    """The body's kind; a semantic rule's with its body's kind."""
    kind = str(body["artifact"]["kind"])
    return f"{kind}:{body['body']['kind']}" if kind == "SemanticRule" else kind


def last_places(rows: list[Any]) -> dict[Member, tuple[int, Path]]:
    """``(kind, member) -> (row, path)`` of the last body and item with the member."""
    return {
        (kind_of(row["instance"]), name_of(path)): (index, path)
        for index, row in enumerate(rows)
        for path in members({k: v for k, v in row["instance"].items() if k != "artifact"})
    }


def _enumerations() -> list[list[Any]]:
    found, stack = [], [json.loads((REPO_ROOT / C202.path).read_bytes())["$defs"]]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if isinstance(node.get("enum"), list):
                found.append(node["enum"])
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def _leaves(value: Any) -> Iterator[Path]:
    """The pointer of every value inside a part held whole, lists of plain values included."""
    stack: list[tuple[Any, Path]] = [(value, ())]
    while stack:
        node, path = stack.pop()
        if is_ref(node) or not isinstance(node, dict | list) or not node:
            yield path
        elif isinstance(node, dict):
            stack.extend((v, (*path, k)) for k, v in node.items())
        elif isinstance(node[0], dict) and not is_ref(node[0]):
            stack.extend((v, (*path, i)) for i, v in enumerate(node))
        else:
            yield path


def _texts_like(value: str) -> tuple[str, ...]:
    """Other texts of the same form: an instant, a digest, a selector, a locator, prose, a name."""
    if value[:4].isdigit() and value.endswith("Z"):
        return _INSTANTS
    if len(value) == 64 and " " not in value:
        return ("0" * 64,)
    alias, colon, cell = value.partition(":")
    if cell.startswith("/fields/"):
        return (f"other{colon}{cell}", f"{alias}{colon}/fields/other")
    if value.startswith("/"):
        return ("/fields/other",)
    if cell.startswith("//"):
        return (f"{alias}://other",)
    if " " in value:
        head, _, last = value.rpartition(" ")
        return ("other", f"{head} more {last}")
    return ("other", "D203:other")


def replaced(value: Any, path: Path, new: Any) -> Any:
    """A copy of ``value`` with the node at ``path`` replaced."""
    if not path:
        return new
    out = copy.deepcopy(value)
    node = out
    for step in path[:-1]:
        node = node[step]
    node[path[-1]] = new
    return out


def node_at(value: Any, path: Path) -> Any:
    for step in path:
        value = value[step]
    return value


class Changes:
    """The other values of the members of one selection (never changed here)."""

    def __init__(self, selection: Selection, validator: SchemaValidator) -> None:
        self._selection, self._validator = selection, validator
        self._enums = _enumerations()
        self.places = last_places(selection["/artifacts"])

    def _refs(self, value: Any) -> list[Any]:
        """Two other held bodies of its kind, a held descriptor, and one no body answers."""
        if not is_artifact_ref(value):
            return [{**value, "id": "other"}]
        same = [n for n, kind in ARTIFACT_ROWS if kind == value["kind"] and n != value["id"]]
        names = [*same[:1], *same[-1:], "nyc-frame", "nyc-rollback"]
        return [ref_of(self._selection, n) for n in dict.fromkeys(names) if n != value["id"]]

    def others(self, value: Any) -> Iterator[Any]:
        if is_ref(value):
            yield from self._refs(value)
        elif isinstance(value, bool):
            yield not value
        elif value is None:
            yield from ("other", _INSTANTS[1], 7, [], ref_of(self._selection, "nyc-frame"))
        elif isinstance(value, int):
            yield from (0, value + 1, value + 200)
        elif isinstance(value, str):
            listed = [o for e in self._enums if value in e for o in e if o != value]
            yield from sorted(set(map(str, listed)))
            yield from (o for o in _texts_like(value) if o != value)
        elif isinstance(value, list):
            if value:
                yield from ([], value[:-1], value[1:], [*value, value[-1]], value[::-1])
                yield from ([*value[:-1], other] for other in self.others(value[-1]))
                yield from ([*value, other] for other in self.others(value[-1]))
            else:
                yield from (["other"], [ref_of(self._selection, "nyc-frame")])

    def of(self, member: Member) -> list[tuple[Path, Any]]:
        """``(path, value)`` of every other schema-valid value of the member, once each."""
        row, path = self.places[member]
        body = self._selection["/artifacts"][row]["instance"]
        value = node_at(body, path)
        parts = _leaves(value) if path[-1] in WHOLE and value else iter([()])
        found: dict[str, tuple[Path, Any]] = {}
        for inner in parts:
            at = (*path, *inner)
            for other in self.others(node_at(body, at)):
                if other != node_at(body, at):
                    found.setdefault(json.dumps([at, other]), (at, other))
        return [c for c in found.values() if self._valid(replaced(body, *c))]

    def _valid(self, body: dict[str, Any]) -> bool:
        fragment = f"/$defs/{body['artifact']['kind']}"
        return self._validator.validate(
            json.loads(json.dumps(body)), C202.uri, fragment, version=C202.version,
            digest=C202.sha256,
        ).valid  # fmt: skip


def follow_citations(selection: Selection, name: str, before: dict[str, Any]) -> None:
    """The manifest entry of the changed body ``name`` requires what the body now cites, less what
    it left out of the old body's citations: only a real relation may then report the change."""
    entries = selection["/artifacts"][ARTIFACT_ROWS.index(("nyc-closure", "DependencyManifest"))][
        "instance"
    ]["entries"]
    now = selection["/artifacts"][[n for n, _ in ARTIFACT_ROWS].index(name)]["instance"]

    def cited(body: dict[str, Any]) -> list[Any]:
        return [ref for _, ref in references(body, "") if is_artifact_ref(ref)]

    if cited(now) == cited(before):
        return
    for entry in entries:
        if exact_key(entry["ref"]) == exact_key(now["artifact"]):
            entry["requires"] = copy.deepcopy(cited(now))


def member_pointer(row: int, path: Path) -> str:
    return place(ARTIFACT_ROWS[row][0], "".join(f"/{step}" for step in path))
