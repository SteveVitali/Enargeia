"""AC2 / AC-DISABLED: one codec owner, library-only entry points, and the ticket packet is the
exact source the tests read."""

from __future__ import annotations

import ast
import hashlib
import json
import re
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
CODEC_MARKERS = ("engine-cjson", "x-digest-profiles")
DOMAIN = "enargeia/"
_UNKNOWN = "\x00"  # a part of a string the folder cannot evaluate
_MAX_CANDIDATES = 64


class _StringFolder:
    """Every string (or bytes) value a module's expressions can spell from literals: constants,
    ``+`` concatenation, f-strings, ``%``/``.format``/``.join`` and names bound to such values
    anywhere in the module. A part it cannot evaluate becomes ``_UNKNOWN``."""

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
            return [re.sub(r"%[-#0 +]*[0-9.]*[a-z%]", _UNKNOWN, text) for text in left]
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
                return self._fold_format(owner, node.args, seen)
            if owner is not None and node.func.attr == "join" and node.args:
                items = node.args[0]
                if isinstance(items, ast.List | ast.Tuple):
                    result = [""]
                    for index, item in enumerate(items.elts):
                        if index:
                            result = self._product(result, owner)
                        result = self._product(result, self.fold(item, seen) or [_UNKNOWN])
                    return result
                return [_UNKNOWN]
        return None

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
        self, templates: list[str], args: list[ast.expr], seen: frozenset[str]
    ) -> list[str]:
        """``str.format`` with positional fields (``{}``/``{0}``) filled from foldable args."""
        folded_args = [self._fold_formatted(arg, seen) for arg in args]
        results: list[str] = []
        for template in templates:
            pieces: list[list[str]] = []
            position = 0
            last = 0
            for field in re.finditer(r"\{([^{}]*)\}", template):
                pieces.append([template[last : field.start()]])
                name = field.group(1).split(":")[0].split("!")[0]
                index = int(name) if name.isdigit() else position if name == "" else -1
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


def _hashes_sorted_json(tree: ast.Module) -> bool:
    """The module imports hashlib (any form or alias) and calls json.dumps / json.JSONEncoder
    (any alias) with ``sort_keys`` not literally false, directly or through a wrapper call."""
    hashlib_imported = False
    json_modules: set[str] = set()
    json_functions: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "hashlib":
                    hashlib_imported = True
                if alias.name == "json":
                    json_modules.add(alias.asname or "json")
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            if node.module == "hashlib":
                hashlib_imported = True
            if node.module == "json":
                json_functions |= {
                    a.asname or a.name for a in node.names if a.name in {"dumps", "JSONEncoder"}
                }

    def is_dumps(expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in json_functions
        return (
            isinstance(expr, ast.Attribute)
            and expr.attr in {"dumps", "JSONEncoder"}
            and isinstance(expr.value, ast.Name)
            and expr.value.id in json_modules
        )

    def sorts_keys(call: ast.Call) -> bool:
        for keyword in call.keywords:
            if keyword.arg == "sort_keys":
                value = keyword.value
                return not (isinstance(value, ast.Constant) and not value.value)
        return False

    calls = (node for node in ast.walk(tree) if isinstance(node, ast.Call))
    dumps_sorted = any(
        sorts_keys(call) and (is_dumps(call.func) or any(is_dumps(arg) for arg in call.args))
        for call in calls
    )
    return hashlib_imported and dumps_sorted


def codec_violations(text: str, path: str | None = None) -> list[str]:
    """What a module outside fund02 may not carry (an AST check, so spelling a marker across
    concatenations, f-strings or variables, or importing under an alias, does not hide it):

    * a string or bytes value that forms a registered domain prefix ``enargeia/<profile>``, or
      ``enargeia/`` followed by a part that cannot be evaluated;
    * the codec name or the profile-registry key (``engine-cjson``, ``x-digest-profiles``);
    * a registered profile id in a module that does not import ``engine.foundation.fund02``;
    * hashlib together with ``json.dumps(sort_keys=True)``, unless ``path`` is allowlisted.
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
    if _hashes_sorted_json(tree) and path not in DUMPS_DIGEST_ALLOWLIST:
        hits.append("hashlib with json.dumps(sort_keys=True): a second JSON digest serializer")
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
