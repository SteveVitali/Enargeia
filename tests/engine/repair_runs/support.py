"""What the cases of the repair writer share."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from tests.support.repair_runs import RepairWorld


def refused(work: Callable[[], Any], world: RepairWorld) -> str:
    """The code of a refusal that left every row as it was."""
    before = world.written()
    with pytest.raises(CommitRefusal) as caught:
        work()
    assert world.written() == before
    return caught.value.code
