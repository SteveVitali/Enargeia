"""Static identities CODEORG05A must preserve (base and head print the same keys)."""

import dataclasses
import json

from engine.database import (
    catalog_inventory,
    core_contract,
    isolation,
    migration,
    row_security,
    storage,
)

try:
    from engine.database.definition import declared_function_bodies
except ImportError:
    from engine.database.core_contract import declared_function_bodies
b = isolation.RoleBinding({f: f"r_{f}" for f in isolation.RUNTIME_FUNCTIONS})
m = core_contract.assemble()
arts = storage.load_storage_artifacts()
out = {
    "BASE": dataclasses.asdict(core_contract.BASE),
    "TAIL": dataclasses.asdict(core_contract.TAIL),
    "INTEGRATED": dataclasses.asdict(core_contract.INTEGRATED),
    "PLATFORM_OVERLAY": dataclasses.asdict(storage.PLATFORM_OVERLAY),
    "ENGINE_STORAGE": dataclasses.asdict(storage.ENGINE_STORAGE),
    "SOURCE_AMENDMENTS": [
        dataclasses.asdict(a) | {"old": a.old.decode(), "new": a.new.decode()}
        for a in storage.SOURCE_AMENDMENTS
    ],
    "INTEGRATED_DEFINITION_SHA256": core_contract.INTEGRATED_DEFINITION_SHA256,
    "STORAGE_DEFINITION_SHA256": storage.STORAGE_DEFINITION_SHA256,
    "ROW_SECURITY_POLICY_DIGEST": row_security.ROW_SECURITY_POLICY_DIGEST,
    "MIGRATION_LOCK_KEY": migration.MIGRATION_LOCK_KEY,
    "manifest_record": m.record(),
    "manifest_entries": [e.as_record() for e in m.entries],
    "manifest_statements": [
        [s.ordinal, s.start_line, s.end_line, s.start_offset, s.end_offset, s.text]
        for s in m.statements
    ],
    "storage_records": [a.record() for a in arts],
    "storage_statements": [
        [[s.ordinal, s.start_line, s.end_line, s.text] for s in a.statements] for a in arts
    ],
    "assembly_binding": core_contract.assembly_binding(),
    "declared_objects_core": {
        k: sorted(v)
        for k, v in dataclasses.asdict(catalog_inventory.declared_objects(m.statements)).items()
    },
    "declared_objects_storage": [
        {
            k: sorted(v)
            for k, v in dataclasses.asdict(catalog_inventory.declared_objects(a.statements)).items()
        }
        for a in arts
    ],
    "declared_bodies_core": declared_function_bodies(m.statements),
    "declared_bodies_base": declared_function_bodies(m.base_statements),
    "declared_bodies_storage": [declared_function_bodies(a.statements) for a in arts],
    "CORE_CONTRACT_CHANGES": {k: list(v) for k, v in storage.CORE_CONTRACT_CHANGES.items()},
    "COMPLETENESS_GUARDS": [dataclasses.asdict(g) for g in catalog_inventory.COMPLETENESS_GUARDS],
    "RUNTIME_FUNCTIONS": list(isolation.RUNTIME_FUNCTIONS),
    "policies": [dataclasses.asdict(p) for p in row_security.declared_objects(b)[0]],
    "policy_statements": list(row_security.declared_objects(b)[1]),
    "removal_statements": list(
        __import__("engine.database.row_security.policies", fromlist=["x"]).removal_statements()
    ),
    "D201_HANDLE_REGISTRATION": dataclasses.asdict(storage.D201_HANDLE_REGISTRATION),
    "registration_sql": storage.D201_HANDLE_REGISTRATION.insert_statement(),
    "DEFERRED_BODY_CHECKS": list(storage.DEFERRED_BODY_CHECKS),
    "administrator_statements": [
        s.as_string(None) for s in isolation.administrator_statements(b, "dbx")
    ],
}
print(json.dumps(out, indent=1, sort_keys=True, default=list))
