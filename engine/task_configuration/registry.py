"""``TaskConfigurations``: the in-process registry of a tenant's task policies, model programs,
prompts and model observations (D-SEM03A-1).

Every record is a sequence of immutable versions with a history; a create records version 1 and
every revision appends the next, never changing a recorded one ("save is a new immutable
version, not live activation"). Nothing here activates, adopts, dispatches or evaluates: a
revision of a model program or task policy is a **challenger** version, recorded beside the
version it would replace, and inherits none of its assurance (the inspection's ``assurance_refs``
are always empty here: evaluation is SEM03B's and the independent evaluator's). Item commands are
also guarded by the shared protocol's If-Match (the record's transport ETag), so a stale preview
is 412. Every revision carries an exact typed expected head (``expected``: the head's C202
``ArtifactRef``; a prompt's is its E201 ``expected_previous``), compared with the head inside the
lock at the append (409 ``<kind>_head_changed``); the admission token never substitutes for it
(packet ``b97``, ADR-183 §3).

**Prompts** (E201 ``PromptVersion``): ``expected_previous`` is null on create
(``expected_previous_on_create``) and exactly the head's E201 ref on revise (409
``expected_previous_missing``/``expected_previous_stale``); variable names are distinct; the
input and output schema refs are versioned and resolve.

**Model programs** (C202 ``ModelProgramVersion``; AC2): the digest is ``logical-artifact/1`` over
our own configuration (provider, model ID, prompt, demonstrations, retrieval packages, schemas,
generation, tools, change policy) and the constants that say a hosted model's behaviour is not
claimed immutable: it never claims fixed hidden weights. A ``reported`` revision names its version
and observation time; an ``unknown`` or ``unavailable`` revision stays null; an observation time
is present exactly when a version or fingerprint was observed, and never in the future. The
processor authority must permit external processing now (403 ``processor_not_current``), the
prompt must be a recorded prompt version of the tenant with the same input and output schemas,
and each retrieval package an exact recorded, unretired package version. A revision that changes
the provider or model ID is recorded as a substitution (``revised:substitution``), never
invisibly.

**Observations** (C202 ``ModelCallReceipt``): ``record_receipt`` is the seam the task executor
(SEM03B) records each call's observables through; the server, not the caller, compares them with
the program version's declared identity (``observe``): a differing observable is ``changed``, an
observable the version did not declare is ``unknown``, both ``required`` revalidation under the
version's adopted change policy; nothing observed is ``unknown``/``unavailable``; otherwise
``same_observable_identity``/``not_due``, which never proves unchanged behaviour or calibration.
Revalidation follows each version's declared identity, never the order of revisions and receipts
(ADR-184 §§1-2): a requiring receipt disables for new task policies
(``model_program_revalidation_required``) every version of the record, recorded before or after
it, whose declared identity it contradicts (not observed from that version's provider, or judged
against it anything but ``same_observable_identity``), until a receipt observed later matches that
identity. A challenger declaring what was observed is released; a revert to a contradicted identity
is not.

**Task policies** (C202 ``TaskPolicyVersion``; AC1): finite and typed. The budget is an exact
current ``BudgetProfile`` (``kernel_ceiling`` reads it in the kernel's dimensions); a method that
calls no model has no model program and zero model calls and tokens, one that does has a model
program and at least one model call; tools listed need tool calls and no tools need zero; each
model program is an exact recorded version, not awaiting revalidation and with no stale
dependency, whose input and output schemas are the policy's input and result schemas, whose output
tokens fit the budget, whose tool schemas are present exactly when the policy allows tools, and
whose processor permission is current now; a model method needs input and output tokens. Every
cited ref resolves exactly (``CitedReferences``). The revalidation of each cited program version is
judged again inside the lock at the append, so a receipt recorded meanwhile is never missed
(ADR-183 §4). A policy revision whose cited programs change provider or model is recorded as a
substitution.

**Currentness.** A program's prompt, retrieval packages and cited refs, and a policy's citations,
are judged again at every read and at every citation (``program_problems``,
``policy_omissions``): a stale dependency disables the program with a named reason and nothing
stale is adopted (ADR-183 §5).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest

from .budget import KernelCeiling, kernel_ceiling
from .documents import (
    body_digest,
    decode_budget,
    decode_policy,
    decode_program,
    decode_prompt,
    decode_receipt,
    exact,
    freeze,
    parse_time,
    plain,
    prompt_digest,
    same,
    scoped_id,
    seal,
)
from .records import (
    BudgetProfiles,
    CitedReferences,
    ConfigurationRefusal,
    Event,
    ProcessorAuthority,
    RefusalKind,
    RetrievalPackages,
)
from .vocabulary import (
    DROPPABLE,
    E201_SCHEMA,
    E201_VERSION,
    MODEL_METHODS,
    OBSERVABLES,
    OBSERVATION_MEMBERS,
    POLICY_KIND,
    PROGRAM_KIND,
    PROMPT_KIND,
    RECEIPT_KIND,
    RECEIPT_SCHEMA_URI,
)

PACKAGE_KIND: Final = "DomainKnowledgePackage"
KINDS: Final = (POLICY_KIND, PROGRAM_KIND, PROMPT_KIND)
_PREFIX: Final = {POLICY_KIND: "task-policy", PROGRAM_KIND: "model-program", PROMPT_KIND: "prompt"}
_NAME: Final = {POLICY_KIND: "policy", PROGRAM_KIND: "program", PROMPT_KIND: "prompt"}


@dataclass(frozen=True, slots=True)
class RecordedVersion:
    """One immutable version. ``ref`` is its C202 ``ArtifactRef`` (a prompt's carries the E201
    contracts' schema version)."""

    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)

    @property
    def version(self) -> str:
        return str(self.ref["version"])

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class Receipt:
    """One recorded ``ModelCallReceipt`` and its identity (``ref``: an E201 ``Ref``)."""

    ref: Mapping[str, Any] = field(repr=False)
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class RecordState:
    """A frozen copy of one record: its versions, history and (a model program) its receipts and
    the versions awaiting revalidation (version -> the receipt that required it)."""

    kind: str
    record_id: str
    tenant_id: str
    versions: tuple[RecordedVersion, ...]
    events: tuple[Event, ...] = field(repr=False)
    receipts: tuple[Receipt, ...] = field(repr=False, default=())
    revalidation: Mapping[str, Mapping[str, Any]] = field(repr=False, default_factory=dict)

    @property
    def head(self) -> RecordedVersion:
        return self.versions[-1]

    def version(self, version: str) -> RecordedVersion | None:
        return next((v for v in self.versions if v.version == version), None)


