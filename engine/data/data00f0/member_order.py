"""Member order of the 83 original C202 case rows, pinned without a serializer (ADR-026).

A case row's digest (``FixtureSchemaAssignment.row_sha256``) is taken under the declared C202
fixture codec, which sorts object members, so it cannot see a consistent member-reorder forgery
(both SEM00F views rewritten with the same members in another order). Cross-cutting invariant 9
requires member order to survive, so each case additionally pins the ordered sequence of the
member pointers of its row, in document order, as FUND02's order-preserving parser reads it
from the committed ``C202-contracts.json`` bytes: the SHA-256 of those pointers joined by line
feeds. No JSON serializer and no second codec is involved; the pins are a separate
mapping keyed by ``case_selector``, so ``C202_ASSIGNMENTS`` and its row digests are unchanged.

A row's member pointers cover its metadata members and every member of its body (``instance``),
recursively through objects and arrays (``/instance/artifact/digest``, ``/instance/items/0/id``).
No original member name holds a line feed (a test proves it), so the line-feed join of a
reordering of the original members is injective.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from engine.data.data00j0.pointer import escape
from engine.foundation.fund02.cjson import MAX_NESTING_DEPTH


def member_pointers(value: object) -> tuple[str, ...] | None:
    """Every object member's RFC 6901 pointer in document (insertion) order, depth first; each
    member's pointer precedes those inside its value. ``None`` for a value that is not a JSON
    tree this can order: a non-string member name or nesting deeper than ``MAX_NESTING_DEPTH``
    containers (so a cyclic value terminates). Iterative; reads containers only."""
    pointers: list[str] = []
    # (is a member, node, pointer, containers enclosing the node)
    stack: list[tuple[bool, object, str, int]] = [(False, value, "", 0)]
    while stack:
        is_member, node, here, depth = stack.pop()
        if is_member:
            pointers.append(here)
        if isinstance(node, dict):
            if depth >= MAX_NESTING_DEPTH or not all(isinstance(key, str) for key in node):
                return None
            children = [
                (True, item, f"{here}/{escape(key)}", depth + 1) for key, item in node.items()
            ]
        elif isinstance(node, list):
            if depth >= MAX_NESTING_DEPTH:
                return None
            children = [(False, item, f"{here}/{i}", depth + 1) for i, item in enumerate(node)]
        else:
            continue
        stack.extend(reversed(children))
    return tuple(pointers)


def member_order_sha256(value: object) -> str | None:
    """SHA-256 (hex) of ``member_pointers(value)`` joined by line feeds; ``None`` when the value
    has no member order (see ``member_pointers``). A surrogate in a presented member name is
    hashed as its code point (``surrogatepass``), never raised."""
    pointers = member_pointers(value)
    if pointers is None:
        return None
    return hashlib.sha256("\n".join(pointers).encode("utf-8", "surrogatepass")).hexdigest()


# member_order_sha256 of each case row as the FUND02 parser reads the committed C202-contracts.json
# bytes, per case group in index order (83 cases, C202_ASSIGNMENTS order; a test re-derives them).
_ORDER_BY_GROUP: Final = {
    "/x_review_journey/artifacts": (
        "d39aec4306e35a374a0ca75060a1180e61ea48f7c03a563e1e4d09884ead94fd",  # 0
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 1
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 2
        "e520c8687dbac954dbb24b770785afe187a2ddd8a5d73c7a121b41a55574346f",  # 3
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 4
        "e520c8687dbac954dbb24b770785afe187a2ddd8a5d73c7a121b41a55574346f",  # 5
        "272227699d0cba4454f3ee3e8231a8a6041dd1771e97f8ecf3209537af7ba5d4",  # 6
        "c79aa97e8b25544a4dc78ba4389413e8ddf4dcdd4ebec2687d589bdcf5c6efb7",  # 7
        "c79aa97e8b25544a4dc78ba4389413e8ddf4dcdd4ebec2687d589bdcf5c6efb7",  # 8
        "fda479eb7990261ec0a7177bb0942938d2837c1087e56b2914dd748cc19ef285",  # 9
        "457b5926863807c91381e6f4f36f42c5c1d198552a17536d2f94efde08c679c5",  # 10
        "c818935a25f73966e1499a78ff8eeb8aaaaac7769c9a237e4618a9530ca4be14",  # 11
        "2deca538956f1c77e6c28e47913a4b8b43b1704d94df8425be9b4419c29c304a",  # 12
        "616cf60f248d8ab848fe725dbe88de7713fd9d944500d1c4929d697c4ee98a8f",  # 13
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 14
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 15
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 16
        "f786c023d8bfc55b79bcef1d83f14f20762d0c5cc6c5d071a1f03c29f7648ae6",  # 17
        "08a69767719d241d17095b8f80ad7e3e520b7c958c9bd9cab8940f767afd6e18",  # 18
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 19
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 20
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 21
        "df1e4590dd600625924ce28d791758601ada9f5537fb617f3257ddedae3ecc43",  # 22
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 23
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 24
        "313f68390e68ddbf04bfa588ad8e2a8a952153ae60c2e6bb37c5aa179a95c44e",  # 25
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 26
        "385402cd4a5d9e18a527ab69d7f96ce33ea90930600dc3f4377918a5febeab5a",  # 27
        "385402cd4a5d9e18a527ab69d7f96ce33ea90930600dc3f4377918a5febeab5a",  # 28
        "84c2835a9af59445e62ecb869e28eb7a9fc50d9eefe498bb58bc2ac622085844",  # 29
        "fb01e54f618fa061788ace25eb96026353f861fb420a1df1eefd8726d0c25fac",  # 30
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 31
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 32
        "7915dae67fd59862b135ca8219531bdce66aec2c1f41386e462ed97fea219a74",  # 33
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 34
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 35
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 36
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 37
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 38
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 39
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 40
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 41
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 42
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 43
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 44
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 45
        "18275a60949f9f322e89738df96ded31100217359bdd5773c8072ace7485252b",  # 46
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 47
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 48
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 49
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 50
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 51
        "9b2b3e8e1cfc343d8f47abc29bfd7c73eb2b35dbb63a67d7afbcc0843eef340a",  # 52
        "da1e0d788255114fdcf121245d46b6464e225b2be140757f733e4a1c627677cd",  # 53
        "4979041b72fd103c2345dba540017453c1c40d9bc6f5c74ef67f7a7b4e4249ec",  # 54
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 55
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 56
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 57
        "1160a444e0f2cb650b99dd9ff30414144a3191f808fc92cd3204e1566d77f92d",  # 58
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 59
        "f3e25ca88abc71335e6c1f3ad6bf3b58dd05282628abc1b694d66cf2d9144458",  # 60
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 61
        "bcf7fa31bec0571fc33d9fb7f7455cfec9bbd718ab7003e54bb2bfe061e1900e",  # 62
        "bae7a87692615b681e66d61c3989e5e1d8e9d9474ae01bd5b5edb07c180e1cbb",  # 63
        "13eefbea619a3beb317d5c04e55b832d2d456fe4d1517212c55cb0c05a2a48a6",  # 64
        "d39aec4306e35a374a0ca75060a1180e61ea48f7c03a563e1e4d09884ead94fd",  # 65
    ),
    "/x_review_correction_instances": (
        "a2d87677c1edbcf601656ffa8e6343324b660e95dea23ad81eec0b0da550bb29",  # 0
        "6429acbd0c355322051bd49cae7c538b060b83916ee4b13fb064342edcde2797",  # 1
        "791f6007bc3ac959aa0499436dc681ba05361cea474f9ff5b8785166be778529",  # 2
        "bad68166c4c907fb5f4301ae3f2b25c27589ec4c582033381c99bc6ab1dfa6f5",  # 3
        "9a4971b05601b841d7151892fddc3699160428eac8d29c95d43626c74ab1aea9",  # 4
        "791f6007bc3ac959aa0499436dc681ba05361cea474f9ff5b8785166be778529",  # 5
        "14a6b24a4dc055ae583c4fa0960aafd5daab2b2adef65baf257b2d7dbcb36743",  # 6
    ),
    "/schema_instance_checks": (
        "a5679ecd1425a14161292270ae323b0ac97d09103af3f5aa0d34b3d1affa46af",  # 0
        "c6e7042ef969b305417a4838f06bf1974d859eb1ff361978beab976fb0ad2b90",  # 1
        "7daba67e7246e6cd8a592564128519de9bcaa150a4b344bb325b3c93a0d45442",  # 2
        "879355c2fe70d0465cfa47482ff64deaa2702de51aa07ff3c44902927d07c091",  # 3
        "4d744005bdf0295daa5525e94ee9b7eb3f9098f92ccadb52ea52c558f380868d",  # 4
        "a5679ecd1425a14161292270ae323b0ac97d09103af3f5aa0d34b3d1affa46af",  # 5
        "c6e7042ef969b305417a4838f06bf1974d859eb1ff361978beab976fb0ad2b90",  # 6
        "aec52262f1548961bb5a17aea7255b4988310af182f0b17aaaee6fa36f9a4a4d",  # 7
        "879355c2fe70d0465cfa47482ff64deaa2702de51aa07ff3c44902927d07c091",  # 8
        "4d744005bdf0295daa5525e94ee9b7eb3f9098f92ccadb52ea52c558f380868d",  # 9
    ),
}
C202_MEMBER_ORDER: Final[Mapping[str, str]] = MappingProxyType(
    {f"{group}/{i}": pin for group, pins in _ORDER_BY_GROUP.items() for i, pin in enumerate(pins)}
)
