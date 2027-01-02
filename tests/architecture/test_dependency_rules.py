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
  (conventions rule 10), unless listed in ``KNOWN_INTERNAL_IMPORTS`` with its ticket, or the
  module is one of the package's public framework modules (``PUBLIC_FRAMEWORK_MODULES``): a module
  that imports Django and that its package root never imports, named by its own path (ADR-094),
  which only its listed workbench importers may import, and only for its own ``__all__`` names
  (ADR-095);
* a ticket-ID token in a production path or module name (conventions rule 1), unless it is one of
  today's names in ``KNOWN_TICKET_NAMES``, which each move ticket deletes;
* a production import of the synthetic-fixture layer (``engine.synthetic`` and today's modules the
  layer table maps to it), unless its exact importer and exact names are a row of
  ``SYNTHETIC_IMPORT_EXCEPTIONS`` citing an ADR; no known edge may cover one. That table has the
  one row of the fixed generation (ADR-327) and fails closed:
  a row may name only ``SYNTHETIC_EXCEPTION_MODULE`` and only ``SYNTHETIC_EXCEPTION_NAMES``, at most
  one importer may exist, and the table must equal the ``import_exceptions`` rows of
  ``docs/engineering/review/module-map.json`` that record a dotted importer (ADR-070 §1, ADR-071
  §1).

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
import importlib
import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import pytest

