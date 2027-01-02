"""The license inventory and the exact public-artifact release control (ADR-220 §7; OPS04 AC5;
REQ-POL-0010; G7).

``LicenseInventory`` keeps three separate inventories, ``software`` (code, schema, docs and
dependencies), ``data`` and ``fixture``: an entry is keyed by its category, so a software license
never stands for a data or fixture right. A software entry names its SPDX license expression or
``None`` (unknown). A data or fixture entry names its rights decision reference and whether that
decision permits public release (``None``: unknown). ``software_from_lock`` builds the software
inventory from ``uv.lock`` with every license unknown until an owner records it (the lock carries
no license data).

``check_public_artifact(manifest, inventory, authorization, now)`` is the one release control at
the exact public trigger. It refuses (every reason found):

* a manifest that lists no file (``manifest_empty``), lists one path twice once normalized
  (``file_repeated``), or whose file digests do not reproduce its artifact digest
  (``artifact_digest_mismatch``; ``manifest_digest``: SHA-256 of the codec bytes of the sorted
  ``[normalized path, file digest]`` pairs) (ADR-222 §5);
* a file under a restricted path (``RESTRICTED_PATHS``: the held C11 and D2-P31 trees, matched
  on the normalized path: backslashes as ``/``, ``//``, ``.`` and ``..`` collapsed, format
  characters such as zero-width spaces removed, compared case-insensitively, so a spelling a
  case-insensitive filesystem resolves to a held file is held too; ``normalize_path``) or
  outside every inventory (``restricted_data``, ``file_uninventoried``);
* a file whose declared category is not the one its path shows (``category_mismatch``), or
  whose path shows none (``category_unknown``). ``path_category`` (ADR-223 §8): a
  ``fixture``/``fixtures`` directory is fixture; any suffix of the file name in
  ``DATA_EXTENSIONS`` (so compound names such as ``.csv.gz`` too), wherever the file sits, or a
  ``data`` directory is data; a final suffix in ``SOFTWARE_EXTENSIONS`` or a name in
  ``SOFTWARE_NAMES`` is software; anything else is ``None``, refused, never software by
  default. So a data file never rides a software license entry;
* a secret-bearing locator (credentials in a URL, a token or key parameter, an environment or
  key file; ``secret_bearing_locator``);
* a data or fixture file without a recorded rights decision that permits public release
  (``data_rights_unpermitted``, ``sample_unpermitted``), a software file whose license is unknown
  (``license_unknown``);
* any customer or payment product (``product_not_activated``: none is activated);
* no publication authorization, or one that is not for exactly this artifact digest, has
  expired, or whose publisher is the deployer (``publication_unauthorized``,
  ``publication_artifact_mismatch``, ``publication_expired``, ``publisher_is_deployer``).

Public G7 activation is conditional: no production publication owner exists, so the shipped
``NO_PUBLICATION`` source answers no authorization and every public artifact is refused.
Fixture layer only (D-OPS04-5).
"""

from __future__ import annotations

import hashlib
import posixpath
import re
import threading
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Protocol

from engine.codec import encode

from .compatibility import locked_packages

CATEGORIES: Final = ("software", "data", "fixture")
RESTRICTED_PATHS: Final = (
    re.compile(r"(^|/)docs/research/C11_artifacts/(.+/)?private(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)docs/research/D2_artifacts/private(/|$)", re.IGNORECASE),
)
DATA_EXTENSIONS: Final = frozenset(
    {".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".parquet", ".sql", ".zip", ".gz", ".xlsx",
     ".geojson", ".sqlite", ".db", ".arrow", ".feather", ".xls", ".avro", ".orc", ".dta", ".sav",
     ".tar", ".tgz", ".bz2", ".xz", ".zst", ".7z", ".dump", ".bak", ".pickle", ".pkl", ".npy",
     ".npz", ".h5", ".hdf5", ".sqlite3", ".duckdb", ".xml", ".kml", ".shp", ".gpkg"}
)  # fmt: skip
# Source, configuration and documentation of the software itself (the final suffix).
SOFTWARE_EXTENSIONS: Final = frozenset(
    {".py", ".pyi", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".css", ".html", ".md",
     ".rst", ".txt", ".toml", ".cfg", ".ini", ".yaml", ".yml", ".sh", ".lock", ".typed",
     ".svg", ".map"}
)  # fmt: skip
# Extensionless files of the software itself (the whole name, case-folded).
SOFTWARE_NAMES: Final = frozenset(
    {"license", "licence", "notice", "readme", "makefile", "dockerfile", "copying", "authors",
     ".gitignore", ".python-version", ".node-version"}
)  # fmt: skip
_SECRET_LOCATOR: Final = (
    re.compile(r"[a-z][a-z0-9+.-]*://[^/@\s]+:[^/@\s]*@", re.IGNORECASE),
    re.compile(
        r"[?&](access_token|token|api_key|apikey|key|secret|password|sig|signature)=", re.IGNORECASE
    ),
    re.compile(r"(^|/)\.env(\.|$)|(^|/)[^/]*credentials[^/]*$|\.(pem|key|p12|pfx)$", re.IGNORECASE),
)


