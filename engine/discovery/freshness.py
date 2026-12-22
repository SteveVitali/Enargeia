"""Per-field metadata freshness of catalog objects, and metadata check drafts (C201 §6, I09).

``MetadataFreshness`` keeps, per realm, tenant and catalog object, the chain of C201
``MetadataObservation`` records made by that tenant's discovery acts, the retention state of each
representation body, the row-evidence clock (the acquisition owner's, never written here) and the
typed impact events. The rules:

* **A 304 revalidates only the exact retained representation.** A ``not_modified`` answer renews
  the fields of the latest observation only when the conditional request carried exactly that
  observation's validator and its body is still retained and usable; then each field's
  ``last_checked_at`` and ``next_due_at`` advance and a field that was current (or had become
  stale) is current again for the check contract. An unknown, omitted or restricted field is never
  upgraded. Otherwise (no prior observation, another validator, an expired or deleted body) the
  304 renews nothing: every field is ``unknown`` and the observation says why
  (``validator_scope_mismatch`` or ``prior_body_unavailable``): semantic reuse is unavailable until
  the representation is acquired again under a new permitted request.
* **Row freshness is never claimed.** Every observation has ``row_freshness_claim: false`` and the
  row-evidence clock is not read or written by a metadata check (``row_observed_at`` is the
  acquisition owner's seam).
* **Drift yields a typed event.** A new representation whose download locator, schema, rights,
  grain, key, time or coverage field changed records a ``MetadataImpactEvent`` naming the changed
  selectors and both observations; a catalog-only change (a title) records none.
* A failed or unavailable check is not a successful check: fields become ``unknown`` and their
  ``last_checked_at`` stays; a restricted answer marks them ``restricted``.

Metadata check drafts are closed E201 ``MetadataCheckDraft`` versions: immutable, the draft head
changed only by an exact ``expected_previous`` compare-and-set (E201 ``x-authoring-storage``).
In process (D-DISC02-1).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

from .documents import record_digest
from .records import DiscoveryRefusal
from .sources import Fetched, FieldValue
from .vocabulary import CHECK_KIND, IMPACT_FIELDS, SCHEMA_VERSION

E201_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1"
CHECK_SCHEMA: Final = E201_SCHEMA + "#/$defs/MetadataCheckDraft"
RECHECK_AFTER: Final = timedelta(days=1)
_STATED: Final = frozenset({"present", "explicit_null", "empty_string", "xml_nil"})


def _time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class Observation:
    """One recorded metadata observation of a catalog object by one tenant."""

    observation_id: str
    object_id: str
    tenant_id: str
    document: Mapping[str, Any] = field(repr=False)
    representation: str | None
    validator: str | None
    at: datetime
    omissions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ImpactEvent:
    """A typed metadata impact event: the changed impactful selectors between two observations."""

    event_id: str
    object_id: str
    tenant_id: str
    selectors: tuple[str, ...]
    before: str
    after: str
    at: datetime


@dataclass(frozen=True, slots=True)
class CheckVersion:
    """One immutable ``MetadataCheckDraft`` version."""

    artifact_id: str
    number: str
    digest: str
    body: Mapping[str, Any] = field(repr=False)
    tenant_id: str
    author: str
    at: datetime
    previous: tuple[str, str] | None  # (version, digest) it replaced


class MetadataFreshness:
    """The metadata freshness book (module docstring). One lock serializes every change."""

    def __init__(self, new_id: Callable[[str], str], recheck_after: timedelta = RECHECK_AFTER):
        self._lock = threading.Lock()
        self._new_id = new_id
        self._recheck_after = recheck_after
        self._chains: dict[tuple[str, str, str], list[Observation]] = {}
        self._bodies: dict[tuple[str, str, str], bool] = {}
        self._rows: dict[tuple[str, str, str], datetime] = {}
        self._impacts: list[tuple[str, ImpactEvent]] = []
        self._checks: dict[tuple[str, str], list[CheckVersion]] = {}

    # --- reads --------------------------------------------------------------------------------

    def chain(self, realm: str, tenant_id: str, object_id: str) -> tuple[Observation, ...]:
        with self._lock:
            return tuple(self._chains.get((realm, tenant_id, object_id), ()))

    def latest(self, realm: str, tenant_id: str, object_id: str) -> Observation | None:
        chain = self.chain(realm, tenant_id, object_id)
        return chain[-1] if chain else None

    def retained_validator(self, realm: str, tenant_id: str, object_id: str) -> str | None:
        """The validator a conditional request may carry: the latest observation's, only while
        its representation body is retained and usable."""
        with self._lock:
            chain = self._chains.get((realm, tenant_id, object_id), [])
            if not chain or chain[-1].representation is None:
                return None
            usable = self._bodies.get((realm, tenant_id, chain[-1].representation), False)
            return chain[-1].validator if usable else None

    def body_usable(self, realm: str, tenant_id: str, representation: str) -> bool:
        with self._lock:
            return self._bodies.get((realm, tenant_id, representation), False)

    def impacts(self, realm: str, tenant_id: str) -> tuple[ImpactEvent, ...]:
        with self._lock:
            return tuple(e for r, e in self._impacts if r == realm and e.tenant_id == tenant_id)

    def row_observed_at(self, realm: str, tenant_id: str, object_id: str) -> datetime | None:
        """The row-evidence clock of the object (the acquisition owner's; never a metadata
        check's)."""
        with self._lock:
            return self._rows.get((realm, tenant_id, object_id))

    # --- owner seams --------------------------------------------------------------------------

    def record_row_observation(
        self, realm: str, tenant_id: str, object_id: str, at: datetime
    ) -> None:
        """The acquisition owner's seam: a successful row acquisition of the object at ``at``."""
        with self._lock:
            self._rows[(realm, tenant_id, object_id)] = at

    def expire_body(self, realm: str, tenant_id: str, representation: str) -> None:
        """The retention owner's seam: the representation body expired or was deleted."""
        with self._lock:
            self._bodies[(realm, tenant_id, representation)] = False

    # --- observations -------------------------------------------------------------------------

    def record(
        self,
        realm: str,
        tenant_id: str,
        object_ref: Mapping[str, Any],
        request_validator: str | None,
        fetched: Fetched,
        started: datetime,
        now: datetime,
        retention_ref: Mapping[str, Any],
        producer_id: str,
    ) -> tuple[Observation, ImpactEvent | None]:
        """Record what one metadata read of the catalog object answered (module docstring)."""
        object_id = str(object_ref["id"])
        key = (realm, tenant_id, object_id)
        with self._lock:
            chain = self._chains.setdefault(key, [])
            previous = chain[-1] if chain else None
            observation_id = self._new_id("metadata-observation")
            evidence = {"kind": "metadata_observation", "id": observation_id, "locator_id": None}
            omissions: list[str] = []
            representation, validator = fetched.representation_digest, fetched.validator
            result = fetched.http_result
            prior = [] if previous is None else list(previous.document["fields"])
            if result == "new_representation":
                fields = [self._fresh(v, prior, evidence, now) for v in fetched.fields]
                if representation is not None:
                    self._bodies[(realm, tenant_id, representation)] = fetched.body_retained
            elif result == "not_modified":
                representation = None if previous is None else previous.representation
                validator = request_validator
                usable = (
                    previous is not None
                    and previous.representation is not None
                    and self._bodies.get((realm, tenant_id, previous.representation), False)
                )
                if (
                    previous is None
                    or request_validator is None
                    or request_validator != previous.validator
                ):
                    omissions.append("validator_scope_mismatch")
                    fields = [_mark(f, "unknown") for f in prior]
                elif not usable:
                    omissions.append("prior_body_unavailable")
                    fields = [_mark(f, "unknown") for f in prior]
                else:
                    fields = [self._revalidated(f, evidence, now) for f in prior]
            else:
                representation = None if previous is None else previous.representation
                verdict = "restricted" if result == "restricted" else "unknown"
                omissions.append(f"check_{result}")
                fields = [_mark(f, verdict) for f in prior]
            document = {
                "envelope": {
                    "id": observation_id,
                    "schema_version": SCHEMA_VERSION,
                    "recorded_at": _time(now),
                    "producer_id": producer_id,
                    "retention_ref": dict(retention_ref),
                    "input_refs": [],
                },
                "object_ref": dict(object_ref),
                "representation_ref": None
                if representation is None
                else {
                    "kind": "source_observation",
                    "id": "representation-" + representation[:32],
                    "locator_id": None,
                },
                "observation_interval_start": _time(started),
                "observation_interval_end": _time(now),
                "fields": fields,
                "http_result": result,
                "validator": validator,
                "validator_variant_fingerprint": None
                if fetched.variant is None or result != "new_representation"
                else {"algorithm": "sha256", "hex": fetched.variant, "subject": "original_bytes"},
                "previous_observation_id": None if previous is None else previous.observation_id,
                "row_freshness_claim": False,
            }
            observation = Observation(
                observation_id, object_id, tenant_id, document, representation, validator, now,
                tuple(omissions),
            )  # fmt: skip
            impact = None
            if result == "new_representation" and previous is not None:
                changed = _changed(prior, fields) & IMPACT_FIELDS
                if changed:
                    impact = ImpactEvent(
                        self._new_id("metadata-impact"), object_id, tenant_id,
                        tuple(sorted(changed)), previous.observation_id, observation_id, now,
                    )  # fmt: skip
                    self._impacts.append((realm, impact))
            chain.append(observation)
            return observation, impact

    def _fresh(
        self,
        value: FieldValue,
        prior: list[Mapping[str, Any]],
        evidence: Mapping[str, Any],
        now: datetime,
    ) -> dict[str, Any]:
        before = next((f for f in prior if f["selector"] == value.selector), None)
        same = before is not None and (before["literal"], before["value_state"]) == (
            value.literal,
            value.value_state,
        )
        if value.value_state in _STATED:
            verdict = "current_for_check_contract"
        elif value.value_state == "policy_omitted":
            verdict = "restricted"
        else:
            verdict = "unknown"
        changed_at = (before or {}).get("last_changed_at") if same else (
            None if before is None else _time(now)
        )  # fmt: skip
        return {
            "selector": value.selector,
            "value_state": value.value_state,
            "literal": value.literal,
            "native_type": value.native_type,
            "source_clock": None
            if value.source_modified is None
            else {
                "literal": value.source_modified,
                "role": "source_asserted_modified",
                "precision": "unknown",
                "timezone": None,
                "basis": "source_assertion",
                "evidence_refs": [dict(evidence)],
            },
            "observed_at": _time(now),
            "last_checked_at": _time(now),
            "last_changed_at": changed_at,
            "next_due_at": _time(now + self._recheck_after),
            "evidence_refs": [dict(evidence)],
            "freshness": verdict,
        }

    def _revalidated(
        self, before: Mapping[str, Any], evidence: Mapping[str, Any], now: datetime
    ) -> dict[str, Any]:
        renewed = dict(before)
        renewed["last_checked_at"] = _time(now)
        renewed["next_due_at"] = _time(now + self._recheck_after)
        renewed["evidence_refs"] = [*before["evidence_refs"], dict(evidence)]
        if before["freshness"] in ("current_for_check_contract", "stale"):
            renewed["freshness"] = "current_for_check_contract"
        return renewed

    # --- metadata check drafts ----------------------------------------------------------------

    def check(self, realm: str, artifact_id: str) -> tuple[CheckVersion, ...]:
        with self._lock:
            return tuple(self._checks.get((realm, artifact_id), ()))

    def append_check(
        self,
        realm: str,
        tenant_id: str,
        body: Mapping[str, Any],
        expected_previous: tuple[str, str, str] | None,
        author: str,
        now: datetime,
    ) -> CheckVersion:
        """Append a draft version: a new draft (``expected_previous`` ``None``) or the next
        version of the draft whose head is exactly ``(id, version, digest)``."""
        with self._lock:
            if expected_previous is None:
                artifact_id = self._new_id("metadata-check")
                versions: list[CheckVersion] = []
                previous = None
            else:
                artifact_id, version, digest = expected_previous
                versions = self._checks.get((realm, artifact_id), [])
                if not versions or versions[0].tenant_id != tenant_id:
                    raise DiscoveryRefusal("absent", "metadata_check_absent")
                head = versions[-1]
                if (head.number, head.digest) != (version, digest):
                    raise DiscoveryRefusal("conflict", "metadata_check_head_stale")
                previous = (head.number, head.digest)
            number = str(len(versions) + 1)
            digest = record_digest(CHECK_KIND, artifact_id, number, CHECK_SCHEMA, body)
            created = CheckVersion(
                artifact_id, number, digest, dict(body), tenant_id, author, now, previous
            )
            self._checks.setdefault((realm, artifact_id), []).append(created)
            return created


def _mark(before: Mapping[str, Any], verdict: str) -> dict[str, Any]:
    marked = dict(before)
    if before["freshness"] != "restricted" or verdict == "restricted":
        marked["freshness"] = verdict
    return marked


def _changed(before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]) -> set[str]:
    old = {f["selector"]: (f["value_state"], f["literal"]) for f in before}
    new = {f["selector"]: (f["value_state"], f["literal"]) for f in after}
    return {s for s in old.keys() | new.keys() if old.get(s) != new.get(s)}
