"""Helpers of the task configuration library tests."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.task_configuration import ConfigurationRefusal


def refusal(act: Callable[[], Any]) -> ConfigurationRefusal:
    with pytest.raises(ConfigurationRefusal) as caught:
        act()
    return caught.value
