"""Wizualizacja jednego scenariusza awarii: Dijkstra i ACO obok siebie (pygame).

    python run_visualization.py Geant2010 0 20 --failure edge
    python run_visualization.py Geant2010 16 25 --failure node --seed 1
    python run_visualization.py Deltacom --ants 40 --beta 4 --rho 0.3
    python run_visualization.py --help
"""
import argparse
import random

from src.structures_and_data.topology import load_topology
from src.visualization.app import SPEEDS, run
from src.visualization.frames import simulate


def main():
    parser = argparse.ArgumentParser(description="Wizualizacja: Dijkstra i ACO przed i po awarii")
    parser.add_argument("topology", nargs="?", default="Geant2010", help="nazwa topologii z data/raw/")
    parser.add_argument("source", nargs="?", help="id węzła źródłowego (bez niego para jest losowana)")
    parser.add_argument("target", nargs="?", help="id węzła docelowego")
    parser.add_argument("--failure", choices=["edge", "node"], default="edge",
                        help="awaria łącza albo węzła wspólnego dla obu tras,"
                             " a jeśli go nie ma, na trasie ACO (domyślnie edge)")
    parser.add_argument("--seed", type=int, default=0,
                        help="ziarno: para węzłów, wybór awarii i losowość mrówek (domyślnie 0)")
    parser.add_argument("--speed", type=float, default=10.0,
                        help=f"kroki na sekundę na starcie, zaokrąglane do {SPEEDS} (domyślnie 10)")

    aco = parser.add_argument_group("ACO")
    aco.add_argument("--ants", type=int, default=20, help="mrówki na iterację przed awarią (domyślnie 20)")
    aco.add_argument("--iterations", type=int, default=50, help="iteracje przed awarią (domyślnie 50)")
    aco.add_argument("--reroute-ants", type=int, default=10, help="mrówki na iterację po awarii (domyślnie 10)")
    aco.add_argument("--reroute-iterations", type=int, default=10, help="iteracje po awarii (domyślnie 10)")
    aco.add_argument("--alpha", type=float, default=1.0, help="waga feromonu (domyślnie 1)")
    aco.add_argument("--beta", type=float, default=2.0, help="waga heurystyki 1/opóźnienie (domyślnie 2)")
    aco.add_argument("--rho", type=float, default=0.1, help="parowanie feromonu na iterację, 0..1 (domyślnie 0.1)")
    aco.add_argument("--q", type=float, default=100.0, help="ilość feromonu zostawiana przez mrówkę (domyślnie 100)")
    args = parser.parse_args()

    graph = load_topology(args.topology)
    if args.source is None or args.target is None:
        args.source, args.target = random.Random(args.seed).sample(sorted(graph.nodes), 2)
    for node in (args.source, args.target):
        if node not in graph:
            parser.error(f"w topologii {args.topology} nie ma węzła {node} (id od 0 do {len(graph) - 1})")

    sim = simulate(graph, args.source, args.target, args.failure, args.seed,
                   aco_params={"alpha": args.alpha, "beta": args.beta, "rho": args.rho, "q": args.q},
                   num_ants=args.ants, num_iterations=args.iterations,
                   reroute_ants=args.reroute_ants, reroute_iterations=args.reroute_iterations)
    run(sim, args.topology, speed=args.speed)


if __name__ == "__main__":
    main()
