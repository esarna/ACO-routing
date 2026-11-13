import math

from src.experiments.aco_baseline import run_aco
from src.experiments.dijkstra_baseline import run_failure_scenarios
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

TOLERANCE = 1e-9


def run_small():
    graph = load_topology("Ans")
    pairs = sample_pairs(graph, n_pairs=3, seed=0)
    baseline, failures = run_aco(graph, pairs, "Ans", seeds=[0, 1])
    return graph, pairs, baseline, failures


def test_baseline_has_row_per_pair_and_seed():
    _, pairs, baseline, _ = run_small()
    assert len(baseline) == len(pairs) * 2
    assert {"topology", "source", "target", "cost", "hops", "time_ms"} <= set(baseline.columns)
    found = baseline[baseline["found"]]
    assert (found["cost_ratio"] >= 1 - TOLERANCE).all()


def test_failures_use_same_edge_as_dijkstra():
    graph, pairs, _, failures = run_small()
    dijkstra_failures = run_failure_scenarios(graph, pairs, "Ans")
    expected = dict(zip(zip(dijkstra_failures["source"], dijkstra_failures["target"]),
                        dijkstra_failures["failed_edge"]))
    for _, row in failures.iterrows():
        assert row["failed_edge"] == expected[(row["source"], row["target"])]


def test_failure_costs_are_consistent():
    _, _, _, failures = run_small()
    for _, row in failures.iterrows():
        if row["disconnected"]:
            assert math.isinf(row["cost_after"])
        else:
            assert row["cost_ratio_vs_optimal"] >= 1 - TOLERANCE
            assert math.isclose(row["cost_ratio"], row["cost_after"] / row["cost_before"])
