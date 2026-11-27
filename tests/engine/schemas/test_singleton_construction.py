"""The one registry and the one validator are each built once, however many threads reach them
first and in whatever order, and each singleton's one test seam forgets only its cached object.

The concurrency probes run in a fresh interpreter. See ADR-026 and E1-02-003.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap

import pytest

from engine import schemas
from engine.schemas import (
    SchemaRegistry,
    SchemaValidator,
)
from engine.schemas import registry as registry_module
from tests.support.paths import REPO_ROOT

REGISTRY_FIRST_ACCESS = textwrap.dedent(
    """
    import json, threading, time
    from engine.schemas import registry as module

    builds = []
    original = module.register

    def counting_register(*args, **kwargs):
        builds.append(threading.get_ident())
        time.sleep(0.2)  # widen the window in which other threads arrive
        return original(*args, **kwargs)

    module.register = counting_register
    threads, results = 8, []
    barrier = threading.Barrier(threads)

    def first_access():
        barrier.wait()
        results.append(module.schema_registry())

    workers = [threading.Thread(target=first_access) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    print(json.dumps({"builds": len(builds), "objects": len({id(r) for r in results}),
                      "results": len(results), "entries": len(results[0].entries("DATA00J0"))}))
    """
)


def test_the_registry_is_built_once_on_concurrent_first_access() -> None:
    """One ``register`` build (of the DATA00J0 slice, then extended) and one object for eight
    threads arriving together, in a fresh interpreter. See E1-02-003."""
    completed = subprocess.run(
        [sys.executable, "-c", REGISTRY_FIRST_ACCESS],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
        cwd=REPO_ROOT,
    )
    outcome = json.loads(completed.stdout.strip().splitlines()[-1])
    assert outcome == {"builds": 1, "objects": 1, "results": 8, "entries": 114}


def test_the_reset_seam_forgets_only_the_cached_registry(composed_registry: SchemaRegistry) -> None:
    """The registry's one test seam forgets the built object (the next access builds an equal
    one) and puts back the session object other fixtures hold."""
    from engine.schemas import registry as module

    assert module.schema_registry() is composed_registry
    module._REGISTRY.reset_for_tests()
    try:
        rebuilt = module.schema_registry()
        assert (
            rebuilt is not composed_registry
            and rebuilt.inventory() == composed_registry.inventory()
        )
        assert module.schema_registry() is rebuilt
    finally:
        module._REGISTRY.reset_for_tests(composed_registry)  # restore the session registry
    assert module.schema_registry() is composed_registry


# Child imports are built from the module objects (a move cannot leave a stale path).


REGISTRY_AND_VALIDATOR_FIRST_ACCESS = (
    "import json, sys, threading, time\n"
    f"from {schemas.__name__} import registry as registry_module\n"
    f"from {schemas.__name__} import validator as validator_module\n"
) + textwrap.dedent(
    """

    registry_builds, validator_builds = [], []
    original_register = registry_module.register

    def counting_register(*args, **kwargs):  # the registry's build starts with one register
        registry_builds.append(threading.get_ident())
        time.sleep(0.2)  # widen the window in which other threads arrive
        return original_register(*args, **kwargs)

    class CountingValidator(validator_module.SchemaValidator):
        def __init__(self, registry):
            validator_builds.append(threading.get_ident())
            time.sleep(0.2)
            super().__init__(registry)

    registry_module.register = counting_register
    validator_module.SchemaValidator = CountingValidator
    threads, registries, validators = 8, [], []
    barrier = threading.Barrier(threads)

    scenario = sys.argv[1]  # which accessor each thread calls first

    def first_access(index):
        registry_first = scenario == "registry-first" or (scenario == "mixed" and index % 2)
        barrier.wait()
        if registry_first:  # schema_registry's own lock alone must serialize these builds
            registries.append(registry_module.schema_registry())
            validators.append(validator_module.schema_validator())
        else:
            validators.append(validator_module.schema_validator())
            registries.append(registry_module.schema_registry())

    workers = [threading.Thread(target=first_access, args=(i,)) for i in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    print(json.dumps({
        "registry_builds": len(registry_builds),
        "validator_builds": len(validator_builds),
        "registries": len({id(r) for r in registries}),
        "validators": len({id(v) for v in validators}),
        "shared": all(v.registry is registries[0] for v in validators),
        "entries": len(registries[0]),
    }))
    """
)


@pytest.mark.parametrize("scenario", ["validator-first", "registry-first", "mixed"])
def test_the_registry_and_validator_are_built_once_on_concurrent_first_access(
    scenario: str,
) -> None:
    """One registry build and one validator build, shared, for eight threads in each order of
    first access, in a fresh interpreter. Only the ``registry-first`` and ``mixed`` scenarios
    reach ``schema_registry()`` without the validator's lock, so only they decide the registry's
    own lock and its inner re-check (mutants L1/L2). See E1-02-003."""
    completed = subprocess.run(
        [sys.executable, "-c", REGISTRY_AND_VALIDATOR_FIRST_ACCESS, scenario],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
        cwd=REPO_ROOT,
    )
    outcome = json.loads(completed.stdout.strip().splitlines()[-1])
    assert outcome == {
        "registry_builds": 1,
        "validator_builds": 1,
        "registries": 1,
        "validators": 1,
        "shared": True,
        "entries": 180,
    }


def test_the_reset_seams_forget_only_the_cached_objects(
    composed_registry: SchemaRegistry, composed_validator: SchemaValidator
) -> None:
    """Each singleton's one test seam forgets its object (the next access builds a new one over
    the rebuilt registry) and puts back the session objects other fixtures hold."""
    from engine.schemas import validator as validator_module

    assert registry_module.schema_registry() is composed_registry
    assert validator_module.schema_validator() is composed_validator
    try:
        validator_module._VALIDATOR.reset_for_tests()
        registry_module._REGISTRY.reset_for_tests()
        rebuilt = registry_module.schema_registry()
        assert (
            rebuilt is not composed_registry
            and rebuilt.inventory() == composed_registry.inventory()
        )
        assert registry_module.schema_registry() is rebuilt
        fresh = validator_module.schema_validator()
        assert fresh is not composed_validator and fresh.registry is rebuilt
        assert validator_module.schema_validator() is fresh
    finally:  # restore the session objects other fixtures hold
        registry_module._REGISTRY.reset_for_tests(composed_registry)
        validator_module._VALIDATOR.reset_for_tests(composed_validator)
