"""Enargeia knowledge engine.

The engine is the reusable knowledge engine of the canonical spec: pinned design contracts, a
PostgreSQL storage schema, security and use-policy authorities, a canonical JSON codec, a schema
registry and validator, and an engineering workbench. The map, the dependency rules and the
conventions are in ``docs/engineering/architecture.md`` and ``docs/engineering/conventions.md``.

The packages are moving from ticket-named paths to domain names (ADR-069). Already at their
domain names: ``engine.codec``, the canonical JSON codec, digest profiles, typed refs, decimal
literals, producer codecs, the RFC 6901 JSON pointer and pinned-document loading;
``engine.database``, PostgreSQL schema installation and runtime isolation, in setup order (core
contract, storage, isolation, row security; the package docstring states the order);
``engine.security``, permissions, limits, security context, release checks, identity, tokens,
passwords, service credentials, browser transport policy and the Django middleware
(``engine.security.middleware``); ``engine.control``, the current-control witness interface; and
``engine.use_policy``, the source-use authority (evaluation, the gate and its seal, the policy
registry, the vocabularies and the closed policy-record validator over its packaged schemas);
``engine.schemas``, JSON Schema: the pinned schema documents, one registry
(``schema_registry()``) and one validator (``schema_validator()``); and ``engine.checkout``, the
one locator of checkout-only repository files; and ``engine.synthetic``, the synthetic-fixture
realm, which production code never imports (its ``review_journey``, ``contract_cases`` and
``corpus``; one planned adapter may take exactly five generation-input names from the corpus).
Today's other path, with the package it is moving to:

* ``engine/admin/admin01a1`` -> ``engine.workbench``: the Django engineering workbench.

Dependencies point from the workbench down to security, schemas and the codec; the database
layer may use security; nothing in ``engine`` imports ``tests``. The rules are enforced by
``tests/architecture/test_dependency_rules.py``.
"""
