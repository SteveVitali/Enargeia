"""The engine's dependency rules, checked on the live tree (docs/engineering/architecture.md).

One declared layer table (``LAYERS``) maps today's package paths to the target layers of
architecture.md; ``ALLOWED`` says which layers each layer may import (ADR-069 §2). An AST scan of
every Python file under ``engine/`` (recursive; a non-empty set is asserted) and ``tests/support/``
resolves each import, including relative, function-local and dynamic ones (``import_module``
under any alias), and fails on:

* an import across layers that ``ALLOWED`` does not permit, unless it is one of today's edges
  in ``KNOWN_EDGES`` that the named later ticket removes (an entry that no longer occurs fails
  too, so the removing ticket deletes it);
* any import of ``tests`` from an ``engine`` module;
* an import of another package's internal module when that package declares ``__all__``
  (conventions rule 10), unless listed in ``KNOWN_INTERNAL_IMPORTS`` with its ticket;
* a ticket-ID token in a production path or module name (conventions rule 1), unless it is one of
  today's names in ``KNOWN_TICKET_NAMES``, which each move ticket deletes;
* a production import of the synthetic-fixture layer, including the names the schema package
  re-exports from it (``SYNTHETIC_REEXPORTED_NAMES``), unless its exact importer and exact names
  are a row of ``SYNTHETIC_IMPORT_EXCEPTIONS`` citing an ADR. That table is empty and fails closed:
  a row may name only ``SYNTHETIC_EXCEPTION_MODULE`` and only ``SYNTHETIC_EXCEPTION_NAMES``, at most
  one importer may exist, and the table must equal the ``import_exceptions`` rows of
  ``docs/engineering/review/module-map.json`` that record a dotted importer (ADR-070 §1, ADR-071
  §1; DATA03B adds the only planned row to both in one commit).

Every known departure pins the exact names its importer takes (``names_taken``: the imported
names, or for a module import the attributes read through it), so a new name behind a listed
module pair is a new violation and a name no longer taken is stale (ADR-074).

Each rule has a seeded control in this module: a synthetic tree carrying the violation, which the
scan must report. A move ticket updates the table, the known lists and this guide's sources in
the same change (conventions rule 9).
"""

from __future__ import annotations

import ast
import dataclasses
import functools
import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import pytest

from tests.support.paths import REPO_ROOT

ENGINE = REPO_ROOT / "engine"
TEST_SUPPORT = REPO_ROOT / "tests/support"
MODULE_MAP = REPO_ROOT / "docs/engineering/review/module-map.json"
ADR_DIRECTORY = REPO_ROOT / "docs/adr"

# --- the declared layer table -----------------------------------------------------------------

# Today's module prefixes -> target layer (architecture.md "Package responsibilities"). The
# longest matching prefix wins. Container packages that hold only ticket-named subpackages are
# "root": they import nothing. Move tickets replace each old prefix with its new package.
LAYERS: Mapping[str, str] = MappingProxyType(
    {
        "engine": "root",
        "engine.foundation": "root",
        "engine.data": "root",
        "engine.semantics": "root",
        "engine.admin": "root",
        # codec (CODEORG03A: engine.codec)
        "engine.foundation.fund02": "codec",
        "engine.data.data00j0.pointer": "codec",
        # database (CODEORG04: engine.database)
        "engine.foundation.fund01_1": "database",
        "engine.foundation.fund01_2": "database",
        "engine.foundation.fund02_1": "database",
        "engine.foundation.amend01": "database",
        # the test-only base applier moves to tests/support (CODEORG04)
        "engine.foundation.fund01_1.apply": "test_support",
        # security (CODEORG06: engine.security)
        "engine.foundation.fund03": "security",
        # use_policy (CODEORG08: engine.use_policy)
        "engine.foundation.fund04": "use_policy",
        # schemas (CODEORG09: engine.schemas)
        "engine.data.data00j0": "schemas",
        "engine.data.data00f0": "schemas",
        # synthetic (CODEORG10A/10B: engine.synthetic)
        "engine.data.data00f0.adapter": "synthetic",
        "engine.data.data00f0.assignments": "synthetic",
        "engine.data.data00f0.member_order": "synthetic",
        "engine.data.data00f1": "synthetic",
        "engine.semantics.sem00f": "synthetic",
        # workbench (CODEORG12A: engine.workbench)
        "engine.admin.admin01a1": "workbench",
        # importable test support (ADR-069 §2: tests may import every engine package)
        "tests.support": "test_support",
    }
)
PRODUCTION_LAYERS = frozenset(
    {"root", "codec", "control", "checkout", "database", "security", "use_policy", "schemas",
     "synthetic", "workbench"}
)  # fmt: skip
# Which layers each layer may import besides itself (architecture.md "Dependency rules").
ALLOWED: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        "root": frozenset(),
        "codec": frozenset(),
        "control": frozenset(),
        "checkout": frozenset(),
        "security": frozenset({"control", "codec"}),
        "database": frozenset({"security", "control", "codec"}),
        "use_policy": frozenset({"control", "codec"}),
        "schemas": frozenset({"codec", "checkout"}),
        "synthetic": frozenset({"schemas", "codec", "checkout"}),
        "workbench": frozenset({"security", "schemas", "control", "codec", "checkout"}),
        "test_support": PRODUCTION_LAYERS - {"root"},
    }
)


@dataclass(frozen=True)
class KnownEdge:
    """Today's import of exactly ``names`` from ``target`` by ``importer`` that breaks a rule;
    ``ticket`` removes it."""

    importer: str
    target: str
    ticket: str
    # exactly what the importer takes today (``names_taken``); a new name is a new violation
    names: frozenset[str]


def known(*rows: tuple[str, str, str, tuple[str, ...]]) -> tuple[KnownEdge, ...]:
    return tuple(
        KnownEdge(importer, target, ticket, frozenset(names))
        for importer, target, ticket, names in rows
    )


