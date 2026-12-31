"""The union's cross-item references resolve across the whole generation (D202
x_required_semantic_checks/15, canonical §11.4, ADR-193 §1): every closure, support, identity and
relationship reference is found in the union, accepted in the base snapshot or answered by the
native-reference seam; an unknown closure or any other unresolved reference refuses the whole
generation, and no native reference is ever passed through without its owner's seam."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import (
    ContentItem,
    ContentLimits,
    ContentUnion,
    NativeRef,
    effect_key,
    references,
    require_references,
)
from engine.canonical_content.references import with_records
from engine.codec import VersionRef

LIMITS = ContentLimits()
OLD = {"kind": "AssertionVersion", "id": "old-A", "version": "1", "digest": "0" * 64}
EVIDENCE = {"kind": "EvidenceRecord", "id": "e-1", "version": "1", "digest": "1" * 64}
OBSERVATION = {"kind": "C201.NativeObservationV2", "id": "native-v2-1"}
RELATION = {"kind": "RelationPlan", "id": "rel-1", "version": "1", "digest": "2" * 64}


def item(category: str, body: Mapping[str, Any]) -> ContentItem:
    return ContentItem(category, effect_key(category, body), dict(body), None)


def union_of(*items: ContentItem) -> ContentUnion:
    dependency = VersionRef("DependencyManifest", "d", "1", "3" * 64)
    manifest = VersionRef("ContentManifest", "m", "1", "4" * 64)
    return ContentUnion(manifest, "inline", (("A", 1),), dependency, items, (), {})


def closure(ref: Mapping[str, Any] = OLD) -> ContentItem:
    return item("closure_refs", ref)


def support(assertion: Mapping[str, Any], *observations: Mapping[str, Any]) -> ContentItem:
    return item(
        "support_attachments",
        {"artifact": {"kind": "SupportAttachment", "id": "s-1", "version": "1",
                      "digest": "5" * 64},
         "assertion_ref": dict(assertion), "observation_refs": [dict(o) for o in observations]},
    )  # fmt: skip


def membership(**refs: list[Mapping[str, Any]]) -> ContentItem:
    body: dict[str, Any] = {
        "artifact": {"kind": "MembershipPlan", "id": "m-1", "version": "1", "digest": "6" * 64},
        "support_refs": [], "contrary_refs": [], "supersedes_decision_refs": [],
    }  # fmt: skip
    body.update({k: [dict(r) for r in v] for k, v in refs.items()})
    return item("membership_plans", body)


def relation(*evidence: Mapping[str, Any]) -> ContentItem:
    return item(
        "relation_plans", {"artifact": dict(RELATION), "evidence_refs": [dict(e) for e in evidence]}
    )


def base(*held: Mapping[str, Any]) -> Any:
    refs = {VersionRef.from_json(dict(h)) for h in held}
    asked: list[tuple[VersionRef, ...]] = []

    def accepted(wanted: tuple[VersionRef, ...]) -> frozenset[VersionRef]:
        asked.append(wanted)
        return frozenset(w for w in wanted if w in refs)

    accepted.asked = asked  # type: ignore[attr-defined]
    return accepted


def natives(*held: Mapping[str, Any]) -> Any:
    refs = {NativeRef(h["kind"], h["id"]) for h in held}
    return lambda wanted: frozenset(w for w in wanted if w in refs)


def code_of(union: ContentUnion, accepted: Any, native: Any = None, **limits: int) -> str:
    with pytest.raises(CommitRefusal) as caught:
        require_references(union, accepted, native, ContentLimits(**limits))
    return caught.value.code


def test_every_reference_member_of_every_category_is_listed() -> None:
    union = union_of(
        closure(), support(OLD, OBSERVATION), membership(contrary_refs=[EVIDENCE]),
        relation(EVIDENCE),
    )  # fmt: skip
    assert [(r.category, r.member, r.target) for r in references(union)] == [
        ("closure_refs", "", VersionRef.from_json(OLD)),
        ("support_attachments", "assertion_ref", VersionRef.from_json(OLD)),
        ("support_attachments", "observation_refs", NativeRef(**OBSERVATION)),
        ("membership_plans", "contrary_refs", VersionRef.from_json(EVIDENCE)),
        ("relation_plans", "evidence_refs", VersionRef.from_json(EVIDENCE)),
    ]


def test_references_resolved_in_the_base_the_union_and_the_seam_pass() -> None:
    union = union_of(
        closure(), support(RELATION, OBSERVATION), relation(EVIDENCE),
        membership(support_refs=[RELATION], supersedes_decision_refs=[OLD]),
    )  # fmt: skip
    accepted = base(OLD, EVIDENCE)
    require_references(union, accepted, natives(OBSERVATION), LIMITS)
    # one batched question, the in-union relation plan never asked of the base
    assert accepted.asked == [(VersionRef.from_json(OLD), VersionRef.from_json(EVIDENCE))]


def test_an_unknown_closure_rejects_the_whole_generation() -> None:
    assert code_of(union_of(closure()), base()) == "closure_unknown"


@pytest.mark.parametrize(
    "unresolved",
    [
        lambda: support(OLD),
        lambda: membership(support_refs=[EVIDENCE]),
        lambda: membership(contrary_refs=[EVIDENCE]),
        lambda: membership(supersedes_decision_refs=[EVIDENCE]),
        lambda: relation(EVIDENCE),
    ],
    ids=["support", "identity-support", "identity-contrary", "identity-supersedes", "relation"],
)
def test_any_other_unresolved_reference_rejects_the_whole_generation(unresolved: Any) -> None:
    assert code_of(union_of(unresolved()), base()) == "reference_unresolved"


def test_a_reference_of_another_digest_does_not_resolve() -> None:
    other = dict(OLD, digest="f" * 64)
    assert code_of(union_of(closure()), base(other)) == "closure_unknown"


def test_a_native_reference_needs_its_owners_seam() -> None:
    union = union_of(support(OLD, OBSERVATION))
    assert code_of(union, base(OLD)) == "reference_resolver_unavailable"
    assert code_of(union, base(OLD), natives()) == "reference_unresolved"


def test_the_seam_answers_only_a_subset_of_what_it_was_asked() -> None:
    union = union_of(support(OLD, OBSERVATION))
    extra = NativeRef("F2.NativeObservation", "elsewhere")
    for answer in ({NativeRef(**OBSERVATION)}, frozenset({NativeRef(**OBSERVATION), extra})):
        assert code_of(union, base(OLD), lambda _r, a=answer: a) == "reference_resolver_result"


def test_more_references_than_admitted_defer_before_any_is_resolved() -> None:
    accepted = base(OLD)
    union = union_of(closure(), relation(EVIDENCE))
    assert code_of(union, accepted, max_references=1) == "content_deferred_oversize"
    assert accepted.asked == []


SUPPORT = {"kind": "SupportAttachment", "id": "s-1", "version": "1", "digest": "5" * 64}


@pytest.mark.parametrize(
    "citing",
    [
        lambda: closure(SUPPORT),
        lambda: membership(support_refs=[SUPPORT]),
        lambda: relation(SUPPORT),
    ],
    ids=["closure", "identity-plan", "relation-plan"],
)
def test_a_support_attachment_of_the_same_generation_resolves_in_the_union(citing: Any) -> None:
    """Re-review MINOR-C (R04): a support attachment's own identity is an in-union referent,
    never asked of the base."""
    held = base(OLD)
    require_references(union_of(support(OLD), citing()), held, None, LIMITS)
    assert held.asked == [(VersionRef.from_json(OLD),)]


def test_exactly_the_admitted_number_of_references_is_resolved() -> None:
    """Re-review MINOR-C (R14): the bound admits exactly ``max_references``; one more defers."""
    union = union_of(closure(), relation(EVIDENCE))
    require_references(union, base(OLD, EVIDENCE), None, ContentLimits(max_references=2))
    assert code_of(union, base(OLD, EVIDENCE), max_references=1) == "content_deferred_oversize"


class Records:
    """The owner of accepted assertions, which are no artifacts."""

    kinds = frozenset({"AssertionVersion"})

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.asked: list[Any] = []

    def accepted(self, conn: Any, refs: Any, base_snapshot: Any, tenant_id: str) -> Any:
        self.asked.append((refs, base_snapshot, tenant_id))
        return self.answer


def test_a_record_reference_is_answered_only_by_its_owner() -> None:
    """ADR-289 §4: an accepted assertion is no artifact, so its owner is asked, and only for its
    own kinds."""
    old, evidence = (VersionRef.from_json(dict(r)) for r in (OLD, EVIDENCE))
    cut, conn = (("A", 1),), None
    artifacts = lambda refs: frozenset(refs)  # noqa: E731
    asked: Any = Records(frozenset({old}))
    found = with_records(conn, artifacts, asked, cut, "t1")((old, evidence))  # type: ignore[arg-type]
    assert found == {old, evidence} and asked.asked == [((old,), cut, "t1")]
    unknown: Any = Records(frozenset())
    assert with_records(conn, artifacts, unknown, cut, "t1")((old,)) == frozenset()  # type: ignore[arg-type]
    assert with_records(conn, artifacts, None, cut, "t1") is artifacts  # type: ignore[arg-type]
    for wrong in (frozenset({evidence}), {old}, None):
        owner: Any = Records(wrong)
        with pytest.raises(CommitRefusal, match="reference_resolver_result"):
            with_records(conn, artifacts, owner, cut, "t1")((old,))  # type: ignore[arg-type]
