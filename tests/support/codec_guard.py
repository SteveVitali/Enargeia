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
import itertools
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
        "engine/database/row_security/installer.py": ReviewedModule(
            "policy_digest is an installation-evidence digest over the AM-02 policy manifest that "
            "backs the pinned ROW_SECURITY_POLICY_DIGEST; it is not an engine digest profile",
            {
                ("hashlib", "policy_digest"): 1,
                ("sorted-dumps", "policy_digest"): 1,
            },
        ),
        "engine/current_control/request.py": ReviewedModule(
            "request_fingerprint is the G5 control_protocol.request_context fingerprint, whose "
            "contract fixes its own preimage (sorted keys, compact separators, ASCII, no floats); "
            "the engine codec spells integers differently, so it is not an engine digest profile "
            "(ADR-110 §3). snapshot_digest hashes exact snapshot bytes; no JSON",
            {
                ("sorted-dumps", "_g5_canonical"): 1,
                ("hashlib", "request_fingerprint"): 1,
                ("hashlib", "snapshot_digest"): 1,
            },
        ),
        "engine/release/records.py": ReviewedModule(
            "proposal_digest is the G4 release_guard proposal digest, whose contract fixes its own "
            "preimage (sorted keys, compact separators, ensure_ascii, thirteen named fields, "
            "lifecycle state excluded); it is G4's contract, not an engine digest profile "
            "(ADR-220 §3)",
            {
                ("sorted-dumps", "_g4_canonical"): 1,
                ("hashlib", "proposal_digest"): 1,
            },
        ),
        "engine/database/core_contract/installer.py": ReviewedModule(
            "InstallationEvidence.to_json is an unhashed evidence rendering; the module imports no "
            "hash module (the migration lock key hash lives in engine/database/migration.py, "
            "which needs no entry: it dumps no JSON)",
            {
                ("sorted-dumps", "InstallationEvidence.to_json"): 1,
            },
        ),
        "engine/database/definition.py": ReviewedModule(
            "definition_digest is the installation-evidence digest of the pg_catalog definition "
            "snapshot that backs the pinned INTEGRATED_DEFINITION_SHA256 and "
            "STORAGE_DEFINITION_SHA256; installed_definition returns that snapshot key-sorted. "
            "Not an engine digest profile",
            {
                ("sorted-items", "installed_definition"): 1,
                ("dumps", "definition_digest"): 1,
                ("sorted-items", "definition_digest"): 1,
                ("hashlib", "definition_digest"): 1,
            },
        ),
        "engine/database/pinned_sql.py": ReviewedModule(
            "the pinned-SQL verifier's two statement-sequence digests (installation-evidence "
            "digests): record_sequence_digest pins the J1 split (INTEGRATED.sequence_sha256, "
            "manifest entry records) and statement_sequence_digest each storage artifact's split "
            "(ordinal, lines, statement SHA-256); not engine digest profiles",
            {
                ("hashlib", "verify_pinned_sql"): 1,
                ("hashlib", "statement_sha256"): 1,
                ("hashlib", "statement_sequence_digest"): 1,
                ("dumps", "statement_sequence_digest"): 1,
                ("hashlib", "record_sequence_digest"): 1,
                ("dumps", "record_sequence_digest"): 1,
            },
        ),
        "engine/database/storage/installer.py": ReviewedModule(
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
_MAX_FOLDED_INT = 2**63  # integer folds stay small: chr/str/index/repeat counts, never big math
_MAX_FOLDED_TEXT = 4096  # a repeated or method-produced string longer than this is not folded
_MAX_JOINED_TEXT = 1 << 20  # a concatenation longer than this folds to ``_UNKNOWN`` (memory bound)
# The work one module's folds may spend: a unit is one candidate combination, 1 KiB of text a
# method scans or 64 KiB of text a concatenation copies. Beyond it ``FoldBudgetExceeded`` is
# raised and both scans report the module: a fold that cannot finish fails closed, never
# silently passes (ADR-078). The engine tree's largest module spends under a tenth of it.
_FOLD_BUDGET = 200_000
_PLAIN_CODECS = frozenset({"ascii", "utf-8", "utf8", "latin-1", "latin1"})  # exact on ASCII text
# Pure ``str`` methods the folder applies to fully folded text (ADR-077). ``encode``/``decode``
# fold only ASCII text, where the latin-1 reading of bytes values is exact.
_TEXT_METHODS = frozenset(
    {
        "lower",
        "upper",
        "casefold",
        "swapcase",
        "title",
        "capitalize",
        "strip",
        "lstrip",
        "rstrip",
        "replace",
        "removeprefix",
        "removesuffix",
        "encode",
        "decode",
    }
)
_INT_OPERATORS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)
# ADR-078: the bitwise operators, shifts and ``**`` (each with operands that keep it small).
_BIT_OPERATORS = (ast.BitOr, ast.BitAnd, ast.BitXor, ast.LShift, ast.RShift, ast.Pow)
# A printf-style field: optional ``(name)``, flags, width, precision, then the conversion.
_PERCENT_FIELD = re.compile(
    r"%(?:\(([^)]*)\))?[-#0 +]*(?:\*|[0-9]+)?(?:\.(?:\*|[0-9]+))?([a-zA-Z%])"
)


