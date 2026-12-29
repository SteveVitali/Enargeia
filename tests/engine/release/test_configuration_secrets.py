"""Secret-like configuration (ADR-223 §2): credentials inside connection strings, query strings
and ``key=value`` lists, and the widened name rules, are redacted mismatches whose value never
reaches ``observed``, ``wire()`` or the digest; the module docstring's rule is the regex's."""

from __future__ import annotations

import pytest

from engine.release import build_matrix
from engine.release.compatibility import REDACTED, secret_reason


def matrix(name, value):
    return build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                        configuration={name: value})  # fmt: skip


# Every example of the re-review (MAJOR-2), then the other forms the brief names.
CAUGHT = [
    ("DATABASE", "host=db user=app password=hunter2 dbname=x", "key_value_pair"),
    ("CONNECTION_STRING", "Server=db;User Id=app;Password=hunter2;", "key_value_pair"),
    ("JDBC", "jdbc:postgresql://db/x?user=app&password=hunter2", "key_value_pair"),
    ("DB_PASS", "hunter2", "name"),
    ("PGPASS", "Tr0ub4dor&3", "name"),
    ("AUTH_HEADER", "Bearer abc123def456", "name"),
    ("SESSION_COOKIE", "s3ss10n-c00k13", "name"),
    ("PRIVATE", "some-private-value", "name"),
    ("ADO", "Data Source=db;Initial Catalog=x;Uid=app;Pwd=hunter2", "key_value_pair"),
    ("LIBPQ", "host=db sslpassword=hunter2", "key_value_pair"),
    ("UPPER", "HOST=db PASSWORD = hunter2", "key_value_pair"),
    ("QUERY", "https://api.example.invalid/x?a=1&token=abc", "key_value_pair"),
    ("YAMLISH", "user: app, passwd: hunter2", "key_value_pair"),
    ("OLDPWD", "opaque-v4lue", "name"),
    ("MY_PASSWD", "opaque-v4lue", "name"),
    ("SERVICE_CREDENTIALS", "opaque-v4lue", "name"),
    ("OAUTH_CLIENT", "opaque-v4lue", "name"),
    ("CSRF_COOKIE_NAME", "opaque-v4lue", "name"),
]


@pytest.mark.parametrize(("name", "value", "why"), CAUGHT, ids=[c[0] for c in CAUGHT])
def test_a_secret_like_value_is_redacted_everywhere(name, value, why):
    assert secret_reason(name, value) == why
    m = matrix(name, value)
    entry = m.entry(f"config:{name}")
    assert entry is not None
    assert (entry.state, entry.observed) == ("mismatch", REDACTED)
    assert entry.reason == f"secret_value_in_configuration:{why}"
    assert value not in repr(m.wire()) and value not in repr(entry)


@pytest.mark.parametrize(("name", "value", "why"), CAUGHT, ids=[c[0] for c in CAUGHT])
def test_a_caught_value_never_reaches_the_digest(name, value, why):
    """Two different values caught for the same reason give one digest."""
    other = value.replace("hunter2", "correct-horse").replace("x", "y") + "z"
    assert secret_reason(name, other) == why
    assert matrix(name, value).digest == matrix(name, other).digest


# The module docstring's name rule, word by word (``secret_reason``'s ``name``).
NAME_RULE = [
    "SECRET", "X_PASS", "PWD", "TOKEN", "CREDENTIAL", "PRIVATE", "AUTH", "COOKIE", "SESSION",
    "DSN", "SALT", "SIGNING", "API_KEY", "API-KEY", "APIKEY", "ACCESS_KEY", "ACCESS-KEY",
    "ACCESSKEY", "KEY", "SIGN.KEY", "KEY_ID", "my-key", "password", "Passwd",
]  # fmt: skip


@pytest.mark.parametrize("name", NAME_RULE)
def test_each_name_rule_of_the_docstring_holds(name):
    assert secret_reason(name, "plain") == "name"


@pytest.mark.parametrize("name", ["MONKEY", "KEYBOARD_LAYOUT", "HOST", "POOL_MAX", "REGION"])
def test_a_key_inside_a_word_is_not_a_secret_name(name):
    assert secret_reason(name, "plain") is None


@pytest.mark.parametrize(
    "value",
    ["host=db port=5432 dbname=x", "Server=db;Database=x;", "https://h.example.invalid/x?a=1",
     "db.internal.example:5432"],
)  # fmt: skip
def test_pairs_without_a_secret_key_stay_verified(value):
    assert secret_reason("TARGET", value) is None
    entry = matrix("TARGET", value).entry("config:TARGET")
    assert entry is not None and (entry.state, entry.observed) == ("verified", value)