# Cross-layer edges in today's tree that the target layout removes, each with the ticket that
# removes it (module-map.json ``removed_edges`` and architecture.md "Forbidden examples").
KNOWN_EDGES: tuple[KnownEdge, ...] = known(
    # the test-only base applier is re-exported by the core-contract package
    (
        "engine.foundation.fund01_1",
        "engine.foundation.fund01_1.apply",
        "CODEORG04",
        ("BaseApplicationError", "IncompatibleServerError", "apply_base_fragment"),
    ),
    # security -> database: the isolation module imports the installers
    (
        "engine.foundation.fund03.isolation",
        "engine.foundation.fund01_2.definition",
        "CODEORG04",
        ("safe_search_path",),
    ),
    (
        "engine.foundation.fund03.isolation",
        "engine.foundation.fund01_2.installer",
        "CODEORG04",
        ("InstallationReport", "MIGRATION_LOCK_KEY"),
    ),
    (
        "engine.foundation.fund03.isolation",
        "engine.foundation.fund02_1",
        "CODEORG04",
        ("NEW_SCHEMAS", "require_complete_installation", "verify_installation"),
    ),
    # use_policy -> security: the evaluator imports the release-check authorization
    (
        "engine.foundation.fund04.evaluate",
        "engine.foundation.fund03.authorization",
        "CODEORG08",
        ("CurrentControl",),
    ),
    # schemas -> synthetic: the schema package re-exports the C202 case harness
    (
        "engine.data.data00f0",
        "engine.data.data00f0.adapter",
        "CODEORG10A",
        (
            "(module)",
            "AdapterRefusal",
            "AdapterReport",
            "CaseOutcome",
            "PopulatedFixtureLike",
            "Problem",
            "evaluate_case",
            "require_fixture",
            "run_c202_adapter",
        ),
    ),
    (
        "engine.data.data00f0",
        "engine.data.data00f0.assignments",
        "CODEORG10A",
        ("(module)", "C202_ASSIGNMENTS", "FixtureSchemaAssignment", "GROUPS"),
    ),
    (
        "engine.data.data00f0",
        "engine.data.data00f0.member_order",
        "CODEORG10A",
        ("(module)", "C202_MEMBER_ORDER"),
    ),
)
# The only known edges that may reach the synthetic layer: the schema package's re-exports of
# the C202 case harness (module-map.json ``removed_edges``, CODEORG10A).
SYNTHETIC_REEXPORT_EDGES = frozenset(
    {
        ("engine.data.data00f0", "engine.data.data00f0.adapter"),
        ("engine.data.data00f0", "engine.data.data00f0.assignments"),
        ("engine.data.data00f0", "engine.data.data00f0.member_order"),
    }
)
# The names the schema package re-exports from those synthetic modules. Taking one of them from
# the package reaches the synthetic layer through an allowed schemas import, so outside the
# package and the synthetic layer it is a synthetic import (ADR-074); CODEORG10A drops them.
SYNTHETIC_REEXPORT_PACKAGES = frozenset(importer for importer, _ in SYNTHETIC_REEXPORT_EDGES)
SYNTHETIC_REEXPORTED_NAMES = frozenset(
    {
        "AdapterRefusal",
        "AdapterReport",
        "CaseOutcome",
        "PopulatedFixtureLike",
        "Problem",
        "evaluate_case",
        "require_fixture",
        "run_c202_adapter",
        "C202_ASSIGNMENTS",
        "FixtureSchemaAssignment",
        "GROUPS",
        "C202_MEMBER_ORDER",
    }
)
# Production imports of another package's internal module (that package declares ``__all__``).
# Each names the later of the importer's and the target's move tickets; an earlier move renames
# the entry, the named ticket deletes it by importing from the package (ADR-073).
KNOWN_INTERNAL_IMPORTS: tuple[KnownEdge, ...] = known(
    (
        "engine.admin.admin01a1.account_contract",
        "engine.foundation.fund02.conformance",
        "CODEORG12A",
        ("load_source",),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund03.passwords",
        "CODEORG12A",
        ("(module)", "MAX_LENGTH", "MIN_LENGTH"),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund03.catalog",
        "CODEORG12A",
        ("LIMITS", "ROLE_PERMISSIONS"),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund03.context",
        "CODEORG12A",
        ("SecurityContext",),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund03.identity",
        "CODEORG12A",
        ("SafeFailure",),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund03.opaque",
        "CODEORG12A",
        ("new_identifier",),
    ),
    (
        "engine.admin.admin01a1.accounts",
        "engine.foundation.fund02.cjson",
        "CODEORG12A",
        ("CodecError",),
    ),
    (
        "engine.admin.admin01a1.catalog",
        "engine.foundation.fund02.conformance",
        "CODEORG12A",
        ("load_source",),
    ),
    (
        "engine.admin.admin01a1.reader",
        "engine.foundation.fund03.authorization",
        "CODEORG12A",
        ("CurrentAuthority", "context_problem"),
    ),
    (
        "engine.admin.admin01a1.reader",
        "engine.foundation.fund03.catalog",
        "CODEORG12A",
        ("LIMITS", "OWNING_COMMAND", "authoring_permission"),
    ),
    (
        "engine.admin.admin01a1.reader",
        "engine.foundation.fund03.context",
        "CODEORG12A",
        ("SecurityContext",),
    ),
    (
        "engine.admin.admin01a1.reader",
        "engine.foundation.fund03.identity",
        "CODEORG12A",
        ("IdentityAuthority",),
    ),
    (
        "engine.admin.admin01a1.routes",
        "engine.foundation.fund03.browser",
        "CODEORG12A",
        ("RequestClass", "Route", "RouteTable"),
    ),
    (
        "engine.admin.admin01a1.runtime",
        "engine.foundation.fund03.identity",
        "CODEORG12A",
        ("Delivery", "IdentityAuthority"),
    ),
    (
        "engine.admin.admin01a1.runtime",
        "engine.foundation.fund03.opaque",
        "CODEORG12A",
        ("DigestKey",),
    ),
    (
        "engine.admin.admin01a1.settings",
        "engine.foundation.fund03.browser",
        "CODEORG12A",
        ("DJANGO_SECURITY_SETTINGS",),
    ),
    (
        "engine.admin.admin01a1.urls",
        "engine.foundation.fund03.identity",
        "CODEORG12A",
        ("SafeFailure",),
    ),
    (
        "engine.admin.admin01a1.urls",
        "engine.foundation.fund03.opaque",
        "CODEORG12A",
        ("new_identifier",),
    ),
    (
        "engine.data.data00f0.adapter",
        "engine.data.data00j0.pointer",
        "CODEORG10A",
        ("PointerError", "resolve_pointer", "value_problems"),
    ),
    ("engine.data.data00f0.adapter", "engine.foundation.fund02.cjson", "CODEORG10A", ("Json",)),
    (
        "engine.data.data00f0.adapter",
        "engine.foundation.fund02.producers",
        "CODEORG10A",
        ("BindingError", "fixture_python_json_ascii_sha256"),
    ),
    (
        "engine.data.data00f0.member_order",
        "engine.data.data00j0.pointer",
        "CODEORG10A",
        ("escape",),
    ),
    (
        "engine.data.data00f0.member_order",
        "engine.foundation.fund02.cjson",
        "CODEORG10A",
        ("MAX_NESTING_DEPTH",),
    ),
    (
        "engine.data.data00f0.validator",
        "engine.data.data00j0.pointer",
        "CODEORG09",
        ("escape", "resolve_pointer"),
    ),
    (
        "engine.data.data00f0.validator",
        "engine.foundation.fund02.cjson",
        "CODEORG09",
        ("CodecError", "Json", "JsonNumber", "MAX_NESTING_DEPTH", "MAX_NUMERIC_TOKEN"),
    ),
    (
        "engine.data.data00f1.a3",
        "engine.foundation.fund02.producers",
        "CODEORG10B",
        ("BindingError", "fixture_python_json_ascii_sha256", "verify_fixture_identity"),
    ),
    (
        "engine.data.data00f1.a3",
        "engine.foundation.fund02.refs",
        "CODEORG10B",
        ("RefError", "VersionRef"),
    ),
    (
        "engine.data.data00f1.factory",
        "engine.foundation.fund02.producers",
        "CODEORG10B",
        (
            "BindingError",
            "FIXTURE_PYTHON_JSON_ASCII",
            "fixture_python_json_ascii_sha256",
            "verify_fixture_identity",
            "verify_logical_artifact",
        ),
    ),
    (
        "engine.data.data00f1.factory",
        "engine.foundation.fund02.refs",
        "CODEORG10B",
        ("C202_SCHEMA_ID", "RefError", "VersionRef"),
    ),
    (
        "engine.data.data00f1.resolution",
        "engine.foundation.fund02.producers",
        "CODEORG10B",
        ("BindingError", "verify_fixture_identity", "verify_logical_artifact"),
    ),
    (
        "engine.data.data00f1.resolution",
        "engine.foundation.fund02.refs",
        "CODEORG10B",
        ("C201Ref", "C202ArtifactRef", "C202_SCHEMA_ID", "RefError", "VersionRef"),
    ),
    (
        "engine.data.data00f1.sources",
        "engine.foundation.fund02.cjson",
        "CODEORG10B",
        ("(module)", "CodecError", "Json", "JsonNumber", "parse"),
    ),
    (
        "engine.data.data00j0.pointer",
        "engine.foundation.fund02.cjson",
        "CODEORG03A",
        ("Json", "JsonNumber"),
    ),
    ("engine.data.data00j0.registry", "engine.foundation.fund02.cjson", "CODEORG09", ("Json",)),
    (
        "engine.data.data00j0.shape",
        "engine.foundation.fund02.cjson",
        "CODEORG09",
        ("CodecError", "Json", "JsonNumber"),
    ),
    (
        "engine.data.data00j0.sources",
        "engine.foundation.fund02.cjson",
        "CODEORG09",
        ("(module)", "CodecError", "Json", "parse"),
    ),
    (
        "engine.data.data00j0.sources",
        "engine.foundation.fund02.refs",
        "CODEORG09",
        ("C201_SCHEMA_ID", "C202_SCHEMA_ID", "D201_SCHEMA_ID"),
    ),
    (
        "engine.foundation.amend01.installer",
        "engine.foundation.fund01_2.definition",
        "CODEORG04",
        ("safe_search_path",),
    ),
    (
        "engine.foundation.amend01.installer",
        "engine.foundation.fund01_2.installer",
        "CODEORG04",
        ("InstallationReport", "MIGRATION_LOCK_KEY"),
    ),
    (
        "engine.foundation.amend01.installer",
        "engine.foundation.fund03.isolation",
        "CODEORG04",
        (
            "IsolationVerificationError",
            "RUNTIME_FUNCTIONS",
            "RoleBinding",
            "require_isolated_installation",
            "verify_isolation",
        ),
    ),
    (
        "engine.foundation.amend01.policies",
        "engine.foundation.fund03.isolation",
        "CODEORG04",
        ("RUNTIME_FUNCTIONS", "RoleBinding"),
    ),
    (
        "engine.foundation.fund02_1.installer",
        "engine.foundation.fund01_2.definition",
        "CODEORG04",
        ("SAFE_SEARCH_PATH", "SCHEMAS", "non_owner_privileges", "safe_search_path"),
    ),
    (
        "engine.foundation.fund03.isolation",
        "engine.foundation.fund01_2.definition",
        "CODEORG04",
        ("safe_search_path",),
    ),
    (
        "engine.foundation.fund03.isolation",
        "engine.foundation.fund01_2.installer",
        "CODEORG04",
        ("InstallationReport", "MIGRATION_LOCK_KEY"),
    ),
    (
        "engine.foundation.fund04.evaluate",
        "engine.foundation.fund02.cjson",
        "CODEORG08",
        ("(module)", "encode"),
    ),
    (
        "engine.foundation.fund04.evaluate",
        "engine.foundation.fund02.refs",
        "CODEORG08",
        ("NativeRef",),
    ),
    (
        "engine.foundation.fund04.evaluate",
        "engine.foundation.fund03.authorization",
        "CODEORG08",
        ("CurrentControl",),
    ),
    (
        "engine.foundation.fund04.schemas",
        "engine.foundation.fund02.cjson",
        "CODEORG08",
        ("JsonNumber",),
    ),
    (
        "engine.semantics.sem00f.journey",
        "engine.foundation.fund02.producers",
        "CODEORG10A",
        ("BindingError", "fixture_python_json_ascii_sha256", "verify_fixture_identity"),
    ),
    (
        "engine.semantics.sem00f.journey",
        "engine.foundation.fund02.refs",
        "CODEORG10A",
        (
            "C201Ref",
            "C202ArtifactRef",
            "C202_PORT_NATIVE_KINDS",
            "PortNativeRef",
            "PortVersionRef",
            "RefError",
        ),
    ),
    (
        "engine.semantics.sem00f.registry",
        "engine.foundation.fund02.refs",
        "CODEORG10A",
        (
            "C201Ref",
            "C202ArtifactRef",
            "PortNativeRef",
            "VersionRef",
            "parse_port_logical_ref",
            "parse_producer_version_ref",
        ),
    ),
    (
        "engine.semantics.sem00f.source",
        "engine.foundation.fund02.cjson",
        "CODEORG10A",
        ("(module)", "CodecError", "Json", "JsonNumber", "parse"),
    ),
    (
        "engine.semantics.sem00f.source",
        "engine.foundation.fund02.refs",
        "CODEORG10A",
        ("C202_SCHEMA_ID",),
    ),
)
# Today's module whose target layer differs from its package's, classified by its package
# until the named ticket moves it (module-map.json gives the target).
PENDING_LAYER_MOVES: Mapping[str, str] = MappingProxyType(
    {"engine.foundation.fund03.isolation": "CODEORG04"}
)