class FoldBudgetExceeded(Exception):
    """One module's folds spent more than ``_FOLD_BUDGET`` work units (ADR-078). The scan cannot
    vouch for the module, so ``codec_violations`` and ``sole_owner_violations`` report it."""


FOLD_BUDGET_HIT = (
    "constant folding exceeded its work budget: the module is not scanned (simplify its "
    "constant expressions, or review it)"
)


def _bit_operation(op: ast.operator, a: int, b: int) -> int | None:
    """``a <op> b`` for the operators of ``_BIT_OPERATORS``, or None when the result would not
    stay small (a shift or exponent beyond 64, a negative shift or exponent)."""
    if isinstance(op, ast.BitOr):
        return a | b
    if isinstance(op, ast.BitAnd):
        return a & b
    if isinstance(op, ast.BitXor):
        return a ^ b
    if b < 0 or (b > 64 and not (isinstance(op, ast.Pow) and abs(a) <= 1)):
        return None
    if isinstance(op, ast.LShift):
        return a << b
    if isinstance(op, ast.RShift):
        return a >> b
    return int(a**b)


class StringFolder:
    """Every string (or bytes) value a module's expressions can spell from literals: constants,
    ``+`` concatenation, f-strings, ``%`` (tuple, dict or single right side, or a name bound to
    one), ``.format`` (positional and keyword fields), ``.join`` (over a list/tuple literal or a
    name bound to one), ``chr``/``str`` of an integer literal (or a name bound to one; ADR-076)
    and names bound to such values anywhere in the module. ADR-077 adds exact folds of constant
    expressions: integer arithmetic (``+ - * // %``, unary ``-``/``+``), ``ord`` of one character
    and ``int`` of decimal text inside ``chr``/``str``; ``str * int``; indexing and slicing with
    constant bounds; the pure ``str`` methods of ``_TEXT_METHODS`` called directly or through
    ``getattr(text, "<method>")`` (also ``__add__``); ``str`` of text; ``bytes``/``bytearray`` of
    an integer list; and ``.join`` over ``map(chr|str, <integer list>)``. ADR-078 adds an
    augmented assignment (``E += "1"``) as a binding of the name to its previous value combined
    with the new one, the bitwise operators, shifts and ``**`` inside ``chr``/``str``, and an item
    of a constant tuple, list or dict (``("~", "x")[0]``, ``{"a": "~"}["a"]``). A part it cannot
    evaluate becomes ``_UNKNOWN``. All the work of one module is charged to ``_FOLD_BUDGET``;
    beyond it ``FoldBudgetExceeded`` is raised (fail closed). A heuristic bounded to these exact
    shapes: it flags them, not every program; a value computed from run-time input is never
    folded, and the shapes ADR-078 lists stay unfolded."""

    def __init__(self, tree: ast.Module) -> None:
        self._bindings: dict[str, list[ast.expr]] = {}
        self._fold_cache: dict[tuple[int, frozenset[str]], list[str] | None] = {}
        self._integer_cache: dict[tuple[int, frozenset[str]], list[int]] = {}
        self._tree = tree  # keeps every cached node alive, so ``id`` keys stay unique
        self._work = 0
        # The value each name holds at this point of the walk, and the ``BinOp`` nodes an
        # augmented assignment makes of it (kept alive here, like the tree, for the ``id`` keys).
        current: dict[str, ast.expr] = {}
        self._combined: list[ast.expr] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    self._bind(target, node.value)
                    if isinstance(target, ast.Name):
                        current[target.id] = node.value
            elif (
                isinstance(node, ast.AnnAssign | ast.AugAssign | ast.NamedExpr)
                and isinstance(node.target, ast.Name)
                and node.value is not None
            ):
                name = node.target.id
                self._bindings.setdefault(name, []).append(node.value)
                if isinstance(node, ast.AugAssign) and name in current:
                    combined = ast.BinOp(left=current[name], op=node.op, right=node.value)
                    self._combined.append(combined)
                    self._bindings[name].append(combined)
                    current[name] = combined
                else:
                    current[name] = node.value

    def _bind(self, target: ast.expr, value: ast.expr) -> None:
        if isinstance(target, ast.Name):
            self._bindings.setdefault(target.id, []).append(value)
        elif isinstance(target, ast.Tuple | ast.List) and isinstance(value, ast.Tuple | ast.List):
            for name, item in zip(target.elts, value.elts, strict=False):
                self._bind(name, item)

    def _charge(self, units: int = 1) -> None:
        """Spend ``units`` of the module's work budget; raise ``FoldBudgetExceeded`` beyond it."""
        self._work += units
        if self._work > _FOLD_BUDGET:
            raise FoldBudgetExceeded(f"{self._work} work units > {_FOLD_BUDGET}")

    def fold(self, node: ast.expr, seen: frozenset[str] = frozenset()) -> list[str] | None:
        """Candidate values of ``node``, or None when it is not a string expression. Results are
        cached per node and set of names being resolved, so a chain of names bound to each other
        folds in linear time (ADR-077)."""
        key = (id(node), seen)
        if key not in self._fold_cache:
            self._fold_cache[key] = self._fold(node, seen)
        cached = self._fold_cache[key]
        return None if cached is None else list(cached)

    def _fold(self, node: ast.expr, seen: frozenset[str]) -> list[str] | None:
        self._charge()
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
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            return self._fold_repeat(node, seen)
        if isinstance(node, ast.Subscript):
            return self._fold_subscript(node, seen)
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
                self._charge()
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
                if node.func.id == "str" and not self._is_bytes(node.args[0], seen):
                    return self.fold(node.args[0], seen)
                return None
            if node.func.id == "str":
                return [str(n) for n in numbers][:_MAX_CANDIDATES]
            return [chr(n) for n in numbers if 0 <= n <= 0x10FFFF][:_MAX_CANDIDATES] or None
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"bytes", "bytearray"}
            and len(node.args) == 1
            and not node.keywords
        ):
            return self._fold_byte_list(node.args[0], seen)
        if (  # getattr(text, "method")(...): the method, called through its folded name
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Name)
            and node.func.func.id == "getattr"
            and len(node.func.args) == 2
        ):
            owner = self.fold(node.func.args[0], seen)
            names = self.fold(node.func.args[1], seen) or []
            if owner is None or len(set(names)) != 1:
                return None
            return self._fold_method(owner, names[0], node.args, node.keywords, seen)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            owner = self.fold(node.func.value, seen)
            if owner is not None and node.func.attr == "format":
                return self._fold_format(owner, node.args, node.keywords, seen)
            if owner is not None and node.func.attr in _TEXT_METHODS | {"__add__"}:
                return self._fold_method(owner, node.func.attr, node.args, node.keywords, seen)
            if owner is not None and node.func.attr == "join" and node.args:
                sequences = self._sequences(node.args[0], seen)
                mapped = self._mapped_integers(node.args[0], seen)
                if mapped is not None:
                    if not mapped:
                        return [_UNKNOWN]
                    return [
                        text for items in mapped for text in self._fold_join_of_texts(owner, items)
                    ][:_MAX_CANDIDATES]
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
        """The integer values of an integer constant expression: a literal, a name bound to one,
        ``+ - * // %`` and unary ``-``/``+`` over them, ``ord`` of a one-character string and
        ``int`` of decimal text (else empty). Values beyond ``_MAX_FOLDED_INT`` are dropped.
        Cached like ``fold``."""
        key = (id(node), seen)
        if key not in self._integer_cache:
            self._charge()
            self._integer_cache[key] = self._integers_uncached(node, seen)
        return list(self._integer_cache[key])

    def _integers_uncached(self, node: ast.expr, seen: frozenset[str]) -> list[int]:
        found: list[int] = []
        if isinstance(node, ast.Constant):
            value = node.value
            found = [value] if type(value) is int else []
        elif isinstance(node, ast.Name) and node.id not in seen:
            for bound in self._bindings.get(node.id, []):
                found += self._integers(bound, seen | {node.id})
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
            sign = -1 if isinstance(node.op, ast.USub) else 1
            found = [sign * n for n in self._integers(node.operand, seen)]
        elif isinstance(node, ast.BinOp) and isinstance(node.op, _INT_OPERATORS):
            lefts, rights = self._integers(node.left, seen), self._integers(node.right, seen)
            for a in lefts:
                for b in rights:
                    self._charge()
                    if isinstance(node.op, ast.Add):
                        found.append(a + b)
                    elif isinstance(node.op, ast.Sub):
                        found.append(a - b)
                    elif isinstance(node.op, ast.Mult):
                        found.append(a * b)
                    elif b:  # ``//`` and ``%`` by zero fold to nothing
                        found.append(a // b if isinstance(node.op, ast.FloorDiv) else a % b)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, _BIT_OPERATORS):
            lefts, rights = self._integers(node.left, seen), self._integers(node.right, seen)
            for a in lefts:
                for b in rights:
                    self._charge()
                    value = _bit_operation(node.op, a, b)
                    if value is not None:
                        found.append(value)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"ord", "int"}
            and len(node.args) == 1
            and not node.keywords
        ):
            texts = self.fold(node.args[0], seen) or []
            if node.func.id == "ord":
                found = [ord(text) for text in texts if len(text) == 1 and text != _UNKNOWN]
            else:
                found = [
                    int(text)
                    for text in texts
                    if text.isascii() and text.isdigit() and len(text) <= 19
                ]
                found += self._integers(node.args[0], seen)
        return [n for n in found if abs(n) <= _MAX_FOLDED_INT][:_MAX_CANDIDATES]

    def _fold_repeat(self, node: ast.BinOp, seen: frozenset[str]) -> list[str] | None:
        """``text * n`` or ``n * text`` with a folded count, up to ``_MAX_FOLDED_TEXT``."""
        for text_side, count_side in ((node.left, node.right), (node.right, node.left)):
            texts = self.fold(text_side, seen)
            if texts is None:
                continue
            counts = self._integers(count_side, seen)
            if not counts:
                return [_UNKNOWN]
            self._charge(len(texts) * len(counts))
            return [
                text * n for text in texts for n in counts if len(text) * n <= _MAX_FOLDED_TEXT
            ][:_MAX_CANDIDATES] or [_UNKNOWN]
        return None

    def _bound(self, node: ast.expr | None, seen: frozenset[str]) -> list[int | None] | None:
        """The candidate values of a constant index or slice bound (None: absent)."""
        if node is None:
            return [None]
        values = self._integers(node, seen)
        return list(values) or None

    def _fold_subscript(self, node: ast.Subscript, seen: frozenset[str]) -> list[str] | None:
        """``text[i]`` or ``text[a:b:c]`` with constant bounds, and an item of a constant tuple,
        list or dict (``_container_items``)."""
        items = self._container_items(node, seen)
        texts = self.fold(node.value, seen)
        if texts is None:
            return None if items is None else items[:_MAX_CANDIDATES] or [_UNKNOWN]
        known = [text for text in texts if _UNKNOWN not in text]
        results: list[str] = []
        if isinstance(node.slice, ast.Slice):
            parts = [self._bound(b, seen) for b in (node.slice.lower, node.slice.upper)]
            steps = self._bound(node.slice.step, seen)
            if parts[0] is None or parts[1] is None or steps is None or 0 in steps:
                return [_UNKNOWN]
            for combination in itertools.product(known, parts[0], parts[1], steps):
                self._charge()
                text, lower, upper, step = combination
                results.append(text[lower:upper:step])
                if len(results) >= _MAX_CANDIDATES:
                    break
        else:
            indexes = self._integers(node.slice, seen)
            self._charge(len(known) * len(indexes))
            results = [text[i] for text in known for i in indexes if -len(text) <= i < len(text)]
        results += items or []
        return results[:_MAX_CANDIDATES] or [_UNKNOWN]

    def _container_items(self, node: ast.Subscript, seen: frozenset[str]) -> list[str] | None:
        """The folded item of ``(a, b)[i]``, ``[a, b][i]`` or ``{"k": v}[key]`` (a constant
        string or integer key), also on a name bound to such a literal (ADR-078); None when the
        subscripted value is no such literal."""
        if isinstance(node.slice, ast.Slice):
            return None
        sequences = self._sequences(node.value, seen)
        mappings = self._dicts(node.value, seen)
        if not sequences and not mappings:
            return None
        indexes = self._integers(node.slice, seen)
        keys: set[str | int] = {text for text in self.fold(node.slice, seen) or []}
        keys |= set(indexes)
        results: list[str] = []
        for elements in sequences:
            for i in indexes:
                self._charge()
                if -len(elements) <= i < len(elements):
                    results += self.fold(elements[i], seen) or [_UNKNOWN]
        for mapping in mappings:
            for key, value in zip(mapping.keys, mapping.values, strict=True):
                self._charge()
                if (
                    isinstance(key, ast.Constant)
                    and type(key.value) in {str, int}
                    and key.value in keys
                ):
                    results += self.fold(value, seen) or [_UNKNOWN]
        return results[:_MAX_CANDIDATES]

    def _dicts(self, node: ast.expr, seen: frozenset[str]) -> list[ast.Dict]:
        """The dict literals ``node`` can be: one, or a name bound to one."""
        self._charge()
        if isinstance(node, ast.Dict):
            return [node]
        if isinstance(node, ast.Name) and node.id not in seen:
            found: list[ast.Dict] = []
            for bound in self._bindings.get(node.id, []):
                found += self._dicts(bound, seen | {node.id})
            return found
        return []

    def _fold_method(
        self,
        owners: list[str],
        method: str,
        args: list[ast.expr],
        keywords: list[ast.keyword],
        seen: frozenset[str],
    ) -> list[str]:
        """A pure ``str`` method (or ``__add__``) applied to fully folded text and positional
        arguments; ``encode``/``decode`` only with no argument or a plain codec (``_PLAIN_CODECS``)
        on ASCII text. A result longer than ``_MAX_FOLDED_TEXT`` is dropped."""
        if method not in _TEXT_METHODS | {"__add__"} or keywords:
            return [_UNKNOWN]
        folded = [self.fold(arg, seen) for arg in args]
        if any(values is None for values in folded):
            return [_UNKNOWN]
        results: list[str] = []
        for owner in owners:
            if _UNKNOWN in owner:
                continue
            # Lazy: each combination is charged as it is tried, and the loop stops at the
            # ``_MAX_CANDIDATES``-th result (the same results as trimming the full product).
            for combination in itertools.product(*[values or [] for values in folded]):
                self._charge(1 + (len(owner) >> 10))  # a method scans its text: per KiB
                if any(_UNKNOWN in value for value in combination):
                    continue
                if method in {"encode", "decode"}:
                    plain = not combination or (
                        len(combination) == 1 and combination[0].lower() in _PLAIN_CODECS
                    )
                    if plain and owner.isascii() and len(owner) <= _MAX_FOLDED_TEXT:
                        results.append(owner)
                elif method == "__add__":
                    results += [
                        owner + value
                        for value in combination
                        if len(owner) + len(value) <= _MAX_FOLDED_TEXT
                    ]
                elif method != "replace" or _replaced_length(owner, *combination) <= (
                    _MAX_FOLDED_TEXT
                ):
                    try:
                        result = getattr(str, method)(owner, *combination)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(result, str) and len(result) <= _MAX_FOLDED_TEXT:
                        results.append(result)
                if len(results) >= _MAX_CANDIDATES:
                    return results[:_MAX_CANDIDATES]
        return results[:_MAX_CANDIDATES] or [_UNKNOWN]

    def _is_bytes(self, node: ast.expr, seen: frozenset[str]) -> bool:
        """``node`` may evaluate to bytes: a bytes literal, ``bytes(...)``/``bytearray(...)``, an
        ``.encode(...)`` call, or a name bound to one (``str`` of bytes is its ``b'...'`` repr)."""
        self._charge()
        if isinstance(node, ast.Constant):
            return isinstance(node.value, bytes)
        if isinstance(node, ast.Call):
            func = node.func
            return (isinstance(func, ast.Name) and func.id in {"bytes", "bytearray"}) or (
                isinstance(func, ast.Attribute) and func.attr == "encode"
            )
        if isinstance(node, ast.Name) and node.id not in seen:
            return any(self._is_bytes(b, seen | {node.id}) for b in self._bindings.get(node.id, []))
        return False

    def _fold_byte_list(self, node: ast.expr, seen: frozenset[str]) -> list[str] | None:
        """``bytes([...])`` of integer constants in 0..255, as the latin-1 text bytes fold to."""
        sequences = self._sequences(node, seen)
        results: list[str] = []
        for elements in sequences:
            combined = [""]
            for item in elements:
                values = [chr(n) for n in self._integers(item, seen) if 0 <= n <= 255]
                combined = self._product(combined, values or [_UNKNOWN])
            results += combined
        return results[:_MAX_CANDIDATES] or None

    def _mapped_integers(
        self, node: ast.expr, seen: frozenset[str]
    ) -> list[list[list[str]]] | None:
        """For ``map(chr, <integer list>)`` or ``map(str, ...)``, the text items of each list the
        argument can be (one alternative per binding; empty when none is a list literal); None
        for any other expression."""
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "map"
            and len(node.args) == 2
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id in {"chr", "str"}
        ):
            return None
        convert = chr if node.args[0].id == "chr" else str
        alternatives: list[list[list[str]]] = []
        for elements in self._sequences(node.args[1], seen):
            items: list[list[str]] = []
            for item in elements:
                numbers = [n for n in self._integers(item, seen) if 0 <= n <= 0x10FFFF]
                items.append([convert(n) for n in numbers] or [_UNKNOWN])
            alternatives.append(items)
        return alternatives

    def _fold_join_of_texts(self, owners: list[str], items: list[list[str]]) -> list[str]:
        results: list[str] = []
        for owner in owners:
            result = [""]
            for index, values in enumerate(items):
                if index:
                    result = self._product(result, [owner])
                result = self._product(result, values)
            results += result
        return results[:_MAX_CANDIDATES]

    def _sequences(self, node: ast.expr, seen: frozenset[str]) -> list[list[ast.expr]]:
        """The element lists a ``.join`` argument can be: a list/tuple literal, or a name bound
        to one."""
        self._charge()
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
        self._charge()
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

    def _product(self, left: list[str], right: list[str]) -> list[str]:
        """Each ``a + b`` in order, up to ``_MAX_CANDIDATES``; one longer than
        ``_MAX_JOINED_TEXT`` is ``_UNKNOWN``. Lazy, and charged per pair and per 64 KiB copied
        (a copy costs about what one combination costs per 64 KiB)."""
        results: list[str] = []
        for a in left:
            for b in right:
                size = len(a) + len(b)
                self._charge(1 + (size >> 16))
                results.append(a + b if size <= _MAX_JOINED_TEXT else _UNKNOWN)
                if len(results) >= _MAX_CANDIDATES:
                    return results
        return results


