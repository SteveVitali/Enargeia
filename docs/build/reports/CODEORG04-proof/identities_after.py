"""Dump every database identity the move must preserve (new names; same keys as before)."""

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
    "manifest_sequence": core_contract.assemble().identity.sequence_sha256,
    "manifest_statements": len(core_contract.assemble().statements),
    "storage_loaded": [a.identity.sequence_sha256 for a in storage.load_storage_artifacts()],
    "CORE_CONTRACT_CHANGES": {k: list(v) for k, v in storage.CORE_CONTRACT_CHANGES.items()},
    "COMPLETENESS_GUARDS": [dataclasses.asdict(g) for g in catalog_inventory.COMPLETENESS_GUARDS],
    "RUNTIME_FUNCTIONS": list(isolation.RUNTIME_FUNCTIONS),
    "policies": [
        dataclasses.asdict(p)
        for p in row_security.declared_objects(
            isolation.RoleBinding({f: f"r_{f}" for f in isolation.RUNTIME_FUNCTIONS})
        )[0]
    ],
    "policy_statements": row_security.declared_objects(
        isolation.RoleBinding({f: f"r_{f}" for f in isolation.RUNTIME_FUNCTIONS})
    )[1],
    "D201_HANDLE_REGISTRATION": dataclasses.asdict(storage.D201_HANDLE_REGISTRATION),
    "DEFERRED_BODY_CHECKS": list(storage.DEFERRED_BODY_CHECKS),
}
print(json.dumps(out, indent=1, sort_keys=True, default=list))
