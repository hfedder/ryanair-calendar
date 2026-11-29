#!/usr/bin/env python3
"""Diagnose GTFS connections to Nizza Monferrato on 7 December 2026."""
from datetime import date
import test_tog_december_2026_v2 as rail

DAY = date(2026, 12, 7)
READY = 15 * 60 + 50  # Milano Centrale, after BGY arrival
VIA = ("ASTI", "ALESSANDRIA")
DESTINATION = "NIZZA MONFERRATO"


def show_connection(path, stops):
    for leg in path:
        start = stops[leg["from_stop_id"]]["stop_name"]
        end = stops[leg["to_stop_id"]]["stop_name"]
        print(
            f"  {start} {rail.clock(leg['departure'])}"
            f" -> {end} {rail.clock(leg['arrival'])}"
            f" | Tog {leg['train']}"
        )


def main():
    trips, by_trip, names, cal, exceptions, stops = rail.load_gtfs()

    starts = rail.resolve(("MILANO CENTRALE",), names)
    destination = rail.resolve((DESTINATION,), names)

    if not starts or not destination:
        raise RuntimeError("Milano Centrale or Nizza missing from GTFS")

    edges = rail.departures_for_day(
        DAY, trips, by_trip, cal, exceptions
    )

    print(f"\nTOGDIAGNOSTIK: {DAY}")
    print("Start: Milano Centrale, klar kl. 15:50")

    for station in VIA:
        via_ids = rail.resolve((station,), names)

        print(f"\n=== VIA {station} ===")

        first_legs = rail.options(
            edges, starts, via_ids, READY, limit=10
        )

        if not first_legs:
            print("Ingen forbindelse til mellemstation")
            continue

        for first
