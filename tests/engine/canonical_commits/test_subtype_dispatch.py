"""One registered subtype-validator dispatch port: an uninstalled subtype is never executed."""

from __future__ import annotations

import dataclasses

import pytest

from engine.canonical_commits import (
    NO_VALIDATORS,
    CommitRefusal,
    SubtypeValidators,
    ValidatorIdentity,
)
from engine.codec import VersionRef
from tests.support.canonical_commits import (
    accepted_proposal,
    decoded,
    refingerprint,
    trusted_handler,
    validator_ref,
)


def test_with_no_installed_validator_every_change_is_unavailable() -> None:
    """The shipped registry is empty: a change is refused and nothing is called."""
    with pytest.raises(CommitRefusal) as caught:
        NO_VALIDATORS.dispatch(decoded(accepted_proposal()))
    assert (caught.value.code, caught.value.disposition) == ("subtype_unavailable", "unavailable")
    assert not NO_VALIDATORS


def test_dispatch_is_by_the_exact_validator_version_reference() -> None:
    """Another digest of the installed validator's identity is not that validator."""
    handler = trusted_handler()
    registry = SubtypeValidators().with_validator(handler)
    assert registry.dispatch(decoded(accepted_proposal())) is handler
    body = accepted_proposal()
    body["effect"]["validator_version"]["digest"] = "b" * 64
    with pytest.raises(CommitRefusal) as caught:
        registry.dispatch(decoded(refingerprint(body)))
    assert caught.value.code == "subtype_unavailable"


@pytest.mark.parametrize(
    ("member", "value"),
    [("requested_operation", "ontology_migration")],
)
def test_an_operation_the_validator_does_not_declare_is_unsupported(
    member: str, value: str
) -> None:
    body = accepted_proposal()
    body["effect"][member] = value
    registry = SubtypeValidators().with_validator(trusted_handler())
    with pytest.raises(CommitRefusal) as caught:
        registry.dispatch(decoded(refingerprint(body)))
    assert (caught.value.code, caught.value.disposition) == ("subtype_unsupported", "invalid")


def test_a_manifest_kind_the_validator_does_not_declare_is_unsupported() -> None:
    handler = trusted_handler()
    handler.identity = dataclasses.replace(
        handler.identity, manifest_kinds=frozenset({"NativeHandlePlan"})
    )
    registry = SubtypeValidators().with_validator(handler)
    with pytest.raises(CommitRefusal) as caught:
        registry.dispatch(decoded(accepted_proposal()))
    assert caught.value.code == "subtype_unsupported"


def test_one_current_revision_per_validator_identity() -> None:
    """A second revision (or a reinstallation) of an installed validator ID is refused."""
    registry = SubtypeValidators().with_validator(trusted_handler())
    other = trusted_handler()
    other.identity = dataclasses.replace(
        other.identity, validator=dataclasses.replace(validator_ref(), version="2")
    )
    with pytest.raises(ValueError, match="current revision"):
        registry.with_validator(other)
    with pytest.raises(ValueError, match="current revision"):
        registry.with_validator(trusted_handler())


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"manifest_kinds": frozenset({"Anything"})}, id="manifest-kind"),
        pytest.param({"operations": frozenset({"merge"})}, id="operation"),
        pytest.param({"required_acts": frozenset()}, id="no-required-act"),
        pytest.param({"required_acts": frozenset({"publish"})}, id="unknown-act"),
    ],
)
def test_a_validator_identity_is_closed(changes: dict[str, object]) -> None:
    base = trusted_handler().identity
    with pytest.raises(ValueError):
        dataclasses.replace(base, **changes)  # type: ignore[arg-type]


def test_a_validator_identity_takes_an_exact_version_ref() -> None:
    class Imitation(VersionRef):
        pass

    with pytest.raises(TypeError):
        ValidatorIdentity(
            Imitation(**validator_ref().to_json()),  # type: ignore[arg-type]
            frozenset({"ContentManifest"}),
            frozenset({"initial_accept"}),
            frozenset({"derive"}),
        )
