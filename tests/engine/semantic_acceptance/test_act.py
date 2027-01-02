"""The act around its transaction, without a database (ADR-285 §1, ADR-286 §§3, 7): which answers
it confirms, what its refusal says, and that nothing in it makes an identity."""

from __future__ import annotations

import copy
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, commit_change
from engine.canonical_commits import acceptance as kernel
from engine.canonical_content import ContentHandlers, ContentLimits
from engine.semantic_acceptance import AssertionIdentity, SemanticAcceptance
from engine.semantic_acceptance import act as act_module
from engine.semantic_acceptance.accepted_content import ChangeContent, Proposed
from engine.semantic_acceptance.act import NOT_LOOKED_UP
from engine.semantic_eligibility import (
    AssertionEligibility,
    EligibilityRefusal,
    SemanticEligibility,
)
from tests.support.bound_uses import JUDGED
from tests.support.canonical_commits import TENANT, accepted_proposal, decoded, gates
from tests.support.canonical_content import content_validator
from tests.support.change_cases import Staging
from tests.support.semantic_acceptance import IDENTITIES, acceptance, change
from tests.support.semantic_eligibility import AssertionWorld

STATUS = psycopg.pq.TransactionStatus


class Clock:
    """A connection that answers the time and nothing else."""

    def execute(self, query: bytes, *_: Any) -> Any:
        assert query == b"SELECT clock_timestamp()"
        return SimpleNamespace(fetchone=lambda: (JUDGED,))


class Judged:
    """The eligibility check, counted. Its n-th answer is ``n``."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.asked: list[Any] = []
        self.confirmed: list[Any] = []
        self.refusal: EligibilityRefusal | None = None

        def ask(_: Any, conn: Any, ref: Any, act: Any) -> Any:
            if self.refusal is not None:
                raise self.refusal
            self.asked.append(ref)
            return SimpleNamespace(number=len(self.asked), binding={})

        def confirm(_: Any, conn: Any, eligible: Any, now: Any) -> None:
            self.confirmed.append(eligible.number)
            if self.refusal is not None:
                raise self.refusal

        monkeypatch.setattr(SemanticEligibility, "require_current", ask)
        monkeypatch.setattr(SemanticEligibility, "confirm", confirm)
        monkeypatch.setattr(act_module, "require_stored_activation", lambda *_: None)


@pytest.fixture
def check(monkeypatch: pytest.MonkeyPatch) -> Judged:
    return Judged(monkeypatch)


def proposed(assertions: AssertionWorld, **changes: Any) -> Any:
    world: Any = Staging()
    return change(world, assertions, **changes)


def run(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, proposal: Any,
    transactions: Callable[..., Any],
) -> Any:  # fmt: skip
    """``commit`` with ``transactions(conn, first, then)`` in the place of the kernel's."""
    monkeypatch.setattr(
        act_module, "commit_change",
        lambda conn, _, *, first, then, **__: transactions(conn, first, then),
    )  # fmt: skip
    connection: Any = Clock()
    return acceptance(assertions).commit(connection, proposal, IDENTITIES, tenant_id=TENANT)


def test_only_the_last_transactions_answer_is_confirmed(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, check: Judged
) -> None:
    monkeypatch.setattr(SemanticAcceptance, "_record", lambda *_: ("rows",))

    def twice(conn: Any, first: Any, then: Any) -> Any:
        first(conn)  # this transaction is rolled back
        first(conn)
        return then(conn, "accepted")

    done = run(monkeypatch, assertions, proposed(assertions), twice)
    assert done.assertions == ("rows",)
    assert check.confirmed == [2]


def test_an_activation_lost_before_the_commit_refuses_the_rows(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, check: Judged
) -> None:
    def record(*_: Any) -> Any:
        check.refusal = EligibilityRefusal("forbidden", "authority_denied", "/authority_ref")
        return ()

    monkeypatch.setattr(SemanticAcceptance, "_record", record)
    with pytest.raises(CommitRefusal, match="authority_denied") as caught:
        run(monkeypatch, assertions, proposed(assertions),
            lambda conn, first, then: (first(conn), then(conn, "accepted")))  # fmt: skip
    assert NOT_LOOKED_UP not in caught.value.detail  # by now it was