@dataclass(frozen=True)
class TicketName:
    """Today's production path carrying a ticket ID; ``ticket`` renames it."""

    path: str
    ticket: str


KNOWN_TICKET_NAMES: tuple[TicketName, ...] = tuple(
    TicketName(*row)
    for row in (
        ("engine/foundation/fund02", "CODEORG03A"),
        ("engine/foundation/fund01_1", "CODEORG04"),
        ("engine/foundation/fund01_2", "CODEORG04"),
        ("engine/foundation/fund02_1", "CODEORG04"),
        ("engine/foundation/amend01", "CODEORG04"),
        ("engine/foundation/fund03", "CODEORG06"),
        ("engine/foundation/fund04", "CODEORG08"),
        ("engine/data/data00j0", "CODEORG09"),
        ("engine/data/data00f0", "CODEORG10A"),
        ("engine/semantics/sem00f", "CODEORG10A"),
        ("engine/data/data00f1", "CODEORG10B"),
        ("engine/admin/admin01a1", "CODEORG12A"),
    )
)

# Ticket-ID tokens (conventions rule 1): a ticket prefix of docs/tickets/00_MANIFEST.md directly
# followed by its number, in any case, with an optional separator. Design-contract IDs (C201,
# D201, E201, F1, J1, A3, ...) are not ticket prefixes.
TICKET_PREFIXES = (
    "admin", "amend", "cap", "codeorg", "data", "disc", "doc", "eval", "fund", "gate", "human",
    "live", "market", "native", "o207f", "ops", "proof", "pub", "read", "rec", "repair", "res",
    "runtime", "sec", "sem", "transfer",
)  # fmt: skip
TICKET_TOKEN = re.compile(
    r"(?<![a-z0-9])(?:(?:" + "|".join(TICKET_PREFIXES) + r")[-_.]?[a-z]?\d|gate[-_.]?accept)",
    re.IGNORECASE,
)

# --- the synthetic-fixture import exception (ADR-070 §1, ADR-071 §1) ---------------------------

