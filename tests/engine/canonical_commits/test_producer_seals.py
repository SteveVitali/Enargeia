"""Reserved artifact kinds are bound to their producer's seal, not to a free string (review
MINOR-2, audit 6, ADR-193 §6): each reserved producer mints its one seal at import, no one mints
it again, no one constructs, copies or pickles one, and only the owner modules mint."""

from __future__ import annotations

import copy
import pickle
import re

import pytest

from engine.canonical_commits import (
    ARTIFACT_KIND_PRODUCERS,
    CommitRefusal,
    ProducerSeal,
    producer_seal,
)
from engine.canonical_commits import artifacts as kernel_artifacts
from engine.canonical_content import staging
from engine.native_handles import registration
from tests.support.paths import REPO_ROOT

MINTERS = {
    "canonical commits": "engine/canonical_commits/artifacts.py",
    "canonical content": "engine/canonical_content/staging.py",
    "native handles": "engine/native_handles/registration.py",
}


def test_each_reserved_producer_has_exactly_its_owner_modules_seal() -> None:
    assert set(ARTIFACT_KIND_PRODUCERS.values()) == set(MINTERS)
    seals = {
        "canonical commits": kernel_artifacts.SEAL,
        "canonical content": staging._SEAL,
        "native handles": registration._SEAL,
    }
    assert {name: seal.name for name, seal in seals.items()} == {n: n for n in MINTERS}
    assert all(type(seal) is ProducerSeal for seal in seals.values())


def test_only_the_owner_modules_mint_a_seal() -> None:
    calls = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "engine").rglob("*.py")
        if re.search(r"\bproducer_seal\(", path.read_text(encoding="utf-8"))
        and path.name != "__init__.py"
    }
    assert calls == set(MINTERS.values())


@pytest.mark.parametrize("name", sorted(MINTERS))
def test_no_seal_is_minted_twice(name: str) -> None:
    with pytest.raises(RuntimeError, match="already minted"):
        producer_seal(name)


def test_a_name_that_reserves_nothing_has_no_seal() -> None:
    with pytest.raises(ValueError):
        producer_seal("another producer")


def test_a_seal_is_never_constructed_copied_or_pickled() -> None:
    with pytest.raises(TypeError):
        ProducerSeal("canonical content", object())
    for attempt in (copy.copy, copy.deepcopy, pickle.dumps):
        with pytest.raises(TypeError):
            attempt(staging._SEAL)


@pytest.mark.parametrize(
    ("producer", "kind"),
    [
        (staging._SEAL, "NativeHandleAttachment"),
        (registration._SEAL, "PartitionContent"),
        (kernel_artifacts.SEAL, "ContentManifest"),
        (staging._SEAL, "FixtureRecord"),
        ("canonical content", "PartitionContent"),
        ("native handles", "FixtureRecord"),
    ],
)
def test_a_seal_writes_its_own_kinds_and_a_reserved_name_needs_its_seal(
    producer: object, kind: str
) -> None:
    owner = ARTIFACT_KIND_PRODUCERS.get(kind)
    if type(producer) is ProducerSeal and owner is None:
        assert kernel_artifacts._producer_name(producer, kind) == producer.name
        return
    with pytest.raises(CommitRefusal) as caught:
        kernel_artifacts._producer_name(producer, kind)  # type: ignore[arg-type]
    assert (caught.value.code, caught.value.disposition) == ("artifact_kind_owned", "forbidden")


def test_the_owner_seals_write_their_reserved_kinds() -> None:
    for kind, owner in ARTIFACT_KIND_PRODUCERS.items():
        seal = {
            "canonical commits": kernel_artifacts.SEAL,
            "canonical content": staging._SEAL,
            "native handles": registration._SEAL,
        }[owner]
        assert kernel_artifacts._producer_name(seal, kind) == owner