from tests.support.paths import REPO_ROOT
from tests.support.ticket_ids import TICKET_TOKEN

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
        # codec
        "engine.codec": "codec",
        # database (CODEORG04)
        "engine.database": "database",
        # control and security (CODEORG06)
        "engine.control": "control",
        "engine.security": "security",
        # use_policy (CODEORG08)
        "engine.use_policy": "use_policy",
        # checkout locator and schemas (CODEORG09)
        "engine.checkout": "checkout",
        "engine.schemas": "schemas",
        # synthetic (CODEORG10A: review journey, contract cases; CODEORG10B: corpus)
        "engine.synthetic": "synthetic",
        # workbench (CODEORG12A)
        "engine.workbench": "workbench",
        # durable execution and root budgets (ADR-106)
        "engine.execution": "execution",
        # the current-control controller (ADR-110)
        "engine.current_control": "current_control",
        # the ontology and type registry (ADR-122)
        "engine.ontology": "ontology",
        # the one job scheduler over the execution kernel (ADR-125)
        "engine.scheduling": "scheduling",
        # the F6 provenance, retention and propagation authority (ADR-130)
        "engine.provenance": "provenance",
        # the source catalog: catalog identities, frozen source groups (ADR-137)
        "engine.source_catalog": "source_catalog",
        # the shared review-decision targets and book (ADR-138)
        "engine.review_decisions": "review_decisions",
        # candidate triage and exact per-use admission (ADR-140)
        "engine.admission": "admission",
        # finite discovery campaigns, their frontier and metadata freshness (ADR-142)
        "engine.discovery": "discovery",
        # the fetch egress guard (ADR-147)
        "engine.egress": "egress",
        # format admission, strict parsing, archive bounds and the parser sandbox (ADR-147)
        "engine.parser_sandbox": "parser_sandbox",
        # versioned native contracts and connector capability qualification (ADR-150)
        "engine.native_contracts": "native_contracts",
        # refresh schedules, acquisition runs and exact checkpoints (ADR-152)
        "engine.acquisition": "acquisition",
        # document extraction and evidence locator resolution (ADR-158)
        "engine.extraction": "extraction",
        # the single canonical transaction, effect and frontier kernel (ADR-162)
        "engine.canonical_commits": "canonical_commits",
        # native handle registration and explicit legacy attachment (ADR-166)
        "engine.native_handles": "native_handles",
        # native acceptance and the V2 batch handoff (ADR-170)
        "engine.native_acceptance": "native_acceptance",
        # semantic packet intake, selective receipts, evidence views and needs (ADR-175)
        "engine.semantic_intake": "semantic_intake",
        # source meaning profiles and domain knowledge packages (ADR-178)
        "engine.semantic_knowledge": "semantic_knowledge",
        # task policies, model programs, prompts and model observations (ADR-182)
        "engine.task_configuration": "task_configuration",
        # typed semantic rules, transforms and pinned operator registries (ADR-185)
        "engine.semantic_rules": "semantic_rules",
        # mapping, joinability and ontology-extension proposals and their review (ADR-188)
        "engine.semantic_proposals": "semantic_proposals",
        # the content subtype: the streamed content union validator and inspection (ADR-191)
        "engine.canonical_content": "canonical_content",
        # the pure typed operator and interpreted-program runtime (ADR-195)
        "engine.interpreter": "interpreter",
        # the closed IR compiler and IR registry: emission rules, manifests, programs (ADR-203)
        "engine.semantic_programs": "semantic_programs",
        # runtime qualification, bounded repair and release control (ADR-220)
        "engine.release": "release",
        # evaluation frames, splits, rubrics, metric policies and labels (ADR-225)
        "engine.evaluation_design": "evaluation_design",
        # the NYC first-workload profile plans, registry rows and type modules (ADR-234)
        "engine.workload_profiles": "workload_profiles",
        # bounded semantic task execution and trusted draft production (ADR-242)
        "engine.semantic_tasks": "semantic_tasks",
        # evaluation charters, runs and trusted study readouts (ADR-246)
        "engine.evaluation_runs": "evaluation_runs",
        # all-in accounting, scenario branches and lifecycle/reuse decisions (ADR-250)
        "engine.economics": "economics",
        # same-frame method comparisons, promotion proposals and bounded investigations (ADR-259)
        "engine.method_comparison": "method_comparison",
        # the one current semantic eligibility check and the assertion handler (ADR-265)
        "engine.semantic_eligibility": "semantic_eligibility",
        # the one native normalization and semantic execution kernel (ADR-270)
        "engine.normalization": "normalization",
        # the one act that accepts semantic proposals, and their exact envelopes (ADR-285)
        "engine.semantic_acceptance": "semantic_acceptance",
        # what accepted assertions say together, and later support for them (ADR-288)
        "engine.reconciliation": "reconciliation",
        # what rests on what, what a change reaches and what must be held (ADR-294)
        "engine.causal_lineage": "causal_lineage",
        # what may be told of accepted content, and its exact stored bodies (ADR-308)
        "engine.content_inspection": "content_inspection",
        # the durable record of a repair, and what no release may tell of meanwhile (ADR-301)
        "engine.repair_runs": "repair_runs",
        # associating two records under an approved join contract, and applying it (ADR-311)
        "engine.relation_planning": "relation_planning",
        # what the indexes hold, and the components of one generation (ADR-318)
        "engine.canonical_projections": "canonical_projections",
        # publishing a generation, and what may be told of what was published (ADR-323)
        "engine.generation_releases": "generation_releases",
        # accepted records in sealed files with exact indexes (ADR-332)
        "engine.canonical_segments": "canonical_segments",
        # which pairs of entities are worth judging, and what was not searched (ADR-343)
        "engine.resolution_candidates": "resolution_candidates",
        # importable test support (ADR-069 §2: tests may import every engine package)
        "tests.support": "test_support",
    }
)
PRODUCTION_LAYERS = frozenset(
    {"root", "codec", "control", "checkout", "database", "security", "use_policy", "schemas",
     "synthetic", "workbench", "execution", "current_control", "ontology", "scheduling",
     "provenance", "source_catalog", "review_decisions", "admission", "discovery", "egress",
     "parser_sandbox", "native_contracts", "acquisition", "extraction", "canonical_commits",
     "native_handles", "native_acceptance", "semantic_intake", "semantic_knowledge",
     "task_configuration", "semantic_rules", "semantic_proposals", "canonical_content",
     "interpreter", "semantic_programs", "release", "evaluation_design", "workload_profiles",
     "semantic_tasks", "evaluation_runs", "economics", "method_comparison",
     "semantic_eligibility", "normalization", "semantic_acceptance", "reconciliation",
     "causal_lineage", "content_inspection", "repair_runs", "relation_planning",
     "canonical_projections", "generation_releases", "canonical_segments",
     "resolution_candidates"}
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
        "synthetic": frozenset(
            {
                "native_handles",
                "canonical_commits",
                "semantic_intake",
                "semantic_rules",
                "semantic_knowledge",
                "semantic_proposals",
                "semantic_programs",
                "task_configuration",
                "ontology",
                "schemas",
                "codec",
                "checkout",
            }
        ),
        "workbench": frozenset(
            {
                "security",
                "schemas",
                "control",
                "codec",
                "checkout",
                "current_control",
                "ontology",
                "execution",
                "provenance",
                "source_catalog",
                "review_decisions",
                "admission",
                "discovery",
                "native_contracts",
                "acquisition",
                "extraction",
                "canonical_commits",
                "native_handles",
                "native_acceptance",
                "semantic_intake",
                "semantic_knowledge",
                "task_configuration",
                "semantic_rules",
                "semantic_proposals",
                "semantic_programs",
                "release",
                "evaluation_design",
                "semantic_tasks",
                "evaluation_runs",
                "economics",
                "method_comparison",
                "normalization",
                "reconciliation",
                "causal_lineage",
                "content_inspection",
                "relation_planning",
                "canonical_projections",
                "generation_releases",
                "resolution_candidates",
                "repair_runs",
            }
        ),
        "execution": frozenset({"control", "codec"}),
        "current_control": frozenset({"execution", "control", "codec"}),
        "ontology": frozenset({"codec"}),
        "scheduling": frozenset({"execution", "control"}),
        "provenance": frozenset({"use_policy", "control"}),
        "source_catalog": frozenset({"codec"}),
        "review_decisions": frozenset({"schemas", "codec"}),
        "admission": frozenset({"source_catalog", "use_policy", "control", "codec"}),
        "discovery": frozenset(
            {"admission", "source_catalog", "use_policy", "execution", "control", "codec"}
        ),
        "egress": frozenset({"security", "codec"}),
        "parser_sandbox": frozenset({"security", "codec"}),
        "native_contracts": frozenset(
            {"admission", "source_catalog", "use_policy", "egress", "codec"}
        ),
        "acquisition": frozenset(
            {
                "native_contracts",
                "admission",
                "use_policy",
                "egress",
                "execution",
                "control",
                "security",
                "codec",
            }
        ),
        "extraction": frozenset(
            {"acquisition", "admission", "use_policy", "parser_sandbox", "security", "codec"}
        ),
        "canonical_commits": frozenset({"execution", "schemas", "control", "codec"}),
        "native_handles": frozenset({"canonical_commits", "schemas", "codec"}),
        "canonical_content": frozenset({"canonical_commits", "execution", "schemas", "codec"}),
        "native_acceptance": frozenset(
            {
                "acquisition",
                "native_contracts",
                "extraction",
                "use_policy",
                "execution",
                "control",
                "schemas",
                "codec",
            }
        ),
        "semantic_intake": frozenset({"admission", "use_policy", "schemas", "codec"}),
        "semantic_knowledge": frozenset(
            {
                "semantic_intake",
                "review_decisions",
                "ontology",
                "admission",
                "use_policy",
                "schemas",
                "codec",
            }
        ),
        "task_configuration": frozenset(
            {"semantic_knowledge", "admission", "use_policy", "execution", "schemas", "codec"}
        ),
        "semantic_rules": frozenset({"schemas", "codec"}),
        "semantic_proposals": frozenset(
            {
                "semantic_knowledge",
                "semantic_rules",
                "review_decisions",
                "ontology",
                "schemas",
                "codec",
            }
        ),
        "interpreter": frozenset({"semantic_rules", "schemas", "codec"}),
        "semantic_programs": frozenset(
            {
                "semantic_proposals",
                "interpreter",
                "semantic_rules",
                "task_configuration",
                "schemas",
                "codec",
            }
        ),
        "release": frozenset({"control", "codec"}),
        "evaluation_design": frozenset({"codec"}),
        "workload_profiles": frozenset({"ontology", "schemas", "codec", "checkout"}),
        "semantic_tasks": frozenset(
            {"semantic_intake", "task_configuration", "execution", "control", "schemas", "codec"}
        ),
        "evaluation_runs": frozenset({"evaluation_design", "execution", "control", "codec"}),
        "economics": frozenset({"codec"}),
        "method_comparison": frozenset({"evaluation_runs", "evaluation_design", "economics"}),
        "semantic_eligibility": frozenset(
            {
                "semantic_programs",
                "semantic_proposals",
                "semantic_knowledge",
                "semantic_rules",
                "task_configuration",
                "evaluation_runs",
                "evaluation_design",
                "canonical_content",
                "canonical_commits",
                "control",
                "codec",
            }
        ),
        "normalization": frozenset(
            {
                "semantic_eligibility",
                "semantic_programs",
                "semantic_proposals",
                "semantic_rules",
                "interpreter",
                "native_acceptance",
                "native_handles",
                "canonical_commits",
                "evaluation_design",
                "execution",
                "schemas",
                "codec",
            }
        ),
        "semantic_acceptance": frozenset(
            {
                "semantic_eligibility",
                "semantic_rules",
                "evaluation_design",
                "normalization",
                "native_acceptance",
                "native_handles",
                "ontology",
                "admission",
                "canonical_content",
                "canonical_commits",
                "use_policy",
                "control",
                "schemas",
                "codec",
            }
        ),
        "reconciliation": frozenset(
            {
                "semantic_acceptance",
                "semantic_eligibility",
                "semantic_rules",
                "interpreter",
                "evaluation_design",
                "normalization",
                "native_acceptance",
                "native_handles",
                "canonical_content",
                "canonical_commits",
                "schemas",
                "codec",
            }
        ),
        "causal_lineage": frozenset(
            {
                "reconciliation",
                "semantic_acceptance",
                "semantic_eligibility",
                "normalization",
                "provenance",
                "canonical_commits",
                "use_policy",
                "schemas",
                "codec",
            }
        ),
        "content_inspection": frozenset(
            {
                "semantic_acceptance",
                "normalization",
                "semantic_eligibility",
                "canonical_content",
                "canonical_commits",
                "schemas",
                "codec",
            }
        ),
        "repair_runs": frozenset(
            {
                "causal_lineage",
                "provenance",
                "canonical_commits",
                "execution",
                "control",
                "use_policy",
                "schemas",
                "codec",
            }
        ),
        "relation_planning": frozenset(
            {
                "semantic_acceptance",
                "semantic_eligibility",
                "semantic_proposals",
                "semantic_rules",
                "interpreter",
                "ontology",
                "normalization",
                "canonical_content",
                "canonical_commits",
                "schemas",
                "codec",
            }
        ),
        "canonical_projections": frozenset(
            {
                "causal_lineage",
                "semantic_acceptance",
                "canonical_commits",
                "execution",
                "control",
                "schemas",
                "codec",
            }
        ),
        "generation_releases": frozenset(
            {
                "canonical_projections",
                "causal_lineage",
                "native_acceptance",
                "canonical_commits",
                "execution",
                "control",
                "schemas",
                "codec",
            }
        ),
        "canonical_segments": frozenset(
            {
                "canonical_content",
                "canonical_projections",
                "causal_lineage",
                "semantic_acceptance",
                "canonical_commits",
                "execution",
                "control",
                "schemas",
                "codec",
            }
        ),
        "resolution_candidates": frozenset(
            {
                "canonical_projections",
                "semantic_acceptance",
                "normalization",
                "semantic_eligibility",
                "canonical_commits",
                "execution",
                "control",
                "schemas",
                "codec",
            }
        ),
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
# removes it (module-map.json ``removed_edges`` and architecture.md "Forbidden examples"). None is
# left: CODEORG10A removed the schema package's re-exports of the case harness, the last ones.
KNOWN_EDGES: tuple[KnownEdge, ...] = known()
# Production imports of another package's internal module (that package declares ``__all__``).
# Each names the later of the importer's and the target's move tickets; an earlier move renames
# the entry, the named ticket deletes it by importing from the package (ADR-073). None is left:
# CODEORG12A's two workbench imports name public framework modules (below, ADR-094).
KNOWN_INTERNAL_IMPORTS: tuple[KnownEdge, ...] = known()


@dataclass(frozen=True)
class FrameworkModule:
    """A public framework module: why it is public and the exact modules that may import it."""

    reason: str
    # the exact production importers outside the package, each in ``FRAMEWORK_IMPORTER_LAYER``
    importers: frozenset[str]


# Public framework modules: modules of a package that declares ``__all__`` which load Django, so
# the package root (Django-free, ADR-070 §3) never imports them. They are public by their own
# path (architecture.md, "Package responsibilities") to exactly the listed importers, and only
# for the names of their own ``__all__`` (ADR-095). ``public_framework_module_problems`` keeps the
# table honest: each entry is a scanned module with a literal ``__all__`` that imports Django and
# that its package root never imports; each listed importer is a workbench module importing it
# (ADR-094, ADR-095).
PUBLIC_FRAMEWORK_MODULES: Mapping[str, FrameworkModule] = MappingProxyType(
    {
        # MIDDLEWARE names BrowserSecurityMiddleware by this path; settings take its exact
        # DJANGO_SECURITY_SETTINGS (conventions rule 12).
        "engine.security.middleware": FrameworkModule(
            "the Django adapter and the exact security settings",
            frozenset({"engine.workbench.settings"}),
        ),
        # The password policy over Django's hashers, with its length bounds.
        "engine.security.passwords": FrameworkModule(
            "the password policy over Django's maintained hashers",
            frozenset({"engine.workbench.account_forms"}),
        ),
    }
)
# The one layer that loads Django (architecture.md, "No Django below the workbench"): only its
# modules may be listed importers of a public framework module.
FRAMEWORK_IMPORTER_LAYER = "workbench"
# Today's module whose target layer differs from its package's, classified by its package
# until the named ticket moves it (module-map.json gives the target).
PENDING_LAYER_MOVES: Mapping[str, str] = MappingProxyType({})


@dataclass(frozen=True)
class TicketName:
    """Today's production path carrying a ticket ID; ``ticket`` renames it."""

    path: str
    ticket: str


# None is left: CODEORG12A moved the last ticket-named path to engine/workbench.
KNOWN_TICKET_NAMES: tuple[TicketName, ...] = ()

# Ticket-ID tokens (conventions rule 1) are ``tests.support.ticket_ids.TICKET_TOKEN``: a ticket
# prefix of docs/tickets/00_MANIFEST.md (``TICKET_PREFIXES``) directly followed by its number. The
# user-visible copy check (tests/engine/workbench/test_page_copy.py) uses the same token.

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


# The fixed generation of ``arch_c04_4`` (D-DATA00F1-4, ADR-327), here and in module-map.json.
SYNTHETIC_IMPORT_EXCEPTIONS: tuple[SyntheticImportException, ...] = (
    SyntheticImportException(
        importer="engine.generation_releases.fixed_generation",
        module=SYNTHETIC_EXCEPTION_MODULE,
        names=SYNTHETIC_EXCEPTION_NAMES,
        adr="ADR-070, ADR-071",
    ),
)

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
    # the simple name a module import binds (``None`` for names, a dotted or a dynamic import)
    bound: str | None = None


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
                yield Import(source.module, alias.name, (), node.lineno, through(bound), bound)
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
                    yield Import(source.module, submodule, (), node.lineno, through(bound), bound)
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
    public_modules: Mapping[str, FrameworkModule] = PUBLIC_FRAMEWORK_MODULES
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


# Subpackages internal to their parent package: code outside the parent imports their names from
# the parent (``engine.security.IdentityAuthority``), never from the subpackage (one import path
# per symbol, ADR-085 §9). Every other subpackage is public, as ``engine.database``'s steps are.
INTERNAL_SUBPACKAGES = frozenset({"engine.security.identity"})


def public_seam(package: str) -> str:
    """The package a consumer imports from instead: the nearest enclosing package that is not
    internal (``engine.security.identity`` -> ``engine.security``)."""
    while package in INTERNAL_SUBPACKAGES:
        package = package.rpartition(".")[0]
    return package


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
        if target is None or (target.is_package and found.target not in INTERNAL_SUBPACKAGES):
            continue
        package = owning_package(found.target, tree.sources)
        if package is None or not declares_all(tree.sources[package]):
            continue
        if found.importer == package or found.importer.startswith(package + "."):
            continue
        if found.target in tree.public_modules:
            refused = framework_import_problem(found, tree)
            if refused is None:
                continue  # public by its own path, to this importer, for its __all__ names
            problems.append(
                f"{found.importer} imports {found.target}, a public framework module of "
                f"{package}, but {refused} (line {found.line}; ADR-095)"
            )
            continue
        pair = (found.importer, found.target)
        seen.setdefault(pair, set()).update(names_taken(found))
        if pair not in known:
            problems.append(
                f"{found.importer} imports {found.target}, an internal module of {package} "
                f"(which declares __all__; import from {public_seam(package)})"
            )
    for edge in tree.known_internal:
        if (edge.importer, edge.target) not in seen:
            problems.append(f"known internal import {edge} no longer occurs: delete it")
    problems += pinned_name_problems("internal import", tree.known_internal, seen)
    return problems


def literal_all(source: Source) -> frozenset[str] | None:
    """The module's ``__all__`` when its last top-level binding is a literal list or tuple of
    strings, else ``None`` (a computed ``__all__`` excuses nothing)."""
    value: ast.expr | None = None
    for node in ast.parse(source.text).body:
        targets = node.targets if isinstance(node, ast.Assign) else []
        if isinstance(node, ast.AnnAssign | ast.AugAssign):
            targets = [node.target]
        if any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            value = node.value if not isinstance(node, ast.AugAssign) else None
    if not isinstance(value, ast.List | ast.Tuple):
        return None
    names = [e.value for e in value.elts if isinstance(e, ast.Constant)]
    if len(names) != len(value.elts) or not all(isinstance(n, str) for n in names):
        return None
    return frozenset(str(n) for n in names)


def bare_uses(source: Source, name: str) -> bool:
    """Whether ``name`` is read other than as ``name.attr`` (passed on, ``getattr``-ed, ...)."""
    tree = parsed(source.text)[0]
    through = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
    }
    return any(
        isinstance(node, ast.Name)
        and node.id == name
        and isinstance(node.ctx, ast.Load)
        and id(node) not in through
        for node in ast.walk(tree)
    )