def test_a_refusal_by_the_check_says_the_effect_was_not_looked_up(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, check: Judged
) -> None:
    check.refusal = EligibilityRefusal("forbidden", "authority_denied", "/authority_ref")
    with pytest.raises(CommitRefusal) as caught:
        run(monkeypatch, assertions, proposed(assertions), lambda conn, first, _: first(conn))
    found = caught.value
    assert (found.disposition, found.code) == ("forbidden", "authority_denied")
    assert found.detail == f"activation /authority_ref; {NOT_LOOKED_UP}"


def test_an_activation_named_many_times_is_judged_once(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, check: Judged
) -> None:
    def repeated(body: Any) -> None:
        (ref,) = body["effect"]["activation_refs"]
        body["effect"]["activation_refs"] = [copy.deepcopy(ref) for _ in range(256)]

    run_first = lambda conn, first, _: first(conn)  # noqa: E731
    run(monkeypatch, assertions, proposed(assertions, edit=repeated), run_first)
    assert len(check.asked) == 1


def test_only_the_one_check_itself_is_taken(assertions: AssertionWorld) -> None:
    class Lenient(AssertionEligibility):
        """A subclass may judge nothing."""

    real = assertions.handler()
    loose = Lenient(**{name: getattr(real, name) for name in real.__dataclass_fields__})
    with pytest.raises(TypeError, match="exactly"):
        SemanticAcceptance(content_validator(ContentHandlers().with_handler(loose)), gates())
    with pytest.raises(TypeError, match="exactly"):
        SemanticAcceptance(content_validator(), gates())


def test_an_identity_is_exactly_what_the_caller_minted(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld
) -> None:
    """08 §4: an ID is minted once in the staged effect, at random. Two sets of names for one
    content are written as they are, so nothing here derives a name from it."""
    proposal = proposed(assertions)
    bodies = accepted_bodies(assertions)
    accepted: Any = SimpleNamespace(
        replayed=False, members=(("A", 2), ("B", 2)), group_id="G2", receipt_ref=None
    )
    monkeypatch.setattr(act_module, "change_content", lambda *_: ChangeContent(bodies))
    monkeypatch.setattr(act_module, "change_lineage", lambda *_: {"edges": [], "roots": []})
    resting: list[Any] = []
    monkeypatch.setattr(act_module, "write_dependencies", lambda _, rows: resting.append(rows))
    for minted in ("7f3a", "c019"):
        written: dict[str, AssertionIdentity] = {}
        monkeypatch.setattr(
            act_module, "write_assertion",
            lambda _, identity, body, *__, w=written: w.update({body["effect_id"]: identity}),
        )  # fmt: skip
        monkeypatch.setattr(
            act_module, "read_accepted",
            lambda *_, w=written: [SimpleNamespace(effect_id=e, identity=i) for e, i in w.items()],
        )  # fmt: skip
        named = {e: AssertionIdentity(f"{minted}-{n}", "1") for n, e in enumerate(IDENTITIES)}
        connection: Any = None
        acceptance(assertions)._record(connection, proposal, named, accepted, TENANT)
        assert written == named
        assert resting[-1].keys() == set(named.values()) and all(resting[-1].values())


def accepted_bodies(assertions: AssertionWorld) -> dict[str, Proposed]:
    world: Any = Staging()
    change(world, assertions)
    effects = world.staged[-1]["assertion_effects"]
    return {b["effect_id"]: Proposed("A", copy.deepcopy(b)) for b in effects}


def test_a_replay_is_answered_only_under_the_accepted_identities(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld
) -> None:
    proposal, act = proposed(assertions), acceptance(assertions)
    accepted: Any = SimpleNamespace(replayed=True, members=(), group_id="G2")
    stored: Any = [SimpleNamespace(effect_id=e, identity=i) for e, i in IDENTITIES.items()]
    monkeypatch.setattr(act_module, "read_accepted", lambda *_: stored)
    content = ChangeContent(accepted_bodies(assertions))
    monkeypatch.setattr(act_module, "change_content", lambda *_: content)
    connection: Any = None
    assert act._record(connection, proposal, IDENTITIES, accepted, TENANT) == stored
    others = IDENTITIES | {"expected-status": AssertionIdentity("another", "1")}
    for named in (others, {"expected-status": IDENTITIES["expected-status"]}):
        with pytest.raises(CommitRefusal, match="accepted_identities_differ"):
            act._record(connection, proposal, named, accepted, TENANT)


