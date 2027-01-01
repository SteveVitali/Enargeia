"""The time of each content read over records in memory, on this host and without a database.

PYTHONPATH=. .venv/bin/python docs/build/reports/DATA02E-proof/read_times.py
"""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable
from typing import Any

from engine.codec import encode
from tests.support.content_inspection import ContentWorld, content, effect, node_of, pinning
from tests.support.semantic_eligibility import NOW, TENANT


def parts(partitions: int, each: int) -> list[dict[str, Any]]:
    """``each`` assertions to a partition, every one accepted under a use of its own."""
    return [
        content("PartitionContent", f"p-{p:03}",
                [effect(f"e-{p:03}-{n:03}") for n in range(each)], partition_id=str(p))
        for p in range(partitions)
    ]  # fmt: skip


def median(run: Callable[[], Any]) -> float:
    times = []
    for _ in range(3):
        start = time.perf_counter()
        run()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def main() -> None:
    print("partitions  assertions  MB     commit  judged last  partition  page")
    for count, each in ((5, 50), (10, 50), (20, 50), (40, 25)):
        world, bodies = ContentWorld(), parts(count, each)
        manifest = pinning("m", bodies)
        world.records.accept("g", manifest, *bodies)
        size = sum(len(encode(body)) for body in bodies) / 1e6
        reader, node = world.reader(), node_of(bodies[0])
        change = world.records.changes[TENANT, "g"]

        def reading(reader: Any = reader, world: Any = world) -> Any:
            return reader.reading(world.conn, TENANT, NOW)

        def release(reader: Any = reader, world: Any = world, change: Any = change) -> Any:
            return reader.released(world.conn, TENANT, change, lambda _: NOW)

        print(
            f"{count:10}  {count * each:10}  {size:5.2f}"
            f"  {median(lambda read=reading: read().commit('g')):6.2f}"
            f"  {median(release):11.3f}"
            f"  {median(lambda read=reading, node=node: read().partition(node)):9.3f}"
            f"  {median(lambda read=reading, node=node: read().artifact(node)):4.3f}"
        )


if __name__ == "__main__":
    main()
