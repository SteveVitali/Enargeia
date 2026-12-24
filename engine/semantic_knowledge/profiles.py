"""Source meaning profiles: immutable C202 ``SemanticMappingProfile`` versions and their review.

``SourceProfiles`` records a tenant's profiles in process (D-SEM01B-1). Each create or revision
is one new immutable version with a server-assigned identity; nothing in a recorded version
changes. A version is checked before it is recorded (AC1, C202 §4):

* its claims keep exactly what the source states and what is not known: an ``unresolved``,
  ``hypothesis`` or ``contradicted`` claim, its alternatives and unknowns are kept as authored;
  a ``documented`` or ``observed_pattern`` claim needs support, and a documented one at least
  one item that is not a model hypothesis; a ``contradicted`` claim needs its contrary evidence;
  every required unresolved claim names a claim that is still unresolved, a hypothesis or
  contradicted (a profile never resolves one by listing it);
* every support and contrary item is an evidence item of the exact current evidence view the
  profile cites as ``packet_ref`` (``EvidenceSource``; never a packet read again);
* ``review_state`` is an authored snapshot: ``reviewed`` or ``rejected`` only with a
  ``review_decision_ref`` naming a recorded decision of that value on an earlier version of the
  same profile (SEAM-REVIEW-UNSUPPORTED); an ``activation_binding_ref`` is never authored here
  (active status comes only from an activation binding, which this owner never writes).

The owner's lifecycle of a version is separate from the snapshot (C202 state transition 9):
``draft`` -> ``proposed`` by the declared ``propose`` transition (the evidence view resolves
exactly and is current), then ``reviewed``, ``needs_evidence`` or ``rejected`` by the latest
independent decision on exactly that version in the one review-decision book.
``ProfileReviewTarget`` is the profile kind's review target: a ``reviewed`` decision needs the
version proposed, its evidence view validated (``valid``) and current, and every cited item still
in it (complete reviewed evidence, AC1).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from engine.review_decisions import (
    DecisionRecord,
    EvidenceRole,
    Locator,
    ReviewDecisionBook,
    ReviewRequest,
    ReviewSubject,
)

from .documents import decode_profile, freeze, plain, same_ref, scoped_id, seal
from .records import Event, EvidenceSource, KnowledgeRefusal
from .vocabulary import (
    AUTHORABLE_STATES,
    C202_SCHEMA,
    DECISION_OF_STATE,
    HYPOTHESIS_CLASSES,
    LIFECYCLE_OF_DECISION,
    PROFILE_KIND,
    PROFILE_SCHEMA_URI,
    SUPPORTED_BASES,
)

VIEW_KIND: Final = "SemanticEvidenceView"
REVIEW_PERMISSION: Final = "engine.meaning.review"
_STILL_OPEN: Final = ("unresolved", "hypothesis", "contradicted")


@dataclass(frozen=True, slots=True)
class ProfileVersion:
    """One immutable recorded version (``ref``: its C202 ``ArtifactRef``)."""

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
class ProfileState:
    """A profile's versions in order, its head's lifecycle, decisions and history (copies)."""

    profile_id: str
    tenant_id: str
    versions: tuple[ProfileVersion, ...]
    lifecycle: str
    decisions: tuple[Mapping[str, Any], ...] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False)
    # Every decision recorded on any version of this profile, in order.
    all_decisions: tuple[Mapping[str, Any], ...] = field(repr=False, default=())

    @property
    def head(self) -> ProfileVersion:
        return self.versions[-1]

    @property
    def author_ids(self) -> frozenset[str]:
        return frozenset(v.author_id for v in self.versions)

    def version(self, version: str) -> ProfileVersion | None:
        return next((v for v in self.versions if v.version == version), None)


@dataclass
class _Profile:
    versions: list[ProfileVersion]
    proposed: set[str] = field(default_factory=set)
    events: list[Event] = field(default_factory=list)


def _claim_problems(body: Mapping[str, Any]) -> list[tuple[str, str]]:
    """``(code, pointer)`` of every claim rule the body breaks (module docstring)."""
    found: list[tuple[str, str]] = []
    claims = body["claims"]
    seen: dict[str, int] = {}
    for i, claim in enumerate(claims):
        here = f"/claims/{i}"
        if claim["claim_id"] in seen:
            found.append(("claim_id_repeated", f"{here}/claim_id"))
        seen.setdefault(claim["claim_id"], i)
        basis = claim["basis"]
        if basis in SUPPORTED_BASES and not claim["support"]:
            found.append(("claim_unsupported", f"{here}/support"))
        if (
            basis == "documented"
            and claim["support"]
            and all(e["evidence_class"] in HYPOTHESIS_CLASSES for e in claim["support"])
        ):
            found.append(("hypothesis_as_documentation", f"{here}/support"))
        if basis == "contradicted" and not claim["contrary"]:
            found.append(("contradiction_without_contrary", f"{here}/contrary"))
    for i, claim_id in enumerate(body["required_unresolved_claims"]):
        here = f"/required_unresolved_claims/{i}"
        if claim_id not in seen:
            found.append(("required_unresolved_unknown", here))
        elif claims[seen[claim_id]]["basis"] not in _STILL_OPEN:
            found.append(("required_unresolved_resolved", here))
    if body["activation_binding_ref"] is not None:
        found.append(("activation_not_authorable", "/activation_binding_ref"))
    return found


def _citations(body: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    return [
        (f"/claims/{i}/{role}/{j}", item)
        for i, claim in enumerate(body["claims"])
        for role in ("support", "contrary")
        for j, item in enumerate(claim[role])
    ]


class SourceProfiles:
    """The in-process registry of a tenant's source meaning profiles (module docstring)."""

    def __init__(
        self,
        evidence: EvidenceSource,
        book: ReviewDecisionBook,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.evidence = evidence
        self.book = book
        # The review target judges evidence currency at this clock (the book passes none).
        self.clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._profiles: dict[tuple[str, str, str], _Profile] = {}

    # --- reads ----------------------------------------------------------------------------

    def profile(self, realm: str, profile_id: str, *, tenant_id: str) -> ProfileState | None:
        with self._lock:
            entry = self._profiles.get((realm, tenant_id, profile_id))
            if entry is None:
                return None
            versions, proposed, events = (
                tuple(entry.versions),
                set(entry.proposed),
                tuple(entry.events),
            )
        return self._state(realm, tenant_id, profile_id, versions, proposed, events)

    def profiles(self, realm: str, *, tenant_id: str) -> tuple[ProfileState, ...]:
        """The tenant's profiles in profile-ID order."""
        with self._lock:
            keys = sorted(k[2] for k in self._profiles if k[:2] == (realm, tenant_id))
        found = (self.profile(realm, k, tenant_id=tenant_id) for k in keys)
        return tuple(s for s in found if s is not None)

    def locate(self, profile_id: str) -> tuple[str, str] | None:
        """``(realm, tenant_id)`` of the profile with this ID (``None``: no such profile)."""
        with self._lock:
            return next(((k[0], k[1]) for k in self._profiles if k[2] == profile_id), None)

    def decisions_on(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> tuple[DecisionRecord, ...]:
        """The recorded decisions whose subject is exactly ``ref``, in order."""
        return tuple(
            d
            for d in self.book.decisions(realm, tenant_id)
            if same_ref(d.document["subject_ref"], ref)
        )

    def _state(
        self,
        realm: str,
        tenant_id: str,
        profile_id: str,
        versions: tuple[ProfileVersion, ...],
        proposed: set[str],
        events: tuple[Event, ...],
    ) -> ProfileState:
        head = versions[-1]
        decisions = self.decisions_on(realm, tenant_id, head.ref)
        if decisions:
            lifecycle = LIFECYCLE_OF_DECISION[str(decisions[-1].document["decision"])]
        else:
            lifecycle = "proposed" if head.version in proposed else "draft"
        every = tuple(
            freeze(d.body())
            for d in self.book.decisions(realm, tenant_id)
            if any(same_ref(d.document["subject_ref"], v.ref) for v in versions)
        )
        return ProfileState(
            profile_id,
            tenant_id,
            versions,
            lifecycle,
            tuple(freeze(d.body()) for d in decisions),
            events,
            every,
        )

    # --- checks ---------------------------------------------------------------------------

    def _view(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], now: datetime
    ) -> tuple[Mapping[str, Any], str]:
        ref = body["packet_ref"]
        if ref["kind"] != VIEW_KIND:
            raise KnowledgeRefusal("invalid", "packet_ref_wrong_kind", "/packet_ref")
        found = self.evidence.view(realm, tenant_id, ref, now)
        if found is None:
            raise KnowledgeRefusal("invalid", "evidence_view_unresolved", "/packet_ref")
        return found

    def _check(
        self,
        realm: str,
        tenant_id: str,
        profile_id: str | None,
        body: Mapping[str, Any],
        prior: Sequence[ProfileVersion],
        now: datetime,
    ) -> None:
        problems = _claim_problems(body)
        if problems:
            raise KnowledgeRefusal("invalid", problems[0][0], problems[0][1])
        decision_ref = body["review_decision_ref"]
        if decision_ref is not None or body["review_state"] not in AUTHORABLE_STATES:
            self._check_snapshot(realm, tenant_id, profile_id, body, prior)
        view, _ = self._view(realm, tenant_id, body, now)
        items = list(view.get("evidence", ()))
        for pointer, item in _citations(body):
            if not any(plain(item) == plain(e) for e in items):
                raise KnowledgeRefusal("invalid", "evidence_not_in_view", pointer)

    def _check_snapshot(
        self,
        realm: str,
        tenant_id: str,
        profile_id: str | None,
        body: Mapping[str, Any],
        prior: Sequence[ProfileVersion],
    ) -> None:
        """A non-null ``review_decision_ref`` names a recorded decision on an earlier version
        of this profile; ``reviewed``/``rejected`` need exactly that decision's value."""
        ref, state = body["review_decision_ref"], body["review_state"]
        code = (
            "review_state_unsupported"
            if state not in AUTHORABLE_STATES
            else "review_decision_unresolved"
        )
        if ref is None or profile_id is None:
            raise KnowledgeRefusal("invalid", code, "/review_state")
        earlier = {v.version: v.ref for v in prior}
        for record in self.book.decisions(realm, tenant_id):
            subject = record.document["subject_ref"]
            if not same_ref(record.document["artifact"], ref) or subject["id"] != profile_id:
                continue
            if not same_ref(subject, earlier.get(str(subject["version"]), {})):
                continue
            if (
                state in AUTHORABLE_STATES
                or record.document["decision"] == DECISION_OF_STATE[state]
            ):
                return
        raise KnowledgeRefusal("invalid", code, "/review_decision_ref")

    def evidence_problems(
        self, realm: str, tenant_id: str, version: ProfileVersion, now: datetime
    ) -> list[str]:
        """Why ``version``'s evidence is not complete and current for a ``reviewed`` decision
        (empty: complete). A view whose use is not current is ``use_not_current``."""
        body = version.document()
        try:
            view, lifecycle = self._view(realm, tenant_id, body, now)
        except KnowledgeRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return [refusal.code]
        problems = [] if lifecycle == "valid" else ["evidence_view_not_validated"]
        items = list(view.get("evidence", ()))
        if any(not any(plain(i) == plain(e) for e in items) for _, i in _citations(body)):
            problems.append("evidence_not_in_view")
        problems += [code for code, _ in _claim_problems(body)]
        return problems

    # --- acts -----------------------------------------------------------------------------

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> ProfileState:
        """Record a new profile's first version (``sem_c02_4``)."""
        body = decode_profile(raw)
        self._check(realm, tenant_id, None, body, (), now)
        profile_id = scoped_id("profile", realm, tenant_id, command_id)
        sealed = seal(body, profile_id, "1", PROFILE_KIND)
        version = ProfileVersion(freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed))
        with self._lock:
            key = (realm, tenant_id, profile_id)
            if key in self._profiles:
                raise KnowledgeRefusal("conflict", "identifier_exhausted")
            entry = _Profile([version])
            entry.events.append(Event(1, now, actor, "created", None, version.ref))
            self._profiles[key] = entry
        return self._require(realm, tenant_id, profile_id)

    def revise(
        self,
        realm: str,
        profile_id: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> ProfileState:
        """Record a new immutable version of an existing profile (``sem_c02_5``); the head it
        follows is the head when it is recorded (the shared If-Match checked it just before)."""
        body = decode_profile(raw)
        current = self._require(realm, tenant_id, profile_id)
        self._check(realm, tenant_id, profile_id, body, current.versions, now)
        with self._lock:
            entry = self._profiles[(realm, tenant_id, profile_id)]
            if entry.versions[-1].ref != current.head.ref:
                raise KnowledgeRefusal("conflict", "profile_head_changed")
            number = str(len(entry.versions) + 1)
            sealed = seal(body, profile_id, number, PROFILE_KIND)
            version = ProfileVersion(
                freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed)
            )
            before = entry.versions[-1].ref
            entry.versions.append(version)
            entry.events.append(
                Event(len(entry.events) + 1, now, actor, "revised", before, version.ref)
            )
        return self._require(realm, tenant_id, profile_id)

    def propose(
        self,
        realm: str,
        profile_id: str,
        target: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        now: datetime,
    ) -> ProfileState:
        """The declared transition ``draft`` -> ``proposed`` of exactly the head version
        (``sem_c02_6``): its evidence view must resolve exactly and be current."""
        current = self._require(realm, tenant_id, profile_id)
        if not same_ref(target, current.head.ref):
            older = any(same_ref(target, v.ref) for v in current.versions)
            raise KnowledgeRefusal(
                "conflict" if older else "invalid",
                "profile_head_changed" if older else "target_differs",
            )
        if current.lifecycle != "draft":
            raise KnowledgeRefusal("conflict", "transition_not_declared")
        self._view(realm, tenant_id, current.head.document(), now)
        with self._lock:
            entry = self._profiles[(realm, tenant_id, profile_id)]
            if entry.versions[-1].ref != current.head.ref or current.head.version in entry.proposed:
                raise KnowledgeRefusal("conflict", "profile_head_changed")
            entry.proposed.add(current.head.version)
            ref = current.head.ref
            entry.events.append(
                Event(
                    len(entry.events) + 1,
                    now,
                    actor,
                    "proposed",
                    ref,
                    ref,
                    (current.head.document()["packet_ref"],),
                )
            )
        return self._require(realm, tenant_id, profile_id)

    def _require(self, realm: str, tenant_id: str, profile_id: str) -> ProfileState:
        state = self.profile(realm, profile_id, tenant_id=tenant_id)
        if state is None:
            raise KnowledgeRefusal("absent", "profile_absent")
        return state