def test_the_act_reads_back_within_its_validators_limits(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld
) -> None:
    given: list[Any] = []
    limits = ContentLimits(max_items=7)
    handlers = ContentHandlers().with_handler(assertions.handler())
    act = SemanticAcceptance(content_validator(handlers, limits=limits), gates())
    monkeypatch.setattr(act_module, "change_content", lambda *_: ChangeContent({}))
    monkeypatch.setattr(act_module, "read_accepted", lambda *found: given.append(found))
    accepted: Any = SimpleNamespace(replayed=True, members=(), group_id="G2")
    assert act._record(cast(Any, None), proposed(assertions), {}, accepted, TENANT) == ()
    assert given == [(None, TENANT, "G2", limits)]


# --- the kernel's first step ----------------------------------------------------------------
class Transactions:
    """A connection that follows its transaction: which one is open, and at what isolation."""

    closed = broken = False

    def __init__(self) -> None:
        self.info = SimpleNamespace(transaction_status=STATUS.IDLE)
        self.number, self.isolation = 0, ""

    def execute(self, query: bytes, params: Any = ()) -> Any:
        text = query.decode()
        if text.startswith("BEGIN"):
            self.info.transaction_status = STATUS.INTRANS
            self.number += 1
            self.isolation = text.removeprefix("BEGIN ISOLATION LEVEL ").lower()
        elif text == "COMMIT":
            self.info.transaction_status = STATUS.IDLE
        else:
            if self.info.transaction_status == STATUS.INERROR:
                raise psycopg.errors.InFailedSqlTransaction("aborted")
            assert "transaction_timestamp()" in text and "transaction_isolation" in text
        return SimpleNamespace(fetchone=lambda: (self.number, self.isolation))

    def commit(self) -> None:
        self.execute(b"COMMIT")

    rollback = commit


@pytest.mark.parametrize(
    ("statements", "refused"),
    [
        ((), False),
        ((b"COMMIT",), True),
        ((b"COMMIT", b"BEGIN ISOLATION LEVEL READ COMMITTED"), True),
        ((b"COMMIT", b"BEGIN ISOLATION LEVEL SERIALIZABLE"), True),
    ],
)
def test_a_first_step_stays_in_its_transaction(
    monkeypatch: pytest.MonkeyPatch, statements: tuple[bytes, ...], refused: bool
) -> None:
    seen: list[str] = []
    connection: Any = Transactions()

    def accept_change(conn: Any, *_: Any, **__: Any) -> str:
        seen.append(conn.isolation)
        return "accepted"

    monkeypatch.setattr(kernel, "accept_change", accept_change)

    def first(conn: Any) -> None:
        for statement in statements:
            conn.execute(statement)

    given: Any = {"validators": None, "gates": None, "retention_ref": "r", "first": first}
    proposal = decoded(accepted_proposal())
    if refused:
        with pytest.raises(CommitRefusal, match="transaction_left"):
            commit_change(connection, proposal, tenant_id=TENANT, **given)
        assert seen == []
    else:
        assert commit_change(connection, proposal, tenant_id=TENANT, **given) == "accepted"
        assert seen == ["serializable"]
    assert connection.info.transaction_status == STATUS.IDLE


def test_a_first_step_that_swallowed_a_database_error_is_refused() -> None:
    """The server refuses every further statement of the transaction until it is rolled back."""
    connection: Any = Transactions()

    def first(conn: Any) -> None:
        conn.info.transaction_status = STATUS.INERROR

    given: Any = {"validators": None, "gates": None, "retention_ref": "r", "first": first}
    with pytest.raises(CommitRefusal, match="transaction_left"):
        commit_change(connection, decoded(accepted_proposal()), tenant_id=TENANT, **given)
    assert connection.info.transaction_status == STATUS.IDLE