def framework_import_problem(found: Import, tree: Tree) -> str | None:
    """Why this import of a public framework module is not excused, or ``None``: only a listed
    importer, and only names of the module's own ``__all__``, taken by name or read as
    attributes of a module bound to a simple name and used for nothing else (ADR-095)."""
    entry = tree.public_modules[found.target]
    if found.importer not in entry.importers:
        return f"only {sorted(entry.importers)} may import it"
    exported = literal_all(tree.sources[found.target]) or frozenset()
    if found.names:
        taken = set(found.names)
    elif found.bound is None:
        return "a module import must bind a simple name (no dotted or dynamic import)"
    elif bare_uses(tree.sources[found.importer], found.bound):
        return f"{found.bound} is used other than to read an attribute"
    else:
        taken = set(found.attributes)
    beyond = sorted(taken - exported)
    if beyond:
        return f"it takes {beyond}, beyond its __all__ {sorted(exported)}"
    return None


def imports_django(source: Source, modules: Mapping[str, Source]) -> bool:
    return any(
        i.target == "django" or i.target.startswith("django.") for i in imports(source, modules)
    )


def public_framework_module_problems(tree: Tree) -> list[str]:
    """Each public framework module is a scanned, non-package module of a package that declares
    ``__all__``; it imports Django and its package root never imports it (ADR-094)."""
    problems: list[str] = []
    for module in tree.public_modules:
        source = tree.sources.get(module)
        package = owning_package(module, tree.sources)
        if source is None or source.is_package:
            problems.append(f"public framework module {module} no longer exists as a module")
            continue
        if package is None or not declares_all(tree.sources[package]):
            problems.append(f"public framework module {module} is not in a package with __all__")
            continue
        if not imports_django(source, tree.sources):
            problems.append(f"public framework module {module} does not import Django")
        if literal_all(source) is None:
            problems.append(f"public framework module {module} declares no literal __all__")
        for importer in sorted(tree.public_modules[module].importers):
            if layer_of(importer, tree.layers) != FRAMEWORK_IMPORTER_LAYER:
                problems.append(
                    f"public framework module {module} lists importer {importer} outside the "
                    f"{FRAMEWORK_IMPORTER_LAYER} layer"
                )
            elif importer not in tree.sources or not any(
                i.target == module for i in imports(tree.sources[importer], tree.sources)
            ):
                problems.append(
                    f"public framework module {module} lists importer {importer}, which does "
                    "not import it"
                )
        if any(i.target == module for i in imports(tree.sources[package], tree.sources)):
            problems.append(
                f"public framework module {module} is imported by its package root {package}"
            )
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
    # A known edge never covers a synthetic target: only an exception row may (ADR-070 §1).
    for edge in tree.known_edges:
        if is_synthetic(edge.target, tree.layers):
            problems.append(
                f"known edge {edge} targets the synthetic realm: only an exception row may"
            )
    for found in all_imports(tree):
        if not is_production(found.importer) or is_synthetic(found.importer, tree.layers):
            continue
        if not is_synthetic(found.target, tree.layers):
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


