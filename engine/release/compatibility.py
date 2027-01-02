"""The sole runtime, configuration, schema and role compatibility matrix (ADR-220 §2; OPS04 AC1).

The historical pins (J1 §7: Python 3.13.18, Django 5.2.19, Gunicorn 27.0.0, psycopg 3.3.8,
PostgreSQL 18, MFA 1.18.1; PostGIS 3.6 from the storage schema) are ``CANDIDATES`` only. The
matrix records what was actually observed, each component's state and the class of the
evidence that observed it:

* ``verified``: the lock pins exactly the candidate, the installed distribution is exactly the
  locked one (or the observed runtime/server is the candidate), at the matrix's evidence class;
* ``candidate_only``: nothing was selected or locked for the candidate (``not_locked``,
  ``distribution_unselected``): it is not usable, never assumed compatible;
* ``mismatch``: the lock, the installation, the runtime or a role departs from it;
* ``unknown``: it was not observed (``not_installed``, ``unobserved``).

Roles are verified only when they exist, are ``NOSUPERUSER NOBYPASSRLS`` (superusers bypass
row security) and cannot reach a superuser or ``BYPASSRLS`` role by membership, direct or
indirect, whatever its inherit or set options (``SET ROLE``; ``role_reaches_privileged``).
Configuration is endpoints and bounds only. An entry is secret-like (``secret_reason``, ADR-224
§1, replacing ADR-223 §2's substring rule), checked in this order:

* by its name (``name``): the name's tokens include one of ``SECRET_TOKENS``. Tokens are the
  name split at every character that is not an ASCII letter or digit (``_``, ``-``, ``.``,
  spaces, quotes), at each lower-to-upper case boundary (``apiKey``), before the last capital of
  a capital run followed by a lower-case letter (``PGPass``) and between letters and digits,
  then lower-cased. A token matches only whole: ``BYPASS_CACHE``, ``AUTHOR``,
  ``SESSION_TIMEOUT``, ``OAUTH_ISSUER_URL`` and ``MONKEY`` have no secret token (``pass``,
  ``auth`` and ``key`` are whole tokens; ``session`` and ``oauth`` are not secret tokens);
* by its value, when it is text: a URL with userinfo (``url_userinfo``); a pair, ``key=value``
  or ``key: value``, anywhere in the value whose key, bare (one or two words of letters, digits,
  ``_``, ``.`` or ``-``) or in single or double quotes, has a secret token
  (``key_value_pair``: libpq keyword DSNs such as ``password=``, ADO strings such as ``Pwd=``,
  JDBC and URL query strings such as ``&password=``, ``--password=x``, JSON and Python-literal
  objects such as ``{"password": "x"}`` and ``{'pwd': 'x'}``); a long option followed by a
  value, ``--name value``, whose name has a secret token (``flag``); the short option ``-p``
  followed by a value (``-p x``, ``-px``) only where the key context names a password: the
  entry's name, or a word of the value, has a token of ``PASSWORD_CONTEXT`` (``flag``; so
  ``mysql -u app -p x`` is caught and ``psql -p 5432`` is not); an Oracle easy-connect
  credential ``user/password@host`` at the value's start or after a space, ``=``, ``:`` or a
  quote, its password holding no space, quote, ``/``, ``:`` or ``@`` and its host not a
  ``sha<n>:`` digest (``oracle_credential``; so ``image/name@sha256:...`` is not one); a known
  key shape (provider key prefixes, a PEM block, a JWT, an HTTP ``Bearer`` or ``Basic``
  credential of 6 or more token characters holding a digit, ``+``, ``/`` or ``=``;
  ``key_shape``); or a token of 20 or more characters mixing letters and digits with at least
  3.5 bits of entropy per character (``high_entropy``).

A secret-like entry carrying a value is a mismatch (``secret_value_in_configuration:<why>``) and
its value is never recorded: ``Entry.observed``, ``wire()`` and the digest carry ``REDACTED``
instead (ADR-222 §3).
``require_verified`` is the one reliance check: every named component verified at exactly the
required evidence class. The matrix is minted only at ``design`` or ``fixture`` class
(``evidence.require_mintable``; the staging, live and human observers are D-OPS04-11).

``PLANES``: PostgreSQL 18 with PostGIS is the one plane with canonical authority; the isolated
DuckDB and growth planes never hold it (``require_canonical_authority``). Neither is locked.

Observation is offline: the lock bytes, ``.python-version``, ``sys.version_info``,
``importlib.metadata`` and, for a database, a caller's connection (``observe_database``,
``observe_roles``). Fixture observations are not staging, runtime or deployment evidence
(D-OPS04-2).
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import math
import re
import sys
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

from engine.codec import encode

from .evidence import FIXTURE, EvidenceClassError, require_mintable, satisfies

VERIFIED: Final = "verified"
CANDIDATE_ONLY: Final = "candidate_only"
MISMATCH: Final = "mismatch"
UNKNOWN: Final = "unknown"
STATES: Final = (VERIFIED, CANDIDATE_ONLY, MISMATCH, UNKNOWN)


@dataclass(frozen=True, slots=True)
class Candidate:
    """A historical pin: a candidate to verify, never a verified fact."""

    component: str
    kind: str  # runtime | package | database | extension
    pin: str
    distribution: str | None  # the lock/installation name; None: no artifact selected yet


CANDIDATES: Final = (
    Candidate("python", "runtime", "3.13.18", None),
    Candidate("django", "package", "5.2.19", "django"),
    Candidate("gunicorn", "package", "27.0.0", "gunicorn"),
    Candidate("psycopg", "package", "3.3.8", "psycopg"),
    Candidate("mfa", "package", "1.18.1", None),
    Candidate("postgresql", "database", "18", None),
    Candidate("postgis", "extension", "3.6", None),
)


@dataclass(frozen=True, slots=True)
class Plane:
    name: str
    canonical_authority: bool
    isolation: str


PLANES: Final = MappingProxyType(
    {
        "postgresql": Plane("postgresql", True, "the canonical store (PostgreSQL 18, PostGIS)"),
        "duckdb": Plane("duckdb", False, "isolated analytic plane; never authority"),
        "growth": Plane("growth", False, "isolated growth plane; never authority"),
    }
)
# The exact secret tokens of a name or pair key (module docstring): every token is matched
# whole, never as a substring.
SECRET_TOKENS: Final = frozenset({
    "secret", "secrets", "clientsecret", "secretkey",
    "password", "passwords", "passwd", "passphrase", "pass", "pgpass", "sslpassword",
    "pw", "pwd", "oldpwd",
    "token", "tokens", "apitoken", "accesstoken", "refreshtoken",
    "credential", "credentials", "cred", "creds",
    "private", "privkey", "privatekey",
    "auth", "authorization", "cookie", "cookies",
    "dsn", "salt", "signing", "bearer",
    "key", "keys", "apikey", "accesskey", "sessionkey", "sessiontoken",
})  # fmt: skip
# The tokens that make ``-p`` a password option (module docstring).
PASSWORD_CONTEXT: Final = frozenset({
    "password", "passwd", "pass", "pwd", "pw",
    "mysql", "mysqldump", "mysqladmin", "mysqlimport", "mariadb", "sshpass",
})  # fmt: skip
_NAME_SPLIT: Final = re.compile(r"[^0-9A-Za-z]+")
_CASE_BOUNDARY: Final = re.compile(
    r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[A-Za-z])(?=[0-9])|(?<=[0-9])(?=[A-Za-z])"
)
# A pair inside a value: a quoted or a bare key, then ``=`` or ``:``.
_PAIR_KEY: Final = re.compile(
    r"(?:\"([^\"]{1,128})\"|'([^']{1,128})'|([0-9A-Za-z_.\-]+(?: [0-9A-Za-z_.\-]+)?))\s*[=:]"
)
_LONG_FLAG: Final = re.compile(r"(?:^|(?<=[\s\"'=]))--([A-Za-z][0-9A-Za-z_.\-]*)\s+(?=\S)")
_SHORT_P: Final = re.compile(r"(?:^|(?<=[\s\"'=]))-p(?:\s+(?=\S)|(?=[^\s=-]))")
_ORACLE: Final = re.compile(
    r"(?:^|(?<=[\s=:\"']))[A-Za-z][0-9A-Za-z_$#.\-]*/[^\s/@\"':]+@(?!sha[0-9]+:)\S"
)
_URL_USERINFO: Final = re.compile(r"(?i)[a-z][a-z0-9+.\-]*://[^/?#\s]*@")
_KEY_SHAPES: Final = re.compile(
    r"(sk|pk|rk)_(live|test)_[0-9A-Za-z]{8,}|sk-[0-9A-Za-z_\-]{16,}|A(KIA|SIA)[0-9A-Z]{16}"
    r"|gh[pousr]_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{20,}|xox[abprs]-[0-9A-Za-z\-]{10,}"
    r"|AIza[0-9A-Za-z_\-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|eyJ[0-9A-Za-z_\-]{8,}\.eyJ[0-9A-Za-z_\-]{8,}\."
    r"|(?i:\b(?:bearer|basic)\s+)(?=[^\s]*[0-9+/=])[0-9A-Za-z+/=._~\-]{6,}"
)
_TOKEN: Final = re.compile(r"[0-9A-Za-z+/=_\-]{20,}")
_ENTROPY_BITS: Final = 3.5
REDACTED: Final = "[redacted]"
_PG_SERVER_VERSION: Final = re.compile(r"[1-9][0-9]{4,5}")


class CompatibilityRefused(ValueError):
    """Reliance refused: ``code`` names why, ``component`` which entry (or ``None``)."""

    def __init__(self, code: str, component: str | None = None) -> None:
        super().__init__(f"{code}: {component}")
        self.code, self.component = code, component


@dataclass(frozen=True, slots=True)
class RoleObservation:
    name: str
    exists: bool
    superuser: bool
    bypass_rls: bool
    # A superuser or BYPASSRLS role reachable by membership (or SET ROLE), by name.
    reaches: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Entry:
    component: str
    kind: str
    candidate: str | None
    locked: str | None
    observed: str | None
    state: str
    reason: str | None

    def wire(self) -> dict[str, Any]:
        return {
            "component": self.component,
            "kind": self.kind,
            "candidate": self.candidate,
            "locked": self.locked,
            "observed": self.observed,
            "state": self.state,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class CompatibilityMatrix:
    """A matrix of one evidence class. Its constructor refuses a class this package may not
    mint (``evidence.require_mintable``: ``staging``, ``live`` and ``human`` need their owner
    seams, D-OPS04-11), so a matrix built directly claims no more than ``build_matrix`` could
    (ADR-223 §6); ``require_verified`` checks the class again."""

    entries: tuple[Entry, ...]
    lock_digest: str | None
    evidence_class: str

    def __post_init__(self) -> None:
        require_mintable(self.evidence_class)

    def entry(self, component: str) -> Entry | None:
        return next((e for e in self.entries if e.component == component), None)

    def wire(self) -> dict[str, Any]:
        return {
            "evidence_class": self.evidence_class,
            "lock_digest": self.lock_digest,
            "entries": [e.wire() for e in self.entries],
            "planes": [
                {"name": p.name, "canonical_authority": p.canonical_authority}
                for p in PLANES.values()
            ],
        }

    @property
    def digest(self) -> str:
        return hashlib.sha256(encode(self.wire())).hexdigest()


def locked_packages(lock: bytes) -> dict[str, str]:
    """``{name: version}`` of every ``[[package]]`` in ``uv.lock`` bytes."""
    document = tomllib.loads(lock.decode("utf-8"))
    packages = document.get("package", [])
    return {p["name"]: p["version"] for p in packages if "name" in p and "version" in p}


def observe_runtime() -> str | None:
    """The running interpreter's exact version, or ``None`` for anything but CPython."""
    if sys.implementation.name != "cpython":
        return None
    major, minor, micro = sys.version_info[:3]
    return f"{major}.{minor}.{micro}"