# The only module a row may name, and the only names a row may ever allow.
SYNTHETIC_EXCEPTION_MODULE = "engine.synthetic.corpus"
SYNTHETIC_EXCEPTION_NAMES = frozenset(
    {
        "prepare_generation_inputs",
        "GenerationInputs",
        "GenerationInputsError",
        "resolve_historical_scope_vector",
        "HistoricalScopeUnavailable",
    }
)


# The decisions that define the exception; every row cites them.
EXCEPTION_ADRS = frozenset({"ADR-070", "ADR-071"})


@dataclass(frozen=True)
class SyntheticImportException:
    """The one production module allowed to import exactly ``names`` from ``module``."""

    importer: str
    module: str
    names: frozenset[str]
    adr: str


# Empty until DATA03B adds its fixed A3 adapter here and in module-map.json in one commit.
SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = ()

# --- the scan ---------------------------------------------------------------------------------


def python_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)


def module_name(relative: str) -> str:
    """``engine/a/b.py`` -> ``engine.a.b``; ``engine/a/__init__.py`` -> ``engine.a``."""
    parts = relative.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


@dataclass(frozen=True)
class Source:
    """One scanned file: its repository-relative path, module name and text."""

    path: str
    module: str
    text: str

    @property
    def is_package(self) -> bool:
        return self.path.endswith("/__init__.py")


def live_sources() -> dict[str, Source]:
    sources: dict[str, Source] = {}
    for root in (ENGINE, TEST_SUPPORT):
        for path in python_files(root):
            relative = path.relative_to(REPO_ROOT).as_posix()
            module = module_name(relative)
            sources[module] = Source(relative, module, path.read_text(encoding="utf-8"))
    return sources


@dataclass(frozen=True)
class Import:
    """``importer`` imports ``target`` (a module), taking ``names`` from it (``()`` for a plain
    ``import``, ``("*",)`` for a star import). For a module import bound to a simple name,
    ``attributes`` are the attributes the importer reads through that name."""

    importer: str
    target: str
    names: tuple[str, ...]
    line: int
    attributes: tuple[str, ...] = ()


# ``importlib.import_module("engine.x")`` and ``__import__("engine.x")`` count as imports, also
# under an alias (``from importlib import import_module as load``).
DYNAMIC_IMPORTERS = frozenset({"import_module", "__import__"})
# What a known departure pins for a module import (``import P.m`` or ``from P import m``).
MODULE_IMPORT = "(module)"


def resolve_relative(source: Source, level: int, module: str | None) -> str:
    package = source.module if source.is_package else source.module.rpartition(".")[0]
    parts = package.split(".")
    if level > 1:
        parts = parts[: len(parts) - (level - 1)]
    base = ".".join(parts)
    return f"{base}.{module}" if module else base


def dynamic_importers(tree: ast.Module) -> frozenset[str]:
    """The names that call the dynamic importers in this module, aliases included."""
    names = set(DYNAMIC_IMPORTERS)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("importlib", "builtins"):
            names.update(
                alias.asname
                for alias in node.names
                if alias.name in DYNAMIC_IMPORTERS and alias.asname
            )
    return frozenset(names)


def attribute_reads(tree: ast.Module) -> dict[str, set[str]]:
    """``name -> {attr}`` for every ``name.attr`` read in this module."""
    reads: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            reads.setdefault(node.value.id, set()).add(node.attr)
    return reads


@functools.cache
def parsed(text: str) -> tuple[ast.Module, frozenset[str], dict[str, set[str]]]:
    """One parse per distinct file text (the seeded controls rescan the live tree many times)."""
    tree = ast.parse(text)
    return tree, dynamic_importers(tree), attribute_reads(tree)


def imports(source: Source, modules: Mapping[str, Source]) -> Iterator[Import]:
    """Every import in ``source`` resolved to the module it loads. ``from P import n`` targets
    the submodule ``P.n`` when that is a scanned module, else ``P`` itself."""
    tree, dynamic, reads = parsed(source.text)

    def through(bound: str | None) -> tuple[str, ...]:
        return tuple(sorted(reads.get(bound, ()))) if bound else ()

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and (
                (isinstance(node.func, ast.Name) and node.func.id in dynamic)
                or (isinstance(node.func, ast.Attribute) and node.func.attr in DYNAMIC_IMPORTERS)
            )
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            yield Import(source.module, node.args[0].value, (), node.lineno)
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or (None if "." in alias.name else alias.name)
                yield Import(source.module, alias.name, (), node.lineno, through(bound))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                package = resolve_relative(source, node.level, node.module)
            else:
                package = node.module or ""
            direct: list[str] = []
            for alias in node.names:
                submodule = f"{package}.{alias.name}"
                if alias.name != "*" and submodule in modules:
                    bound = alias.asname or alias.name
                    yield Import(source.module, submodule, (), node.lineno, through(bound))
                else:
                    direct.append(alias.name)
            if direct:
                yield Import(source.module, package, tuple(direct), node.lineno)


def names_taken(found: Import) -> frozenset[str]:
    """What an import takes from its target: its names, or for a module import the module and
    the attributes read through it."""
    if found.names:
        return frozenset(found.names)
    return frozenset({MODULE_IMPORT, *found.attributes})


def layer_of(module: str, layers: Mapping[str, str] = LAYERS) -> str | None:
    """The layer of the longest matching prefix. A "root" container matches only itself, so a
    new package outside the table is unmapped (``None``), never silently "root"."""
    best = ""
    for prefix in layers:
        if (module == prefix or module.startswith(prefix + ".")) and len(prefix) > len(best):
            best = prefix
    layer = layers.get(best)
    if layer == "root" and module != best:
        return None
    return layer


def is_production(module: str) -> bool:
    """Every module under ``engine`` is production code, whatever its target layer."""
    return module == "engine" or module.startswith("engine.")


def declares_all(source: Source) -> bool:
    tree = ast.parse(source.text)
    return any(
        isinstance(node, ast.Assign | ast.AnnAssign)
        and any(
            isinstance(t, ast.Name) and t.id == "__all__"
            for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
        )
        for node in tree.body
    )


@dataclass(frozen=True)
class Tree:
    """The scanned files plus the declared tables, so seeded controls can vary each."""

    sources: Mapping[str, Source]
    layers: Mapping[str, str] = LAYERS
    known_edges: tuple[KnownEdge, ...] = KNOWN_EDGES
    known_internal: tuple[KnownEdge, ...] = KNOWN_INTERNAL_IMPORTS
    known_names: tuple[TicketName, ...] = KNOWN_TICKET_NAMES
    exceptions: tuple[SyntheticImportException, ...] = SYNTHETIC_IMPORT_EXCEPTIONS
    # every file under engine/ (Python or not), repository-relative, for the name rule
    paths: tuple[str, ...] = ()


SYNTHETIC_PACKAGE = "engine.synthetic"  # the target package; today's modules map by LAYERS


def is_synthetic(module: str, layers: Mapping[str, str]) -> bool:
    return (
        module == SYNTHETIC_PACKAGE
        or module.startswith(SYNTHETIC_PACKAGE + ".")
        or layer_of(module, layers) == "synthetic"
    )


def all_imports(tree: Tree) -> list[Import]:
    found: list[Import] = []
    for source in tree.sources.values():
        found.extend(imports(source, tree.sources))
    return found


