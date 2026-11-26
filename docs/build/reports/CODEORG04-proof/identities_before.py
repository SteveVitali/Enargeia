"""Dump every database identity the move must preserve (old names)."""

import dataclasses
import json

from engine.foundation import amend01, fund01_1, fund01_2, fund02_1
from engine.foundation.fund03 import isolation

out = {
    "BASE": dataclasses.asdict(fund01_1.BASE),
    "TAIL": dataclasses.asdict(fund01_2.TAIL),
    "INTEGRATED": dataclasses.asdict(fund01_2.INTEGRATED),
    "PLATFORM_OVERLAY": dataclasses.asdict(fund02_1.PLATFORM_OVERLAY),
    "ENGINE_STORAGE": dataclasses.asdict(fund02_1.D201_SCHEMA),
    "SOURCE_AMENDMENTS": [
        dataclasses.asdict(a) | {"old": a.old.decode(), "new": a.new.decode()}
        for a in fund02_1.SOURCE_AMENDMENTS
    ],
    "INTEGRATED_DEFINITION_SHA256": fund01_2.INTEGRATED_DEFINITION_SHA256,
    "STORAGE_DEFINITION_SHA256": fund02_1.STORAGE_DEFINITION_SHA256,
    "ROW_SECURITY_POLICY_DIGEST": amend01.AM02_POLICY_DIGEST,
    "MIGRATION_LOCK_KEY": fund01_2.MIGRATION_LOCK_KEY,
    "manifest_sequence": fund01_2.assemble().identity.sequence_sha256,
    "manifest_statements": len(fund01_2.assemble().statements),
    "storage_loaded": [a.identity.sequence_sha256 for a in fund02_1.load_successor()],
    "CORE_CONTRACT_CHANGES": {k: list(v) for k, v in fund02_1.J1_DELTA.items()},
    "COMPLETENESS_GUARDS": [dataclasses.asdict(g) for g in fund01_1.LATER_GUARDS],
    "RUNTIME_FUNCTIONS": list(isolation.RUNTIME_FUNCTIONS),
    "policies": [
        dataclasses.asdict(p)
        for p in amend01.declared_objects(
            isolation.RoleBinding({f: f"r_{f}" for f in isolation.RUNTIME_FUNCTIONS})
        )[0]
    ],
    "policy_statements": amend01.declared_objects(
        isolation.RoleBinding({f: f"r_{f}" for f in isolation.RUNTIME_FUNCTIONS})
    )[1],
    "D201_HANDLE_REGISTRATION": dataclasses.asdict(fund02_1.D201_HANDLE_REGISTRATION),
    "DEFERRED_BODY_CHECKS": list(fund02_1.DEFERRED_BODY_CHECKS),
}
print(json.dumps(out, indent=1, sort_keys=True, default=list))