class LicenseRefused(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class LicenseEntry:
    category: str
    name: str
    version: str
    license_id: str | None  # software: an SPDX expression, None unknown
    rights_decision_ref: str | None  # data/fixture: the recorded rights decision
    permits_public: bool | None  # data/fixture: what that decision says; None unknown


@dataclass(frozen=True, slots=True)
class ArtifactFile:
    path: str
    digest: str
    category: str
    entry_name: str
    entry_version: str
    locator: str | None = None


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    artifact_digest: str
    files: tuple[ArtifactFile, ...]
    deployer_id: str
    products: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PublicationAuthorization:
    artifact_digest: str
    publisher_id: str
    destination: str
    expires_at: datetime


class PublicationSource(Protocol):
    def authorization(self, artifact_digest: str) -> PublicationAuthorization | None: ...


class _NoPublication:
    def authorization(self, artifact_digest: str) -> PublicationAuthorization | None:
        return None


NO_PUBLICATION: Final[PublicationSource] = _NoPublication()


class LicenseInventory:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str, str], LicenseEntry] = {}

    def record(self, entry: LicenseEntry) -> None:
        if entry.category not in CATEGORIES:
            raise LicenseRefused("category_unknown")
        if entry.category == "software":
            if entry.rights_decision_ref is not None or entry.permits_public is not None:
                raise LicenseRefused("software_entry_with_data_rights")
        elif entry.license_id is not None:
            raise LicenseRefused("data_entry_with_software_license")
        key = (entry.category, entry.name, entry.version)
        with self._lock:
            known = self._entries.get(key)
            if known is not None and known != entry:
                raise LicenseRefused("entry_recorded")
            self._entries[key] = entry

    def entry(self, category: str, name: str, version: str) -> LicenseEntry | None:
        with self._lock:
            return self._entries.get((category, name, version))

    def entries(self, category: str) -> tuple[LicenseEntry, ...]:
        with self._lock:
            return tuple(e for k, e in sorted(self._entries.items()) if k[0] == category)


def software_from_lock(lock: bytes, inventory: LicenseInventory) -> int:
    """Record every locked package as a software entry with its license unknown."""
    count = 0
    for name, version in sorted(locked_packages(lock).items()):
        inventory.record(LicenseEntry("software", name, version, None, None, None))
        count += 1
    return count


def normalize_path(path: str) -> str:
    """The path as matching sees it (module docstring): NFKC, format characters removed,
    backslashes as ``/``, ``//``, ``.`` and ``..`` collapsed, case folded."""
    text = unicodedata.normalize("NFKC", path)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf").replace("\\", "/")
    collapsed = posixpath.normpath(text) if text else text
    return collapsed.lstrip("/").casefold()


def path_category(path: str) -> str | None:
    """The inventory category a file's path shows, or ``None`` when it shows none (module
    docstring)."""
    parts = normalize_path(path).split("/")
    name = parts[-1]
    if any(p in ("fixture", "fixtures") for p in parts[:-1]):
        return "fixture"
    suffixes = _suffixes(name)
    if any(x in DATA_EXTENSIONS for x in suffixes) or "data" in parts[:-1]:
        return "data"
    if (suffixes and suffixes[-1] in SOFTWARE_EXTENSIONS) or name in SOFTWARE_NAMES:
        return "software"
    return None


