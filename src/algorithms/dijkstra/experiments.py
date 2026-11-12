from pathlib import Path

import pandas as pd

from src.algorithms.dijkstra.dijkstra import dijkstra, reroute
from src.config import TOPOLOGIES
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology


def run_baseline(graph, pairs, topology):
    rows = []
    for s, t in pairs:
        r = dijkstra(graph, s, t)

        if r.path is not None:
            hops = len(r.path) - 1
        else:
            hops = None

        rows.append({
            "topology": topology,
            "source": s,
            "target": t,
            "cost": r.cost,
            "hops": hops,
            "time_ms": r.time,
        })
    return pd.DataFrame(rows)


def run_failure_scenarios(graph, pairs, topology):
    rows = []
    for s, t in pairs:
        before = dijkstra(graph, s, t)
        if before.path is None:
            continue

        failed_edge = (before.path[0], before.path[1])
        after = reroute(graph, s, t, failed_edges=[failed_edge])

        rows.append({
            "topology": topology,
            "source": s,
            "target": t,
            "failed_edge": failed_edge,
            "cost_before": before.cost,
            "cost_after": after.cost,
            "cost_ratio": after.cost / before.cost,
            "disconnected": after.path is None,
            "time_ms": after.time,
        })
    return pd.DataFrame(rows)


if __name__ == '__main__':
    for topology in TOPOLOGIES:
        graph = load_topology(topology)
        pairs = sample_pairs(graph, n_pairs=100, seed=0)
        Path("results").mkdir(exist_ok=True)
        baseline = run_baseline(graph, pairs, topology)
        baseline.to_csv(f"results/dijkstra_{topology}.csv", index=False)
        scenerios = run_failure_scenarios(graph, pairs, topology)
        scenerios.to_csv(f"results/dijkstra_failures_{topology}.csv", index=False)

