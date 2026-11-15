"""Wizualizacja jednego scenariusza awarii: Dijkstra i ACO obok siebie (pygame).

    python run_visualization.py Geant2010 0 20 --failure edge
    python run_visualization.py Geant2010 16 25 --failure node --seed 1
    python run_visualization.py --help
"""
import argparse
import random

from src.structures_and_data.topology import load_topology
from src.visualization.app import run
from src.visualization.frames import simulate


def main():
    parser = argparse.ArgumentParser(description="Wizualizacja: Dijkstra i ACO przed i po awarii")
    parser.add_argument("topology", nargs="?", default="Geant2010")
    parser.add_argument("source", nargs="?")
    parser.add_argument("target", nargs="?")
    parser.add_argument("--failure", choices=["edge", "node"], default="edge")
    parser.add_argument("--seed", type=int, default=0, help="ziarno: para wezlow, wybor awarii i losowosc mrowek")
    parser.add_argument("--speed", type=float, default=10.0, help="kroki na sekunde na starcie (1, 2, 5, 10, 20 albo 40)")
    args = parser.parse_args()

    graph = load_topology(args.topology)
    if args.source is None or args.target is None:
        args.source, args.target = random.Random(args.seed).sample(sorted(graph.nodes), 2)

    sim = simulate(graph, args.source, args.target, args.failure, args.seed)
    run(sim, args.topology, speed=args.speed)


if __name__ == "__main__":
    main()
