"""Jedna trasa algorytmem mrówkowym na wybranej topologii.

    python -m src.algorithms.aco Geant2010 0 20
    python -m src.algorithms.aco Geant2010 0 20 --ants 30 --iterations 100 --alpha 1 --beta 2 --rho 0.1
    python -m src.algorithms.aco Geant2010              # losowa para węzłów
"""
import argparse
import random

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.metrics import time_metrics
from src.structures_and_data.topology import load_topology
from src.algorithms.dijkstra.dijkstra import dijkstra


def main():
    parser = argparse.ArgumentParser(description="ACO: trasa źródło -> cel")
    parser.add_argument("topology", nargs="?", default="Geant2010")
    parser.add_argument("source", nargs="?")
    parser.add_argument("target", nargs="?")
    parser.add_argument("--ants", type=int, default=20)
    parser.add_argument("--iterations", type=int, default=50)
    parser.add_argument("--alpha", type=float, default=1.0)
    parser.add_argument("--beta", type=float, default=2.0)
    parser.add_argument("--rho", type=float, default=0.1)
    parser.add_argument("--q", type=float, default=100.0)
    parser.add_argument("--seed", type=int, default=0, help="ziarno: para węzłów i losowość mrówek")
    args = parser.parse_args()

    graph = load_topology(args.topology)
    if args.source is None or args.target is None:
        args.source, args.target = random.Random(args.seed).sample(sorted(graph.nodes), 2)

    router = AntColonyRouteFinder(graph, alpha=args.alpha, beta=args.beta, rho=args.rho, q=args.q, seed=args.seed)
    r = router.find_route(args.source, args.target, num_ants=args.ants, num_iterations=args.iterations)
    labels = [graph.nodes[n]["label"] for n in r.path] if r.path else None

    print(f"topologia: {args.topology}  ({args.source} -> {args.target})")
    print(f"trasa:     {r.path}")
    print(f"etykiety:  {labels}")
    print(f"koszt:     {r.cost:.3f} ms")
    times = time_metrics(r)
    if times["time_ms"] is not None:
        print(f"iteracja:  {times['stable_iteration']} (w niej znaleziono końcową trasę)")
        print(f"czas:      {times['time_ms']:.3f} ms do znalezienia tej trasy")
    print(f"budżet:    {times['max_iterations']} iteracji, {times['total_time_ms']:.3f} ms")

    # dla porównania: optimum z Dijkstry
    opt = dijkstra(graph, args.source, args.target)
    print(f"optimum (Dijkstra): {opt.cost:.3f} ms  -> ACO / optimum = {r.cost / opt.cost:.3f}")


if __name__ == "__main__":
    main()
