"""Mutations of a journey selection (selector -> body), shared by the journey factories' tests.

Every mutation edits a deep copy of a built selection in place; nothing here edits a committed
fixture, digest or expected value."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from engine.codec import resolve_pointer, unescape

Selection = dict[str, Any]
Mutation = Callable[[Selection], None]


def at(selection: Selection, pointer: str) -> Any:
    """The node at a journey pointer (``/member/...``) of a selection."""
    member, _, rest = pointer.lstrip("/").partition("/")
    node = selection[f"/{member}"]
    return resolve_pointer(node, f"/{rest}") if rest else node


def put(pointer: str, value: Any) -> Mutation:
    """Replace the node at ``pointer`` by ``value``."""

    def mutate(selection: Selection) -> None:
        parent, _, last = pointer.rpartition("/")
        if not parent:
            selection[pointer] = value
            return
        container = at(selection, parent)
        key: Any = int(last) if isinstance(container, list) else unescape(last)
        container[key] = value

    return mutate


def drop(pointer: str) -> Mutation:
    """Remove the member or item at ``pointer`` (a whole owned member when it has one step)."""

    def mutate(selection: Selection) -> None:
        parent, _, last = pointer.rpartition("/")
        if not parent:
            del selection[pointer]
            return
        container = at(selection, parent)
        del container[int(last) if isinstance(container, list) else unescape(last)]

    return mutate


def swap(pointer: str, first: int, second: int) -> Mutation:
    """Exchange two items of the array at ``pointer``."""

    def mutate(selection: Selection) -> None:
        items = at(selection, pointer)
        items[first], items[second] = items[second], items[first]

    return mutate


def edit(pointer: str, change: Callable[[Any], None]) -> Mutation:
    """Apply ``change`` to the node at ``pointer`` in place."""

    def mutate(selection: Selection) -> None:
        change(at(selection, pointer))

    return mutate


def combined(*mutations: Mutation) -> Mutation:
    """Every mutation, in order."""

    def apply(selection: Selection) -> None:
        for mutate in mutations:
            mutate(selection)

    return apply


def reverse_members(pointer: str) -> Mutation:
    """Reverse the member order of the object at ``pointer`` (same members and values)."""

    def mutate(selection: Selection) -> None:
        node = at(selection, pointer)
        items = list(node.items())[::-1]
        node.clear()
        node.update(items)

    return mutate


def reported(problems: Any) -> set[tuple[str, str, str]]:
    return {(p.check, p.pointer, p.detail) for p in problems}


def checks_of(problems: Any) -> set[str]:
    return {p.check for p in problems}
