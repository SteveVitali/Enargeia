"""The codec sole-owner scan: what a module outside the codec package may not carry.

Driven by ``tests/architecture/test_codec_sole_owner.py`` over every engine module, and by the
codec's own adverse tests, which feed it evading shapes. ``ALLOWLIST`` is the one path-keyed
table of reviewed digest/serialization sites in other packages (each entry needs an ADR:
ADR-022, ADR-023, ADR-024); a move ticket updates its keys in the same change.
``DUMPS_DIGEST_ALLOWLIST`` (the reason) and ``DUMPS_DIGEST_SITES`` (the pinned sites) are
read-only views of it. The codec owner is named by its module object, so a rename of the codec
package cannot turn the check into a no-op.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from engine import codec
from engine.codec import PROFILES

CODEC_PACKAGE = Path(codec.__file__).parent
CODEC_OWNER = codec.__name__


def python_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)


@dataclass(frozen=True)
class ReviewedModule:
    """A module outside the codec that needs a reviewed entry (see ``DigestScan.needs_review``:
    any sorted dumps, or a hash module with any dumps or hand-sorted items) without being a second
    codec: why, and its exact reviewed sites per enclosing function (a module-level assignment
    is named by its target), by ``DigestScan`` kind: ``hashlib`` (every use of a hash module
    name), ``sorted-dumps``, ``dumps`` and ``sorted-items``. A hashing module pins all its sites,
    a non-hashing one only its sorted dumps. Any new, moved or removed site fails the guard
    (ADR-023, ADR-024)."""

    reason: str
    sites: Mapping[tuple[str, str], int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "sites", MappingProxyType(dict(self.sites)))


# Reviewed entries only; each new entry needs an ADR (ADR-022 records the first two, ADR-024 the
# other four).
ALLOWLIST: Mapping[str, ReviewedModule] = MappingProxyType(
    {
        "engine/foundation/amend01/installer.py": ReviewedModule(
            "policy_digest is an installation-evidence digest over the AM-02 policy manifest that "
            "backs the pinned AM02_POLICY_DIGEST; it is not an engine digest profile",
            {
                ("hashlib", "policy_digest"): 1,
                ("sorted-dumps", "policy_digest"): 1,
            },
        ),
        "engine/foundation/fund01_2/installer.py": ReviewedModule(
            "MIGRATION_LOCK_KEY (an advisory-lock key hash) and InstallationEvidence.to_json (an "
            "unhashed rendering) share a module; neither is a JSON digest",
            {
                ("hashlib", "MIGRATION_LOCK_KEY"): 1,
                ("sorted-dumps", "InstallationEvidence.to_json"): 1,
            },
        ),
        "engine/foundation/fund01_2/definition.py": ReviewedModule(
            "definition_digest is the installation-evidence digest of the pg_catalog definition "
            "snapshot that backs the pinned INTEGRATED_DEFINITION_SHA256; installed_definition "
            "returns that snapshot key-sorted. Not an engine digest profile",
            {
                ("sorted-items", "installed_definition"): 1,
                ("dumps", "definition_digest"): 1,
                ("sorted-items", "definition_digest"): 1,
                ("hashlib", "definition_digest"): 1,
            },
        ),
        "engine/foundation/fund01_2/manifest.py": ReviewedModule(
            "sequence_digest pins the J1 SQL statement split (an installation-evidence digest "
            "over the ordered manifest entries); not an engine digest profile",
            {
                ("hashlib", "verify_tail_bytes"): 1,
                ("hashlib", "assemble_from"): 2,
                ("dumps", "sequence_digest"): 1,
                ("hashlib", "sequence_digest"): 1,
            },
        ),
        "engine/foundation/fund02_1/artifacts.py": ReviewedModule(
            "sequence_digest pins the J2 successor SQL statement split (ordinal, lines, statement "
            "SHA-256); an installation-evidence digest, not an engine digest profile",
            {
                ("hashlib", "apply_source_amendments"): 1,
                ("hashlib", "verify_artifact_bytes"): 1,
                ("hashlib", "statement_sha256"): 1,
                ("hashlib", "sequence_digest"): 1,
                ("dumps", "sequence_digest"): 1,
            },
        ),
        "engine/foundation/fund02_1/installer.py": ReviewedModule(
            "StorageEvidence.to_json is an unhashed evidence rendering; the module imports no "
            "hash module",
            {
                ("sorted-dumps", "StorageEvidence.to_json"): 1,
            },
        ),
    }
)
DUMPS_DIGEST_ALLOWLIST: Mapping[str, str] = MappingProxyType(
    {path: entry.reason for path, entry in ALLOWLIST.items()}
)
DUMPS_DIGEST_SITES: Mapping[str, Mapping[tuple[str, str], int]] = MappingProxyType(
    {path: entry.sites for path, entry in ALLOWLIST.items()}
)
CODEC_MARKERS = ("engine-cjson", "x-digest-profiles")
DOMAIN = "enargeia/"
_UNKNOWN = "\x00"  # a part of a string the folder cannot evaluate
_MAX_CANDIDATES = 64
# A printf-style field: optional ``(name)``, flags, width, precision, then the conversion.
_PERCENT_FIELD = re.compile(
    r"%(?:\(([^)]*)\))?[-#0 +]*(?:\*|[0-9]+)?(?:\.(?:\*|[0-9]+))?([a-zA-Z%])"
)


class StringFolder:
    """Every string (or bytes) value a module's expressions can spell from literals: constants,
    ``+`` concatenation, f-strings, ``%`` (tuple, dict or single right side, or a name bound to
    one), ``.format`` (positional and keyword fields), ``.join`` (over a list/tuple literal or a
    name bound to one), ``chr``/``str`` of an integer literal (or a name bound to one; ADR-076)
    and names bound to such values anywhere in the module. A part it cannot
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
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"chr", "str"}
            and len(node.args) == 1
            and not node.keywords
        ):
            numbers = self._integers(node.args[0], seen)
            if not numbers:
                return None
            if node.func.id == "str":
                return [str(n) for n in numbers][:_MAX_CANDIDATES]
            return [chr(n) for n in numbers if 0 <= n <= 0x10FFFF][:_MAX_CANDIDATES] or None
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

    def _integers(self, node: ast.expr, seen: frozenset[str]) -> list[int]:
        """The integer values of an integer literal or a name bound to one (else empty)."""
        if isinstance(node, ast.Constant):
            value = node.value
            return [value] if type(value) is int else []
        if isinstance(node, ast.Name) and node.id not in seen:
            found: list[int] = []
            for bound in self._bindings.get(node.id, []):
                found += self._integers(bound, seen | {node.id})
            return found[:_MAX_CANDIDATES]
        return []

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


