import random

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.simulation import choose_failed_edge, choose_failed_node, graph_after_failure

ADAPTATION_THRESHOLD = 1.05


def adaptation_iteration(history, optimal_cost, threshold=ADAPTATION_THRESHOLD):
    if optimal_cost is None:
        return None
    for entry in history:
        if entry["best_cost"] is not None and entry["best_cost"] <= threshold * optimal_cost:
            return entry["iteration"]
    return None


def variant_row(scenario, algorithm, result, optimal_cost):
    found = result.path is not None
    iteration = adaptation_iteration(result.history, optimal_cost)
    return {
        **scenario,
        "algorithm": algorithm,
        "found": found,
        "cost": result.cost if found else None,
        "optimal_cost": optimal_cost,
        "cost_ratio": result.cost / optimal_cost if found and optimal_cost is not None else None,
        "time_ms": result.time,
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

    if failed_element is None:
        return []

    if failure_kind == "edge":
        failed_graph = graph_after_failure(graph, failed_edges=[failed_element])
    else:
        failed_graph = graph_after_failure(graph, failed_nodes=[failed_element])

    dijkstra_after = dijkstra(failed_graph, source, target)
    optimal_after = dijkstra_after.cost if dijkstra_after.path is not None else None

    aco.rng = random.Random(reroute_seed)
    warm = aco.reroute(failed_graph, source, target,
                       num_ants=reroute_ants, num_iterations=reroute_iterations)

    cold_aco = AntColonyRouteFinder(failed_graph, seed=reroute_seed, **aco_params)
    cold = cold_aco.find_route(source, target, num_ants=reroute_ants, num_iterations=reroute_iterations)

    scenario = {
        "topology": topology,
        "source": source,
        "target": target,
        "seed": seed,
        "reroute_seed": reroute_seed,
        "failure_kind": failure_kind,
        "failed_element": failed_element,
    }
    return [
        variant_row(scenario, "aco_warm", warm, optimal_after),
        variant_row(scenario, "aco_cold", cold, optimal_after),
    ]
