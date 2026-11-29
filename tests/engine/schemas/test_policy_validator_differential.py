"""The use-policy record validator (``engine.use_policy.record_schemas``) is never more
permissive than the schema validator on JSON-valid instances of the shared F2 definitions, over
the named corpus (the records built from ``World`` and their mutants). What it alone rejects is
``format: date-time`` (an assertion there, an annotation here). On the non-JSON mutants the two
agree: since ADR-108 §8 it refuses lone surrogates too (``POLICY_VALIDATOR_ONLY_ACCEPTS`` is
empty; it held 234 surrogate mutants before, finding F-030).

See ADR-026, ADR-027, ADR-028 (E1-02-009, E1-02-r2-004) and ADR-108.
"""

from __future__ import annotations

import collections
from collections.abc import Iterator

import pytest

from engine.schemas import (
    InstanceError,
    SchemaValidator,
    json_instance,
)
from tests.engine.schemas.support import (
    mutants,
    policy_record_corpus,
)


def test_the_policy_record_validator_is_never_more_permissive(
    composed_validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every instance the policy record validator accepts, ``schema_validator`` accepts; each
    instance only the policy record validator rejects is a ``format: date-time`` rejection, shown
    by accepting them all once its date-time assertion is removed."""
    from engine.use_policy import record_schemas as fund04_schemas
    from engine.use_policy.record_schemas import F2_URI, SCHEMAS, SchemaError
    from engine.use_policy.record_schemas import validate as fund04_validate

    shared = list(SCHEMAS[F2_URI]["$defs"])
    assert shared == [
        "PolicyBinding", "F1UseEvaluation", "F1UseScope", "F1VersionRef", "F1KnownValue",
        "VersionRef",
    ]  # fmt: skip
    corpus = policy_record_corpus()
    assert {name for name, _ in corpus} == set(shared)
    checked, only_fund04_rejects = 0, collections.Counter[str]()
    rejected_by_fund04_only: list[tuple[str, object]] = []
    for name, base in corpus:
        uri = f"{F2_URI}#/$defs/{name}"
        entry = composed_validator.registry.lookup_uri(uri)
        for instance in (base, *mutants(base)):
            try:
                fund04_validate(uri, instance)
                fund04_ok = True
            except SchemaError:
                fund04_ok = False
            f0 = composed_validator.validate(json_instance(instance), uri, version=entry.version,  # type: ignore[arg-type]
                                    digest=entry.digest)  # fmt: skip
            checked += 1
            assert f0.valid or not fund04_ok, (name, instance, f0.issues)
            if instance is base:
                assert fund04_ok and f0.valid, name
            if f0.valid and not fund04_ok:
                only_fund04_rejects[name] += 1
                rejected_by_fund04_only.append((uri, instance))
    assert checked > 1000
    # The named example: a bad date-time FUND04 rejects and schema_validator (annotation) accepts.
    evaluation = next(b for n, b in corpus if n == "F1UseEvaluation")
    assert isinstance(evaluation, dict)
    bad = {**evaluation, "evaluated_at": "2030-01-01 00:00:00"}
    with pytest.raises(SchemaError, match="date-time"):
        fund04_validate(f"{F2_URI}#/$defs/F1UseEvaluation", bad)
    entry = composed_validator.registry.lookup_uri(f"{F2_URI}#/$defs/F1UseEvaluation")
    assert composed_validator.validate(
        bad, entry.uri, version=entry.version, digest=entry.digest
    ).valid
    assert only_fund04_rejects["F1UseEvaluation"] > 0
    # Every FUND04-only rejection is date-time: without that one assertion FUND04 accepts them.
    monkeypatch.setattr(fund04_schemas, "_date_time", lambda text: True)
    for uri, instance in rejected_by_fund04_only:
        fund04_validate(uri, instance)


# Observed on the named corpus before ADR-108: the only mutants the policy record validator
# accepted while schema_validator refused were lone surrogates in a string value (U+D800 alone,
# 117, or U+DC00 appended, 117). It now refuses them with SchemaError (finding F-030), so the
# two validators agree on every non-JSON mutant.


POLICY_VALIDATOR_ONLY_ACCEPTS: dict[str, int] = {}


def _non_json_mutants(instance: object) -> Iterator[tuple[str, object]]:
    """One change per mutant at every leaf and every member name: lone surrogates, ``1.0``,
    ``-0.0``, ``2**70``, NaN, a trailing line feed and the float of an integer."""
    if isinstance(instance, dict):
        for key, value in instance.items():
            for label, child in _non_json_mutants(value):
                yield label, {**instance, key: child}
            renamed = {(k + "\ud800" if k == key else k): v for k, v in instance.items()}
            yield "lone surrogate member name", renamed
        return
    if isinstance(instance, list):
        for i, item in enumerate(instance):
            for label, child in _non_json_mutants(item):
                yield label, [*instance[:i], child, *instance[i + 1 :]]
        return
    if isinstance(instance, str):
        yield "lone surrogate", "\ud800"
        yield "appended lone surrogate", instance + "\udc00"
        yield "trailing line feed", instance + "\n"
    if type(instance) is int:
        yield "float of an integer", float(instance)
    yield "1.0", 1.0
    yield "-0.0", -0.0
    yield "2**70", 2**70
    yield "NaN", float("nan")


def test_the_policy_record_validator_accepts_only_non_json_mutants_refused_here(
    composed_validator: SchemaValidator,
) -> None:
    """On JSON-valid instances the policy record validator is never more permissive, and it
    accepts no non-JSON value the schema validator refuses (``POLICY_VALIDATOR_ONLY_ACCEPTS`` is
    empty); every mutant label is exercised."""
    from engine.use_policy.record_schemas import F2_URI, SchemaError
    from engine.use_policy.record_schemas import validate as fund04_validate

    only_fund04: collections.Counter[str] = collections.Counter()
    checked: collections.Counter[str] = collections.Counter()
    for name, base in policy_record_corpus():
        uri = f"{F2_URI}#/$defs/{name}"
        entry = composed_validator.registry.lookup_uri(uri)
        for label, instance in _non_json_mutants(base):
            checked[label] += 1
            try:
                fund04_validate(uri, instance)
                fund04_ok = True
            except SchemaError:
                fund04_ok = False
            try:
                plain = json_instance(instance)  # type: ignore[arg-type]
            except InstanceError:
                f0_ok = json_valid = False
            else:
                json_valid = True
                f0_ok = composed_validator.validate(
                    plain, uri, version=entry.version, digest=entry.digest
                ).valid
            if fund04_ok and not f0_ok:
                assert not json_valid, (label, name)  # never on a JSON-valid instance
                only_fund04[label] += 1
    assert set(checked) == {
        "lone surrogate", "appended lone surrogate", "trailing line feed", "float of an integer",
        "1.0", "-0.0", "2**70", "NaN", "lone surrogate member name",
    }  # fmt: skip
    assert sum(checked.values()) > 1400
    assert dict(only_fund04) == POLICY_VALIDATOR_ONLY_ACCEPTS