class ProfileReviewTarget:
    """The ``SemanticMappingProfile`` review target in the one review-decision book: the
    subject is a profile's exact head, its rubric the head's ``assurance_policy_ref``, its
    readout the head's exact evidence view and its impact the head itself."""

    permission: Final = REVIEW_PERMISSION

    def __init__(self, profiles: SourceProfiles) -> None:
        self.profiles = profiles

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        if (
            tenant_id is None
            or cited.kind != PROFILE_KIND
            or cited.schema_uri != PROFILE_SCHEMA_URI
        ):
            return None
        state = self.profiles.profile(realm, cited.id, tenant_id=tenant_id)
        if state is None:
            return None
        head = state.head
        rubric = head.document()["assurance_policy_ref"]
        return ReviewSubject(
            Locator(
                PROFILE_SCHEMA_URI,
                PROFILE_KIND,
                state.profile_id,
                head.version,
                str(head.ref["digest"]),
            ),
            plain(head.ref),
            state.author_ids,
            Locator(C202_SCHEMA, rubric["kind"], rubric["id"], rubric["version"], rubric["digest"]),
        )

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        """The exact ``ArtifactRef`` a tenant's profile head holds for ``cited`` in ``role``
        (which profile is the subject is checked in ``check``)."""
        if tenant_id is None:
            return None
        member = {"rubric": "assurance_policy_ref", "readout": "packet_ref"}.get(role)
        for state in self.profiles.profiles(realm, tenant_id=tenant_id):
            body = state.head.document()
            found = body[member] if member is not None else plain(state.head.ref)
            if _locates(found, cited):
                return {k: str(v) for k, v in found.items()}
        return None

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        """Transition 9's guards: the exact head is proposed; the cited readouts are its
        evidence view and the impact is the head; ``reviewed`` needs complete current evidence."""
        current = subject.current
        tenant, realm = self._scope(review, subject)
        state = self.profiles.profile(realm, current.id, tenant_id=tenant)
        if state is None or state.head.version != current.version:
            return ["candidate_changed"]
        if state.lifecycle != "proposed":
            return ["profile_not_proposed"]
        request: ReviewRequest = review
        view = state.head.document()["packet_ref"]
        if not request.readouts or not all(_locates(view, r) for r in request.readouts):
            return ["readout_not_profile_evidence"]
        if not _locates(plain(state.head.ref), request.impact):
            return ["impact_not_profile"]
        if decision == "reviewed":
            return self.profiles.evidence_problems(realm, tenant, state.head, self.profiles.clock())
        return []

    def _scope(self, review: Any, subject: ReviewSubject) -> tuple[str, str]:
        """The tenant and realm of the subject's profile (a profile ID is unique: it is derived
        from the realm, tenant and creating command)."""
        found = self.profiles.locate(subject.current.id)
        if found is None:
            raise KnowledgeRefusal("absent", "profile_absent")
        return found[1], found[0]


def _locates(ref: Mapping[str, Any], cited: Locator) -> bool:
    return all(
        ref.get(name) == value
        for name, value in (
            ("kind", cited.kind),
            ("id", cited.id),
            ("version", cited.version),
            ("digest", cited.digest),
        )
    )
