"""Count executed assert statements (pytest_assertion_pass) and pytest.raises entries per test."""

import json
import os
from collections import Counter, defaultdict

import pytest

COUNTS = defaultdict(Counter)
_current = {"id": None}
_orig_raises = pytest.raises


def _counting_raises(*args, **kwargs):
    if _current["id"] is not None:
        COUNTS[_current["id"]]["raises"] += 1
    return _orig_raises(*args, **kwargs)


def pytest_configure(config):
    pytest.raises = _counting_raises
    import engine
    import tests.support.codec_guard as g

    COUNTS["<origin>"]["guard=" + g.__file__ + " engine=" + engine.__file__] += 1


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    _current["id"] = item.nodeid
    COUNTS[item.nodeid]["assert"] += 0
    yield
    _current["id"] = None


def pytest_assertion_pass(item, lineno, orig, expl):
    COUNTS[item.nodeid]["assert"] += 1


def pytest_sessionfinish(session):
    with open(os.environ["COUNT_OUT"], "w") as f:
        json.dump({k: dict(v) for k, v in COUNTS.items()}, f, indent=0, sort_keys=True)
