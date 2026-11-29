"""Runs one failure scenario: Dijkstra and ACO before and after the failure.

    python run_simulation.py Geant2010 0 20 --failure edge
    python run_simulation.py Geant2010 0 20 --failure node --seed 1
    python run_simulation.py --help
"""
import argparse
import random

from src.simulation import run_scenario
from src.structures_and_data.topology import load_topology


def format_value(value, unit=""):
    return "brak" if value is None else f"{value:.3f}{unit}"


def main():
    parser = argparse.ArgumentParser(description="Symulacja awarii: Dijkstra i ACO przed i po awarii")
    parser.add_argument("topology", nargs="?", default="Geant2010")
    parser.add_argument("source", nargs="?")
    parser.add_argument("target", nargs="?")
    parser.add_argument("--failure", choices=["edge", "node"], default="edge")
    parser.add_argument("--seed", type=int, default=0, help="ziarno: para wezlow, wybor awarii i losowosc mrowek")
    args = parser.parse_args()

    graph = load_topology(args.topology)
    if args.source is None or args.target is None:
        args.source, args.target = random.Random(args.seed).sample(sorted(graph.nodes), 2)

    rows = run_scenario(graph, args.topology, args.source, args.target, args.failure, args.seed)

    print(f"topologia: {args.topology}  ({args.source} -> {args.target})")
    sources = {"common": "wspólna część tras", "aco": "trasa ACO", "dijkstra": "trasa Dijkstry"}
    failed = rows[0]["failed_element"]
    print(f"awaria:    {args.failure} "
          + (f"{failed} ({sources[rows[0]['failure_source']]})" if failed else "(brak elementu do uszkodzenia)"))
    for row in rows:
        print(f"\n{row['algorithm']} / {row['phase']}")
        print(f"  trasa:          {' -> '.join(row['path']) if row['path'] else 'brak'}")
        print(f"  koszt:          {format_value(row['cost'], ' ms')}")
        print(f"  czas:           {format_value(row['time_ms'], ' ms')}")
        if row["algorithm"] == "aco":
            print(f"  iteracja:       {row['stable_iteration'] if row['stable_iteration'] is not None else 'brak'}")
            print(f"  maks. iteracji: {row['max_iterations']} ({format_value(row['total_time_ms'], ' ms')})")
            print(f"  pierwsza trasa: {format_value(row['first_route_time_ms'], ' ms')}")
            print(f"  do 5% od opt.:  {format_value(row['adaptation_time_ms'], ' ms')}")
        print(f"  cost_ratio:     {format_value(row['cost_ratio'])}")
        print(f"  disconnected:   {row['disconnected']}")
        if row["route_survived"] is not None:
            print(f"  route_survived: {row['route_survived']}")


if __name__ == "__main__":
    main()