def _suffixes(name: str) -> list[str]:
    """Every ``.suffix`` of a (normalized) file name after its stem: ``a.csv.gz`` has
    ``.csv`` and ``.gz``; a leading dot is part of the name (``.env`` has none)."""
    body = name.lstrip(".")
    return ["." + x for x in body.split(".")[1:] if x]


def manifest_digest(files: Iterable[ArtifactFile]) -> str:
    """The artifact digest a manifest's files reproduce (module docstring)."""
    pairs = sorted([normalize_path(f.path), f.digest] for f in files)
    return hashlib.sha256(encode(pairs)).hexdigest()


def _restricted(path: str) -> bool:
    normalized = normalize_path(path)
    return any(p.search(normalized) for p in RESTRICTED_PATHS)


def _secret(text: str) -> bool:
    return any(p.search(text) for p in _SECRET_LOCATOR)


def _file_reasons(file: ArtifactFile, inventory: LicenseInventory) -> list[str]:
    reasons = []
    if _restricted(file.path) or (file.locator is not None and _restricted(file.locator)):
        reasons.append("restricted_data")
    if _secret(file.path) or (file.locator is not None and _secret(file.locator)):
        reasons.append("secret_bearing_locator")
    if file.category not in CATEGORIES:
        return [*reasons, "file_uninventoried"]
    shown = path_category(file.path)
    if shown is None:
        reasons.append("category_unknown")
    elif shown != file.category:
        reasons.append("category_mismatch")
    entry = inventory.entry(file.category, file.entry_name, file.entry_version)
    if entry is None:
        return [*reasons, "file_uninventoried"]
    if file.category == "software":
        if entry.license_id is None:
            reasons.append("license_unknown")
    elif entry.rights_decision_ref is None or entry.permits_public is not True:
        reasons.append(
            "data_rights_unpermitted" if file.category == "data" else "sample_unpermitted"
        )
    return reasons


def check_public_artifact(
    manifest: ArtifactManifest,
    inventory: LicenseInventory,
    publications: PublicationSource,
    now: datetime,
) -> tuple[str, ...]:
    """Every reason ``manifest`` may not be published now (empty: it may; module docstring)."""
    reasons: list[str] = []
    if not manifest.files:
        reasons.append("manifest_empty")
    paths = [normalize_path(f.path) for f in manifest.files]
    if len(set(paths)) != len(paths):
        reasons.append("file_repeated")
    if manifest_digest(manifest.files) != manifest.artifact_digest:
        reasons.append("artifact_digest_mismatch")
    for file in manifest.files:
        reasons += _file_reasons(file, inventory)
    if manifest.products:
        reasons.append("product_not_activated")
    try:
        authorization = publications.authorization(manifest.artifact_digest)
    except Exception:
        authorization = None
    if type(authorization) is not PublicationAuthorization:
        reasons.append("publication_unauthorized")
    else:
        if authorization.artifact_digest != manifest.artifact_digest:
            reasons.append("publication_artifact_mismatch")
        if not now < authorization.expires_at:
            reasons.append("publication_expired")
        if authorization.publisher_id == manifest.deployer_id:
            reasons.append("publisher_is_deployer")
    return tuple(dict.fromkeys(reasons))


def inventory_counts(
    inventory: LicenseInventory, categories: Iterable[str] = CATEGORIES
) -> dict[str, int]:
    return {c: len(inventory.entries(c)) for c in categories}


__all__ = [
    "CATEGORIES",
    "DATA_EXTENSIONS",
    "NO_PUBLICATION",
    "RESTRICTED_PATHS",
    "SOFTWARE_EXTENSIONS",
    "SOFTWARE_NAMES",
    "ArtifactFile",
    "ArtifactManifest",
    "LicenseEntry",
    "LicenseInventory",
    "LicenseRefused",
    "PublicationAuthorization",
    "PublicationSource",
    "check_public_artifact",
    "inventory_counts",
    "manifest_digest",
    "normalize_path",
    "path_category",
    "software_from_lock",
]