def imports_codec(tree: ast.Module) -> bool:
    """The module imports the codec package (``CODEC_OWNER``) or one of its modules."""
    owner = CODEC_OWNER
    parent, _, leaf = owner.rpartition(".")
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == owner or node.module.startswith(f"{owner}."):
                return True
            if parent and node.module == parent and any(a.name == leaf for a in node.names):
                return True
        elif isinstance(node, ast.Import) and any(
            a.name == owner or a.name.startswith(f"{owner}.") for a in node.names
        ):
            return True
    return False


# Modules whose functions produce a digest or MAC (ADR-024 adds ``_hashlib`` and ``hmac``).
_HASH_MODULES = frozenset({"hashlib", "_hashlib", "hmac"})
_JSON_MODULES = frozenset({"json", "json.encoder"})
_DUMPS_NAMES = frozenset({"dumps", "dump", "JSONEncoder"})


class DigestScan:
    """Where a module hashes and serializes JSON (a heuristic AST check: it flags these shapes,
    not every program). ``sites`` counts each use per enclosing scope (a module-level assignment
    is named by its target), by kind:

    * ``hashlib``: a use of ``hashlib``, ``_hashlib`` or ``hmac`` (or a name imported from one);
    * ``sorted-dumps``: a ``json.dumps``/``dump``/``JSONEncoder`` call (also
      ``json.encoder.JSONEncoder``, a wrapper call such as ``functools.partial`` or a name bound
      to one) with ``sort_keys`` not literally false;
    * ``dumps``: any other such call;
    * ``sorted-items``: a ``sorted(<x>.items())`` value that is not a loop or comprehension
      iterator (a hand-sorted serialization).

    The modules count under any import form or alias, including ``importlib.import_module``,
    ``__import__``, ``sys.modules[...]``/``sys.modules.get(...)`` and names bound to them;
    ``getattr(json, "dumps")`` counts as dumps. A ``**`` mapping counts as sorting unless it is
    a dict literal or ``dict(...)`` call without a true ``sort_keys`` (ADR-022, -023, -024)."""

    def __init__(self, tree: ast.Module) -> None:
        self.hashlib_imported = False
        self.sites: Counter[tuple[str, str]] = Counter()
        self._json_modules: set[str] = set()
        self._json_functions: set[str] = set()
        self._hashlib_names: set[str] = set()
        self._importers: set[str] = {"__import__"}
        self._importlib: set[str] = set()
        self._sys: set[str] = set()
        self._sys_modules: set[str] = set()
        self._folder = StringFolder(tree)
        self._bindings: dict[str, list[ast.expr]] = {}
        self._iterators: set[int] = set()  # ids of loop/comprehension iterator expressions
        for node in ast.walk(tree):
            if isinstance(node, ast.For | ast.AsyncFor | ast.comprehension):
                self._iterators.add(id(node.iter))
            if isinstance(node, ast.Import):
                for alias in node.names:
                    bound = alias.asname or alias.name.split(".")[0]
                    if alias.name in _HASH_MODULES:
                        self.hashlib_imported = True
                        self._hashlib_names.add(bound)
                    elif alias.name in _JSON_MODULES:
                        self._json_modules.add(bound)
                    elif alias.name == "importlib":
                        self._importlib.add(bound)
                    elif alias.name == "sys":
                        self._sys.add(bound)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = {a.name: a.asname or a.name for a in node.names}
                if node.module in _HASH_MODULES:
                    self.hashlib_imported = True
                    self._hashlib_names |= set(names.values())
                elif node.module in _JSON_MODULES:
                    self._json_functions |= {
                        bound for name, bound in names.items() if name in _DUMPS_NAMES
                    }
                    if node.module == "json" and "encoder" in names:
                        self._json_modules.add(names["encoder"])
                elif node.module == "importlib" and "import_module" in names:
                    self._importers.add(names["import_module"])
                elif node.module == "sys" and "modules" in names:
                    self._sys_modules.add(names["modules"])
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

    def _single(self, node: ast.expr) -> str | None:
        names = self._folder.fold(node) or []
        return names[0] if len(set(names)) == 1 else None

    def _is_sys_modules(self, node: ast.expr) -> bool:
        if isinstance(node, ast.Name):
            return node.id in self._sys_modules
        return (
            isinstance(node, ast.Attribute)
            and node.attr == "modules"
            and isinstance(node.value, ast.Name)
            and node.value.id in self._sys
        )

    def _imported_module(self, node: ast.expr) -> str | None:
        """The module ``node`` evaluates to when it names one by a string that folds to one
        value: ``importlib.import_module("x")`` / ``__import__("x")`` (any alias),
        ``sys.modules["x"]`` or ``sys.modules.get("x")``."""
        if isinstance(node, ast.Subscript) and self._is_sys_modules(node.value):
            return self._single(node.slice)
        if not isinstance(node, ast.Call) or not node.args:
            return None
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr == "get"
            and self._is_sys_modules(func.value)
        ):
            return self._single(node.args[0])
        importer = (isinstance(func, ast.Name) and func.id in self._importers) or (
            isinstance(func, ast.Attribute)
            and func.attr in {"import_module", "__import__"}
            and isinstance(func.value, ast.Name)
            and func.value.id in self._importlib
        )
        if not importer:
            return None
        return self._single(node.args[0])

    def _propagate_aliases(self) -> None:
        """Names bound to hash/json modules or to json.dumps, to a fixed point."""
        changed = True
        while changed:
            changed = False
            for name, values in self._bindings.items():
                for value in values:
                    imported = self._imported_module(value)
                    if imported in _HASH_MODULES or self._is_hashlib(value):
                        self.hashlib_imported |= imported in _HASH_MODULES
                        group = self._hashlib_names
                    elif imported in _JSON_MODULES or self._is_json_module(value):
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
        if self._imported_module(expr) in _HASH_MODULES:
            return True
        return isinstance(expr, ast.Name) and expr.id in self._hashlib_names

    def _is_json_module(self, expr: ast.expr) -> bool:
        """``json``, ``json.encoder`` or a name, import or ``sys.modules`` entry bound to one."""
        if isinstance(expr, ast.Name):
            return expr.id in self._json_modules
        if isinstance(expr, ast.Attribute) and expr.attr == "encoder":
            return self._is_json_module(expr.value)
        return self._imported_module(expr) in _JSON_MODULES

    def _is_dumps(self, expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in self._json_functions
        if isinstance(expr, ast.Attribute):
            return expr.attr in _DUMPS_NAMES and self._is_json_module(expr.value)
        return (  # getattr(json, "dumps")
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Name)
            and expr.func.id == "getattr"
            and len(expr.args) >= 2
            and self._is_json_module(expr.args[0])
            and self._single(expr.args[1]) in _DUMPS_NAMES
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
        elif isinstance(node, ast.Subscript) and self._imported_module(node) in _HASH_MODULES:
            self.hashlib_imported = True
            self.sites["hashlib", scope] += 1
        elif isinstance(node, ast.Call):
            if self._imported_module(node) in _HASH_MODULES:
                self.hashlib_imported = True
                self.sites["hashlib", scope] += 1
            elif self._is_dumps(node.func) or any(self._is_dumps(arg) for arg in node.args):
                kind = "sorted-dumps" if self._sorts_keys(node) else "dumps"
                self.sites[kind, scope] += 1
            elif self._sorted_items(node) and id(node) not in self._iterators:
                self.sites["sorted-items", scope] += 1

    @staticmethod
    def _sorted_items(node: ast.Call) -> bool:
        return (
            isinstance(node.func, ast.Name)
            and node.func.id == "sorted"
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Call)
            and isinstance(node.args[0].func, ast.Attribute)
            and node.args[0].func.attr == "items"
        )

    def _has(self, kind: str) -> bool:
        return any(k == kind for k, _ in self.sites)

    @property
    def sorted_dumps(self) -> bool:
        return self._has("sorted-dumps")

    @property
    def needs_review(self) -> bool:
        """Any sorted dumps (a digest serializer can be hashed in another module), or a hash
        module together with any dumps or hand-sorted items (ADR-024)."""
        return self.sorted_dumps or (
            self.hashlib_imported and (self._has("dumps") or self._has("sorted-items"))
        )

    def reviewed_sites(self) -> dict[tuple[str, str], int]:
        """The sites an allowlist entry pins: all of them in a hashing module, else only the
        sorted dumps (a non-hashing module's plain dumps and sorted items are not digests)."""
        if self.hashlib_imported:
            return dict(self.sites)
        return {site: n for site, n in self.sites.items() if site[0] == "sorted-dumps"}