def observe_installed(names: Iterable[str]) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for name in names:
        try:
            found[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            found[name] = None
    return found


def observe_database(conn: Any) -> dict[str, str | None]:
    """The server's major version and the installed PostGIS version through ``conn``."""
    with conn.cursor() as cur:
        cur.execute("SELECT current_setting('server_version_num')")
        raw = cur.fetchone()[0]
        cur.execute("SELECT extversion FROM pg_catalog.pg_extension WHERE extname = 'postgis'")
        row = cur.fetchone()
    major = (
        str(int(raw) // 10000) if type(raw) is str and _PG_SERVER_VERSION.fullmatch(raw) else None
    )
    return {"postgresql": major, "postgis": None if row is None else str(row[0])}


_ROLE: Final = (
    "SELECT r.rolsuper, r.rolbypassrls, ARRAY(SELECT p.rolname FROM pg_catalog.pg_roles p"
    "  WHERE p.oid <> r.oid AND (p.rolsuper OR p.rolbypassrls)"
    "  AND pg_catalog.pg_has_role(r.oid, p.oid, 'MEMBER') ORDER BY p.rolname)"
    " FROM pg_catalog.pg_roles r WHERE r.rolname = %s"
)


def observe_roles(conn: Any, names: Iterable[str]) -> tuple[RoleObservation, ...]:
    """Each role's own attributes and the superuser or BYPASSRLS roles it reaches by
    membership, direct or indirect (``pg_has_role(..., 'MEMBER')`` ignores the inherit and
    set options, so a role that may ``SET ROLE`` to one reaches it)."""
    out = []
    with conn.cursor() as cur:
        for name in names:
            cur.execute(_ROLE, (name,))
            row = cur.fetchone()
            if row is None:
                out.append(RoleObservation(name, False, False, False))
            else:
                reached = tuple(str(r) for r in (row[2] or ()))
                out.append(RoleObservation(name, True, row[0] is True, row[1] is True, reached))
    return tuple(out)


def _package(candidate: Candidate, locked: str | None, installed: str | None) -> Entry:
    def entry(state: str, reason: str | None) -> Entry:
        return Entry(candidate.component, candidate.kind, candidate.pin, locked, installed, state,
                     reason)  # fmt: skip

    if candidate.distribution is None:
        return entry(CANDIDATE_ONLY, "distribution_unselected")
    if locked is None:
        return entry(CANDIDATE_ONLY, "not_locked")
    if locked != candidate.pin:
        return entry(MISMATCH, "lock_differs_from_candidate")
    if installed is None:
        return entry(UNKNOWN, "not_installed")
    if installed != locked:
        return entry(MISMATCH, "installed_differs_from_lock")
    return entry(VERIFIED, None)


def _observed(candidate: Candidate, observed: str | None, declared: str | None = None) -> Entry:
    def entry(state: str, reason: str | None) -> Entry:
        return Entry(candidate.component, candidate.kind, candidate.pin, declared, observed, state,
                     reason)  # fmt: skip

    if observed is None:
        return entry(UNKNOWN, "unobserved")
    if candidate.kind == "extension":
        matches = observed == candidate.pin or observed.startswith(candidate.pin + ".")
    else:
        matches = observed == candidate.pin
    if not matches:
        return entry(MISMATCH, "observed_differs_from_candidate")
    if declared is not None and declared != observed:
        return entry(MISMATCH, "declared_differs_from_observed")
    return entry(VERIFIED, None)


def _role(role: RoleObservation) -> Entry:
    def entry(state: str, reason: str | None) -> Entry:
        return Entry(f"role:{role.name}", "role", "nosuperuser nobypassrls", None,
                     None if not role.exists else
                     ("superuser" if role.superuser else "nosuperuser")
                     + (" bypassrls" if role.bypass_rls else " nobypassrls"),
                     state, reason)  # fmt: skip

    if not role.exists:
        return entry(UNKNOWN, "role_absent")
    if role.superuser:
        return entry(MISMATCH, "role_superuser")
    if role.bypass_rls:
        return entry(MISMATCH, "role_bypasses_rls")
    if role.reaches:
        return entry(MISMATCH, "role_reaches_privileged")
    return entry(VERIFIED, None)


def _entropy(text: str) -> float:
    counts: dict[str, int] = {}
    for char in text:
        counts[char] = counts.get(char, 0) + 1
    size = len(text)
    return -sum(n / size * math.log2(n / size) for n in counts.values())


def name_tokens(name: str) -> tuple[str, ...]:
    """The lower-cased tokens of a configuration name or pair key (module docstring)."""
    return tuple(
        token.lower()
        for part in _NAME_SPLIT.split(name)
        for token in _CASE_BOUNDARY.split(part)
        if token
    )


def secret_name(name: str) -> bool:
    """Whether a name or pair key has a token of ``SECRET_TOKENS``."""
    return not SECRET_TOKENS.isdisjoint(name_tokens(name))


def _password_context(name: str, value: str) -> bool:
    return not PASSWORD_CONTEXT.isdisjoint((*name_tokens(name), *name_tokens(value)))


def secret_reason(name: str, value: str | None) -> str | None:
    """Why a configuration entry is secret-like (``name``, ``url_userinfo``, ``key_value_pair``,
    ``flag``, ``oracle_credential``, ``key_shape``, ``high_entropy``; module docstring), or
    ``None``; an entry without a value carries no secret."""
    if value is None:
        return None
    if secret_name(name):
        return "name"
    if type(value) is not str:
        return "value_not_text"
    if _URL_USERINFO.search(value):
        return "url_userinfo"
    if any(secret_name("".join(key)) for key in _PAIR_KEY.findall(value)):
        return "key_value_pair"
    if any(secret_name(flag) for flag in _LONG_FLAG.findall(value)):
        return "flag"
    if _SHORT_P.search(value) and _password_context(name, value):
        return "flag"
    if _ORACLE.search(value):
        return "oracle_credential"
    if _KEY_SHAPES.search(value):
        return "key_shape"
    for token in _TOKEN.findall(value):
        mixed = any(c.isdigit() for c in token) and any(c.isalpha() for c in token)
        if mixed and _entropy(token) >= _ENTROPY_BITS:
            return "high_entropy"
    return None


def _configuration(name: str, value: str | None) -> Entry:
    why = secret_reason(name, value)
    if why is not None:
        # The value itself is never recorded: a marker and the reason only.
        return Entry(f"config:{name}", "configuration", None, None, REDACTED, MISMATCH,
                     f"secret_value_in_configuration:{why}")  # fmt: skip
    return Entry(f"config:{name}", "configuration", None, None, value, VERIFIED, None)


def build_matrix(
    *,
    lock: bytes | None,
    python_version_file: str | None,
    runtime: str | None,
    installed: Mapping[str, str | None],
    database: Mapping[str, str | None] | None = None,
    roles: Iterable[RoleObservation] = (),
    configuration: Mapping[str, str | None] | None = None,
    evidence_class: str = FIXTURE,
) -> CompatibilityMatrix:
    """The matrix of exactly these observations (module docstring)."""
    require_mintable(evidence_class)
    packages = {} if lock is None else locked_packages(lock)
    entries: list[Entry] = []
    for candidate in CANDIDATES:
        if candidate.kind == "package":
            name = candidate.distribution
            entries.append(
                _package(
                    candidate,
                    None if name is None else packages.get(name),
                    None if name is None else installed.get(name),
                )
            )
        elif candidate.kind == "runtime":
            declared = None if python_version_file is None else python_version_file.strip()
            entries.append(_observed(candidate, runtime, declared))
        else:
            seen = None if database is None else database.get(candidate.component)
            entries.append(_observed(candidate, seen))
    entries.extend(_role(role) for role in roles)
    entries.extend(_configuration(n, v) for n, v in sorted((configuration or {}).items()))
    digest = None if lock is None else hashlib.sha256(lock).hexdigest()
    return CompatibilityMatrix(tuple(entries), digest, evidence_class)


def require_verified(
    matrix: CompatibilityMatrix, components: Iterable[str], *, evidence_class: str
) -> None:
    """Refuse reliance unless the matrix is of exactly ``evidence_class`` and every named
    component is ``verified`` (an absent component is refused). A matrix whose class this package
    may not mint (however it was built) is refused (``evidence_owner_unconnected``)."""
    if type(matrix) is not CompatibilityMatrix:
        raise CompatibilityRefused("matrix_not_minted")
    try:
        require_mintable(matrix.evidence_class)
    except EvidenceClassError:
        raise CompatibilityRefused("evidence_owner_unconnected") from None
    if not satisfies(matrix.evidence_class, evidence_class):
        raise CompatibilityRefused("evidence_class_mismatch")
    for component in components:
        entry = matrix.entry(component)
        if entry is None:
            raise CompatibilityRefused("component_absent", component)
        if entry.state != VERIFIED:
            raise CompatibilityRefused(f"component_{entry.state}", component)


def require_canonical_authority(plane: str) -> Plane:
    """The plane when it holds canonical authority; an isolated or unknown plane is refused."""
    found = PLANES.get(plane)
    if found is None:
        raise CompatibilityRefused("plane_unknown", plane)
    if not found.canonical_authority:
        raise CompatibilityRefused("plane_not_canonical", plane)
    return found


__all__ = [
    "CANDIDATES",
    "CANDIDATE_ONLY",
    "MISMATCH",
    "PASSWORD_CONTEXT",
    "PLANES",
    "REDACTED",
    "SECRET_TOKENS",
    "STATES",
    "UNKNOWN",
    "VERIFIED",
    "Candidate",
    "CompatibilityMatrix",
    "CompatibilityRefused",
    "Entry",
    "Plane",
    "RoleObservation",
    "build_matrix",
    "locked_packages",
    "name_tokens",
    "observe_database",
    "observe_installed",
    "observe_roles",
    "observe_runtime",
    "require_canonical_authority",
    "require_verified",
    "secret_name",
    "secret_reason",
]
