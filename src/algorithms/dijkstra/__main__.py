"""Jedna trasa Dijkstrą na wybranej topologii.

    python -m src.algorithms.dijkstra Geant2010 0 20
    python -m src.algorithms.dijkstra Geant2010          # losowa para węzłów
"""
import argparse
import random

from src.structures_and_data.topology import load_topology
from src.algorithms.dijkstra.dijkstra import dijkstra


def main():
    parser = argparse.ArgumentParser(description="Dijkstra: trasa źródło -> cel")
    parser.add_argument("topology", nargs="?", default="Geant2010")
    parser.add_argument("source", nargs="?")
    parser.add_argument("target", nargs="?")
    parser.add_argument("--seed", type=int, default=0, help="ziarno losowania pary węzłów")
    args = parser.parse_args()

    graph = load_topology(args.topology)
    if args.source is None or args.target is None:
        args.source, args.target = random.Random(args.seed).sample(sorted(graph.nodes), 2)

    r = dijkstra(graph, args.source, args.target)
    labels = [graph.nodes[n]["label"] for n in r.path] if r.path else None
    print(f"topologia: {args.topology}  ({args.source} -> {args.target})")
    print(f"trasa:     {r.path}")
    print(f"etykiety:  {labels}")
    print(f"koszt:     {r.cost:.3f} ms")
    print(f"czas:      {r.time:.3f} ms")


if __name__ == "__main__":
    main()
