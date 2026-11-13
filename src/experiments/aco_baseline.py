import math
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS, TOPOLOGIES
from src.metrics import adaptation_iteration, cost_ratio, route_hops
from src.simulation import apply_failure
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

# ten sam budżet co w src/simulation.py: run_scenario()
NUM_ANTS = 20
NUM_ITERATIONS = 50
REROUTE_ANTS = 10
REROUTE_ITERATIONS = 10


def run_aco(graph, pairs, topology, seeds):
    """Dla każdej pary i seeda: trasa ACO, potem awaria pierwszego łącza trasy Dijkstry i reroute ACO.

    Awaria jest ta sama co w dijkstra_baseline.run_failure_scenarios(), więc wyniki łączą się
    z results/dijkstra_failures_<topologia>.csv po (topology, source, target).
    """
    baseline_rows = []
    failure_rows = []
    for s, t in pairs:
        dijkstra_before = dijkstra(graph, s, t)
        optimal_before = dijkstra_before.cost if dijkstra_before.path is not None else None
        failed_edge = None
        failed_graph = None
        optimal_after = None
        if dijkstra_before.path is not None:
            failed_edge = (dijkstra_before.path[0], dijkstra_before.path[1])
            failed_graph = apply_failure(graph, "edge", failed_edge)
            dijkstra_after = dijkstra(failed_graph, s, t)
            optimal_after = dijkstra_after.cost if dijkstra_after.path is not None else None

        for seed in seeds:
            aco = AntColonyRouteFinder(graph, seed=seed)
            before = aco.find_route(s, t, num_ants=NUM_ANTS, num_iterations=NUM_ITERATIONS)
            found = before.path is not None
            baseline_rows.append({
                "topology": topology,
                "source": s,
                "target": t,
                "seed": seed,
                "found": found,
                "cost": before.cost,
                "hops": route_hops(before.path),
                "time_ms": before.time,
                "optimal_cost": optimal_before,
                "cost_ratio": cost_ratio(before.cost, optimal_before),
            })
            if not found or failed_edge is None:
                continue

            after = aco.reroute(failed_graph, s, t, num_ants=REROUTE_ANTS, num_iterations=REROUTE_ITERATIONS)
            # jak w run_scenario(): jeśli stara trasa przetrwała awarię i jest tańsza, zostaje
            failure_hit_aco_route = not nx.is_path(failed_graph, before.path)
            route_survived = False
            cost_after = after.cost
            if not failure_hit_aco_route:
                surviving_cost = nx.path_weight(failed_graph, before.path, "weight")
                if surviving_cost < cost_after:
                    cost_after = surviving_cost
                    route_survived = True

            disconnected = optimal_after is None
            failure_rows.append({
                "topology": topology,
                "source": s,
                "target": t,
                "seed": seed,
                "failed_edge": failed_edge,
                "cost_before": before.cost,
                "cost_after": cost_after,
                "cost_ratio": cost_after / before.cost,
                "disconnected": disconnected,
                "time_ms": after.time,
                "found_after": not math.isinf(cost_after),
                "failure_hit_aco_route": failure_hit_aco_route,
                "route_survived": route_survived,
                "optimal_after": optimal_after,
                "cost_ratio_vs_optimal": cost_ratio(cost_after, optimal_after),
                "adaptation_iteration": adaptation_iteration(after.history, optimal_after),
            })
    return pd.DataFrame(baseline_rows), pd.DataFrame(failure_rows)


if __name__ == "__main__":
    Path("results").mkdir(exist_ok=True)
    for topology in TOPOLOGIES:
        graph = load_topology(topology)
        pairs = sample_pairs(graph, n_pairs=100, seed=0)
        baseline, failures = run_aco(graph, pairs, topology, SEEDS)
        baseline.to_csv(f"results/aco_{topology}.csv", index=False)
        failures.to_csv(f"results/aco_failures_{topology}.csv", index=False)

        connected = failures[~failures["disconnected"]]
        print(f"== {topology} ==")
        print(f"  przed awarią: found_rate={baseline['found'].mean():.3f}  "
              f"median cost_ratio={baseline['cost_ratio'].median():.3f}  "
              f"median time_ms={baseline['time_ms'].median():.2f}")
        print(f"  po awarii:    scenariusze={len(failures)} (odcięte: {failures['disconnected'].sum()})  "
              f"median cost_ratio_vs_optimal={connected['cost_ratio_vs_optimal'].median():.3f}  "
              f"median time_ms={connected['time_ms'].median():.2f}")