def layer_violations(tree: Tree) -> list[str]:
    """Cross-layer imports ``ALLOWED`` does not permit (minus ``known_edges``), imports of
    ``tests`` from ``engine`` and unmapped modules; stale known edges too."""
    problems: list[str] = []
    for module in tree.sources:
        if layer_of(module, tree.layers) is None:
            problems.append(f"{module} has no layer in the layer table")
    seen: dict[tuple[str, str], set[str]] = {}
    known = {(e.importer, e.target) for e in tree.known_edges}
    for found in all_imports(tree):
        if found.importer.startswith("engine") and (
            found.target == "tests" or found.target.startswith("tests.")
        ):
            problems.append(f"{found.importer} imports {found.target}: engine never imports tests")
            continue
        if not (found.target == "engine" or found.target.startswith("engine.")):
            continue
        source, target = layer_of(found.importer, tree.layers), layer_of(found.target, tree.layers)
        if is_synthetic(found.target, tree.layers):
            target = "synthetic"
        if source is None or target is None or source == target:
            continue
        if target in ALLOWED[source]:
            continue
        pair = (found.importer, found.target)
        seen.setdefault(pair, set()).update(names_taken(found))
        if target == "synthetic" and source in PRODUCTION_LAYERS:
            continue  # reported by synthetic_import_violations unless known
        if pair not in known:
            problems.append(
                f"{found.importer} ({source}) imports {found.target} ({target}): "
                f"not an allowed dependency (line {found.line})"
            )
    for edge in tree.known_edges:
        if (edge.importer, edge.target) not in seen:
            problems.append(f"known edge {edge} no longer occurs: {edge.ticket} deletes it")
    problems += pinned_name_problems("edge", tree.known_edges, seen)
    return problems


def pinned_name_problems(
    kind: str, entries: tuple[KnownEdge, ...], seen: Mapping[tuple[str, str], set[str]]
) -> list[str]:
    """A known departure covers exactly the names it pins: a name its importer takes beyond
    them is a new violation, a pinned name no longer taken is stale (ADR-074)."""
    problems: list[str] = []
    for entry in entries:
        taken = seen.get((entry.importer, entry.target))
        if taken is None:
            continue  # reported as no longer occurring
        added, gone = sorted(taken - entry.names), sorted(entry.names - taken)
        if added:
            problems.append(
                f"{entry.importer} takes {added} from {entry.target} beyond the known {kind} "
                f"(pinned {sorted(entry.names)}): a new name is a new violation"
            )
        if gone:
            problems.append(
                f"known {kind} {entry.importer} -> {entry.target} no longer takes {gone}: "
                f"{entry.ticket} unpins them"
            )
    return problems


def owning_package(module: str, sources: Mapping[str, Source]) -> str | None:
    """The package whose internal module ``module`` is: its parent package, if scanned."""
    parent = module.rpartition(".")[0]
    return parent if parent in sources and sources[parent].is_package else None


def internal_import_violations(tree: Tree) -> list[str]:
    """Imports of a module inside a package that declares ``__all__`` from outside it."""
    problems: list[str] = []
    seen: dict[tuple[str, str], set[str]] = {}
    known = {(e.importer, e.target) for e in tree.known_internal}
    for found in all_imports(tree):
        if not is_production(found.importer):
            continue  # tests may import anything (ADR-069 §2)
        target = tree.sources.get(found.target)
        if target is None or target.is_package:
            continue
        package = owning_package(found.target, tree.sources)
        if package is None or not declares_all(tree.sources[package]):
            continue
        if found.importer == package or found.importer.startswith(package + "."):
            continue
        pair = (found.importer, found.target)
        seen.setdefault(pair, set()).update(names_taken(found))
        if pair not in known:
            problems.append(
                f"{found.importer} imports {found.target}, an internal module of {package} "
                f"(which declares __all__; import from {package})"
            )
    for edge in tree.known_internal:
        if (edge.importer, edge.target) not in seen:
            problems.append(f"known internal import {edge} no longer occurs: delete it")
    problems += pinned_name_problems("internal import", tree.known_internal, seen)
    return problems


def ticket_name_violations(tree: Tree) -> list[str]:
    """Production path segments (packages and modules) that carry a ticket-ID token."""
    named: set[str] = set()
    for path in sorted({s.path for s in tree.sources.values()} | set(tree.paths)):
        if not path.startswith("engine/"):
            continue
        parts = path.split("/")
        parts[-1] = parts[-1].split(".", 1)[0]
        for depth in range(1, len(parts) + 1):
            if TICKET_TOKEN.search(parts[depth - 1]):
                named.add("/".join(parts[:depth]))
    known = {n.path for n in tree.known_names}
    problems = [f"{path} carries a ticket ID in its name" for path in sorted(named - known)]
    problems += [
        f"known ticket name {name.path} no longer exists: {name.ticket} deletes it"
        for name in tree.known_names
        if name.path not in named
    ]
    return problems


def exception_table_problems(tree: Tree) -> list[str]:
    """The exception table fails closed: one importer at most, the pinned module and names only,
    an existing production importer and an ADR that exists."""
    problems: list[str] = []
    exceptions, sources = tree.exceptions, tree.sources
    if len(exceptions) > 1:
        problems.append(f"{len(exceptions)} synthetic import exceptions: at most one importer")
    for row in exceptions:
        if row.module != SYNTHETIC_EXCEPTION_MODULE:
            problems.append(f"{row.importer}: exception module {row.module} is not allowed")
        if not row.names:
            problems.append(f"{row.importer}: an exception row must name what it imports")
        extra = sorted(row.names - SYNTHETIC_EXCEPTION_NAMES)
        if extra:
            problems.append(f"{row.importer}: names {extra} are not allowed by ADR-071 §1")
        if row.importer not in sources or not sources[row.importer].path.startswith("engine/"):
            problems.append(f"{row.importer}: the importer is not an existing engine module")
        elif is_synthetic(row.importer, tree.layers):
            problems.append(f"{row.importer}: the importer is not a production module")
        else:
            taken = {
                name
                for found in imports(sources[row.importer], sources)
                if found.target == row.module
                for name in found.names
            }
            if taken != set(row.names):
                problems.append(
                    f"{row.importer}: the row allows {sorted(row.names)} but the module imports "
                    f"{sorted(taken)} from {row.module}: a row names exactly what it imports"
                )
        cited = set(re.findall(r"ADR-\d{3}", row.adr))
        if not cited >= EXCEPTION_ADRS or not all(
            any(ADR_DIRECTORY.glob(f"{adr}-*.md")) for adr in cited
        ):
            problems.append(f"{row.importer}: the row must cite ADR-070 and ADR-071 ({row.adr!r})")
    return problems