@dataclass
class _Record:
    versions: list[RecordedVersion]
    events: list[Event] = field(default_factory=list)
    receipts: list[Receipt] = field(default_factory=list)
    # Derived from the receipts and each version's declared identity (``blocking``), never from
    # the order of revisions and receipts: version -> the receipt that requires its revalidation.
    revalidation: dict[str, Mapping[str, Any]] = field(default_factory=dict)

    def version(self, number: str) -> RecordedVersion | None:
        return next((v for v in self.versions if v.version == number), None)

    def matches(self, receipt: Receipt, declared: Mapping[str, Any]) -> bool:
        """Whether ``receipt`` is evidence for the identity ``declared``: observed from the same
        provider, and judged against it ``same_observable_identity`` (nothing changed, dropped or
        undeclared)."""
        observed = self.version(str(receipt._document["model_program_ref"]["version"]))
        if observed is None or observed.document()["provider"] != declared["provider"]:
            return False
        return observe(receipt.document(), declared) == ("same_observable_identity", "not_due")

    def ordered(self) -> list[Receipt]:
        """The receipts in observation order (recording order among equal instants)."""
        return sorted(self.receipts, key=_observed_at)

    def blocking(self, declared: Mapping[str, Any]) -> list[Receipt]:
        """The requiring receipts that contradict the identity ``declared`` and that no later
        receipt matching it superseded (ADR-184 §1): judged against the declared identity of
        every version, whenever it was recorded, so no record-wide answer releases an identity
        no evidence matched."""
        found: list[Receipt] = []
        for receipt in self.ordered():
            if self.matches(receipt, declared):
                found = []
            elif receipt._document["revalidation_state"] == "required":
                found.append(receipt)
        return found

    def judge(self, version: RecordedVersion) -> list[Receipt]:
        """Record whether ``version`` awaits revalidation now; its blocking receipts."""
        found = self.blocking(version.document())
        if found:
            self.revalidation[version.version] = found[0].ref
        else:
            self.revalidation.pop(version.version, None)
        return found

    def observed(self, receipt: Receipt) -> None:
        """Re-judge every version of the record after ``receipt`` was appended."""
        at = _observed_at(receipt)
        if any(_observed_at(r) > at for r in self.receipts[:-1]):
            for version in self.versions:  # a late observation: judged again in order
                self.judge(version)
            return
        required = receipt._document["revalidation_state"] == "required"
        for version in self.versions:
            if self.matches(receipt, version.document()):
                self.revalidation.pop(version.version, None)
            elif required:
                self.revalidation.setdefault(version.version, receipt.ref)

    def event(
        self,
        at: datetime,
        actor: str,
        action: str,
        operation_id: str,
        before: Any,
        after: Any,
        evidence: Sequence[Mapping[str, Any]] = (),
    ) -> None:
        self.events.append(
            Event(
                len(self.events) + 1,
                at,
                actor,
                action,
                operation_id,
                before,
                after,
                tuple(freeze(e) for e in evidence),
            )
        )


