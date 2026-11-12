import random
import time
from pathlib import Path

import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import TOPOLOGIES
from src.simulation import choose_failed_edge, choose_failed_node, graph_after_failure
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

ADAPTATION_THRESHOLD = 1.05
OPTIMAL_RATIO = 1.000001
TIE_TOLERANCE = 1e-9


def adaptation_iteration(history, optimal_cost, threshold=ADAPTATION_THRESHOLD):
    if optimal_cost is None:
        return None
    for entry in history:
        if entry["best_cost"] is not None and entry["best_cost"] <= threshold * optimal_cost:
            return entry["iteration"]
    return None


def variant_row(scenario, algorithm, result, optimal_cost, time_ms):
    found = result.path is not None
    iteration = adaptation_iteration(result.history, optimal_cost)
    return {
        **scenario,
        "algorithm": algorithm,
        "found": found,
        "cost": result.cost if found else None,
        "optimal_cost": optimal_cost,
        "cost_ratio": result.cost / optimal_cost if found and optimal_cost is not None else None,
        "time_ms": time_ms,
        "adaptation_iteration": iteration,
        "adaptation_success": iteration is not None,
        "disconnected": optimal_cost is None,
    }


def compare_warm_cold(graph, topology, source, target, failure_kind, seed, reroute_seed,
                      aco_params=None, num_ants=20, num_iterations=50,
                      reroute_ants=10, reroute_iterations=10):
    aco_params = aco_params or {}
    aco = AntColonyRouteFinder(graph, seed=seed, **aco_params)
    aco_before = aco.find_route(source, target, num_ants=num_ants, num_iterations=num_iterations)

    if failure_kind == "edge":
        failed_element = choose_failed_edge(aco_before.path, seed)
    elif failure_kind == "node":
        failed_element = choose_failed_node(aco_before.path, seed)
    else:
        raise ValueError(f"Nieznany rodzaj awarii: {failure_kind}")

    if aco_before.path is None:
        return [], "no_initial_aco_route"
    if failed_element is None:
        return [], "no_failure_element"

    if failure_kind == "edge":
        failed_graph = graph_after_failure(graph, failed_edges=[failed_element])
    else:
        failed_graph = graph_after_failure(graph, failed_nodes=[failed_element])

    dijkstra_after = dijkstra(failed_graph, source, target)
    optimal_after = dijkstra_after.cost if dijkstra_after.path is not None else None

    warm_start = time.perf_counter()
    aco.rng = random.Random(reroute_seed)
    warm = aco.reroute(failed_graph, source, target,
                       num_ants=reroute_ants, num_iterations=reroute_iterations)
    warm_time_ms = (time.perf_counter() - warm_start) * 1000

    cold_start = time.perf_counter()
    cold_aco = AntColonyRouteFinder(failed_graph, seed=reroute_seed, **aco_params)
    cold = cold_aco.find_route(source, target, num_ants=reroute_ants, num_iterations=reroute_iterations)
    cold_time_ms = (time.perf_counter() - cold_start) * 1000

    scenario = {
        "topology": topology,
        "source": source,
        "target": target,
        "seed": seed,
        "reroute_seed": reroute_seed,
        "failure_kind": failure_kind,
        "failed_element": failed_element,
    }
    rows = [
        variant_row(scenario, "aco_warm", warm, optimal_after, warm_time_ms),
        variant_row(scenario, "aco_cold", cold, optimal_after, cold_time_ms),
    ]
    return rows, None


def run_experiment(topology, n_pairs, seeds, failure_kinds=("edge", "node")):
    graph = load_topology(topology)
    pairs = sample_pairs(graph, n_pairs, seed=0)
    rows = []
    counts = []
    for failure_kind in failure_kinds:
        skipped = {"no_initial_aco_route": 0, "no_failure_element": 0}
        attempted = 0
        for source, target in pairs:
            for seed in seeds:
                attempted += 1
                scenario_rows, skip_reason = compare_warm_cold(
                    graph, topology, source, target, failure_kind, seed, reroute_seed=1000 + seed)
                if skip_reason:
                    skipped[skip_reason] += 1
                rows += scenario_rows
        valid = attempted - sum(skipped.values())
        disconnected = sum(row["disconnected"] for row in rows
                           if row["failure_kind"] == failure_kind and row["algorithm"] == "aco_warm")
        counts.append({
            "topology": topology,
            "failure_kind": failure_kind,
            "attempted_scenarios": attempted,
            "valid_scenarios": valid,
            "skipped_scenarios": sum(skipped.values()),
            **skipped,
            "disconnected_scenarios": disconnected,
            "connected_scenarios": valid - disconnected,
        })
    return pd.DataFrame(rows), pd.DataFrame(counts)


