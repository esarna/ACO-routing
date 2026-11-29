import math

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.experiments.aco_baseline import NUM_ANTS, NUM_ITERATIONS, run_aco
from src.simulation import failure_candidates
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


def test_failure_hits_shared_edge_or_aco_route():
    graph, _, _, failures = run_small()
    assert len(failures) > 0
    for _, row in failures.iterrows():
        aco = AntColonyRouteFinder(graph, seed=row["seed"])
        aco_path = aco.find_route(row["source"], row["target"], NUM_ANTS, NUM_ITERATIONS).path
        on_aco = set(failure_candidates(aco_path, "edge"))
        on_both = on_aco & set(failure_candidates(dijkstra(graph, row["source"], row["target"]).path, "edge"))
        assert row["failed_edge"] in (on_both or on_aco)
        assert row["failure_source"] == ("common" if on_both else "aco")


def test_saved_times_are_ordered():
    _, _, baseline, failures = run_small()
    for frame in (baseline, failures):
        found = frame[frame["time_ms"].notna()]
        assert (found["first_route_time_ms"] <= found["time_ms"]).all()
        assert (found["time_ms"] <= found["total_time_ms"]).all()


def test_failure_costs_are_consistent():
    _, _, _, failures = run_small()
    for _, row in failures.iterrows():
        if row["disconnected"]:
            assert math.isinf(row["cost_after"])
        elif row["found_after"]:
            assert row["cost_ratio_vs_optimal"] >= 1 - TOLERANCE
            assert math.isclose(row["cost_ratio"], row["cost_after"] / row["cost_before"])