def _observed_at(receipt: Receipt) -> datetime:
    observed = parse_time(receipt._document["observed_at"])
    assert observed is not None  # checked when the receipt was recorded
    return observed


def prompt_e201_ref(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The E201 ``Ref`` of a recorded prompt version (what ``expected_previous`` names)."""
    return {"schema_uri": E201_SCHEMA} | {k: ref[k] for k in ("kind", "id", "version", "digest")}


def observe(observation: Mapping[str, Any], program: Mapping[str, Any]) -> tuple[str, str]:
    """``(change_status, revalidation_state)`` of one call's observables against the program
    version's declared identity (module docstring). A declared revision or fingerprint the call
    no longer reports never matches (``DROPPABLE``)."""
    pairs = [(observation[got], program[declared]) for got, declared in OBSERVABLES]
    if any(a is not None and b is not None and a != b for a, b in pairs):
        return "changed", "required"
    dropped = [
        observation[got] is None and program[declared] is not None
        for got, declared in OBSERVABLES
        if got in DROPPABLE
    ]
    if any(dropped) or any(a is not None and b is None for a, b in pairs):
        return "unknown", "required"
    if not any(a is not None and b is not None for a, b in pairs):
        return "unknown", "unavailable"
    return "same_observable_identity", "not_due"


class TaskConfigurations:
    """The in-process registry (module docstring)."""

    def __init__(
        self,
        budgets: BudgetProfiles,
        processor: ProcessorAuthority,
        references: CitedReferences,
        packages: RetrievalPackages,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.budgets = budgets
        self.processor = processor
        self.references = references
        self.packages = packages
        self.clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str, str, str], _Record] = {}

    # --- reads ----------------------------------------------------------------------------

    def record(
        self, realm: str, kind: str, record_id: str, *, tenant_id: str
    ) -> RecordState | None:
        with self._lock:
            entry = self._records.get((realm, tenant_id, kind, record_id))
            if entry is None:
                return None
            return RecordState(
                kind,
                record_id,
                tenant_id,
                tuple(entry.versions),
                tuple(entry.events),
                tuple(entry.receipts),
                dict(entry.revalidation),
            )

    def records(self, realm: str, kind: str, *, tenant_id: str) -> tuple[RecordState, ...]:
        with self._lock:
            keys = sorted(k[3] for k in self._records if k[:3] == (realm, tenant_id, kind))
        found = (self.record(realm, kind, k, tenant_id=tenant_id) for k in keys)
        return tuple(s for s in found if s is not None)

    def resolve(
        self, realm: str, kind: str, ref: Mapping[str, Any], *, tenant_id: str
    ) -> tuple[RecordState, RecordedVersion] | None:
        """The tenant's recorded version named exactly by ``ref`` (kind, ID, version, digest and
        schema version), else ``None``."""
        if ref.get("kind") != kind:
            return None
        state = self.record(realm, kind, str(ref.get("id")), tenant_id=tenant_id)
        version = None if state is None else state.version(str(ref.get("version")))
        if state is None or version is None or not same(ref, version.ref):
            return None
        if ref.get("schema_version") != version.ref["schema_version"]:
            return None
        return state, version

    # --- judgements -----------------------------------------------------------------------

    def processor_judgement(
        self, realm: str, tenant_id: str, program: Mapping[str, Any], now: datetime
    ) -> str:
        """``permit`` or why the program's processor authority does not permit sending task
        inputs to its provider now (unknown control raises ``unavailable``)."""
        return self.processor.judge(realm, tenant_id, program, now)

    def program_problems(
        self, realm: str, tenant_id: str, body: Mapping[str, Any]
    ) -> list[tuple[RefusalKind, str, str]]:
        """What no longer holds for a program version's dependencies now, as ``(kind, code,
        pointer)``: its prompt (an exact recorded prompt version with the same schemas), each
        retrieval package (an exact recorded, unretired version) and every other cited ref."""
        found: list[tuple[RefusalKind, str, str]] = []
        prompt = self.resolve(realm, PROMPT_KIND, body["prompt_artifact_ref"], tenant_id=tenant_id)
        if prompt is None:
            found.append(("invalid", "prompt_unresolved", "/prompt_artifact_ref"))
        else:
            document = prompt[1].document()
            for name in ("input_schema_ref", "output_schema_ref"):
                if not same(body[name], document[name]):
                    found.append(("invalid", "prompt_schema_mismatch", f"/{name}"))
        for i, ref in enumerate(body["retrieval_package_refs"]):
            pointer = f"/retrieval_package_refs/{i}"
            package = (
                None
                if ref["kind"] != PACKAGE_KIND
                else self.packages.package(realm, str(ref["id"]), tenant_id=tenant_id)
            )
            versions = () if package is None else package.versions
            if not any(same(ref, v.ref) and ref == dict(v.ref) for v in versions):
                found.append(("invalid", "retrieval_package_unresolved", pointer))
            elif package is not None and package.lifecycle == "retired":
                found.append(("conflict", "retrieval_package_retired", pointer))
        cited = [
            (f"/{n}", body[n])
            for n in ("input_schema_ref", "output_schema_ref", "change_policy_ref")
        ]
        for member in ("demonstration_refs", "tool_schema_refs"):
            cited += [(f"/{member}/{i}", r) for i, r in enumerate(body[member])]
        found += self._unresolved(realm, tenant_id, cited)
        return found

    def availability(
        self,
        realm: str,
        state: RecordState,
        now: datetime,
        version: RecordedVersion | None = None,
    ) -> tuple[str, list[str]]:
        """The E201 ``ModelInspection`` availability of a program version (its head by default)
        and why: awaiting revalidation, a stale dependency (``<code>:<pointer>``) or processor
        permission not current; unknown control is ``unknown``."""
        chosen = state.head if version is None else version
        reasons = []
        if chosen.version in state.revalidation:
            reasons.append("revalidation_required")
        document = chosen.document()
        reasons += [
            f"{code}:{pointer}"
            for _, code, pointer in self.program_problems(realm, state.tenant_id, document)
        ]
        try:
            judged = self.processor_judgement(realm, state.tenant_id, document, now)
        except ConfigurationRefusal as refusal:
            if refusal.kind != "unavailable":
                raise
            return "unknown", [*reasons, "processor_authority_unknown"]
        if judged != "permit":
            reasons.append(f"processor_not_current:{judged}")
        return ("disabled" if reasons else "available"), reasons

    def budget(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> dict[str, Any]:
        """The exact current ``BudgetProfile`` ``ref`` names (decoded), or a refusal."""
        raw = self.budgets.profile(realm, tenant_id, ref)
        if raw is None:
            raise ConfigurationRefusal("invalid", "budget_unresolved", "/budget_ref")
        try:
            body = decode_budget(plain(raw))
        except ConfigurationRefusal:
            raise ConfigurationRefusal("invalid", "budget_schema_invalid", "/budget_ref") from None
        digest = owner_digest("logical-artifact/1", cast(JsonValue, exact(body))).hex
        if dict(body["artifact"]) != dict(ref) or digest != ref["digest"]:
            raise ConfigurationRefusal("invalid", "budget_not_exact", "/budget_ref")
        expires = parse_time(body["expires_at"])
        if expires is None or expires <= now:
            raise ConfigurationRefusal("conflict", "budget_expired", "/budget_ref")
        bound = body["charge_bound_ref"]
        if bound is not None and not self.references.resolves(
            realm, tenant_id, "charge_bound_ref", bound
        ):
            raise ConfigurationRefusal("invalid", "charge_bound_unresolved", "/budget_ref")
        return body

    def ceiling(
        self, realm: str, tenant_id: str, policy: Mapping[str, Any], now: datetime
    ) -> KernelCeiling:
        """The kernel ceiling of a policy's exact current budget (AC1)."""
        return kernel_ceiling(self.budget(realm, tenant_id, policy["budget_ref"], now))

    def policy_omissions(self, realm: str, state: RecordState, now: datetime) -> list[str]:
        """What no longer holds for a policy's head now: its expiry, its budget, its cited refs
        and each model program's revalidation, dependencies and processor permission (judged
        again at every read)."""
        body = state.head.document()
        tenant = state.tenant_id
        omissions = []
        expiry = parse_time(body["expiry"])
        if expiry is None or expiry <= now:
            omissions.append("policy_expired")
        try:
            ceiling = self.ceiling(realm, tenant, body, now)
        except ConfigurationRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            omissions.append(f"budget:{refusal.code}")
        else:
            if ceiling.paid_blocked is not None:
                omissions.append(f"paid_dispatch_blocked:{ceiling.paid_blocked}")
        omissions += [
            f"{code}:{pointer}"
            for _, code, pointer in self._unresolved(realm, tenant, _policy_citations(body))
        ]
        for ref in body["allowed_model_program_refs"]:
            found = self.resolve(realm, PROGRAM_KIND, ref, tenant_id=tenant)
            if found is None:
                omissions.append(f"model_program_unresolved:{ref['id']}")
                continue
            program, version = found
            if version.version in program.revalidation:
                omissions.append(f"model_program_revalidation_required:{ref['id']}")
            document = version.document()
            for _, code, _ in self.program_problems(realm, tenant, document):
                omissions.append(f"model_program_stale:{ref['id']}:{code}")
            judged = self.processor_judgement(realm, tenant, document, now)
            if judged != "permit":
                omissions.append(f"processor_not_current:{ref['id']}")
        return omissions

    # --- checks ---------------------------------------------------------------------------

    def _unresolved(
        self, realm: str, tenant_id: str, refs: Sequence[tuple[str, Any]]
    ) -> list[tuple[RefusalKind, str, str]]:
        return [
            ("invalid", "reference_unresolved", pointer)
            for pointer, ref in refs
            if not self.references.resolves(realm, tenant_id, pointer.split("/")[1], ref)
        ]

    def _cited(self, realm: str, tenant_id: str, refs: Sequence[tuple[str, Any]]) -> None:
        for kind, code, pointer in self._unresolved(realm, tenant_id, refs)[:1]:
            raise ConfigurationRefusal(kind, code, pointer)

    def _check_prompt(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        names = body["variable_names"]
        for i, name in enumerate(names):
            if name in names[:i]:
                raise ConfigurationRefusal("invalid", "variable_repeated", f"/variable_names/{i}")
        for name in ("input_schema_ref", "output_schema_ref"):
            if "version" not in body[name]:
                raise ConfigurationRefusal("invalid", "ref_not_exact", f"/{name}")
        for kind, code, pointer in self.prompt_problems(realm, tenant_id, body)[:1]:
            raise ConfigurationRefusal(kind, code, pointer)

    def prompt_problems(
        self, realm: str, tenant_id: str, body: Mapping[str, Any]
    ) -> list[tuple[RefusalKind, str, str]]:
        """What no longer holds for a prompt version's citations now, as ``(kind, code,
        pointer)``: its input and output schemas, prohibitions and demonstrations each resolve
        exactly (the checks its create makes; SEM02B judges a compiled model program's prompt
        through this, ADR-206 §4)."""
        cited = [(f"/{n}", body[n]) for n in ("input_schema_ref", "output_schema_ref")]
        for member in ("prohibition_refs", "demonstration_refs"):
            cited += [(f"/{member}/{i}", r) for i, r in enumerate(body[member])]
        return self._unresolved(realm, tenant_id, cited)

    def _check_program(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> None:
        state, version = body["provider_revision_state"], body["resolved_provider_version"]
        if state == "reported" and version is None:
            raise ConfigurationRefusal("invalid", "revision_missing", "/resolved_provider_version")
        if state != "reported" and version is not None:
            raise ConfigurationRefusal(
                "invalid", "revision_not_reported", "/resolved_provider_version"
            )
        observed = parse_time(body["revision_observed_at"])
        seen = version is not None or body["provider_fingerprint"] is not None
        if seen and observed is None:
            raise ConfigurationRefusal(
                "invalid", "revision_observed_at_missing", "/revision_observed_at"
            )
        if not seen and observed is not None:
            raise ConfigurationRefusal(
                "invalid", "revision_observed_without_observation", "/revision_observed_at"
            )
        if observed is not None and observed > now:
            raise ConfigurationRefusal(
                "invalid", "revision_observed_in_future", "/revision_observed_at"
            )
        for kind, code, pointer in self.program_problems(realm, tenant_id, body)[:1]:
            raise ConfigurationRefusal(kind, code, pointer)
        judged = self.processor_judgement(realm, tenant_id, body, now)
        if judged != "permit":
            raise ConfigurationRefusal(
                "forbidden", "processor_not_current", "/processor_authority_ref"
            )

    def _check_policy(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> None:
        expiry = parse_time(body["expiry"])
        if expiry is None or expiry <= now:
            raise ConfigurationRefusal("invalid", "policy_expired", "/expiry")
        tools = body["allowed_tools"]
        for i, tool in enumerate(tools):
            if tool in tools[:i]:
                raise ConfigurationRefusal("invalid", "tool_repeated", f"/allowed_tools/{i}")
        budget = self.budget(realm, tenant_id, body["budget_ref"], now)
        programs = body["allowed_model_program_refs"]
        if body["method"] in MODEL_METHODS:
            if not programs:
                raise ConfigurationRefusal(
                    "invalid", "model_program_missing", "/allowed_model_program_refs"
                )
            for name in ("model_calls", "input_tokens", "output_tokens"):
                if budget[name] < 1:
                    raise ConfigurationRefusal("invalid", f"{name}_zero", "/budget_ref")
        else:
            if programs:
                raise ConfigurationRefusal(
                    "invalid", "model_program_not_allowed", "/allowed_model_program_refs"
                )
            if any(budget[n] for n in ("model_calls", "input_tokens", "output_tokens")):
                raise ConfigurationRefusal("invalid", "model_budget_not_zero", "/budget_ref")
        if tools and budget["tool_calls"] < 1:
            raise ConfigurationRefusal("invalid", "tool_calls_zero", "/budget_ref")
        if not tools and budget["tool_calls"]:
            raise ConfigurationRefusal("invalid", "tool_budget_not_zero", "/budget_ref")
        for i, ref in enumerate(programs):
            pointer = f"/allowed_model_program_refs/{i}"
            if any(same(ref, other) for other in programs[:i]):
                raise ConfigurationRefusal("invalid", "model_program_repeated", pointer)
            found = self.resolve(realm, PROGRAM_KIND, ref, tenant_id=tenant_id)
            if found is None:
                raise ConfigurationRefusal("invalid", "model_program_unresolved", pointer)
            program, version = found
            if version.version in program.revalidation:
                raise ConfigurationRefusal(
                    "conflict", "model_program_revalidation_required", pointer
                )
            document = version.document()
            if self.program_problems(realm, tenant_id, document):
                raise ConfigurationRefusal("conflict", "model_program_dependency_stale", pointer)
            if not same(document["input_schema_ref"], body["input_schema_ref"]) or not same(
                document["output_schema_ref"], body["result_schema_ref"]
            ):
                raise ConfigurationRefusal("invalid", "model_program_schema_mismatch", pointer)
            if document["generation"]["max_output_tokens"] > budget["output_tokens"]:
                raise ConfigurationRefusal("invalid", "model_output_exceeds_budget", pointer)
            if bool(document["tool_schema_refs"]) != bool(tools):
                raise ConfigurationRefusal("invalid", "model_program_tools_mismatch", pointer)
            if self.processor_judgement(realm, tenant_id, document, now) != "permit":
                raise ConfigurationRefusal("forbidden", "processor_not_current", pointer)
        self._cited(realm, tenant_id, _policy_citations(body))

    # --- acts -----------------------------------------------------------------------------

    def _decoded(self, kind: str, raw: Any) -> dict[str, Any]:
        if kind == PROMPT_KIND:
            return decode_prompt(raw)
        return decode_program(raw) if kind == PROGRAM_KIND else decode_policy(raw)

    def _check(self, kind: str, realm: str, tenant_id: str, body: Any, now: datetime) -> None:
        if kind == PROMPT_KIND:
            self._check_prompt(realm, tenant_id, body)
        elif kind == PROGRAM_KIND:
            self._check_program(realm, tenant_id, body, now)
        else:
            self._check_policy(realm, tenant_id, body, now)

    def _recheck(self, kind: str, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        """Under the lock, just before the append: no cited program version awaits revalidation
        now (a receipt recorded after the checks is never missed, ADR-183 §4)."""
        if kind != POLICY_KIND:
            return
        for i, ref in enumerate(body["allowed_model_program_refs"]):
            pointer = f"/allowed_model_program_refs/{i}"
            entry = self._records.get((realm, tenant_id, PROGRAM_KIND, str(ref["id"])))
            if entry is None:
                raise ConfigurationRefusal("invalid", "model_program_unresolved", pointer)
            if str(ref["version"]) in entry.revalidation:
                raise ConfigurationRefusal(
                    "conflict",
                    "model_program_revalidation_required",
                    pointer,
                )

    @staticmethod
    def _version(
        kind: str,
        record_id: str,
        number: str,
        body: Mapping[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
    ) -> RecordedVersion:
        if kind == PROMPT_KIND:
            ref = {
                "id": record_id,
                "version": number,
                "kind": PROMPT_KIND,
                "schema_version": E201_VERSION,
                "digest": prompt_digest(record_id, number, body),
            }
            return RecordedVersion(freeze(ref), actor, command_id, now, freeze(plain(body)))
        sealed = seal(body, record_id, number, kind)
        return RecordedVersion(freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed))

    def create(
        self,
        realm: str,
        kind: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record a new record's version 1 (``sem_c06_10``/``15``/``20``)."""
        body = self._decoded(kind, raw)
        if kind == PROMPT_KIND and body["expected_previous"] is not None:
            raise ConfigurationRefusal(
                "invalid", "expected_previous_on_create", "/expected_previous"
            )
        self._check(kind, realm, tenant_id, body, now)
        record_id = scoped_id(_PREFIX[kind], realm, tenant_id, command_id)
        version = self._version(kind, record_id, "1", body, actor, command_id, now)
        with self._lock:
            key = (realm, tenant_id, kind, record_id)
            if key in self._records:
                raise ConfigurationRefusal("conflict", "identifier_exhausted")
            self._recheck(kind, realm, tenant_id, body)
            entry = _Record([version])
            entry.event(now, actor, "created", operation_id, None, version.ref)
            self._records[key] = entry
        return self._require(realm, kind, tenant_id, record_id)

    def revise(
        self,
        realm: str,
        kind: str,
        record_id: str,
        raw: Any,
        *,
        expected: Mapping[str, Any] | None,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> RecordState:
        """Record the next immutable (challenger) version (``sem_c06_11``/``16``/``21``) over
        exactly the ``expected`` head: a policy's or program's C202 ``ArtifactRef`` (``None``
        for a prompt, whose expected head is its body's ``expected_previous``)."""
        body = self._decoded(kind, raw)
        current = self._require(realm, kind, tenant_id, record_id)
        if kind == PROMPT_KIND:
            self._expected(current, body["expected_previous"])
            head: Mapping[str, Any] = body["expected_previous"]
        elif expected is None:
            raise ConfigurationRefusal("conflict", "expected_head_missing")
        else:
            head = expected
        self._check(kind, realm, tenant_id, body, now)
        with self._lock:
            entry = self._records[(realm, tenant_id, kind, record_id)]
            before = entry.versions[-1]
            at = prompt_e201_ref(before.ref) if kind == PROMPT_KIND else dict(before.ref)
            if dict(head) != at:
                raise ConfigurationRefusal("conflict", f"{_NAME[kind]}_head_changed")
            self._recheck(kind, realm, tenant_id, body)
            number = str(len(entry.versions) + 1)
            version = self._version(kind, record_id, number, body, actor, command_id, now)
            action = "revised"
            if self._substitutes(realm, tenant_id, kind, before.document(), body):
                action = "revised:substitution"
            entry.versions.append(version)
            carried = entry.judge(version) if kind == PROGRAM_KIND else []
            entry.event(
                now,
                actor,
                action,
                operation_id,
                before.ref,
                version.ref,
                tuple(r.ref for r in carried),
            )
        return self._require(realm, kind, tenant_id, record_id)

    def _substitutes(
        self,
        realm: str,
        tenant_id: str,
        kind: str,
        before: Mapping[str, Any],
        after: Mapping[str, Any],
    ) -> bool:
        """A revision that changes the provider or model a program calls, or (a policy) the set
        of providers and models its cited programs call, is a substitution (07 §6.1)."""
        if kind == PROGRAM_KIND:
            return any(before[m] != after[m] for m in ("provider", "model_id"))
        if kind != POLICY_KIND:
            return False

        def called(body: Mapping[str, Any]) -> set[tuple[str, str]]:
            found = set()
            for ref in body["allowed_model_program_refs"]:
                entry = self._records.get((realm, tenant_id, PROGRAM_KIND, str(ref["id"])))
                version = None if entry is None else entry.version(str(ref["version"]))
                if version is not None:
                    document = version.document()
                    found.add((str(document["provider"]), str(document["model_id"])))
            return found

        return called(before) != called(after)

    @staticmethod
    def _expected(current: RecordState, expected: Mapping[str, Any] | None) -> None:
        if expected is None:
            raise ConfigurationRefusal(
                "conflict", "expected_previous_missing", "/expected_previous"
            )
        if dict(expected) != prompt_e201_ref(current.head.ref):
            raise ConfigurationRefusal("conflict", "expected_previous_stale", "/expected_previous")

    def record_receipt(
        self,
        realm: str,
        observation: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        operation_id: str,
        now: datetime,
    ) -> Receipt:
        """Record one model call's observables (the executor's seam, SEM03B) as a C202
        ``ModelCallReceipt`` whose change status and revalidation state the server judges; a
        ``required`` revalidation disables the program version for new task policies."""
        if type(observation) is not dict or set(observation) != set(OBSERVATION_MEMBERS):
            raise ConfigurationRefusal("invalid", "receipt_schema_invalid", "/")
        program_ref = observation["model_program_ref"]
        if type(program_ref) is not dict:
            raise ConfigurationRefusal("invalid", "receipt_schema_invalid", "/model_program_ref")
        provisional = decode_receipt(
            plain(observation) | {"change_status": "unknown", "revalidation_state": "unavailable"}
        )
        found = self.resolve(realm, PROGRAM_KIND, program_ref, tenant_id=tenant_id)
        if found is None:
            raise ConfigurationRefusal("absent", "model_program_absent", "/model_program_ref")
        observed = parse_time(provisional["observed_at"])
        if observed is None or observed > now:
            raise ConfigurationRefusal("invalid", "observed_in_future", "/observed_at")
        program, version = found
        if observed < version.recorded_at:
            raise ConfigurationRefusal("invalid", "observed_before_version", "/observed_at")
        document = version.document()
        status, revalidation = observe(provisional, document)
        body = decode_receipt(
            provisional | {"change_status": status, "revalidation_state": revalidation}
        )
        receipt_id = scoped_id("model-call-receipt", realm, tenant_id, command_id)
        ref = {
            "schema_uri": RECEIPT_SCHEMA_URI,
            "kind": RECEIPT_KIND,
            "id": receipt_id,
            "version": "1",
            "digest": body_digest(body),
        }
        receipt = Receipt(freeze(ref), now, freeze(body))
        response = body["provider_response_id"]
        with self._lock:
            entry = self._records[(realm, tenant_id, PROGRAM_KIND, program.record_id)]
            if any(r.ref["id"] == receipt_id for r in entry.receipts):
                raise ConfigurationRefusal("conflict", "receipt_recorded")
            if response is not None:
                for recorded in entry.receipts:
                    seen = recorded._document
                    if seen["provider_response_id"] == response and same(
                        seen["model_program_ref"], version.ref
                    ):
                        if recorded.document() == body:
                            return recorded  # the same provider response: one receipt
                        raise ConfigurationRefusal(
                            "conflict", "receipt_identity_conflict", "/provider_response_id"
                        )
            entry.receipts.append(receipt)
            entry.observed(receipt)
            entry.event(
                now, actor, f"observed:{status}", operation_id, version.ref, version.ref, (ref,)
            )
        return receipt

    def _require(self, realm: str, kind: str, tenant_id: str, record_id: str) -> RecordState:
        state = self.record(realm, kind, record_id, tenant_id=tenant_id)
        if state is None:
            raise ConfigurationRefusal("absent", f"{_NAME[kind]}_absent")
        return state


def _policy_citations(body: Mapping[str, Any]) -> list[tuple[str, Any]]:
    """Every ref a policy cites through ``CitedReferences`` (its budget and programs are judged
    by their own owners)."""
    scope = body["scope"]
    cited = [(f"/{n}", body[n]) for n in ("input_schema_ref", "result_schema_ref")]
    cited.append(("/scope/population_ref", scope["population_ref"]))
    cited += [(f"/scope/source_refs/{i}", r) for i, r in enumerate(scope["source_refs"])]
    return cited