def synthetic_import_violations(tree: Tree) -> list[str]:
    """Production imports of the synthetic layer not covered by an exact exception row."""
    problems = exception_table_problems(tree)
    rows = {row.importer: row for row in tree.exceptions}
    # A known edge may cover a synthetic target only if it is one of the pinned re-exports.
    known = {
        (e.importer, e.target)
        for e in tree.known_edges
        if (e.importer, e.target) in SYNTHETIC_REEXPORT_EDGES
    }
    for edge in tree.known_edges:
        pair = (edge.importer, edge.target)
        if is_synthetic(edge.target, tree.layers) and pair not in SYNTHETIC_REEXPORT_EDGES:
            problems.append(
                f"known edge {edge} targets the synthetic realm: only an exception row may"
            )
    for found in all_imports(tree):
        if not is_production(found.importer) or is_synthetic(found.importer, tree.layers):
            continue
        if found.target in SYNTHETIC_REEXPORT_PACKAGES and not (
            found.importer == found.target or found.importer.startswith(found.target + ".")
        ):
            reached = reexport_reach(found)
            if reached:
                problems.append(
                    f"{found.importer} takes {reached} from {found.target} (line {found.line}): "
                    "re-exports of the synthetic case harness are synthetic imports (ADR-074)"
                )
            continue
        if not is_synthetic(found.target, tree.layers) or (found.importer, found.target) in known:
            continue
        row = rows.get(found.importer)
        if (
            row is not None
            and found.target == row.module
            and found.names
            and set(found.names) <= row.names
        ):
            continue
        what = ", ".join(found.names) if found.names else "the module"
        problems.append(
            f"{found.importer} imports {what} from synthetic {found.target} (line {found.line}): "
            "production never imports the synthetic-fixture realm (ADR-070 §1)"
        )
    return problems


def reexport_reach(found: Import) -> list[str]:
    """The synthetic re-exports an import of a re-exporting package may reach: the names it
    takes, everything for a star import, or a module import whose attribute reads are unknown."""
    if found.names:
        if "*" in found.names:
            return ["*"]
        return sorted(set(found.names) & SYNTHETIC_REEXPORTED_NAMES)
    if not found.attributes:
        return [MODULE_IMPORT]
    return sorted(set(found.attributes) & SYNTHETIC_REEXPORTED_NAMES)


def all_violations(tree: Tree) -> list[str]:
    return (
        layer_violations(tree)
        + internal_import_violations(tree)
        + ticket_name_violations(tree)
        + synthetic_import_violations(tree)
    )


# --- the live tree ----------------------------------------------------------------------------


def require_files(root: Path) -> list[Path]:
    files = python_files(root)
    assert files, f"no Python files under {root}: the scan would pass vacuously"
    return files


def engine_paths() -> tuple[str, ...]:
    """Every file under ``engine/`` (templates, SQL, JSON too), for the name rule."""
    return tuple(
        sorted(
            p.relative_to(REPO_ROOT).as_posix()
            for p in ENGINE.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )
    )


@functools.cache
def live_tree() -> Tree:
    require_files(ENGINE)
    return Tree(live_sources(), paths=engine_paths())


def test_the_scan_reads_every_engine_module_and_every_table_entry_matches_one() -> None:
    """The scan is recursive and non-empty, and every layer-table prefix still names code, so a
    moved package cannot leave a table entry that silently matches nothing."""
    sources = live_tree().sources
    assert {s.path for s in sources.values() if s.path.startswith("engine/")} == {
        p.relative_to(REPO_ROOT).as_posix() for p in python_files(ENGINE)
    }
    assert any(s.path.count("/") >= 3 for s in sources.values()), "the scan is not recursive"
    for prefix in LAYERS:
        assert any(m == prefix or m.startswith(prefix + ".") for m in sources), prefix
    for module in PENDING_LAYER_MOVES:
        assert module in sources, module


def test_engine_imports_follow_the_layer_rules() -> None:
    """Every cross-layer import is allowed by architecture.md, or a known edge with its ticket;
    no engine module imports ``tests`` (ADR-069 §2)."""
    assert layer_violations(live_tree()) == []


def test_no_production_module_imports_another_packages_internal_module() -> None:
    """Code outside a package that declares ``__all__`` imports from the package, not from its
    internal modules (conventions rule 10)."""
    assert internal_import_violations(live_tree()) == []


def test_no_production_path_or_module_name_carries_a_ticket_id() -> None:
    """Packages and modules are named by responsibility, never by ticket (conventions rule 1)."""
    assert ticket_name_violations(live_tree()) == []


def test_production_never_imports_the_synthetic_fixture_realm() -> None:
    """Only an exact exception row lets one production module import the five generation-input
    names; the table is empty (ADR-070 §1, ADR-071 §1)."""
    assert synthetic_import_violations(live_tree()) == []


