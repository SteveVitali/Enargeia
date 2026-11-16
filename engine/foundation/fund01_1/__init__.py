"""FUND01.1 — denied physical storage primitives (original J1 SQL lines 1-1213).

The base is an exact, byte-verified fragment, not an installation. It grants nothing to
runtime callers, carries no installation-complete marker, and is never operational on its
own. FUND01.2 consumes it unchanged (``BASE``, ``load_base``, ``assembly_binding``) and owns
the complete integrated installation. Only library and isolated-test entrypoints exist.
"""

from .apply import BaseApplicationError, IncompatibleServerError, apply_base_fragment
from .artifact import (
    BASE,
    BaseArtifact,
    BaseIdentity,
    BaseIntegrityError,
    assembly_binding,
    load_base,
    verify_assembly_binding,
    verify_base_bytes,
)
from .inventory import (
    LATER_GUARDS,
    IncompleteInstallationError,
    LaterGuard,
    SchemaObjects,
    catalog_interface,
    catalog_objects,
    declared_objects,
    missing_later_guards,
    refuse_incomplete_installation,
)
from .sqlsplit import SqlSplitError, Statement, split_statements

__all__ = [
    "BASE",
    "LATER_GUARDS",
    "BaseApplicationError",
    "BaseArtifact",
    "BaseIdentity",
    "BaseIntegrityError",
    "IncompatibleServerError",
    "IncompleteInstallationError",
    "LaterGuard",
    "SchemaObjects",
    "SqlSplitError",
    "Statement",
    "apply_base_fragment",
    "assembly_binding",
    "catalog_interface",
    "catalog_objects",
    "declared_objects",
    "load_base",
    "missing_later_guards",
    "refuse_incomplete_installation",
    "split_statements",
    "verify_assembly_binding",
    "verify_base_bytes",
]
