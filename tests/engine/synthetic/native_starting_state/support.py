"""Resealing of the native starting state used by its adverse tests."""

from __future__ import annotations

from engine.codec import fixture_python_json_ascii_sha256
from tests.engine.synthetic.mutations import Mutation, Selection


def resealed(mutate: Mutation) -> Mutation:
    """``mutate``, then the batch manifest and the packet fingerprint recomputed (and the receipt's
    copy of it), so that only the checks the change itself breaks report it."""

    def apply(selection: Selection) -> None:
        mutate(selection)
        batch = selection["/accepted_batch"]
        batch["manifest_hash"] = fixture_python_json_ascii_sha256(selection["/native_observations"])
        packet = selection["/parent_packet"]
        subject = {k: v for k, v in packet.items() if k != "fingerprint"}
        packet["fingerprint"]["hex"] = fixture_python_json_ascii_sha256(subject)
        selection["/consumer_receipt_boundary"]["packet_fingerprint"] = dict(packet["fingerprint"])

    return apply