def _module_map() -> dict[str, object]:
    data = json.loads(MODULE_MAP.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_the_exception_names_are_the_reviewed_five_from_the_corpus() -> None:
    """The names a row may ever allow are exactly ADR-071 §1's five from the corpus package, as
    recorded independently in module-map.json ``import_exceptions``."""
    assert SYNTHETIC_EXCEPTION_MODULE == "engine.synthetic.corpus"
    assert {
        "prepare_generation_inputs",
        "GenerationInputs",
        "GenerationInputsError",
        "resolve_historical_scope_vector",
        "HistoricalScopeUnavailable",
    } == SYNTHETIC_EXCEPTION_NAMES
    recorded = _module_map()["import_exceptions"]
    assert isinstance(recorded, list) and recorded
    for row in recorded:
        assert row["target"] == SYNTHETIC_EXCEPTION_MODULE
        assert set(row["names"]) == SYNTHETIC_EXCEPTION_NAMES


DOTTED_MODULE = re.compile(r"engine(?:\.[a-z_][a-z0-9_]*)+")


def test_the_exception_table_equals_the_module_map_rows_that_record_an_importer() -> None:
    """DATA03B records its adapter in both places in one commit; until then neither names a
    dotted importer, and the table is empty."""
    recorded = {
        (row["importer"], row["target"], frozenset(row["names"]), row["adr"])
        for row in _module_map()["import_exceptions"]  # type: ignore[attr-defined]
        if DOTTED_MODULE.fullmatch(row["importer"])
    }
    assert {(r.importer, r.module, r.names, r.adr) for r in SYNTHETIC_IMPORT_EXCEPTIONS} == recorded
    assert exception_table_problems(live_tree()) == []


def test_the_layer_table_agrees_with_the_reviewed_module_map() -> None:
    """Each mapped module's layer here is the layer of its target in module-map.json (or of its
    current package while a pending move says so), so the table cannot drift from the plan."""
    plan = _module_map()
    target_layers = plan["layers"]
    assert isinstance(target_layers, dict)
    sources = live_tree().sources
    checked = 0
    for row in plan["rows"]:  # type: ignore[attr-defined]
        if row["kind"] != "module" or not row["new"]:
            continue
        expected = layer_of(row["new"], target_layers)
        if row["old"] in sources and row["old"] not in PENDING_LAYER_MOVES:
            assert layer_of(row["old"]) == expected, row
            checked += 1
        elif row["old"] not in sources and row["new"] in sources:
            assert layer_of(row["new"]) == expected, row
            checked += 1
    assert checked, "no module row was compared"
    for module, ticket in PENDING_LAYER_MOVES.items():
        row = next(r for r in plan["rows"] if r["kind"] == "module" and r["old"] == module)  # type: ignore[attr-defined]
        assert row["ticket"] == ticket and layer_of(module) != layer_of(row["new"], target_layers)


MANIFEST = REPO_ROOT / "docs/tickets/00_MANIFEST.md"
DESIGN_CONTRACT_IDS = (
    "C201", "C202", "D201", "D202", "D203", "E201", "F1", "F2", "F3", "F6", "J1", "G2", "G3",
    "A3", "O207", "O208",
)  # fmt: skip


def test_the_ticket_token_matches_every_manifest_ticket_and_no_design_contract_id() -> None:
    """Every ticket ID in the manifest chain is caught, and design-contract IDs, which may name
    contracts in code, are not (conventions rules 1-2)."""
    tickets = set(re.findall(r"`\d+[a-z]?_([A-Za-z0-9.-]+?)__", MANIFEST.read_text("utf-8")))
    assert len(tickets) > 50, "the manifest chain was not read"
    missed = sorted(t for t in tickets if not TICKET_TOKEN.search(t))
    assert missed == []
    assert [c for c in DESIGN_CONTRACT_IDS if TICKET_TOKEN.search(c)] == []


def test_every_known_entry_names_a_corrective_ticket() -> None:
    """Each tolerated exception is owned: it names the corrective ticket that removes it."""
    tickets = _module_map()["tickets"]
    assert isinstance(tickets, dict)
    for edge in (*KNOWN_EDGES, *KNOWN_INTERNAL_IMPORTS):
        assert edge.ticket in tickets, edge
    for name in KNOWN_TICKET_NAMES:
        assert name.ticket in tickets, name
    for ticket in PENDING_LAYER_MOVES.values():
        assert ticket in tickets


# --- seeded controls: each rule must report its seeded violation ------------------------------


def seeded(*files: tuple[str, str], **tables: object) -> Tree:
    """The live tree plus seeded files (repository path, text) and replaced tables."""
    sources = dict(live_tree().sources)
    for path, text in files:
        sources[module_name(path)] = Source(path, module_name(path), text)
    return dataclasses.replace(live_tree(), sources=sources, **tables)  # type: ignore[arg-type]


ADAPTER = "engine/foundation/fund04/generation_adapter.py"
APPLY = "engine/foundation/fund01_1/apply.py"  # production code mapped to the test-support layer
ALLOWED_ROW = SyntheticImportException(
    importer=module_name(ADAPTER),
    module=SYNTHETIC_EXCEPTION_MODULE,
    names=frozenset({"prepare_generation_inputs", "GenerationInputs"}),
    adr="ADR-070, ADR-071",
)
ADAPTER_SOURCE = "from engine.synthetic.corpus import GenerationInputs, prepare_generation_inputs\n"
ISOLATION = "engine/foundation/fund03/isolation.py"
URLS = "engine/admin/admin01a1/urls.py"
ACCOUNTS = "engine/admin/admin01a1/accounts.py"
WORKBENCH_SEED = "engine/admin/admin01a1/seeded.py"


def plus(path: str, text: str) -> tuple[str, str]:
    """The live file at ``path`` with ``text`` appended (a new import behind an existing one)."""
    return path, live_tree().sources[module_name(path)].text + text


def with_pinned(edges: tuple[KnownEdge, ...], importer: str, extra: str) -> tuple[KnownEdge, ...]:
    """``edges`` with one more pinned name on ``importer``'s first entry."""
    first = next(e for e in edges if e.importer == importer)
    return tuple(
        dataclasses.replace(e, names=e.names | {extra}) if e is first else e for e in edges
    )


@pytest.mark.parametrize(
    ("check", "tree", "expected"),
    [
        pytest.param(
            layer_violations,
            lambda: seeded((ADAPTER, "from engine.foundation.fund02_1 import install\n")),
            "not an allowed dependency",
            id="forbidden-import-use-policy-to-database",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(("engine/foundation/fund02/seeded.py", "import tests.support.paths\n")),
            "engine never imports tests",
            id="engine-imports-tests",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                ("engine/newpackage/__init__.py", "from . import sibling\n"),
                ("engine/newpackage/sibling.py", "from engine.foundation import fund02\n"),
            ),
            "has no layer in the layer table",
            id="unmapped-package-is-reported",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                known_edges=(
                    *KNOWN_EDGES,
                    KnownEdge("engine.x", "engine.y", "CODEORG04", frozenset()),
                )
            ),
            "no longer occurs",
            id="stale-known-edge",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded((ADAPTER, 'importlib.import_module("engine.foundation.fund02_1")\n')),
            "not an allowed dependency",
            id="dynamic-import-is-an-import",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                (
                    ADAPTER,
                    "from importlib import import_module as load\n"
                    'load("engine.foundation.fund02_1")\n',
                )
            ),
            "not an allowed dependency",
            id="aliased-dynamic-import-is-an-import",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(plus(ISOLATION, "from engine.foundation.fund02_1 import install\n")),
            "takes ['install'] from engine.foundation.fund02_1 beyond the known edge",
            id="new-name-behind-a-known-edge",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                known_edges=with_pinned(KNOWN_EDGES, "engine.foundation.fund03.isolation", "gone")
            ),
            "no longer takes ['gone']",
            id="stale-pinned-name-on-a-known-edge",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(plus(URLS, "from engine.foundation.fund03.identity import Delivery\n")),
            "takes ['Delivery'] from engine.foundation.fund03.identity beyond the known internal",
            id="new-name-behind-a-known-internal-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(plus(ACCOUNTS, "LIMIT = passwords.hash_password\n")),
            "takes ['hash_password'] from engine.foundation.fund03.passwords beyond the known",
            id="new-attribute-behind-a-known-module-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(
                known_internal=(
                    *KNOWN_INTERNAL_IMPORTS,
                    KnownEdge("engine.x", "engine.y", "CODEORG04", frozenset()),
                )
            ),
            "known internal import",
            id="stale-known-internal-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(
                known_internal=with_pinned(
                    KNOWN_INTERNAL_IMPORTS, "engine.admin.admin01a1.urls", "gone"
                )
            ),
            "no longer takes ['gone']",
            id="stale-pinned-name-on-a-known-internal-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((APPLY, "from engine.foundation.fund03.identity import Delivery\n")),
            "an internal module of engine.foundation.fund03",
            id="internal-import-from-an-engine-module-mapped-to-test-support",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.foundation.fund03.identity import Delivery\n")),
            "an internal module of engine.foundation.fund03",
            id="internal-module-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.foundation.fund03 import identity\n")),
            "an internal module of engine.foundation.fund03",
            id="internal-module-import-from-package",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(("engine/foundation/fund04/ops01_gate.py", "")),
            "engine/foundation/fund04/ops01_gate carries a ticket ID",
            id="ticket-id-module-name",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(("engine/proof02/__init__.py", "")),
            "engine/proof02 carries a ticket ID",
            id="ticket-id-package-name",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(paths=("engine/foundation/fund04/ops01.sql",)),
            "engine/foundation/fund04/ops01 carries a ticket ID",
            id="ticket-id-resource-name",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(paths=("engine/x/ops01/template.html",)),
            "engine/x/ops01 carries a ticket ID",
            id="ticket-id-directory-without-python",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(
                known_names=(*KNOWN_TICKET_NAMES, TicketName("engine/gone01", "CODEORG04"))
            ),
            "no longer exists",
            id="stale-known-ticket-name",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((ADAPTER, "from engine.synthetic.corpus import build_corpus\n")),
            "production never imports the synthetic-fixture realm",
            id="production-imports-engine-synthetic",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((WORKBENCH_SEED, "from engine.data.data00f0 import run_c202_adapter\n")),
            "re-exports of the synthetic case harness are synthetic imports",
            id="workbench-takes-the-case-harness-from-the-schema-package",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(plus(ACCOUNTS, "from engine.data.data00f0 import C202_ASSIGNMENTS\n")),
            "takes ['C202_ASSIGNMENTS'] from engine.data.data00f0",
            id="re-exported-name-beside-allowed-schema-names",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (
                    WORKBENCH_SEED,
                    "from engine.data import data00f0\nRUN = data00f0.run_c202_adapter\n",
                )
            ),
            "takes ['run_c202_adapter'] from engine.data.data00f0",
            id="re-exported-name-read-through-a-module-import",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((WORKBENCH_SEED, "from engine.data.data00f0 import *\n")),
            "takes ['*'] from engine.data.data00f0",
            id="star-import-of-the-schema-package",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((ADAPTER, 'importlib.import_module("engine.synthetic.corpus")\n')),
            "production never imports the synthetic-fixture realm",
            id="dynamic-import-of-engine-synthetic",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((APPLY, "from engine.semantics.sem00f import load_fixture\n")),
            "production never imports the synthetic-fixture realm",
            id="synthetic-import-from-an-engine-module-mapped-to-test-support",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, "from engine.synthetic.corpus import build_corpus\n"),
                known_edges=(
                    *KNOWN_EDGES,
                    KnownEdge(
                        module_name(ADAPTER),
                        "engine.synthetic.corpus",
                        "CODEORG10A",
                        frozenset({"build_corpus"}),
                    ),
                ),
            ),
            "targets the synthetic realm",
            id="known-edge-cannot-cover-a-synthetic-import",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((ADAPTER, "from engine.semantics.sem00f import load_fixture\n")),
            "production never imports the synthetic-fixture realm",
            id="production-imports-todays-synthetic-module",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, "import engine.synthetic.corpus\n"), exceptions=(ALLOWED_ROW,)
            ),
            "production never imports the synthetic-fixture realm",
            id="exception-row-does-not-cover-a-module-import",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, "from engine.synthetic.corpus import GenerationInputsError\n"),
                exceptions=(ALLOWED_ROW,),
            ),
            "production never imports the synthetic-fixture realm",
            id="exception-row-does-not-cover-an-unlisted-name",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                ("engine/admin/admin01a1/second.py", ADAPTER_SOURCE),
                exceptions=(
                    ALLOWED_ROW,
                    dataclasses.replace(ALLOWED_ROW, importer="engine.admin.admin01a1.second"),
                ),
            ),
            "at most one importer",
            id="second-importer-in-the-exception-table",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                ("engine/admin/admin01a1/second.py", ADAPTER_SOURCE),
                exceptions=(ALLOWED_ROW,),
            ),
            "engine.admin.admin01a1.second imports",
            id="second-unlisted-importer",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                exceptions=(
                    dataclasses.replace(ALLOWED_ROW, names=ALLOWED_ROW.names | {"build_corpus"}),
                ),
            ),
            "names ['build_corpus'] are not allowed",
            id="exception-row-naming-a-sixth-name",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, "from engine.synthetic.review_journey import load_journey\n"),
                exceptions=(
                    dataclasses.replace(ALLOWED_ROW, module="engine.synthetic.review_journey"),
                ),
            ),
            "is not allowed",
            id="exception-row-naming-another-module",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                exceptions=(dataclasses.replace(ALLOWED_ROW, adr="none"),),
            ),
            "must cite ADR-070 and ADR-071",
            id="exception-row-without-an-adr",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                exceptions=(dataclasses.replace(ALLOWED_ROW, adr="ADR-001"),),
            ),
            "must cite ADR-070 and ADR-071",
            id="exception-row-citing-another-adr",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, "import json\n"),
                exceptions=(dataclasses.replace(ALLOWED_ROW, names=SYNTHETIC_EXCEPTION_NAMES),),
            ),
            "a row names exactly what it imports",
            id="unused-exception-row",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                ("engine/synthetic/inside.py", ADAPTER_SOURCE),
                exceptions=(dataclasses.replace(ALLOWED_ROW, importer="engine.synthetic.inside"),),
            ),
            "not a production module",
            id="exception-row-for-an-importer-inside-engine-synthetic",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(exceptions=(ALLOWED_ROW,)),
            "not an existing engine module",
            id="exception-row-for-a-missing-importer",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                ("engine/semantics/sem00f/inside.py", ADAPTER_SOURCE),
                exceptions=(
                    dataclasses.replace(ALLOWED_ROW, importer="engine.semantics.sem00f.inside"),
                ),
            ),
            "not a production module",
            id="exception-row-for-a-synthetic-importer",
        ),
    ],
)
def test_each_rule_reports_its_seeded_violation(
    check: Callable[[Tree], list[str]], tree: Callable[[], Tree], expected: str
) -> None:
    """Removal-sensitive controls (conventions rule 25): a rule that stops reporting its seeded
    violation fails here."""
    problems = check(tree())
    assert any(expected in p for p in problems), problems