def _replaced_length(text: str, old: str = "", new: str = "", *rest: str) -> int:
    """The length ``text.replace(old, new)`` would have, without building it (a third argument
    is never folded: it is an integer, and folded arguments are strings)."""
    if rest:
        return 0  # ``str.replace`` refuses a string count; nothing is built
    occurrences = text.count(old) if old else len(text) + 1
    return len(text) + occurrences * (len(new) - len(old))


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
        self._folder._charge()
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

    Known heuristic limits (ADR-024, narrowed by ADR-077 and ADR-078): a name built from run-time
    input and a hand-written encoder are not detected. A name spelled from constants through the
    folds of ``StringFolder`` (``.lower()``, ``[::-1]``, ``bytes([...])``, ``.replace``, integer
    arithmetic, …) is. A module whose folds exceed ``_FOLD_BUDGET`` is reported
    (``FOLD_BUDGET_HIT``), never passed.
    """
    try:
        return _codec_violations(text, path)
    except FoldBudgetExceeded:
        return [FOLD_BUDGET_HIT]


def _codec_violations(text: str, path: str | None) -> list[str]:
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


_JSON_PARSE_MODULES = frozenset({"json", "json.decoder"})


def _parses_json(tree: ast.Module, scan: DigestScan | None = None) -> bool:
    """The module refers to a JSON parser: stdlib ``json.loads``/``json.load``/
    ``json.JSONDecoder`` (also from ``json.decoder``) or the codec's ``parse``. A reference is
    any use, called or not (``read = json.loads``, ``map(json.loads, …)``,
    ``functools.partial(json.loads)``). The parser is found under every import form and alias,
    a star import, a name bound to it, ``getattr(module, "<name>")``, and a module reached
    through ``importlib.import_module``/``__import__``/``sys.modules`` (resolved as
    ``DigestScan`` resolves the hash and json modules) or through the codec's dotted path
    (``import engine.codec`` then ``engine.codec.parse``) (ADR-076 §3, ADR-077)."""
    scan = scan or DigestScan(tree)
    owner = CODEC_OWNER
    parent, _, leaf = owner.rpartition(".")

    def in_codec(module: str | None) -> bool:
        return module is not None and (module == owner or module.startswith(f"{owner}."))

    json_modules: set[str] = set()
    codec_modules: set[str] = set()
    parsers: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in _JSON_PARSE_MODULES:
                    json_modules.add(alias.asname or alias.name.split(".")[0])
                elif in_codec(alias.name):
                    codec_modules.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            module = node.module
            for alias in node.names:
                bound = alias.asname or alias.name
                if alias.name == "*" and (module in _JSON_PARSE_MODULES or in_codec(module)):
                    parsers |= _JSON_PARSERS if module in _JSON_PARSE_MODULES else _CODEC_PARSERS
                elif (module in _JSON_PARSE_MODULES and alias.name in _JSON_PARSERS) or (
                    in_codec(module) and alias.name in _CODEC_PARSERS
                ):
                    parsers.add(bound)
                elif module == "json" and alias.name == "decoder":
                    json_modules.add(bound)
                elif in_codec(module) or (module == parent and alias.name == leaf):
                    codec_modules.add(bound)

    def is_json_module(expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name) and expr.id in json_modules:
            return True
        if isinstance(expr, ast.Attribute) and expr.attr == "decoder":
            return is_json_module(expr.value)
        return scan._is_json_module(expr) or scan._imported_module(expr) in _JSON_PARSE_MODULES

    def is_codec_module(expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name) and expr.id in codec_modules:
            return True
        return in_codec(_dotted(expr)) or in_codec(scan._imported_module(expr))

    def is_parser(expr: ast.expr) -> bool:
        if isinstance(expr, ast.Name):
            return expr.id in parsers
        if isinstance(expr, ast.Attribute):
            return (expr.attr in _JSON_PARSERS and is_json_module(expr.value)) or (
                expr.attr in _CODEC_PARSERS and is_codec_module(expr.value)
            )
        if (  # getattr(json, "loads"), getattr(codec, "parse")
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Name)
            and expr.func.id == "getattr"
            and len(expr.args) >= 2
        ):
            names = set(scan._folder.fold(expr.args[1]) or [])
            return (bool(names & _JSON_PARSERS) and is_json_module(expr.args[0])) or (
                bool(names & _CODEC_PARSERS) and is_codec_module(expr.args[0])
            )
        return False

    bindings: list[tuple[str, ast.expr]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            bindings += [
                (target.id, node.value) for target in node.targets if isinstance(target, ast.Name)
            ]
        elif (
            isinstance(node, ast.AnnAssign | ast.NamedExpr)
            and isinstance(node.target, ast.Name)
            and node.value is not None
        ):
            bindings.append((node.target.id, node.value))
    changed = True
    while changed:  # names bound to a json module, a codec module or a parser, to a fixed point
        changed = False
        for name, value in bindings:
            for group, test in (
                (parsers, is_parser),
                (json_modules, is_json_module),
                (codec_modules, is_codec_module),
            ):
                if name not in group and test(value):
                    group.add(name)
                    changed = True
    return any(isinstance(node, ast.expr) and is_parser(node) for node in ast.walk(tree))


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

    The escapes are found also when spelled from constants through the folds of
    ``StringFolder`` (``chr(126) + "1"``, ``chr(0x7D + 1)``, ``"1~"[::-1]``, ``bytes([126, 49])``,
    ``getattr("~", "__add__")("1")``; ADR-076 §3, ADR-077), and the parse as any reference to a
    parser, under every import form, alias, ``getattr``, ``importlib``/``__import__``/
    ``sys.modules`` and the codec's dotted path (``_parses_json``). Not detected, by design
    (D-CODEORG03A-3, ADR-077): a token grammar built from run-time input, a hash computed in one
    module for a parse in another, and the typed comparisons (no syntactic signature separates a
    copy from the reviewed comparisons that differ on purpose). Review and the differential tests
    cover them. ADR-078 lists the further constant shapes left unfolded (the guard is a review aid
    bounded to exact signatures). A module whose folds exceed ``_FOLD_BUDGET`` is reported
    (``FOLD_BUDGET_HIT``), never passed.
    """
    try:
        return _sole_owner_violations(text)
    except FoldBudgetExceeded:
        return [FOLD_BUDGET_HIT]


def _sole_owner_violations(text: str) -> list[str]:
    tree = ast.parse(text)
    folder = StringFolder(tree)
    values: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.expr):
            values.update(folder.fold(node) or [])
    hits: list[str] = []
    if values & POINTER_ESCAPES:
        hits.append("RFC 6901 token escapes ~0/~1: a second JSON pointer")
    scan = DigestScan(tree)
    if scan.hashlib_imported and _parses_json(tree, scan):
        hits.append("a hash module with a JSON parse: a second pinned-document loader")
    return hits
