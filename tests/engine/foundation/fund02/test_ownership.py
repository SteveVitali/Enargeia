"""AC2 / AC-DISABLED: one codec owner, library-only entry points, and the ticket packet is the
exact source the tests read."""

from __future__ import annotations

import ast
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from engine.foundation import fund02
from engine.foundation.fund02.profiles import PROFILES

from .conftest import ROOT

PACKAGE = Path(fund02.__file__).parent
ENGINE = ROOT / "engine"
PACKET = ROOT / "docs/build/planning/v09/packets/FUND02"
PACKET_CONTRACTS_SHA256 = "8efdf29f4ac12eae263f8daa515cd0dfffd14604d3f2357e1a142c1f88718eef"


def _python_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)


# Modules that both import hashlib and call json.dumps(sort_keys=True) without being a second
# codec. Reviewed entries only; each new entry needs an ADR (ADR-022 records these two).
DUMPS_DIGEST_ALLOWLIST: dict[str, str] = {
    "engine/foundation/amend01/installer.py": (
        "policy_digest is an installation-evidence digest over the AM-02 policy manifest that "
        "backs the pinned AM02_POLICY_DIGEST; it is not an engine digest profile"
    ),
    "engine/foundation/fund01_2/installer.py": (
        "MIGRATION_LOCK_KEY (an advisory-lock key hash) and InstallationEvidence.to_json (an "
        "unhashed rendering) share a module; neither is a JSON digest"
    ),
}
# The exact reviewed call sites of each allowlisted module, per enclosing function (a module-level
# assignment is named by its target): ``hashlib`` counts every use of a hashlib name,
# ``sorted-dumps`` every json.dumps/JSONEncoder call with sort_keys not literally false. Any new,
# moved or removed site in an allowlisted module fails the guard (ADR-023).
DUMPS_DIGEST_SITES: dict[str, dict[tuple[str, str], int]] = {
    "engine/foundation/amend01/installer.py": {
        ("hashlib", "policy_digest"): 1,
        ("sorted-dumps", "policy_digest"): 1,
    },
    "engine/foundation/fund01_2/installer.py": {
        ("hashlib", "MIGRATION_LOCK_KEY"): 1,
        ("sorted-dumps", "InstallationEvidence.to_json"): 1,
    },
}
CODEC_MARKERS = ("engine-cjson", "x-digest-profiles")
DOMAIN = "enargeia/"
_UNKNOWN = "\x00"  # a part of a string the folder cannot evaluate
_MAX_CANDIDATES = 64
# A printf-style field: optional ``(name)``, flags, width, precision, then the conversion.
_PERCENT_FIELD = re.compile(
    r"%(?:\(([^)]*)\))?[-#0 +]*(?:\*|[0-9]+)?(?:\.(?:\*|[0-9]+))?([a-zA-Z%])"
)