def test_an_exact_exception_row_admits_exactly_its_importer_and_names() -> None:
    """The positive control: the one exact row lets its importer take its listed names."""
    tree = seeded((ADAPTER, ADAPTER_SOURCE), exceptions=(ALLOWED_ROW,))
    assert synthetic_import_violations(tree) == []
    assert layer_violations(tree) == []


def test_the_scan_refuses_an_empty_tree(tmp_path: Path) -> None:
    """A moved directory that leaves the scan with zero files fails instead of passing."""
    empty = tmp_path / "engine"
    empty.mkdir()
    assert python_files(empty) == []
    with pytest.raises(AssertionError, match="no Python files"):
        require_files(empty)


def _removed_edge_pairs() -> set[tuple[str, str]]:
    return {
        (module_name(edge["source"]), edge["target"])
        for edge in _module_map()["removed_edges"]  # type: ignore[attr-defined]
    }


def test_the_synthetic_reexported_names_are_what_the_pinned_reexports_take() -> None:
    """The re-exported names barred outside the package are exactly the names its pinned
    re-export edges take, so a new re-export cannot slip past the synthetic bar."""
    taken = {
        name
        for edge in KNOWN_EDGES
        if (edge.importer, edge.target) in SYNTHETIC_REEXPORT_EDGES
        for name in edge.names
    }
    assert taken - {MODULE_IMPORT} == SYNTHETIC_REEXPORTED_NAMES


def test_an_allowed_schema_import_beside_the_reexports_is_not_synthetic() -> None:
    """Negative control: the workbench's validator imports from the schema package stay allowed."""
    tree = seeded((WORKBENCH_SEED, "from engine.data.data00f0 import InstanceError\n"))
    assert synthetic_import_violations(tree) == []


def test_the_allowed_layers_equal_the_reviewed_module_map() -> None:
    """``ALLOWED`` is module-map.json ``allowed`` exactly, so the live rules cannot drift from
    the reviewed plan."""
    recorded = _module_map()["allowed"]
    assert isinstance(recorded, dict)
    assert {layer: frozenset(deps) for layer, deps in recorded.items()} == dict(ALLOWED)


def test_synthetic_reexport_edges_are_the_reviewed_removed_edges() -> None:
    """The only known edges allowed to reach the synthetic layer are module-map ``removed_edges``,
    and every removed edge of the plan is a listed known edge."""
    known = {(e.importer, e.target) for e in KNOWN_EDGES}
    assert _removed_edge_pairs() >= SYNTHETIC_REEXPORT_EDGES
    assert known >= _removed_edge_pairs()