def all_violations(tree: Tree) -> list[str]:
    return (
        layer_violations(tree)
        + internal_import_violations(tree)
        + public_framework_module_problems(tree)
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


def test_every_internal_subpackage_is_a_scanned_package() -> None:
    """Each internal-subpackage entry still names a package whose parent declares ``__all__``,
    so a moved package cannot leave an entry that silently guards nothing."""
    sources = live_tree().sources
    for name in INTERNAL_SUBPACKAGES:
        assert name in sources and sources[name].is_package, name
        parent = owning_package(name, sources)
        assert parent is not None and declares_all(sources[parent]), name


def test_engine_imports_follow_the_layer_rules() -> None:
    """Every cross-layer import is allowed by architecture.md, or a known edge with its ticket;
    no engine module imports ``tests`` (ADR-069 §2)."""
    assert layer_violations(live_tree()) == []


def test_no_production_module_imports_another_packages_internal_module() -> None:
    """Code outside a package that declares ``__all__`` imports from the package, not from its
    internal modules (conventions rule 10)."""
    assert internal_import_violations(live_tree()) == []


def test_each_public_framework_module_loads_django_and_its_root_never_imports_it() -> None:
    """The public framework modules are exactly what their rule says: Django-loading modules
    their Django-free package root never imports, so the table cannot excuse an internal module
    (ADR-094)."""
    assert public_framework_module_problems(live_tree()) == []
    assert PUBLIC_FRAMEWORK_MODULES, "no public framework module is declared"


def test_no_production_path_or_module_name_carries_a_ticket_id() -> None:
    """Packages and modules are named by responsibility, never by ticket (conventions rule 1)."""
    assert ticket_name_violations(live_tree()) == []


def test_production_never_imports_the_synthetic_fixture_realm() -> None:
    """Only an exact exception row lets one production module import the five generation-input
    names; the table is empty (ADR-070 §1, ADR-071 §1)."""
    assert synthetic_import_violations(live_tree()) == []


def test_the_exception_names_are_public_names_of_the_corpus() -> None:
    """Each name a row may allow is a public name of the real corpus package, so renaming one in
    the corpus cannot leave the exception table naming nothing (ADR-071 §1, ADR-090)."""
    corpus = importlib.import_module(SYNTHETIC_EXCEPTION_MODULE)
    assert set(corpus.__all__) >= SYNTHETIC_EXCEPTION_NAMES
    assert all(hasattr(corpus, name) for name in SYNTHETIC_EXCEPTION_NAMES)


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
    """The one adapter (ADR-327) is recorded in both places, and nothing else is."""
    (own,) = SYNTHETIC_IMPORT_EXCEPTIONS
    assert own.importer == "engine.generation_releases.fixed_generation"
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


ADAPTER = "engine/use_policy/generation_adapter.py"
# A hypothetical engine module whose target layer is test support (as the base applier was until
# CODEORG04 moved it to tests/support): the production rules still apply to it.
APPLY = "engine/database/fixture_applier.py"
APPLY_LAYERS: Mapping[str, str] = MappingProxyType({**LAYERS, module_name(APPLY): "test_support"})
ALLOWED_ROW = SyntheticImportException(
    importer=module_name(ADAPTER),
    module=SYNTHETIC_EXCEPTION_MODULE,
    names=frozenset({"prepare_generation_inputs", "GenerationInputs"}),
    adr="ADR-070, ADR-071",
)
ADAPTER_SOURCE = "from engine.synthetic.corpus import GenerationInputs, prepare_generation_inputs\n"
# A seeded forbidden edge (use_policy -> database) and the known entry pinning what it takes, for
# the pinned-name controls now that no known edge is left in the live tree.
FORBIDDEN_EDGE_SOURCE = "from engine.database.storage import install\n"
SEEDED_KNOWN_EDGE = KnownEdge(
    module_name(ADAPTER), "engine.database.storage", "CODEORG10B", frozenset({"install"})
)
SETTINGS = "engine/workbench/settings.py"  # imports the public framework module middleware
ACCOUNTS = "engine/workbench/account_forms.py"
WORKBENCH_SEED = "engine/workbench/seeded.py"
# A seeded internal import (use_policy -> engine.security.tokens) and the known entry pinning what
# it takes, for the pinned-name controls now that no known internal import is left in the tree.
INTERNAL_IMPORT_SOURCE = "from engine.security.tokens import new_secret\n"
# A seeded public framework module entry for the table controls (no importer may use it).
SEEDED_FRAMEWORK = FrameworkModule("seeded", frozenset())
MIDDLEWARE = "engine.security.middleware"
DATABASE_SEED = "engine/database/seeded.py"


def with_importers(module: str, *importers: str) -> Mapping[str, FrameworkModule]:
    """The live table with ``importers`` added to ``module``'s entry."""
    entry = PUBLIC_FRAMEWORK_MODULES[module]
    added = dataclasses.replace(entry, importers=entry.importers | set(importers))
    return {**PUBLIC_FRAMEWORK_MODULES, module: added}


# Imports of a public framework module the exemption does not excuse (ADR-095): each was
# accepted by the unnarrowed exemption of ADR-094 and must be reported.
UNEXCUSED_FRAMEWORK_IMPORTS = [
    pytest.param(
        (ACCOUNTS, "from engine.security.passwords import hash_password, check\n"),
        "takes ['check'], beyond its __all__",
        id="a-name-outside-the-modules-all",
    ),
    pytest.param(
        (
            SETTINGS,
            "from engine.security.middleware import _django_csrf_ok, _headers, django_settings\n",
        ),
        "takes ['_django_csrf_ok', '_headers', 'django_settings'], beyond its __all__",
        id="private-and-imported-names-of-the-adapter",
    ),
    pytest.param(
        (SETTINGS, "from engine.security import middleware\nCSRF = middleware._django_csrf_ok\n"),
        "takes ['_django_csrf_ok'], beyond its __all__",
        id="a-private-attribute-through-the-module",
    ),
    pytest.param(
        (SETTINGS, "import engine.security.middleware as adapter\nH = adapter._headers\n"),
        "takes ['_headers'], beyond its __all__",
        id="a-private-attribute-through-an-aliased-module",
    ),
    pytest.param(
        (SETTINGS, "from engine.security.middleware import browser\n"),
        "takes ['browser'], beyond its __all__",
        id="an-internal-module-through-a-re-export",
    ),
    pytest.param(
        (SETTINGS, "from engine.security.middleware import *\n"),
        "takes ['*'], beyond its __all__",
        id="a-star-import",
    ),
    pytest.param(
        (SETTINGS, 'from engine.security import middleware\nH = getattr(middleware, "_headers")\n'),
        "middleware is used other than to read an attribute",
        id="the-module-object-handed-on",
    ),
    pytest.param(
        (SETTINGS, "import engine.security.middleware\n"),
        "a module import must bind a simple name",
        id="a-dotted-module-import",
    ),
    pytest.param(
        (SETTINGS, 'importlib.import_module("engine.security.middleware")\n'),
        "a module import must bind a simple name",
        id="a-dynamic-import",
    ),
    pytest.param(
        (DATABASE_SEED, "from engine.security.middleware import DJANGO_SECURITY_SETTINGS\n"),
        "only ['engine.workbench.settings'] may import it",
        id="a-database-module-imports-the-adapter",
    ),
    pytest.param(
        (WORKBENCH_SEED, "from engine.security.passwords import MIN_LENGTH\n"),
        "only ['engine.workbench.account_forms'] may import it",
        id="an-unlisted-workbench-module",
    ),
]
SEEDED_KNOWN_INTERNAL = KnownEdge(
    module_name(ADAPTER), "engine.security.tokens", "CODEORG12A", frozenset({"new_secret"})
)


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
            lambda: seeded((ADAPTER, "from engine.database.storage import install\n")),
            "not an allowed dependency",
            id="forbidden-import-use-policy-to-database",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(("engine/codec/seeded.py", "import tests.support.paths\n")),
            "engine never imports tests",
            id="engine-imports-tests",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                ("engine/newpackage/__init__.py", "from . import sibling\n"),
                ("engine/newpackage/sibling.py", "from engine import codec\n"),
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
            lambda: seeded((ADAPTER, 'importlib.import_module("engine.database.storage")\n')),
            "not an allowed dependency",
            id="dynamic-import-is-an-import",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                (
                    ADAPTER,
                    "from importlib import import_module as load\n"
                    'load("engine.database.storage")\n',
                )
            ),
            "not an allowed dependency",
            id="aliased-dynamic-import-is-an-import",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                (ADAPTER, FORBIDDEN_EDGE_SOURCE + "from engine.database.storage import verify\n"),
                known_edges=(SEEDED_KNOWN_EDGE,),
            ),
            "takes ['verify'] from engine.database.storage beyond the known edge",
            id="new-name-behind-a-known-edge",
        ),
        pytest.param(
            layer_violations,
            lambda: seeded(
                (ADAPTER, FORBIDDEN_EDGE_SOURCE),
                known_edges=with_pinned((SEEDED_KNOWN_EDGE,), module_name(ADAPTER), "gone"),
            ),
            "no longer takes ['gone']",
            id="stale-pinned-name-on-a-known-edge",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(
                (
                    ADAPTER,
                    INTERNAL_IMPORT_SOURCE
                    + "from engine.security.tokens import new_secret, digests_equal\n",
                ),
                known_internal=(SEEDED_KNOWN_INTERNAL,),
            ),
            "takes ['digests_equal'] from engine.security.tokens beyond the known internal",
            id="new-name-behind-a-known-internal-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(
                (
                    ADAPTER,
                    "from engine.security import tokens\n"
                    "A = tokens.new_secret\nB = tokens.digests_equal\n",
                ),
                known_internal=(
                    dataclasses.replace(
                        SEEDED_KNOWN_INTERNAL, names=frozenset({"(module)", "new_secret"})
                    ),
                ),
            ),
            "takes ['digests_equal'] from engine.security.tokens beyond the known",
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
                (ADAPTER, INTERNAL_IMPORT_SOURCE),
                known_internal=with_pinned((SEEDED_KNOWN_INTERNAL,), module_name(ADAPTER), "gone"),
            ),
            "no longer takes ['gone']",
            id="stale-pinned-name-on-a-known-internal-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(public_modules={}),
            "imports engine.security.middleware, an internal module of engine.security",
            id="public-framework-module-entry-removed",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(plus(ACCOUNTS, "from engine.security.tokens import new_secret\n")),
            "imports engine.security.tokens, an internal module of engine.security",
            id="internal-import-beside-a-public-framework-module-import",
        ),
        pytest.param(
            public_framework_module_problems,
            lambda: seeded(
                public_modules={
                    **PUBLIC_FRAMEWORK_MODULES,
                    "engine.security.tokens": SEEDED_FRAMEWORK,
                }
            ),
            "public framework module engine.security.tokens does not import Django",
            id="public-framework-module-without-django",
        ),
        pytest.param(
            public_framework_module_problems,
            lambda: seeded(plus("engine/security/__init__.py", "from . import passwords\n")),
            "public framework module engine.security.passwords is imported by its package root",
            id="public-framework-module-imported-by-its-root",
        ),
        pytest.param(
            public_framework_module_problems,
            lambda: seeded(
                public_modules={
                    **PUBLIC_FRAMEWORK_MODULES,
                    "engine.security.gone": SEEDED_FRAMEWORK,
                }
            ),
            "public framework module engine.security.gone no longer exists",
            id="stale-public-framework-module",
        ),
        pytest.param(
            public_framework_module_problems,
            lambda: seeded(
                public_modules={**PUBLIC_FRAMEWORK_MODULES, "engine.checkout": SEEDED_FRAMEWORK}
            ),
            "public framework module engine.checkout is not in a package with __all__",
            id="public-framework-module-outside-a-package-with-all",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded(
                (APPLY, "from engine.security.identity.challenges import Delivery\n"),
                layers=APPLY_LAYERS,
            ),
            "an internal module of engine.security",
            id="internal-import-from-an-engine-module-mapped-to-test-support",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.security.identity.challenges import Delivery\n")),
            "an internal module of engine.security",
            id="internal-module-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.security.identity.challenges import Delivery\n")),
            "(which declares __all__; import from engine.security)",
            id="internal-subpackage-module-import-advises-the-public-seam",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.security import tokens\n")),
            "an internal module of engine.security",
            id="internal-module-import-from-package",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.security.identity import IdentityAuthority\n")),
            "imports engine.security.identity, an internal module of engine.security (",
            id="internal-subpackage-import",
        ),
        pytest.param(
            internal_import_violations,
            lambda: seeded((ADAPTER, "from engine.security import identity\n")),
            "imports engine.security.identity, an internal module of engine.security (",
            id="internal-subpackage-import-from-package",
        ),
        pytest.param(
            ticket_name_violations,
            lambda: seeded(("engine/use_policy/ops01_gate.py", "")),
            "engine/use_policy/ops01_gate carries a ticket ID",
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
            lambda: seeded(paths=("engine/use_policy/ops01.sql",)),
            "engine/use_policy/ops01 carries a ticket ID",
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
            lambda: seeded(
                (
                    WORKBENCH_SEED,
                    "from engine.synthetic.contract_cases import check_contract_cases\n",
                )
            ),
            "imports check_contract_cases from synthetic engine.synthetic.contract_cases",
            id="workbench-imports-the-contract-cases",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(plus(ACCOUNTS, "from engine.synthetic import REALM\n")),
            "imports REALM from synthetic engine.synthetic",
            id="synthetic-name-beside-allowed-imports",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (
                    WORKBENCH_SEED,
                    "from engine.synthetic import review_journey\n"
                    "load = review_journey.load_journey\n",
                )
            ),
            "imports the module from synthetic engine.synthetic.review_journey",
            id="synthetic-subpackage-imported-through-the-package",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((WORKBENCH_SEED, "from engine.synthetic.contract_cases import *\n")),
            "imports * from synthetic engine.synthetic.contract_cases",
            id="star-import-of-a-synthetic-package",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded((ADAPTER, 'importlib.import_module("engine.synthetic.corpus")\n')),
            "production never imports the synthetic-fixture realm",
            id="dynamic-import-of-engine-synthetic",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (APPLY, "from engine.synthetic.review_journey import load_journey\n"),
                layers=APPLY_LAYERS,
            ),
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
            lambda: seeded((ADAPTER, "from engine.synthetic.corpus.factory import build_corpus\n")),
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
                ("engine/workbench/second.py", ADAPTER_SOURCE),
                exceptions=(
                    ALLOWED_ROW,
                    dataclasses.replace(ALLOWED_ROW, importer="engine.workbench.second"),
                ),
            ),
            "at most one importer",
            id="second-importer-in-the-exception-table",
        ),
        pytest.param(
            synthetic_import_violations,
            lambda: seeded(
                (ADAPTER, ADAPTER_SOURCE),
                ("engine/workbench/second.py", ADAPTER_SOURCE),
                exceptions=(ALLOWED_ROW,),
            ),
            "engine.workbench.second imports",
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
                ("engine/synthetic/corpus/inside.py", ADAPTER_SOURCE),
                exceptions=(
                    dataclasses.replace(ALLOWED_ROW, importer="engine.synthetic.corpus.inside"),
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


@pytest.mark.parametrize(("seed", "expected"), UNEXCUSED_FRAMEWORK_IMPORTS)
def test_an_unexcused_public_framework_module_import_is_reported(
    seed: tuple[str, str], expected: str
) -> None:
    """The exemption covers only a listed importer taking names of the module's own ``__all__``
    (ADR-095): each seeded import beside the live ones is reported."""
    path, text = seed
    live = module_name(path) in live_tree().sources
    problems = internal_import_violations(seeded(plus(path, text) if live else (path, text)))
    assert any(
        expected in p and "a public framework module of engine.security" in p for p in problems
    ), problems


@pytest.mark.parametrize(
    ("tables", "expected"),
    [
        pytest.param(
            lambda: {"public_modules": with_importers(MIDDLEWARE, "engine.database.storage")},
            "lists importer engine.database.storage outside the workbench layer",
            id="a-listed-importer-below-the-workbench",
        ),
        pytest.param(
            lambda: {"public_modules": with_importers(MIDDLEWARE, "engine.workbench.urls")},
            "lists importer engine.workbench.urls, which does not import it",
            id="a-stale-listed-importer",
        ),
    ],
)
def test_the_framework_importer_lists_are_checked(
    tables: Callable[[], dict[str, object]], expected: str
) -> None:
    """Each listed importer is a workbench module that imports its framework module (ADR-095)."""
    problems = public_framework_module_problems(seeded(**tables()))
    assert any(expected in p for p in problems), problems


def test_a_computed_all_excuses_nothing() -> None:
    """A public framework module must declare a literal ``__all__``; a rebinding it cannot read
    statically is reported and excuses no name (ADR-095)."""
    tree = seeded(plus("engine/security/passwords.py", "__all__ = [*__all__, 'check']\n"))
    assert any(
        "engine.security.passwords declares no literal __all__" in p
        for p in public_framework_module_problems(tree)
    )
    assert any(
        "engine.workbench.account_forms imports engine.security.passwords" in p
        for p in internal_import_violations(tree)
    )


def test_a_listed_importer_may_read_exported_names_through_the_module() -> None:
    """The positive control: the listed importer may take ``__all__`` names by name or as
    attributes of the module it binds (ADR-095)."""
    text = "from engine.security import middleware\nM = middleware.BrowserSecurityMiddleware\n"
    tree = seeded(plus(SETTINGS, text))
    assert internal_import_violations(tree) == []
    assert public_framework_module_problems(tree) == []


def test_an_exact_exception_row_admits_exactly_its_importer_and_names() -> None:
    """The positive control: the one exact row lets its importer take its listed names. The live
    importer, whose row it replaces, takes nothing here."""
    (live,) = SYNTHETIC_IMPORT_EXCEPTIONS
    nothing = (live_tree().sources[live.importer].path, "from __future__ import annotations\n")
    tree = seeded((ADAPTER, ADAPTER_SOURCE), nothing, exceptions=(ALLOWED_ROW,))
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


def test_no_known_edge_reaches_the_synthetic_layer() -> None:
    """No known edge reaches the synthetic layer any more: the schema package's re-exports of the
    case harness are gone (CODEORG10A), so a re-export of a synthetic name can only come back as
    a production import of the realm, which ``synthetic_import_violations`` reports."""
    assert [e for e in KNOWN_EDGES if is_synthetic(e.target, LAYERS)] == []
    tree = seeded(("engine/schemas/reexport.py", "from engine.synthetic.contract_cases import *\n"))
    assert any("engine.schemas.reexport imports *" in p for p in synthetic_import_violations(tree))


def test_an_allowed_schema_import_is_not_synthetic() -> None:
    """Negative control: the workbench's validator imports from the schema package stay allowed."""
    tree = seeded((WORKBENCH_SEED, "from engine.schemas import InstanceError, json_instance\n"))
    assert synthetic_import_violations(tree) == []


def test_the_allowed_layers_equal_the_reviewed_module_map() -> None:
    """``ALLOWED`` is module-map.json ``allowed`` exactly, so the live rules cannot drift from
    the reviewed plan."""
    recorded = _module_map()["allowed"]
    assert isinstance(recorded, dict)
    assert {layer: frozenset(deps) for layer, deps in recorded.items()} == dict(ALLOWED)


def removed_edge_recurrences(tree: Tree) -> list[str]:
    """Imports that re-create an edge the plan removed (module-map.json ``removed_edges``):
    the importer imports the target itself, or names it as a submodule of its package."""
    removed = _removed_edge_pairs()
    problems = []
    for found in all_imports(tree):
        reached = {found.target, *(f"{found.target}.{name}" for name in found.names)}
        for target in sorted(reached):
            if (found.importer, target) in removed:
                problems.append(f"{found.importer} imports {target}: a removed edge recurs")
    return problems


def test_no_removed_edge_of_the_plan_recurs() -> None:
    """Every edge the plan removed stays removed: no live import re-creates one (the tickets that
    removed them deleted their importers' entries, as CODEORG04 and CODEORG10A did), and no known
    edge lists one again."""
    assert _removed_edge_pairs(), "the plan records no removed edge: the check would be vacuous"
    assert removed_edge_recurrences(live_tree()) == []
    assert {(e.importer, e.target) for e in KNOWN_EDGES} & _removed_edge_pairs() == set()


def _removed_edges() -> list[dict[str, str]]:
    edges = _module_map()["removed_edges"]
    assert isinstance(edges, list)
    return edges


@pytest.mark.parametrize("form", ["name-from-the-module", "submodule-through-the-package"])
@pytest.mark.parametrize("index", range(len(_removed_edges())))
def test_a_seeded_removed_edge_is_reported(index: int, form: str) -> None:
    """Removal-sensitive control: each removed edge of the plan, seeded back into its importer
    (a name from the target module, or the target as a submodule of the package), is reported."""
    edge = _removed_edges()[index]
    leaf = edge["target"].rpartition(".")[2]
    if form == "name-from-the-module":
        text = f"from .{leaf} import seeded\n"
    else:
        text = f"from . import {leaf}\n"
    tree = seeded((edge["source"], text))
    assert any("a removed edge recurs" in p for p in removed_edge_recurrences(tree))
