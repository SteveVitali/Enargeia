"""One registered subtype-validator dispatch port: an uninstalled subtype is never executed."""

from __future__ import annotations

import dataclasses
from typing import Any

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
    assert registry.dispatch(decoded(accepted_proposal())).validator is handler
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


# --- ADR-165 §2: an operation reserved to exactly one validator (DATA02B K2) -----------------


def another_validator(operations: frozenset[str], validator_id: str = "other-validator") -> object:
    """A second trusted handler of another validator identity declaring ``operations``."""
    handler = trusted_handler()
    handler.identity = dataclasses.replace(
        handler.identity,
        validator=dataclasses.replace(validator_ref(), id=validator_id),
        operations=operations,
    )
    return handler


def test_a_reserved_operation_refuses_a_second_validator_declaring_it() -> None:
    reserved = SubtypeValidators().with_validator(trusted_handler(), exclusive={"initial_accept"})
    key = (validator_ref().kind, validator_ref().id)
    assert reserved.reserved == {"initial_accept": key}
    with pytest.raises(ValueError, match="reserved to validator"):
        reserved.with_validator(another_validator(frozenset({"initial_accept"})))  # type: ignore[arg-type]
    # an operation nobody reserved stays shareable
    shared = reserved.with_validator(another_validator(frozenset({"correction"})))  # type: ignore[arg-type]
    assert len(shared.installed) == 2
    assert shared.dispatch(decoded(accepted_proposal())).identity.validator == validator_ref()


def test_an_operation_another_validator_declares_cannot_be_reserved() -> None:
    registry = SubtypeValidators().with_validator(
        another_validator(frozenset({"initial_accept"}))  # type: ignore[arg-type]
    )
    with pytest.raises(ValueError, match="already declared"):
        registry.with_validator(trusted_handler(), exclusive=("initial_accept",))
    assert registry.with_validator(trusted_handler()).reserved == {}  # unreserved: allowed


@pytest.mark.parametrize(
    "exclusive",
    [pytest.param({"retraction"}, id="undeclared"), pytest.param({1}, id="not-text")],
)
def test_a_validator_reserves_only_operations_it_declares(exclusive: set[object]) -> None:
    with pytest.raises(ValueError, match="only operations it declares"):
        SubtypeValidators().with_validator(trusted_handler(), exclusive=exclusive)  # type: ignore[arg-type]


def test_a_registry_built_directly_keeps_each_reservation_exclusive() -> None:
    key = (validator_ref().kind, validator_ref().id)
    other = another_validator(frozenset({"initial_accept"}))
    installed = {key: trusted_handler(), (validator_ref().kind, "other-validator"): other}
    with pytest.raises(ValueError, match="reserved to exactly"):
        SubtypeValidators(installed, {"initial_accept": key})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="reserved to exactly"):
        SubtypeValidators({}, {"initial_accept": key})


# --- ADR-197 §5: dispatch runs no validator code (re-review MINOR-1, probe P7) ----------------


class IdentityReader:
    """A validator whose ``identity`` is a property: every read is recorded, and after
    installation it answers another identity (one that takes no ``initial_accept``)."""

    def __init__(self) -> None:
        self.inner = trusted_handler()
        self.reads = 0
        self.installed = False

    @property
    def identity(self) -> ValidatorIdentity:
        self.reads += 1
        if self.installed:
            return dataclasses.replace(self.inner.identity, operations=frozenset({"correction"}))
        return self.inner.identity

    def validate(self, conn: object, change: object) -> object:  # pragma: no cover - unused
        raise AssertionError("not called")


def test_dispatch_uses_the_identity_copied_at_installation() -> None:
    """``with_validator`` reads ``identity`` once and keeps an exact copy; ``dispatch`` reads
    only the copy, so a property that changes (or writes) after installation is never run."""
    handler = IdentityReader()
    registry = SubtypeValidators().with_validator(handler)  # type: ignore[arg-type]
    assert handler.reads == 1
    handler.installed = True
    found = registry.dispatch(decoded(accepted_proposal()))
    assert handler.reads == 1
    assert found.validator is handler
    assert found.identity == trusted_handler().identity
    assert type(found.identity.validator) is VersionRef
    assert registry.installed == (trusted_handler().identity,)
    assert handler.reads == 1


def test_a_supplied_dispatched_entry_has_its_identity_copied() -> None:
    """Re-review NIT-A (ADR-200 §6): a caller-supplied ``Dispatched`` kept its identity as given,
    so a mutable member set changed after installation changed the dispatched identity. The
    registry copies it exactly, as ``with_validator`` does; a subclass of ``Dispatched`` is
    refused."""
    from engine.canonical_commits import Dispatched

    handler = trusted_handler()
    exact = handler.identity
    loose: Any = dataclasses.replace(exact, operations=set(exact.operations))
    key = (exact.validator.kind, exact.validator.id)
    registry = SubtypeValidators({key: Dispatched(handler, loose)})
    loose.operations.clear()
    found = registry.dispatch(decoded(accepted_proposal()))
    assert found.validator is handler
    assert found.identity == exact and found.identity is not loose
    assert type(found.identity.operations) is frozenset
    assert registry.installed == (exact,)

    class Wider(Dispatched):
        __slots__ = ()

    with pytest.raises(TypeError, match="exactly a Dispatched"):
        SubtypeValidators({key: Wider(handler, exact)})