def needs_digest_review(tree: ast.Module) -> bool:
    """The module needs a reviewed ``DUMPS_DIGEST_SITES`` entry (see ``DigestScan``)."""
    return DigestScan(tree).needs_review


def codec_violations(text: str, path: str | None = None) -> list[str]:
    """What a module outside the codec package may not carry (an AST check, so spelling a marker
    across concatenations, f-strings or variables, or importing under an alias, does not hide it):

    * a string or bytes value that forms a registered domain prefix ``enargeia/<profile>``, or
      ``enargeia/`` followed by a part that cannot be evaluated;
    * the codec name or the profile-registry key (``engine-cjson``, ``x-digest-profiles``);
    * a registered profile id in a module that does not import the codec (``CODEC_OWNER``);
    * any ``json.dumps(sort_keys=True)`` / ``JSONEncoder(sort_keys=True)``, or a hash module
      (``hashlib``, ``_hashlib``, ``hmac``) together with any ``json.dumps`` or hand-sorted
      ``sorted(x.items())``, unless ``path`` is allowlisted and its reviewed sites equal the
      pinned ``DUMPS_DIGEST_SITES`` entry exactly (ADR-024).

    Known heuristic limits (ADR-024): names spelled at run time (``.lower()``, ``[::-1]``,
    ``bytes([...])``, ``.replace``) and hand-written encoders are not detected.
    """
    tree = ast.parse(text)
    folder = StringFolder(tree)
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
    if not imports_codec(tree) and any(p in value for p in PROFILES for value in values):
        hits.append(f"profile id without importing {CODEC_OWNER}")
    scan = DigestScan(tree)
    if scan.needs_review:
        if path is None or path not in DUMPS_DIGEST_ALLOWLIST:
            hits.append(
                "sorted json.dumps, or a hash module with json.dumps or sorted items: a second "
                "JSON digest serializer"
            )
        elif scan.reviewed_sites() != DUMPS_DIGEST_SITES[path]:
            hits.append(
                f"hashlib/dumps sites {scan.reviewed_sites()} differ from the reviewed "
                f"allowlist entry {dict(DUMPS_DIGEST_SITES[path])}"
            )
    return hits


