"""Baseline support-mode probe for CODEORG01 (results: baseline-support.json).

Run it with the interpreter of a fresh environment that has the built wheel installed, from a
directory outside the checkout, with ``python -I``. Each line shows whether an entry point works
from the installed package alone (wheel-owned) or needs the repository checkout. The names are the
reviewed-commit names; corrective tickets probe the renamed entry points the same way.

2026-11-26 (CODEORG03A repair, ADR-076 §5): the codec probe names ``engine.codec``, the codec's
path since CODEORG03A; its result equals the baseline's ``codec parse``. The other probes keep
the reviewed-commit names until their own tickets move them.

2026-11-26 (CODEORG04, ADR-079): the core-contract, storage, row-security and isolation probes
name ``engine.database``; their results equal the baseline's (labels kept). The ``fund01_2`` /
``fund02_1`` / ``amend01`` / ``fund03.isolation`` names in the labels are the reviewed-commit
names.

2026-11-26 (CODEORG06, ADR-084): the security probe names ``engine.security`` (label kept; result
equals the baseline's); a new ``control witness`` probe names ``engine.control``.

2026-11-26 (CODEORG08, ADR-086): the use-policy probe names ``engine.use_policy.record_schemas``
(label kept; it reports the module name, so its value names the new path); a new ``use policy
record schemas resource`` probe reads the packaged, pinned JSON from the installed package (the
number of extracted schema documents).

2026-11-27 (CODEORG09, ADR-088): the schema registry and validator probes name
``engine.schemas.schema_registry`` / ``schema_validator`` (labels kept); both stay checkout-only
and fail outside the checkout as the baseline did (``SchemaRegistrationError`` ``source``, now
with the checkout locator's message). A new ``checkout locator`` probe names
``engine.checkout.repository_root``.

2026-11-27 (CODEORG10A, ADR-089): the review journey probe names
``engine.synthetic.review_journey.load_journey`` (label kept); it stays checkout-only and fails
outside the checkout as the baseline did (``FixtureSourceError`` ``source-path``, now with the
checkout locator's message). A new ``contract cases`` probe imports
``engine.synthetic.contract_cases`` (the case run itself needs the loaded journey).

2026-11-27 (CODEORG10B, ADR-090): a new ``fixture corpus sources`` probe reads the corpus's pinned
source documents through ``engine.synthetic.corpus`` (checkout-only: it fails outside the checkout
with ``CorpusSourceError`` ``source-path`` and the checkout locator's message; at the base
``engine/data/data00f1`` failed there the same way), and a new ``generation inputs`` probe imports
``prepare_generation_inputs``. The other labels are kept: they are the keys of the reviewed
baseline (``baseline-support.json``), compared label by label.

2026-11-27 (CODEORG12A, ADR-094): the two workbench probes name ``engine.workbench.catalog``
(the package root's public name; the module is ``engine.workbench.capability_catalog``) and
``engine.workbench.account_operations.account_operations`` (labels kept). Both stay checkout-only
and fail outside the checkout, now with the checkout locator's ``CheckoutNotFoundError`` (at the
base they failed with ``FileNotFoundError`` on a ``parents[3]`` path).
"""

import importlib
import json
from collections.abc import Callable

results: dict[str, str] = {}


def probe(name: str, call: Callable[[], object]) -> None:
    try:
        results[name] = "ok: " + str(call())[:80]
    except Exception as exc:  # the probe records every failure as data
        results[name] = f"FAIL {type(exc).__name__}: {str(exc)[:110]}"


def module(name: str) -> object:
    return importlib.import_module(name)


results["engine.__file__"] = module("engine").__file__  # type: ignore[attr-defined]
probe("codec parse", lambda: module("engine.codec").parse(b'{"a":1}'))  # type: ignore[attr-defined]
probe(
    "core schema base+tail (fund01_2.assemble)",
    lambda: len(module("engine.database.core_contract").assemble().statements),  # type: ignore[attr-defined]
)
probe(
    "storage artifacts (fund02_1.load_successor)",
    lambda: len(module("engine.database.storage").load_storage_artifacts()),  # type: ignore[attr-defined]
)
probe(
    "row security import (amend01)",
    lambda: module("engine.database.row_security").ROW_SECURITY_POLICY_DIGEST,  # type: ignore[attr-defined]
)
probe(
    "security import (fund03)",
    lambda: module("engine.security").IdentityAuthority.__name__,  # type: ignore[attr-defined]
)
probe(
    "control witness (engine.control)",
    lambda: module("engine.control").CONTROL_UNAVAILABLE.available("t", None),  # type: ignore[attr-defined]
)
probe(
    "isolation import",
    lambda: module("engine.database.isolation").RUNTIME_FUNCTIONS[:1],  # type: ignore[attr-defined]
)
probe(
    "use policy record schemas (fund04.schemas)",
    lambda: module("engine.use_policy.record_schemas").__name__,  # type: ignore[attr-defined]
)
probe(
    "use policy record schemas resource (engine.use_policy.SCHEMAS)",
    lambda: len(module("engine.use_policy").SCHEMAS),  # type: ignore[attr-defined]
)
probe(
    "checkout locator (engine.checkout.repository_root)",
    lambda: module("engine.checkout").repository_root(),  # type: ignore[attr-defined]
)
probe(
    "schema registry (data00j0.j0_registry)",
    lambda: len(module("engine.schemas").schema_registry().entries()),  # type: ignore[attr-defined]
)
probe(
    "schema validator (data00f0.f0_validator)",
    lambda: module("engine.schemas").schema_validator(),  # type: ignore[attr-defined]
)
probe(
    "review journey (sem00f.load_fixture)",
    lambda: module("engine.synthetic.review_journey").load_journey(realm="synthetic-fixture"),  # type: ignore[attr-defined]
)
probe(
    "contract cases (engine.synthetic.contract_cases)",
    lambda: module("engine.synthetic.contract_cases").check_contract_cases.__name__,  # type: ignore[attr-defined]
)
probe(
    "fixture corpus sources (engine.synthetic.corpus)",
    lambda: len(module("engine.synthetic.corpus.sources").committed_documents()),  # type: ignore[attr-defined]
)
probe(
    "generation inputs (engine.synthetic.corpus.prepare_generation_inputs)",
    lambda: module("engine.synthetic.corpus").prepare_generation_inputs.__name__,  # type: ignore[attr-defined]
)
probe(
    "workbench capability catalog",
    lambda: module("engine.workbench").catalog(),  # type: ignore[attr-defined]
)
probe(
    "workbench account operations",
    lambda: module("engine.workbench.account_operations").account_operations(),  # type: ignore[attr-defined]
)
print(json.dumps(results, indent=1))