def summarize_variants(raw):
    connected = raw[~raw["disconnected"]]
    summary = []
    for (failure_kind, algorithm), group in connected.groupby(["failure_kind", "algorithm"]):
        successes = group[group["adaptation_success"]]
        summary.append({
            "failure_kind": failure_kind,
            "algorithm": algorithm,
            "scenarios": len(group),
            "found_rate": group["found"].mean(),
            "mean_cost_ratio": group["cost_ratio"].mean(),
            "median_cost_ratio": group["cost_ratio"].median(),
            "optimal_rate": (group["cost_ratio"] <= OPTIMAL_RATIO).mean(),
            "adaptation_success_rate": group["adaptation_success"].mean(),
            "median_adaptation_iteration": successes["adaptation_iteration"].median(),
            "mean_time_ms": group["time_ms"].mean(),
            "median_time_ms": group["time_ms"].median(),
        })
    return pd.DataFrame(summary)


def summarize_pairs(raw):
    scenario_key = ["topology", "source", "target", "seed", "failure_kind"]
    connected = raw[~raw["disconnected"]]
    warm = connected[connected["algorithm"] == "aco_warm"].set_index(scenario_key)
    cold = connected[connected["algorithm"] == "aco_cold"].set_index(scenario_key)
    paired = warm.join(cold, lsuffix="_warm", rsuffix="_cold")

    summary = []
    for failure_kind, group in paired.groupby("failure_kind"):
        both = group[group["found_warm"] & group["found_cold"]]
        delta_ratio = both["cost_ratio_cold"] - both["cost_ratio_warm"]
        both_adapted = group[group["adaptation_success_warm"] & group["adaptation_success_cold"]]
        delta_iteration = both_adapted["adaptation_iteration_cold"] - both_adapted["adaptation_iteration_warm"]
        summary.append({
            "failure_kind": failure_kind,
            "scenarios": len(group),
            "both_found": len(both),
            "warm_only_found": (group["found_warm"] & ~group["found_cold"]).sum(),
            "cold_only_found": (~group["found_warm"] & group["found_cold"]).sum(),
            "neither_found": (~group["found_warm"] & ~group["found_cold"]).sum(),
            "warm_better": (delta_ratio > TIE_TOLERANCE).sum(),
            "cold_better": (delta_ratio < -TIE_TOLERANCE).sum(),
            "tie": (delta_ratio.abs() <= TIE_TOLERANCE).sum(),
            "mean_delta_cost_ratio": delta_ratio.mean(),
            "median_delta_cost_ratio": delta_ratio.median(),
            "both_adapted": len(both_adapted),
            "warm_adapted_faster": (delta_iteration > 0).sum(),
            "cold_adapted_faster": (delta_iteration < 0).sum(),
            "same_adaptation_iteration": (delta_iteration == 0).sum(),
            "median_delta_adaptation_iteration": delta_iteration.median(),
        })
    return pd.DataFrame(summary)


if __name__ == "__main__":
    Path("results").mkdir(exist_ok=True)
    for topology in TOPOLOGIES:
        raw, counts = run_experiment(topology, n_pairs=10, seeds=range(10))
        variants = summarize_variants(raw)
        pairs = summarize_pairs(raw)

        raw.to_csv(f"results/aco_memory_raw_{topology}.csv", index=False)
        counts.to_csv(f"results/aco_memory_counts_{topology}.csv", index=False)
        variants.to_csv(f"results/aco_memory_variants_{topology}.csv", index=False)
        pairs.to_csv(f"results/aco_memory_pairs_{topology}.csv", index=False)

        with pd.option_context("display.width", 200, "display.max_columns", None, "display.precision", 3):
            print(f"== {topology} ==")
            print(counts.to_string(index=False))
            print()
            print(variants[["failure_kind", "algorithm", "scenarios", "found_rate", "median_cost_ratio",
                            "optimal_rate", "adaptation_success_rate", "median_time_ms"]].to_string(index=False))
            print()
            print(pairs[["failure_kind", "both_found", "warm_only_found", "cold_only_found", "neither_found",
                         "warm_better", "cold_better", "tie", "median_delta_cost_ratio"]].to_string(index=False))
            print()
