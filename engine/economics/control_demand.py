"""The current-control demand of a stated planning fixture (G6 ``P01_contract.json
/control_demand``).

``control_demand`` applies the G6 formulae to the fixture's own ``drivers``:

* controlled transitions: each source run's admission and close, each job's claim, renewals and
  completion (renewals stop before the job completes), policy and tenant changes, floor and
  effect reservations;
* release gates: each response takes one gate per started 64 KiB chunk and at least one even when
  empty, plus the job claims and the TX-A and TX-P checks. No positive cache answers a gate;
* class B reads: two heads per gate, the verification heads per transition, reconciliation,
  backup and effect reads;
* class A writes: two per transition (pending, then ready), failed compare-and-swaps, listings and
  every physical object written;
* retained storage: the mutable control heads plus each family's objects held for its retention,
  in provider-labelled GB-months of the stated period. No byte size is implied by that label.
  The PostgreSQL copies of the heads are separate storage and reported apart.

The result is a hypothetical steady plan, never observed traffic, a capacity, a permission, an
allowance claim or an invoice, and it applies no price. A driver given as ``None`` is unknown and
leaves every figure that needs it null and naming it. See ADR-252 §5.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

from .documents import EconomicsRefusal, Number, maybe_value
from .quantities import Quantity, Tally, count

CHUNK_BYTES: Final = 65536  # G5: one fresh gate per controlled chunk of at most 64 KiB
_TRANSITION_WRITES: Final = 2  # the pending and the ready Put
_GATE_READS: Final = 2  # the deployment and the scope head
INTERPRETATION: Final = "hypothetical steady planning fixture, not traffic, capacity or invoice"

# Every count of the fixture's ``drivers``, under its own name.
CONTROL_DRIVERS: Final = (
    "days", "source_runs", "controls_per_source_run", "jobs", "job_seconds", "renew_every_seconds",
    "claim_controls", "completion_controls", "policy_changes", "tenant_changes",
    "effect_reservations", "floor_reservations", "verification_reads_per_mutation",
    "failed_CAS_A", "reconciliation_reads", "ordinary_responses", "ordinary_response_bytes",
    "export_reads", "export_bytes", "TX_A_checks", "TX_P_checks", "backup_objects",
    "export_artifacts", "list_multipart_A", "backup_reads", "effect_reads_per_reservation",
    "current_heads", "R2_copies_per_head", "PG_copies_per_head",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class RetainedObjects:
    """One family of retained objects: how many per unit of ``driver`` (a counted driver's name),
    their physical copies, how often each is written (its creation is one write), how long it is
    kept and its provider-labelled GB (``None``: unknown)."""

    family: str
    driver: str
    objects_per_driver: int | None
    copies: int | None
    ttl_days: Number | None
    gb_per_object: Number | None
    writes_per_object: int | None = 1

    def __post_init__(self) -> None:
        if self.driver not in CONTROL_DRIVERS:
            raise EconomicsRefusal("invalid", "retained_driver")
        for value in (self.objects_per_driver, self.copies, self.writes_per_object):
            count(value, "retained")
        if self.writes_per_object == 0:
            raise EconomicsRefusal("invalid", "retained_writes")
        maybe_value(self.ttl_days, "ttl_days")
        maybe_value(self.gb_per_object, "gb_per_object")


@dataclass(frozen=True, slots=True)
class ControlDemand:
    """The transitions, gates, class A and class B requests, the retained storage per family and
    in all, and the separate PostgreSQL copies of the heads."""

    transitions: Quantity
    gates: Quantity
    class_a: Quantity
    class_b: Quantity
    retained: Mapping[str, Quantity]
    physical_gb_month: Quantity
    database_heads_gb: Quantity
    interpretation: str = INTERPRETATION


def _ceil_div(amount: int, size: int) -> int:
    return -(-amount // size)


def _chunks(size: int | None) -> int | None:
    return None if size is None else max(1, _ceil_div(size, CHUNK_BYTES))


def _merge(into: Tally, part: Tally, times: int = 1) -> None:
    into.total += part.total * times
    into.unknown += part.unknown


def control_demand(
    drivers: Mapping[str, int | None],
    retained: Sequence[RetainedObjects],
    *,
    gb_per_head: Number | None,
) -> ControlDemand:
    """The G6 control demand of ``drivers`` (module docstring)."""
    if set(drivers) != set(CONTROL_DRIVERS):
        raise EconomicsRefusal("invalid", "control_drivers_incomplete")
    if len({objects.family for objects in retained}) != len(retained):
        raise EconomicsRefusal("invalid", "retained_family_repeated")
    d = {name: count(value, "driver") for name, value in drivers.items()}
    if d["days"] == 0 or d["renew_every_seconds"] == 0:
        raise EconomicsRefusal("invalid", "driver_period")
    seconds, every = d["job_seconds"], d["renew_every_seconds"]

    transitions = Tally()
    transitions.add(source_runs=d["source_runs"],
                    controls_per_source_run=d["controls_per_source_run"])  # fmt: skip
    transitions.add(jobs=d["jobs"], claim_controls=d["claim_controls"])
    if seconds is None or every is None:
        transitions.add(jobs=d["jobs"], job_seconds=seconds, renew_every_seconds=every)
    else:
        transitions.add(jobs=d["jobs"], renewals=max(0, _ceil_div(seconds, every) - 1))
    transitions.add(jobs=d["jobs"], completion_controls=d["completion_controls"])
    for name in ("policy_changes", "tenant_changes", "floor_reservations", "effect_reservations"):
        transitions.add(**{name: d[name]})

    gates = Tally()
    gates.add(ordinary_responses=d["ordinary_responses"],
              ordinary_response_bytes=_chunks(d["ordinary_response_bytes"]))  # fmt: skip
    gates.add(export_reads=d["export_reads"], export_bytes=_chunks(d["export_bytes"]))
    gates.add(jobs=d["jobs"], claim_controls=d["claim_controls"])
    gates.add(TX_A_checks=d["TX_A_checks"])
    gates.add(TX_P_checks=d["TX_P_checks"])

    reads = Tally()
    _merge(reads, gates, _GATE_READS)
    verification = d["verification_reads_per_mutation"]
    if verification is None:
        reads.unknown.append("verification_reads_per_mutation")
    else:
        _merge(reads, transitions, verification)
    reads.add(reconciliation_reads=d["reconciliation_reads"])
    reads.add(backup_reads=d["backup_reads"])
    reads.add(effect_reservations=d["effect_reservations"],
              effect_reads_per_reservation=d["effect_reads_per_reservation"])  # fmt: skip

    writes = Tally()
    _merge(writes, transitions, _TRANSITION_WRITES)
    writes.add(failed_CAS_A=d["failed_CAS_A"])
    writes.add(list_multipart_A=d["list_multipart_A"])

    storage, families = Tally(), {}
    storage.add(current_heads=d["current_heads"], R2_copies_per_head=d["R2_copies_per_head"],
                gb_per_head=gb_per_head)  # fmt: skip
    for objects in retained:
        held = {objects.driver: d[objects.driver], "objects_per_driver": objects.objects_per_driver,
                "copies": objects.copies}  # fmt: skip
        writes.add(**held, writes_per_object=objects.writes_per_object)
        kept = Tally()
        kept.add(**held, ttl_days=objects.ttl_days, gb_per_object=objects.gb_per_object)
        if d["days"] is None:
            kept.unknown.append("days")
        else:
            kept.total = kept.total / Fraction(d["days"])
        families[objects.family] = kept.quantity("provider_GB_month")
        _merge(storage, kept)
    heads = Tally()
    heads.add(current_heads=d["current_heads"], PG_copies_per_head=d["PG_copies_per_head"],
              gb_per_head=gb_per_head)  # fmt: skip
    return ControlDemand(
        transitions.quantity("transition"),
        gates.quantity("gate"),
        writes.quantity("class_A_request"),
        reads.quantity("class_B_request"),
        families,
        storage.quantity("provider_GB_month"),
        heads.quantity("provider_GB_month"),
    )
