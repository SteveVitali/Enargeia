"""The content validator's own allocation agreement (D201 x-semantic-rules/30, D202 example 28):
the stored allocation must allocate every union key exactly once, to the registered owner."""

from __future__ import annotations

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import (
    ContentLimits,
    assemble,
    head_version,
    require_bijection,
)
from engine.codec import VersionRef
from tests.support.canonical_content import d202_example, resolving

RELATION = '["assertion_effects","expected-scoped-relation"]'
STATUS = '["assertion_effects","expected-status"]'
OWNERS = {RELATION: "B", STATUS: "A"}


def union() -> object:
    return assemble(d202_example(10)["instance"], resolving(), ContentLimits())


@pytest.mark.parametrize(
    ("stored", "code"),
    [
        (((RELATION, "B"), (RELATION, "B"), (STATUS, "A")), "allocation_duplicate"),
        (((RELATION, "B"),), "allocation_unallocated"),
        (((RELATION, "B"), (STATUS, "A"), ('["closure_refs","x"]', "A")), "allocation_extra"),
        (((RELATION, "A"), (STATUS, "A")), "allocation_owner_mismatch"),
    ],
    ids=["duplicate", "unallocated", "extra", "owner"],
)
def test_each_disagreement_is_refused(stored: tuple[tuple[str, str], ...], code: str) -> None:
    with pytest.raises(CommitRefusal) as caught:
        require_bijection(union(), OWNERS, stored)  # type: ignore[arg-type]
    assert caught.value.code == code


def test_the_exact_allocation_agrees() -> None:
    require_bijection(union(), OWNERS, ((RELATION, "B"), (STATUS, "A")))  # type: ignore[arg-type]


def test_a_head_version_longer_than_an_identifier_is_refused() -> None:
    assert head_version(VersionRef("ContentManifest", "m", "1", "0" * 64)) == '["m","1"]'
    with pytest.raises(CommitRefusal) as caught:
        head_version(VersionRef("ContentManifest", "m" * 510, "1", "0" * 64))
    assert caught.value.code == "identifier_too_long"


def test_one_current_handler_per_d202_category() -> None:
    from engine.canonical_content import ContentHandlers
    from tests.support.canonical_content import RuleOwners

    installed = ContentHandlers().with_handler(RuleOwners({}))
    assert installed.categories == ("assertion_effects",)
    with pytest.raises(ValueError, match="already has a current handler"):
        installed.with_handler(RuleOwners({}))
    with pytest.raises(ValueError, match="not a D202 content category"):
        ContentHandlers().with_handler(RuleOwners({}, category="effects"))
    with pytest.raises(TypeError):
        ContentHandlers().with_handler(RuleOwners({}, handler="fixture"))  # type: ignore[arg-type]
    assert ContentHandlers().categories == ()
