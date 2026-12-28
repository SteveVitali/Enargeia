"""PostgreSQL schema installation and runtime isolation, in setup order.

A database is set up by these steps, each run once, in this order:

1. ``engine.database.core_contract``: the migration owner installs the J1 core contract objects
   (database schemas ``g2_contract`` and ``j1_contract``; base SQL + tail SQL, one transaction).
2. The administrator creates PostGIS: ``CREATE EXTENSION postgis SCHEMA public``. It needs a
   superuser, so no installer ever runs it; the storage installer only verifies it.
3. ``engine.database.storage``: the migration owner installs the platform overlay
   (``platform_contract``) and then the D201 engine storage objects (``engine_p2``), one
   transaction.
4. ``engine.database.isolation``: the administrator creates the runtime roles
   (``administrator_statements``); the migration owner then revokes the PUBLIC defaults and sets
   the CONNECT boundary (``apply_isolation``). ``tenant_transaction`` is the runtime tenant
   context every tenant-serving call uses.
5. ``engine.database.row_security``: the migration owner adds the tenant row-level-security
   policies and the writer-only tenantless path (``apply_row_security``).
6. ``engine.database.policy_registry``: the migration owner adds the policy-registry schema, the
   append-only journal of every policy-registry write with its own row security
   (``install_policy_registry``; operator decision B71, ADR-219). It changes no earlier object.

Each step refuses a database that is not exactly the result of the steps before it, and each
step's verifier composes the previous ones: after step 4 call
``isolation.require_isolated_installation``, after step 5 ``row_security.require_row_security``,
after step 6 ``policy_registry.require_policy_registry``.
Shared pieces: ``migration`` (the connection type, the error base ``MigrationError``, the one
migration lock, the one runner every step runs through, the statement executor and the
verification report), ``pinned_sql`` (the packaged-SQL reader and the one verifier of pinned SQL
bytes, with both statement-sequence digests), ``sql_script`` (the SQL statement splitter),
``catalog_inventory`` (declared versus installed catalog objects), ``definition`` (the
``pg_catalog`` definition snapshot and its digest) and ``hygiene`` (foreign objects, undeclared
properties and privileges that must be absent). The package root imports nothing, so importing a
step loads only that step.
"""

__all__: list[str] = []