# --- the codec's other sole owners: the RFC 6901 pointer and the pinned-document loader ---------

POINTER_ESCAPES = frozenset({"~0", "~1"})
_JSON_PARSERS = frozenset({"loads", "load", "JSONDecoder"})
_CODEC_PARSERS = frozenset({"parse"})


def _parses_json(tree: ast.Module) -> bool:
    """The module calls a JSON parser: stdlib ``json.loads``/``json.load`` or constructs a
    ``json.JSONDecoder`` (any import form or alias), or calls the codec's ``parse`` imported by
    name, read through the codec package or through its dotted path (``import engine.codec``
    then ``engine.codec.parse``)."""
    json_modules: set[str] = set()
    parsers: set[str] = set()
    codec_modules: set[str] = set()
    owner = CODEC_OWNER
    parent, _, leaf = owner.rpartition(".")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in _JSON_MODULES:
                    json_modules.add(alias.asname or alias.name.split(".")[0])
                elif alias.name == owner or alias.name.startswith(f"{owner}."):
                    codec_modules.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            in_codec = node.module == owner or node.module.startswith(f"{owner}.")
            for alias in node.names:
                bound = alias.asname or alias.name
                if (node.module in _JSON_MODULES and alias.name in _JSON_PARSERS) or (
                    in_codec and alias.name in _CODEC_PARSERS
                ):
                    parsers.add(bound)
                elif in_codec or (node.module == parent and alias.name == leaf):
                    codec_modules.add(bound)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in parsers:
            return True
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            if func.value.id in json_modules and func.attr in _JSON_PARSERS:
                return True
            if func.value.id in codec_modules and func.attr in _CODEC_PARSERS:
                return True
        if isinstance(func, ast.Attribute) and func.attr in _CODEC_PARSERS:
            dotted = _dotted(func.value)
            if dotted is not None and (dotted == owner or dotted.startswith(f"{owner}.")):
                return True
    return False


