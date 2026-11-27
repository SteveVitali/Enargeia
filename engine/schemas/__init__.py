"""JSON Schema: the pinned schema documents, the one registry and the one validator.

* ``documents``: the five pinned schema documents (C201 native observation, C202 semantic program,
  D201 engine storage, F2 policy binding and D202 operator contracts), each with the identity its
  source declares (URI, version, SHA-256 of the committed bytes), read from the repository
  checkout through ``engine.checkout`` and parsed by the sole codec.
* ``SELECTIONS``: the one ordered table of registered selections (document, selector,
  provenance): the 114 ``DATA00J0`` rows, then the 66 ``DATA00F0`` rows.
* ``schema_registry()``: the one registry of the complete registered set (180 entries, exact
  original bodies under their original URI, version and digest, closed offline ``$ref``
  resolution), built exactly once. ``register`` and ``SchemaRegistry.extend`` build other
  registries with the same checks (all-or-nothing; a selection or provenance registers once).
* ``shape_problems`` and the keyword vocabulary (``KEYWORDS``, ``SUBSCHEMA_*``): the complete
  2020-12 shape check of a body, shared by the registry and the validator.
* ``schema_validator()``: the one JSON Schema 2020-12 validator over that registry (offline,
  ECMA-262 ``pattern``, ``format`` annotation-only, plain-JSON instances only;
  ``json_instance`` converts an exact codec value). Its ``registry`` is ``schema_registry()``.

Static schema conformance only: no runtime eligibility, source truth, human truth or current
authorization. A checkout-only capability: the documents live under ``docs/design``.
"""

from __future__ import annotations

from .documents import (
    C201,
    C202,
    D201,
    D202,
    F2,
    SCHEMA_DOCUMENTS,
    SchemaDocument,
    SchemaSourceError,
    load_document,
    read_document,
)
from .registry import (
    REGISTRATION_QUALIFICATION,
    InventoryDiff,
    ResolvedRef,
    SchemaEntry,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    composition_problems,
    inventory_diff,
    register,
    schema_registry,
    selection_inventory_problems,
    selection_problems,
)
from .selections import (
    KEY_ORDER_RELAXED,
    SELECTION_INVENTORY,
    SELECTIONS,
    SelectionProvenance,
    SelectionRow,
)
from .shape import (
    KEYWORDS,
    SUBSCHEMA_KEYWORDS,
    SUBSCHEMA_LIST_KEYWORDS,
    SUBSCHEMA_MAP_KEYWORDS,
    shape_problems,
)
from .validator import (
    VALIDATION_QUALIFICATION,
    InstanceError,
    SchemaValidator,
    SchemaValidatorError,
    ValidationIssue,
    ValidationResult,
    instance_problems,
    json_instance,
    schema_validator,
)

__all__ = [
    "C201",
    "C202",
    "D201",
    "D202",
    "F2",
    "KEYWORDS",
    "KEY_ORDER_RELAXED",
    "REGISTRATION_QUALIFICATION",
    "SCHEMA_DOCUMENTS",
    "SELECTIONS",
    "SELECTION_INVENTORY",
    "SUBSCHEMA_KEYWORDS",
    "SUBSCHEMA_LIST_KEYWORDS",
    "SUBSCHEMA_MAP_KEYWORDS",
    "VALIDATION_QUALIFICATION",
    "InstanceError",
    "InventoryDiff",
    "ResolvedRef",
    "SchemaDocument",
    "SchemaEntry",
    "SchemaLookupError",
    "SchemaRegistrationError",
    "SchemaRegistry",
    "SchemaSourceError",
    "SchemaValidator",
    "SchemaValidatorError",
    "Selection",
    "SelectionProvenance",
    "SelectionRow",
    "ValidationIssue",
    "ValidationResult",
    "composition_problems",
    "instance_problems",
    "inventory_diff",
    "json_instance",
    "load_document",
    "read_document",
    "register",
    "schema_registry",
    "schema_validator",
    "selection_inventory_problems",
    "selection_problems",
    "shape_problems",
]
