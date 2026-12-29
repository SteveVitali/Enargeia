"""Secret-like configuration (ADR-223 §2, ADR-224 §1): credentials in names (by exact token),
connection strings, query strings, quoted pairs, options and Oracle connect strings are redacted
mismatches whose value never reaches ``observed``, ``wire()`` or the digest, and ordinary bounds
and endpoints stay verified; the module docstring states the rules exactly."""

from __future__ import annotations

import pytest

from engine.release import build_matrix
from engine.release.compatibility import REDACTED, name_tokens, secret_reason


def matrix(name, value):
    return build_matrix(lock=None, python_version_file=None, runtime=None, installed={},
                        configuration={name: value})  # fmt: skip


# One table (ADR-224 §1): every example of both re-reviews (re-review MAJOR-2, re-review 2
# MINOR-1), positives and negatives together, then the other forms the briefs name. ``why`` is
# the reason, ``None`` for an entry that is not secret-like.
SECRETS = [
    # re-review MAJOR-2
    ("DATABASE", "host=db user=app password=hunter2 dbname=x", "key_value_pair"),
    ("CONNECTION_STRING", "Server=db;User Id=app;Password=hunter2;", "key_value_pair"),
    ("JDBC", "jdbc:postgresql://db/x?user=app&password=hunter2", "key_value_pair"),
    ("DB_PASS", "hunter2", "name"),
    ("PGPASS", "Tr0ub4dor&3", "name"),
    ("AUTH_HEADER", "Bearer abc123def456", "name"),
    ("SESSION_COOKIE", "s3ss10n-c00k13", "name"),
    ("PRIVATE", "some-private-value", "name"),
    # re-review 2 MINOR-1: false negatives
    ("DB_OPTIONS", '{"password": "hunter2"}', "key_value_pair"),
    ("OPTIONS", "{'pwd':'hunter2'}", "key_value_pair"),
    ("ARGS", "--password hunter2", "flag"),
    ("CONNECT", "scott/tiger@orcl", "oracle_credential"),
    ("DB_PW", "hunter2", "name"),
    ("CREDS", "hunter2", "name"),
    # re-review 2 MINOR-1: false refusals, now passing
    ("SESSION_TIMEOUT", "300", None),
    ("OAUTH_ISSUER_URL", "https://issuer.example.invalid/", None),
    ("BYPASS_CACHE", "true", None),
    ("AUTHOR", "release-bot", None),
    # the round-3 brief's forms
    ("ARGS_EQ", "--password=hunter2", "key_value_pair"),
    ("MYSQL_ARGS", "-u app -p hunter2", "flag"),
    ("CMD", "mysql -u app -phunter2 db", "flag"),
    ("PSQL_ARGS", "-h db -p 5432", None),
    ("ARGS_P", "-p 5432", None),
    ("PW", "hunter2", "name"),
    ("SMTP_PW", "hunter2", "name"),
    ("DB_CREDS", "hunter2", "name"),
    ("AWS_CREDS_FILE", "/run/x", "name"),
    ("ORACLE", "app/hunter2@//db.example.invalid:1521/orcl", "oracle_credential"),
    ("ORACLE_QUOTED", 'url="scott/tiger@orcl"', "oracle_credential"),
    ("PG_IMAGE", "postgis/postgis@sha256:" + "a" * 64, None),
    ("PG_IMAGE_TAG", "postgis/postgis:18-3.6", None),
    ("JSON_PLAIN", '{"host": "db", "port": 5432}', None),
    # the earlier rounds' forms
    ("ADO", "Data Source=db;Initial Catalog=x;Uid=app;Pwd=hunter2", "key_value_pair"),
    ("LIBPQ", "host=db sslpassword=hunter2", "key_value_pair"),
    ("UPPER", "HOST=db PASSWORD = hunter2", "key_value_pair"),
    ("QUERY", "https://api.example.invalid/x?a=1&token=abc", "key_value_pair"),
    ("YAMLISH", "user: app, passwd: hunter2", "key_value_pair"),
    ("HEADER", "Authorization: Bearer abc123def456", "key_value_pair"),
    ("UPSTREAM_HEADER", "Bearer abc123def456", "key_shape"),
    ("OLDPWD", "opaque-v4lue", "name"),
    ("MY_PASSWD", "opaque-v4lue", "name"),
    ("SERVICE_CREDENTIALS", "opaque-v4lue", "name"),
    ("OAUTH_CLIENT_SECRET", "opaque-v4lue", "name"),
    ("OAUTH_CLIENT", "client-1", None),
    ("CSRF_COOKIE_NAME", "opaque-v4lue", "name"),
    ("apiKey", "opaque-v4lue", "name"),
    ("PGPassword", "opaque-v4lue", "name"),
    ("PASSWORD2", "opaque-v4lue", "name"),
    ("TARGET", "host=db port=5432 dbname=x", None),
    ("TARGET_ADO", "Server=db;Database=x;", None),
    ("TARGET_URL", "https://h.example.invalid/x?a=1", None),
    ("TARGET_HOST", "db.internal.example:5432", None),
]  # fmt: skip
CAUGHT = [row for row in SECRETS if row[2] is not None]


@pytest.mark.parametrize(("name", "value", "why"), SECRETS, ids=[r[0] for r in SECRETS])
def test_each_example_is_judged_as_the_table_says(name, value, why):
    assert secret_reason(name, value) == why
    entry = matrix(name, value).entry(f"config:{name}")
    assert entry is not None
    if why is None:
        assert (entry.state, entry.observed) == ("verified", value)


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


# The module docstring's name rule, token by token (``secret_reason``'s ``name``).
NAME_RULE = [
    "SECRET", "X_PASS", "PWD", "TOKEN", "CREDENTIAL", "PRIVATE", "AUTH", "COOKIE",
    "DSN", "SALT", "SIGNING", "API_KEY", "API-KEY", "APIKEY", "ACCESS_KEY", "ACCESS-KEY",
    "ACCESSKEY", "KEY", "SIGN.KEY", "KEY_ID", "my-key", "password", "Passwd", "PW", "CREDS",
]  # fmt: skip


@pytest.mark.parametrize("name", NAME_RULE)
def test_each_name_rule_of_the_docstring_holds(name):
    assert secret_reason(name, "plain") == "name"


@pytest.mark.parametrize(
    "name",
    ["MONKEY", "KEYBOARD_LAYOUT", "HOST", "POOL_MAX", "REGION", "SESSION", "SESSION_TIMEOUT",
     "BYPASS_CACHE", "AUTHOR", "OAUTH_ISSUER_URL", "PASSPORT_REGION", "COMPASS", "TOKENIZER"],
)  # fmt: skip
def test_a_secret_word_inside_another_token_is_not_a_secret_name(name):
    assert secret_reason(name, "plain") is None


def test_name_tokens_split_at_separators_case_and_digits():
    assert name_tokens("PGPassword_v2-api.KEY") == ("pg", "password", "v", "2", "api", "key")
    assert name_tokens("apiKey") == ("api", "key")
    assert name_tokens("OAUTH_ISSUER_URL") == ("oauth", "issuer", "url")


@pytest.mark.parametrize(
    "value",
    ["host=db port=5432 dbname=x", "Server=db;Database=x;", "https://h.example.invalid/x?a=1",
     "db.internal.example:5432"],
)  # fmt: skip
def test_pairs_without_a_secret_key_stay_verified(value):
    assert secret_reason("TARGET", value) is None
    entry = matrix("TARGET", value).entry("config:TARGET")
    assert entry is not None and (entry.state, entry.observed) == ("verified", value)