def _dotted(node: ast.expr) -> str | None:
    """``a.b.c`` for a chain of attribute reads on a name, else None."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return ".".join([node.id, *reversed(parts)])


def sole_owner_violations(text: str) -> list[str]:
    """What a module outside the codec may not carry besides a second codec (ADR-075), an AST
    check over the same folded strings as ``codec_violations``:

    * the RFC 6901 token escapes ``~0`` or ``~1`` as a string value: a second pointer resolver or
      token grammar (``engine.codec.escape``/``unescape``/``resolve_pointer`` own it);
    * a hash module (``hashlib``, ``_hashlib``, ``hmac``) together with a JSON parse
      (``json.loads``/``json.load`` or the codec's ``parse``): a second pinned-document loader
      (``engine.codec.load_pinned_json``/``load_pinned_views`` own it).

    The escapes are found also when spelled through ``chr``/``str`` of an integer literal
    (``chr(126) + "1"``), and the parse also through the codec's dotted path and a
    ``json.JSONDecoder`` (ADR-076 §3). Known heuristic limits: a token grammar spelled with values
    computed at run time (``chr(0x7D + 1)``, ``getattr``, ``importlib``), a hash computed in one
    module for a parse in another, and the typed comparisons are not detected; they are reviewed
    and covered by the differential tests (D-CODEORG03A-3).
    """
    tree = ast.parse(text)
    folder = StringFolder(tree)
    values: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.expr):
            values.update(folder.fold(node) or [])
    hits: list[str] = []
    if values & POINTER_ESCAPES:
        hits.append("RFC 6901 token escapes ~0/~1: a second JSON pointer")
    if DigestScan(tree).hashlib_imported and _parses_json(tree):
        hits.append("a hash module with a JSON parse: a second pinned-document loader")
    return hits