class _StringFolder:
    """Every string (or bytes) value a module's expressions can spell from literals: constants,
    ``+`` concatenation, f-strings, ``%`` (tuple, dict or single right side, or a name bound to
    one), ``.format`` (positional and keyword fields), ``.join`` (over a list/tuple literal or a
    name bound to one) and names bound to such values anywhere in the module. A part it cannot
    evaluate becomes ``_UNKNOWN``. A heuristic: it flags these shapes, not every program."""

    def __init__(self, tree: ast.Module) -> None:
        self._bindings: dict[str, list[ast.expr]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    self._bind(target, node.value)
            elif (
                isinstance(node, ast.AnnAssign | ast.AugAssign | ast.NamedExpr)
                and isinstance(node.target, ast.Name)
                and node.value is not None
            ):
                self._bindings.setdefault(node.target.id, []).append(node.value)

    def _bind(self, target: ast.expr, value: ast.expr) -> None:
        if isinstance(target, ast.Name):
            self._bindings.setdefault(target.id, []).append(value)
        elif isinstance(target, ast.Tuple | ast.List) and isinstance(value, ast.Tuple | ast.List):
            for name, item in zip(target.elts, value.elts, strict=False):
                self._bind(name, item)

    def fold(self, node: ast.expr, seen: frozenset[str] = frozenset()) -> list[str] | None:
        """Candidate values of ``node``, or None when it is not a string expression."""
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return [node.value]
            if isinstance(node.value, bytes):
                return [node.value.decode("latin-1")]
            return None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = self.fold(node.left, seen), self.fold(node.right, seen)
            if left is None and right is None:
                return None
            return self._product(left or [_UNKNOWN], right or [_UNKNOWN])
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            left = self.fold(node.left, seen)
            if left is None:
                return None
            return self._fold_percent(left, node.right, seen)
        if isinstance(node, ast.JoinedStr):
            result = [""]
            for part in node.values:
                if isinstance(part, ast.FormattedValue):
                    folded = self._fold_formatted(part.value, seen)
                else:
                    folded = self.fold(part, seen) or [_UNKNOWN]
                result = self._product(result, folded)
            return result
        if isinstance(node, ast.Name):
            if node.id in seen or node.id not in self._bindings:
                return None
            values: list[str] = []
            for bound in self._bindings[node.id]:
                values += self.fold(bound, seen | {node.id}) or []
            return values[:_MAX_CANDIDATES] or None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            owner = self.fold(node.func.value, seen)
            if owner is not None and node.func.attr == "format":
                return self._fold_format(owner, node.args, node.keywords, seen)
            if owner is not None and node.func.attr == "join" and node.args:
                sequences = self._sequences(node.args[0], seen)
                if not sequences:
                    return [_UNKNOWN]
                results: list[str] = []
                for elements in sequences:
                    result = [""]
                    for index, item in enumerate(elements):
                        if index:
                            result = self._product(result, owner)
                        result = self._product(result, self.fold(item, seen) or [_UNKNOWN])
                    results += result
                return results[:_MAX_CANDIDATES]
        return None

    def _sequences(self, node: ast.expr, seen: frozenset[str]) -> list[list[ast.expr]]:
        """The element lists a ``.join`` argument can be: a list/tuple literal, or a name bound
        to one."""
        if isinstance(node, ast.List | ast.Tuple):
            return [list(node.elts)]
        if isinstance(node, ast.Name) and node.id not in seen:
            found: list[list[ast.expr]] = []
            for bound in self._bindings.get(node.id, []):
                found += self._sequences(bound, seen | {node.id})
            return found
        return []

    def _fold_percent(
        self, templates: list[str], right: ast.expr, seen: frozenset[str]
    ) -> list[str]:
        """``template % args`` with the right side folded: a tuple, a dict literal with string
        keys, a name bound to either, or a single value. A field it cannot fill is unknown."""
        candidates: list[ast.expr] = [right]
        if isinstance(right, ast.Name) and right.id not in seen:
            candidates = self._bindings.get(right.id, []) or [right]
            seen = seen | {right.id}
        argsets: list[tuple[list[list[str]], dict[str, list[str]]]] = []
        for value in candidates:
            if isinstance(value, ast.Tuple):
                argsets.append(([self._fold_formatted(e, seen) for e in value.elts], {}))
            elif isinstance(value, ast.Dict):
                named = {
                    key.value: self._fold_formatted(item, seen)
                    for key, item in zip(value.keys, value.values, strict=True)
                    if isinstance(key, ast.Constant) and isinstance(key.value, str)
                }
                argsets.append(([], named))
            else:
                argsets.append(([self._fold_formatted(value, seen)], {}))
        results: list[str] = []
        for template in templates:
            for positional, named in argsets:
                pieces: list[list[str]] = []
                position = 0
                last = 0
                for field in _PERCENT_FIELD.finditer(template):
                    pieces.append([template[last : field.start()]])
                    if field.group(2) == "%":
                        pieces.append(["%"])
                    elif field.group(1) is not None:
                        pieces.append(named.get(field.group(1), [_UNKNOWN]))
                    else:
                        known = position < len(positional)
                        pieces.append(positional[position] if known else [_UNKNOWN])
                        position += 1
                    last = field.end()
                pieces.append([template[last:]])
                combined = [""]
                for piece in pieces:
                    combined = self._product(combined, piece)
                results += combined
        return results[:_MAX_CANDIDATES]

    def _fold_formatted(self, node: ast.expr, seen: frozenset[str]) -> list[str]:
        """A value interpolated into a string: a string expression, a number or ``_UNKNOWN``."""
        if isinstance(node, ast.Constant) and not isinstance(node.value, str | bytes):
            return [str(node.value)]
        if isinstance(node, ast.Name) and node.id not in seen:
            values: list[str] = []
            for bound in self._bindings.get(node.id, []):
                values += self._fold_formatted(bound, seen | {node.id})
            if values:
                return values[:_MAX_CANDIDATES]
        return self.fold(node, seen) or [_UNKNOWN]

    def _fold_format(
        self,
        templates: list[str],
        args: list[ast.expr],
        keywords: list[ast.keyword],
        seen: frozenset[str],
    ) -> list[str]:
        """``str.format`` with positional (``{}``/``{0}``) and keyword (``{name}``, also from a
        ``**{...}`` dict literal) fields filled from foldable args."""
        folded_args = [self._fold_formatted(arg, seen) for arg in args]
        named: dict[str, list[str]] = {}
        for keyword in keywords:
            if keyword.arg is not None:
                named[keyword.arg] = self._fold_formatted(keyword.value, seen)
            elif isinstance(keyword.value, ast.Dict):
                for key, item in zip(keyword.value.keys, keyword.value.values, strict=True):
                    if isinstance(key, ast.Constant) and isinstance(key.value, str):
                        named[key.value] = self._fold_formatted(item, seen)
        results: list[str] = []
        for template in templates:
            pieces: list[list[str]] = []
            position = 0
            last = 0
            for field in re.finditer(r"\{([^{}]*)\}", template):
                pieces.append([template[last : field.start()]])
                name = field.group(1).split(":")[0].split("!")[0]
                if name and not name.isdigit():
                    pieces.append(named.get(name, [_UNKNOWN]))
                    last = field.end()
                    continue
                index = int(name) if name.isdigit() else position
                position += name == ""
                pieces.append(folded_args[index] if 0 <= index < len(args) else [_UNKNOWN])
                last = field.end()
            pieces.append([template[last:]])
            combined = [""]
            for piece in pieces:
                combined = self._product(combined, piece)
            results += combined
        return results[:_MAX_CANDIDATES]

    @staticmethod
    def _product(left: list[str], right: list[str]) -> list[str]:
        return [a + b for a in left for b in right][:_MAX_CANDIDATES]


def _imports_fund02(tree: ast.Module) -> bool:
    owner = "engine.foundation.fund02"
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == owner or node.module.startswith(f"{owner}."):
                return True
            if node.module == "engine.foundation" and any(a.name == "fund02" for a in node.names):
                return True
        elif isinstance(node, ast.Import) and any(
            a.name == owner or a.name.startswith(f"{owner}.") for a in node.names
        ):
            return True
    return False


class _DigestScan:
    """Where a module uses hashlib and calls json.dumps / json.JSONEncoder with ``sort_keys``
    not literally false (directly, through a wrapper call such as ``functools.partial``, or
    through a name bound to dumps). hashlib and json count under any import form or alias,
    including ``importlib.import_module``/``__import__`` and names bound to them; a ``**``
    mapping counts as sorting unless it is a dict literal or ``dict(...)`` call without a true
    ``sort_keys``. ``sites`` counts each use per enclosing scope (a module-level assignment is
    named by its target). A heuristic AST check: it flags these shapes, not every program."""

    def __init__(self, tree: ast.Module) -> None:
        self.hashlib_imported = False
        self.sites: Counter[tuple[str, str]] = Counter()
        self._json_modules: set[str] = set()
        self._json_functions: set[str] = set()
        self._hashlib_names: set[str] = set()
        self._importers: set[str] = {"__import__"}
        self._importlib: set[str] = set()
        self._folder = _StringFolder(tree)
        self._bindings: dict[str, list[ast.expr]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    if alias.name == "hashlib":
                        self.hashlib_imported = True
                        self._hashlib_names.add(bound)
                    elif alias.name == "json":
                        self._json_modules.add(bound)
                    elif alias.name == "importlib":
                        self._importlib.add(bound)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = {a.name: a.asname or a.name for a in node.names}
                if node.module == "hashlib":
                    self.hashlib_imported = True
                    self._hashlib_names |= set(names.values())
                elif node.module == "json":
                    self._json_functions |= {
                        bound for name, bound in names.items() if name in {"dumps", "JSONEncoder"}
                    }
                elif node.module == "importlib" and "import_module" in names:
                    self._importers.add(names["import_module"])
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    self._bind(target, node.value)
            elif (
                isinstance(node, ast.AnnAssign | ast.NamedExpr)
                and isinstance(node.target, ast.Name)
                and node.value is not None
            ):
                self._bindings.setdefault(node.target.id, []).append(node.value)
        self._propagate_aliases()
        self._count(tree.body, "")

    def _bind(self, target: ast.expr, value: ast.expr) -> None:
        if isinstance(target, ast.Name):
            self._bindings.setdefault(target.id, []).append(value)
        elif isinstance(target, ast.Tuple | ast.List) and isinstance(value, ast.Tuple | ast.List):
            for name, item in zip(target.elts, value.elts, strict=False):
                self._bind(name, item)

    def _imported_module(self, node: ast.expr) -> str | None:
        """``importlib.import_module("x")`` / ``__import__("x")`` (any alias): the module named,
        when its argument folds to one value."""
        if not isinstance(node, ast.Call) or not node.args:
            return None
        func = node.func
        importer = (isinstance(func, ast.Name) and func.id in self._importers) or (
            isinstance(func, ast.Attribute)
            and func.attr in {"import_module", "__import__"}
            and isinstance(func.value, ast.Name)
            and func.value.id in self._importlib
        )
        if not importer:
            return None
        names = self._folder.fold(node.args[0]) or []
        return names[0] if len(set(names)) == 1 else None

    def _propagate_aliases(self) -> None:
        """Names bound to hashlib/json modules or to json.dumps, to a fixed point."""
        changed = True
        while changed:
            changed = False
            for name, values in self._bindings.items():
                for value in values:
                    imported = self._imported_module(value)
                    if imported == "hashlib" or self._is_hashlib(value):
                        self.hashlib_imported |= imported == "hashlib"
                        group = self._hashlib_names
                    elif imported == "json" or (
                        isinstance(value, ast.Name) and value.id in self._json_modules
                    ):
                        group = self._json_modules
                    elif self._is_dumps(value):
                        group = self._json_functions
                    else:
                        continue
                    if name not in group:
                        group.add(name)
                        changed = True

    def _is_hashlib(self, expr: ast.expr) -> bool:
        while isinstance(expr, ast.Attribute):
            expr = expr.value
        return isinstance(expr, ast.Name) and expr.id in self._hashlib_names

    def _is_dumps(self, expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in self._json_functions
        return (
            isinstance(expr, ast.Attribute)
            and expr.attr in {"dumps", "JSONEncoder"}
            and isinstance(expr.value, ast.Name)
            and expr.value.id in self._json_modules
        )

    def _mapping_sorts(self, value: ast.expr, seen: frozenset[str] = frozenset()) -> bool:
        """Whether a ``**`` mapping may carry a true ``sort_keys`` (unknown ones may)."""
        if isinstance(value, ast.Dict):
            for key, item in zip(value.keys, value.values, strict=True):
                if key is None:
                    if self._mapping_sorts(item, seen):
                        return True
                elif not isinstance(key, ast.Constant):
                    return True
                elif key.value == "sort_keys":
                    return not (isinstance(item, ast.Constant) and not item.value)
            return False
        if (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Name)
            and value.func.id == "dict"
            and not value.args
        ):
            return self._sorts_keys(value, seen)
        if isinstance(value, ast.Name) and value.id not in seen and value.id in self._bindings:
            return any(
                self._mapping_sorts(bound, seen | {value.id}) for bound in self._bindings[value.id]
            )
        return True

    def _sorts_keys(self, call: ast.Call, seen: frozenset[str] = frozenset()) -> bool:
        for keyword in call.keywords:
            if keyword.arg == "sort_keys":
                value = keyword.value
                return not (isinstance(value, ast.Constant) and not value.value)
            if keyword.arg is None and self._mapping_sorts(keyword.value, seen):
                return True
        return False

    def _count(self, body: list[ast.stmt], scope: str) -> None:
        for statement in body:
            here = scope
            if not scope and isinstance(statement, ast.Assign | ast.AnnAssign):
                targets = (
                    statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                )
                here = ",".join(t.id for t in targets if isinstance(t, ast.Name))
            self._visit(statement, here)

    def _visit(self, node: ast.AST, scope: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            inner = f"{scope}.{node.name}" if scope else node.name
            for child in ast.iter_child_nodes(node):
                if child not in node.body:  # decorators, bases, defaults, annotations
                    self._visit(child, scope)
            self._count(node.body, inner)
            return
        if isinstance(node, ast.expr):
            self._site(node, scope or "<module>")
        for child in ast.iter_child_nodes(node):
            self._visit(child, scope)

    def _site(self, node: ast.expr, scope: str) -> None:
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in self._hashlib_names:
                self.sites["hashlib", scope] += 1
        elif isinstance(node, ast.Call):
            if self._imported_module(node) == "hashlib":
                self.hashlib_imported = True
                self.sites["hashlib", scope] += 1
            elif self._sorts_keys(node) and (
                self._is_dumps(node.func) or any(self._is_dumps(arg) for arg in node.args)
            ):
                self.sites["sorted-dumps", scope] += 1

    @property
    def sorted_dumps(self) -> bool:
        return any(kind == "sorted-dumps" for kind, _ in self.sites)


def _hashes_sorted_json(tree: ast.Module) -> bool:
    """The module uses hashlib and calls json.dumps / json.JSONEncoder with ``sort_keys`` not
    literally false (see ``_DigestScan``)."""
    scan = _DigestScan(tree)
    return scan.hashlib_imported and scan.sorted_dumps


def codec_violations(text: str, path: str | None = None) -> list[str]:
    """What a module outside fund02 may not carry (an AST check, so spelling a marker across
    concatenations, f-strings or variables, or importing under an alias, does not hide it):

    * a string or bytes value that forms a registered domain prefix ``enargeia/<profile>``, or
      ``enargeia/`` followed by a part that cannot be evaluated;
    * the codec name or the profile-registry key (``engine-cjson``, ``x-digest-profiles``);
    * a registered profile id in a module that does not import ``engine.foundation.fund02``;
    * hashlib together with ``json.dumps(sort_keys=True)``, unless ``path`` is allowlisted and
      its hashlib/sorted-dumps sites equal the pinned ``DUMPS_DIGEST_SITES`` entry exactly.
    """
    tree = ast.parse(text)
    folder = _StringFolder(tree)
    values: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.expr):
            values.update(folder.fold(node) or [])
    hits: list[str] = []
    for profile_id in PROFILES:
        if any(f"{DOMAIN}{profile_id}" in value for value in values):
            hits.append(f"domain prefix {DOMAIN}{profile_id}")
    if any(f"{DOMAIN}{_UNKNOWN}" in value for value in values):
        hits.append(f"domain prefix {DOMAIN}<computed>")
    hits += [marker for marker in CODEC_MARKERS if any(marker in value for value in values)]
    if not _imports_fund02(tree) and any(p in value for p in PROFILES for value in values):
        hits.append("profile id without importing engine.foundation.fund02")
    scan = _DigestScan(tree)
    if scan.hashlib_imported and scan.sorted_dumps:
        if path not in DUMPS_DIGEST_ALLOWLIST:
            hits.append("hashlib with json.dumps(sort_keys=True): a second JSON digest serializer")
        elif dict(scan.sites) != DUMPS_DIGEST_SITES[path]:
            hits.append(
                f"hashlib/sorted-dumps sites {dict(scan.sites)} differ from the reviewed "
                f"allowlist entry {DUMPS_DIGEST_SITES[path]}"
            )
    return hits


def test_the_ownership_check_flags_second_codecs_and_allows_consumers() -> None:
    offenders = [
        'PREFIX = b"enargeia/canonical-change/2\\n"',
        'CODEC = "engine-cjson/1"',
        'h = sha256(dumps(x)); kind = "release-manifest/2"',
    ]
    for source in offenders:
        assert codec_violations(source), source
    consumer = (
        'from engine.foundation.fund02 import owner_digest\nowner_digest("repair-effect/1", r)'
    )
    assert codec_violations(consumer) == []
    assert codec_violations("import hashlib\nhashlib.sha256(original_bytes)") == []


def test_no_other_engine_module_implements_the_codec_or_a_digest_domain() -> None:
    for path in _python_files(ENGINE):
        if PACKAGE in path.parents:
            continue
        relative = path.relative_to(ROOT).as_posix()
        hits = codec_violations(path.read_text(encoding="utf-8"), relative)
        assert not hits, f"{path.relative_to(ROOT)} carries codec/domain markers {hits}"


def test_the_package_is_library_only() -> None:
    forbidden = {"psycopg", "socket", "http", "urllib", "subprocess", "asyncio", "os", "sys"}
    for path in _python_files(PACKAGE):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            assert not set(names) & forbidden, f"{path.name} imports {names}"
        assert "open(" not in path.read_text(encoding="utf-8"), f"{path.name} opens files"
    assert not (PACKAGE / "__main__.py").exists()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[project.scripts]" not in pyproject and "entry-points" not in pyproject


def test_public_api_is_exactly_exported() -> None:
    for name in fund02.__all__:
        assert hasattr(fund02, name), name


def _decode(node: Any, nodes: list[Any]) -> Any:
    if isinstance(node, dict):
        if set(node) == {"$pack"}:
            return _decode(nodes[node["$pack"]], nodes)
        return {key: _decode(value, nodes) for key, value in node.items()}
    if isinstance(node, list):
        return [_decode(item, nodes) for item in node]
    return node


def _pointer(document: Any, pointer: str) -> Any:
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        document = document[int(part)] if isinstance(document, list) else document[part]
    return document


def test_the_ticket_packet_reconstructs_exactly_the_sources_tested() -> None:
    """The mandatory packet (lossless documentary factoring) equals the read source selectors,
    after its declared codec derivations; so testing the sources tests the ticket's contract."""
    data = (PACKET / "contracts.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == PACKET_CONTRACTS_SHA256
    packet = json.loads(data)
    derived = {(d["root"], d["field"]) for d in packet["exact_readable_derivations"]}
    sources: dict[str, Any] = {}
    for index, root in enumerate(packet["roots"]):
        root = _decode(root, packet["nodes"])
        path = root["source"]["path"]
        if path not in sources:
            raw = (ROOT / path).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == root["source"]["original_sha256"]
            sources[path] = json.loads(raw)
        value = dict(root["value"]) if isinstance(root["value"], dict) else root["value"]
        if (index, "expected_preimage_utf8") in derived:
            spec = value["expected_preimage_utf8"]
            assert spec["$codec_derived"] == "prefix_plus_same_vector_payload_json"
            value["expected_preimage_utf8"] = spec["prefix"] + json.dumps(
                value["payload"],
                sort_keys=spec["sort_keys"],
                ensure_ascii=spec["ensure_ascii"],
                separators=tuple(spec["separators"]),
            )
        if (index, "expected_preimage_hex") in derived:
            value["expected_preimage_hex"] = value["expected_preimage_utf8"].encode().hex()
        assert value == _pointer(sources[path], root["source"]["selector"]), root["source"]
    assert len(packet["roots"]) == 78
