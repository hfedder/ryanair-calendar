#!/usr/bin/env python3
"""Alternative GTFS route search. Does not modify calendars."""

import bisect
import heapq
from collections import defaultdict

MAX_TRANSFERS = 4
MIN_CHANGE = 10
MAX_CHANGE = 45
MAX_EXPLORED = 100000


def find_routes(edges, start_ids, target_ids, ready, limit=10):
    """Find routes while tracking train changes and preserving alternatives."""
    departures = {
        sid: [edge[0] for edge in seq]
        for sid, seq in edges.items()
    }

    heap = []
    serial = 0

    for sid in start_ids:
        heapq.heappush(
            heap, (ready, 0, serial, sid, None, (), frozenset((sid,)))
        )
        serial += 1

    results = []
    explored = 0
    seen = defaultdict(int)

    while heap and explored < MAX_EXPLORED:
        arrival, changes, _, station, current_trip, path, visited = (
            heapq.heappop(heap)
        )
        explored += 1

        if path and station in target_ids:
            results.append(list(path))
            if len(results) >= limit * 5:
                break
            continue

        if changes > MAX_TRANSFERS:
            continue

        earliest = arrival + (MIN_CHANGE if path else 0)
        latest = min(
            arrival + (MAX_CHANGE if path else 360),
            ready + 720
        )

        seq = edges.get(station, [])
        lo = bisect.bisect_left(
            departures.get(station, []), earliest
        )

        for dep, end, destination, trip, train in seq[lo:]:
            if dep > latest:
                break

            if destination in visited:
                continue

            next_changes = changes
            if current_trip is not None and trip != current_trip:
                next_changes += 1

            if next_changes > MAX_TRANSFERS:
                continue

            key = (
                destination,
                trip,
                end,
                next_changes,
                len(path)
            )

            if seen[key] >= 3:
                continue

            seen[key] += 1

            segment = {
                "from_stop_id": station,
                "to_stop_id": destination,
                "departure": dep,
                "arrival": end,
                "train": train,
                "trip_id": trip,
            }

            heapq.heappush(
                heap,
                (
                    end,
                    next_changes,
                    serial,
                    destination,
                    trip,
                    path + (segment,),
                    visited | {destination},
                )
            )
            serial += 1

    results.sort(
        key=lambda p: (
            p[-1]["arrival"],
            sum(
                a["trip_id"] != b["trip_id"]
                for a, b in zip(p, p[1:])
            ),
            p[0]["departure"],
        )
    )

    distinct = []
    signatures = set()

    for path in results:
        signature = tuple(x["trip_id"] for x in path)

        if signature not in signatures:
            signatures.add(signature)
            distinct.append(path)

        if len(distinct) >= limit:
            break

    return distinct