class Rows:
    """The owner of the rows of support attachments, and what it was asked."""

    category = "support_attachments"

    def __init__(self) -> None:
        self.asked: list[Any] = []
        self.answer: Any = None  # instead of the activations

    def activations(self, conn: Any, items: Any, tenant_id: str) -> Any:
        self.asked.append(("activations", list(items), tenant_id))
        return self.answer(items) if self.answer else [i["under"] for i in items]

    def write(self, conn: Any, item: Any, commit: Any, change: Any) -> None:
        self.asked.append(("write", item, commit))

    def require_written(self, conn: Any, items: Any, commits: Any, tenant_id: str) -> None:
        self.asked.append(("require_written", [i.body for i in items], commits, tenant_id))


def attaching(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, *rows: Rows
) -> tuple[SemanticAcceptance, Any, dict[str, Any], Any]:
    """The act over a change with one support attachment, and the owners ``rows``."""
    proposal = proposed(assertions)
    item = {"under": proposal.effect()["activation_refs"][0]}
    content = ChangeContent({}, ("support_attachments",),
                            {"support_attachments": (Proposed("B", item),)})  # fmt: skip
    monkeypatch.setattr(act_module, "change_content", lambda *_: content)
    monkeypatch.setattr(act_module, "change_lineage", lambda *_: {"edges": [], "roots": []})
    monkeypatch.setattr(act_module, "read_accepted", lambda *_: ())
    accepted: Any = SimpleNamespace(replayed=False, members=(("A", 2), ("B", 3)), group_id="G2",
                                    receipt_ref=None)  # fmt: skip
    handlers = ContentHandlers().with_handler(assertions.handler())
    return SemanticAcceptance(content_validator(handlers), gates(), rows), proposal, item, accepted


def test_other_content_is_written_by_its_owner_and_compared_on_every_answer(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld
) -> None:
    rows, connection = Rows(), cast(Any, None)
    act, proposal, item, accepted = attaching(monkeypatch, assertions, rows)
    compared = ("require_written", [item], {"A": 2, "B": 3}, TENANT)
    assert act._record(connection, proposal, {}, accepted, TENANT) == ()
    assert rows.asked == [("activations", [item], TENANT), ("write", item, ("B", 3)), compared]
    rows.asked.clear()
    accepted.replayed = True
    act._record(connection, proposal, {}, accepted, TENANT)
    assert rows.asked == [compared]


@pytest.mark.parametrize("replayed", [False, True])
def test_content_nobody_writes_is_refused_the_first_time_and_every_other(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, replayed: bool
) -> None:
    other = Rows()
    other.category = "membership_plans"
    for owners in ((), (other,)):
        act, proposal, _, accepted = attaching(monkeypatch, assertions, *owners)
        accepted.replayed = replayed
        with pytest.raises(CommitRefusal, match=r"content_rows_unowned: support_attachments$"):
            act._record(cast(Any, None), proposal, {}, accepted, TENANT)
    assert other.asked == []


@pytest.mark.parametrize(
    "answer",
    [lambda _: None, lambda _: "ab", lambda _: [], lambda _: [None], lambda _: {"x": 1},
     lambda items: [items[0]["under"]] * 2],
)  # fmt: skip
def test_an_owner_of_rows_that_names_no_activation_for_each_item_is_refused(
    monkeypatch: pytest.MonkeyPatch, assertions: AssertionWorld, answer: Any
) -> None:
    rows = Rows()
    rows.answer = answer
    act, proposal, _, accepted = attaching(monkeypatch, assertions, rows)
    with pytest.raises(CommitRefusal) as caught:
        act._record(cast(Any, None), proposal, {}, accepted, TENANT)
    found = caught.value.disposition, caught.value.code
    assert found == ("unavailable", "content_activations_malformed")
    assert [asked[0] for asked in rows.asked] == ["activations"]


def test_a_category_has_one_owner_of_its_rows(assertions: AssertionWorld) -> None:
    validator = content_validator(ContentHandlers().with_handler(assertions.handler()))
    own = Rows()
    own.category = "assertion_effects"
    for rows in ((Rows(), Rows()), (own,)):
        with pytest.raises(ValueError, match="one owner"):
            SemanticAcceptance(validator, gates(), rows)
